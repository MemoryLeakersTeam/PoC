"""Confronta la cache esatta e la cache semantica di base di LiteLLM sul dataset della issue #194 (Documenti#195).

Per ogni cache riavvia il proxy con la sua configurazione, quindi Redis e la memoria del proxy partono vuoti.
Poi, per ogni coppia a domanda singola di coppie_attese.csv, manda al proxy la prima domanda e la seconda e
registra se la seconda arriva dalla cache, segnalato dall'header x-litellm-cache-key. Il proxy salva la voce in
background dopo aver risposto, quindi tra le due domande si aspetta PAUSA_SALVATAGGIO secondi. Ogni coppia usa un
namespace della cache suo, quindi parte da una cache vuota senza vedere le voci delle altre. Alla fine scrive
una riga per coppia e un riepilogo, anche senza le parafrasi la cui risposta cambia con la data o con chi chiede
(risposta_variabile nel dataset). Le risposte sono quelle del modello simulato: la misura non ha costi.
"""

import argparse
import csv
import json
import os
import subprocess
import time
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from urllib.request import Request, urlopen

from memoryleakers.dataset.genera import CARTELLA as CARTELLA_DATASET

CARTELLA_POC = Path(__file__).parents[1]
COMPOSE = CARTELLA_POC / "docker-compose.yml"
CARTELLA_RISULTATI = Path(__file__).parent / "risultati"
URL_PROXY = "http://127.0.0.1:4000"
TIPI_ESCLUSI = {"contesto_diverso"}
ATTESA_MASSIMA_PROXY = 120
TIMEOUT_RICHIESTA = 60
PAUSA_SALVATAGGIO = 0.5


class Cache(StrEnum):
    ESATTA = "esatta"
    SEMANTICA = "semantica"


CONFIGURAZIONI = {Cache.ESATTA: "config-cache-esatta.yaml", Cache.SEMANTICA: "config-cache-semantica.yaml"}


class Esito(StrEnum):
    HIT_CORRETTO = "hit_corretto"
    HIT_SBAGLIATO = "hit_sbagliato"
    MISS_CORRETTO = "miss_corretto"
    MISS_SBAGLIATO = "miss_sbagliato"


@dataclass(frozen=True)
class Coppia:
    prima: str
    seconda: str
    tipo: str
    atteso: str
    testo_prima: str
    testo_seconda: str
    risposta_variabile: bool = False


@dataclass(frozen=True)
class Riga:
    coppia: Coppia
    hit: bool
    esito: Esito


def carica_coppie(cartella: Path) -> list[Coppia]:
    with open(cartella / "conversazioni.jsonl", encoding="utf-8") as righe:
        conversazioni = {c["id"]: c for c in map(json.loads, righe)}
    with open(cartella / "coppie_attese.csv", encoding="utf-8") as file_coppie:
        return [
            Coppia(
                c["prima"],
                c["seconda"],
                c["tipo"],
                c["esito"],
                conversazioni[c["prima"]]["turni"][-1],
                conversazioni[c["seconda"]]["turni"][-1],
                conversazioni[c["prima"]]["risposta_variabile"],
            )
            for c in csv.DictReader(file_coppie)
            if c["tipo"] not in TIPI_ESCLUSI
        ]


def esito(atteso: str, hit: bool) -> Esito:
    if hit:
        return Esito.HIT_CORRETTO if atteso == "hit" else Esito.HIT_SBAGLIATO
    return Esito.MISS_CORRETTO if atteso == "miss" else Esito.MISS_SBAGLIATO


def _aspetta_il_salvataggio() -> None:
    time.sleep(PAUSA_SALVATAGGIO)


def misura(
    coppie: Sequence[Coppia],
    chiedi: Callable[[str, str], bool],
    attendi: Callable[[], None] = _aspetta_il_salvataggio,
    chiedi_seconda: Callable[[str, str], bool] | None = None,
) -> list[Riga]:
    righe: list[Riga] = []
    for coppia in coppie:
        spazio = f"{coppia.prima}-{coppia.seconda}"
        if chiedi(coppia.testo_prima, spazio):
            raise RuntimeError(f"La cache non era vuota: {coppia.prima} è stata servita dalla cache")
        attendi()
        hit = (chiedi_seconda or chiedi)(coppia.testo_seconda, spazio)
        righe.append(Riga(coppia, hit, esito(coppia.atteso, hit)))
    return righe


