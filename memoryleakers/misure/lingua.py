"""Misura la cache semantica di Memory Leakers con e senza il controllo della lingua, a più soglie (Documenti#265).

Per ogni variante (soglia, controllo acceso o spento) scrive una configurazione presa da config-cache-memoryleakers.yaml
con quei due valori, riavvia il proxy con la cache nostra attiva e misura le coppie a domanda singola come
memoryleakers.misure.cache. L'immagine del proxy si costruisce una volta sola all'inizio, perché il compose la prende dal
repository. Con --tempi misura invece quanto costa il controllo della lingua a ogni ricerca e lo stampa, senza scrivere
file: i tempi cambiano da un'esecuzione all'altra, i file di risultati no.
"""

import argparse
import csv
import json
import os
import statistics
import subprocess
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import yaml

from memoryleakers.cache import ControlloLingua
from memoryleakers.dataset.genera import CARTELLA as CARTELLA_DATASET
from memoryleakers.misure.cache import (
    CARTELLA_POC,
    COMPOSE,
    URL_PROXY,
    Proxy,
    Riga,
    avvia,
    carica_coppie,
    misura,
    riepiloga,
    riepiloga_senza_risposte_variabili,
)

CONFIGURAZIONE_BASE = CARTELLA_POC / "config-cache-memoryleakers.yaml"
CONFIGURAZIONE_MISURA = "misure/config-misura-lingua.yaml"
CARTELLA_RISULTATI = Path(__file__).parent / "risultati" / "lingua"
AMBIENTE = {"MEMORYLEAKERS_CACHE_ENABLED": "true"}
RIPETIZIONI_TEMPI = 20


@dataclass(frozen=True)
class Variante:
    soglia: float
    controllo_lingua: bool

    @property
    def nome(self) -> str:
        return f"soglia-{self.soglia:.2f}-{'con' if self.controllo_lingua else 'senza'}-controllo"


VARIANTI = [
    Variante(0.85, False),
    Variante(0.80, True),
    Variante(0.85, True),
    Variante(0.86, True),
    Variante(0.87, True),
    Variante(0.90, True),
]


def _come_dizionario(valore: object, dove: str) -> dict[str, object]:
    if not isinstance(valore, dict):
        raise TypeError(f"{CONFIGURAZIONE_BASE.name}: {dove} non è una sezione")
    return {str(chiave): contenuto for chiave, contenuto in valore.items()}


def configurazione(variante: Variante) -> dict[str, object]:
    dati = _come_dizionario(yaml.safe_load(CONFIGURAZIONE_BASE.read_text(encoding="utf-8")), "il file")
    impostazioni = _come_dizionario(dati.get("litellm_settings"), "litellm_settings")
    parametri = _come_dizionario(impostazioni.get("cache_params"), "cache_params")
    controllo = _come_dizionario(parametri.get("controllo_lingua") or {}, "controllo_lingua")
    parametri["similarity_threshold"] = variante.soglia
    parametri["controllo_lingua"] = controllo | {"attivo": variante.controllo_lingua}
    impostazioni["cache_params"] = parametri
    dati["litellm_settings"] = impostazioni
    return dati


def scrivi(misure: dict[Variante, list[Riga]], cartella: Path) -> None:
    cartella.mkdir(parents=True, exist_ok=True)
    with open(cartella / "coppie.csv", "w", encoding="utf-8", newline="\n") as file_coppie:
        scrittore = csv.writer(file_coppie, lineterminator="\n")
        scrittore.writerow(
            [
                "soglia",
                "controllo_lingua",
                "prima",
                "seconda",
                "tipo",
                "risposta_variabile",
                "atteso",
                "ottenuto",
                "esito",
            ]
        )
        for variante, righe in misure.items():
            for r in righe:
                c = r.coppia
                scrittore.writerow(
                    [
                        f"{variante.soglia:.2f}",
                        "sì" if variante.controllo_lingua else "no",
                        c.prima,
                        c.seconda,
                        c.tipo,
                        "sì" if c.risposta_variabile else "no",
                        c.atteso,
                        "hit" if r.hit else "miss",
                        r.esito,
                    ]
                )
    riepilogo = {
        variante.nome: {"soglia": variante.soglia, "controllo_lingua": variante.controllo_lingua}
        | riepiloga(righe)
        | {"senza_risposte_variabili": riepiloga_senza_risposte_variabili(righe)}
        for variante, righe in misure.items()
    }
    (cartella / "riepilogo.json").write_text(
        json.dumps(riepilogo, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def tempi(testi: Sequence[str], ripetizioni: int) -> dict[str, float | int]:
    controllo = ControlloLingua()
    controllo.ammette(testi[0], testi[0])
    durate: list[float] = []
    for _ in range(ripetizioni):
        for testo in testi:
            inizio = time.perf_counter_ns()
            controllo.ammette(testo, testo)
            durate.append((time.perf_counter_ns() - inizio) / 1e6)
    percentili = statistics.quantiles(durate, n=100, method="inclusive")
    return {
        "testi": len(testi),
        "ripetizioni": ripetizioni,
        "core": os.cpu_count() or 0,
        "p50_ms": round(percentili[49], 4),
        "p90_ms": round(percentili[89], 4),
    }


def main(argomenti: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tempi", action="store_true", help="misura solo il tempo del controllo della lingua")
    parser.add_argument("--dataset", type=Path, default=CARTELLA_DATASET)
    parser.add_argument("--uscita", type=Path, default=CARTELLA_RISULTATI)
    parser.add_argument("--url", default=URL_PROXY)
    opzioni = parser.parse_args(argomenti)

    coppie = carica_coppie(opzioni.dataset)
    if opzioni.tempi:
        testi = list(dict.fromkeys(t for c in coppie for t in (c.testo_prima, c.testo_seconda)))
        sys.stdout.write(json.dumps(tempi(testi, RIPETIZIONI_TEMPI)) + "\n")
        return 0

    proxy = Proxy(opzioni.url, os.environ["LITELLM_MASTER_KEY"])
    subprocess.run(["docker", "compose", "-f", str(COMPOSE), "build", "litellm"], check=True)
    file_configurazione = CARTELLA_POC / CONFIGURAZIONE_MISURA
    misure: dict[Variante, list[Riga]] = {}
    try:
        for variante in VARIANTI:
            file_configurazione.write_text(yaml.safe_dump(configurazione(variante), sort_keys=False), encoding="utf-8")
            avvia(CONFIGURAZIONE_MISURA, opzioni.url, AMBIENTE)
            misure[variante] = misura(coppie, proxy.chiedi)
    finally:
        file_configurazione.unlink(missing_ok=True)
    scrivi(misure, opzioni.uscita)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