def riepiloga(righe: Sequence[Riga]) -> dict[str, object]:
    esiti = Counter(r.esito for r in righe)
    hit = esiti[Esito.HIT_CORRETTO] + esiti[Esito.HIT_SBAGLIATO]
    per_tipo: dict[str, dict[str, int]] = {}
    for riga in righe:
        conteggio = per_tipo.setdefault(riga.coppia.tipo, {"hit": 0, "miss": 0})
        conteggio["hit" if riga.hit else "miss"] += 1
    return {
        "coppie": len(righe),
        "hit": hit,
        "miss": len(righe) - hit,
        "esiti": {e.value: esiti[e] for e in Esito},
        "quota_hit_corretti": esiti[Esito.HIT_CORRETTO] / hit if hit else None,
        "per_tipo": per_tipo,
    }


def riepiloga_senza_risposte_variabili(righe: Sequence[Riga]) -> dict[str, object]:
    return riepiloga([r for r in righe if not (r.coppia.risposta_variabile and r.coppia.atteso == "hit")])


def scrivi_coppie(colonna: str, misure: Iterable[tuple[str, Sequence[Riga]]], cartella: Path) -> None:
    cartella.mkdir(parents=True, exist_ok=True)
    with open(cartella / "coppie.csv", "w", encoding="utf-8", newline="\n") as file_coppie:
        scrittore = csv.writer(file_coppie, lineterminator="\n")
        scrittore.writerow([colonna, "prima", "seconda", "tipo", "risposta_variabile", "atteso", "ottenuto", "esito"])
        for nome, righe in misure:
            for r in righe:
                c = r.coppia
                variabile = "sì" if c.risposta_variabile else "no"
                ottenuto = "hit" if r.hit else "miss"
                scrittore.writerow([nome, c.prima, c.seconda, c.tipo, variabile, c.atteso, ottenuto, r.esito])


def scrivi(misure: dict[Cache, list[Riga]], cartella: Path) -> None:
    scrivi_coppie("cache", misure.items(), cartella)
    riepilogo = {
        scelta.value: riepiloga(righe)
        | {
            "senza_risposte_variabili": riepiloga_senza_risposte_variabili(righe),
            "configurazione": CONFIGURAZIONI[scelta],
        }
        for scelta, righe in misure.items()
    }
    (cartella / "riepilogo.json").write_text(
        json.dumps(riepilogo, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


class Proxy:
    def __init__(self, url: str, chiave: str, modello: str = "finto") -> None:
        self.url = url
        self.chiave = chiave
        self.modello = modello

    def invia(self, percorso: str, corpo: dict[str, object]) -> tuple[dict[str, str], bytes]:
        richiesta = Request(
            f"{self.url}{percorso}",
            data=json.dumps(corpo).encode(),
            headers={"Authorization": f"Bearer {self.chiave}", "Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(richiesta, timeout=TIMEOUT_RICHIESTA) as risposta:
            return {k.lower(): v for k, v in risposta.headers.items()}, risposta.read()

    def chiedi(self, testo: str, spazio: str) -> bool:
        corpo: dict[str, object] = {
            "model": self.modello,
            "messages": [{"role": "user", "content": testo}],
            "cache": {"namespace": spazio},
        }
        intestazioni, _ = self.invia("/v1/chat/completions", corpo)
        return "x-litellm-cache-key" in intestazioni


def avvia_proxy(scelta: Cache, url: str) -> None:
    avvia(CONFIGURAZIONI[scelta], url)


def avvia(configurazione: str, url: str, ambiente: dict[str, str] | None = None) -> None:
    subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE), "--profile", "cache", "up", "-d", "--force-recreate"],
        env=os.environ | (ambiente or {}) | {"POC_CONFIG": configurazione},
        check=True,
    )
    scadenza = time.monotonic() + ATTESA_MASSIMA_PROXY
    while True:
        try:
            with urlopen(f"{url}/health/liveliness", timeout=5):
                return
        except OSError:
            if time.monotonic() > scadenza:
                raise
            time.sleep(2)


def main(argomenti: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", choices=[c.value for c in Cache], action="append", help="di default tutte e due")
    parser.add_argument("--dataset", type=Path, default=CARTELLA_DATASET)
    parser.add_argument("--uscita", type=Path, default=CARTELLA_RISULTATI)
    parser.add_argument("--url", default=URL_PROXY)
    opzioni = parser.parse_args(argomenti)

    proxy = Proxy(opzioni.url, os.environ["LITELLM_MASTER_KEY"])
    coppie = carica_coppie(opzioni.dataset)
    misure: dict[Cache, list[Riga]] = {}
    for scelta in [Cache(c) for c in opzioni.cache or list(Cache)]:
        avvia_proxy(scelta, opzioni.url)
        misure[scelta] = misura(coppie, proxy.chiedi)
    scrivi(misure, opzioni.uscita)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
