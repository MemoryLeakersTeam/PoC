"""Verifica che la cache del gruppo sia condivisa tra utenti, team e modelli (Documenti#264).

Misura due volte le coppie a domanda singola di memoryleakers.misure.cache, con la cache nostra attiva e vuota: prima le
due domande sono dello stesso utente, poi la seconda è di un altro utente, di un altro team e per un altro modello. Gli
esiti devono coincidere coppia per coppia, altrimenti lo script elenca le coppie diverse ed esce con 1. L'immagine del
proxy si costruisce una volta sola all'inizio, perché il compose la prende dal repository. Gli utenti esistono solo
durante la misura: alla fine si eliminano i team e con loro le chiavi, che non si scrivono mai su file o a schermo.
"""

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from memoryleakers.dataset.genera import CARTELLA as CARTELLA_DATASET
from memoryleakers.misure.cache import (
    COMPOSE,
    URL_PROXY,
    Coppia,
    Proxy,
    Riga,
    avvia,
    carica_coppie,
    misura,
    riepiloga,
    riepiloga_senza_risposte_variabili,
    scrivi_coppie,
)

CONFIGURAZIONE = "config-cache-memoryleakers.yaml"
AMBIENTE = {"MEMORYLEAKERS_CACHE_ENABLED": "true", "POC_CONFIG": CONFIGURAZIONE}
CARTELLA_RISULTATI = Path(__file__).parent / "risultati" / "condivisa"
DURATA_CHIAVI = "1h"


@dataclass(frozen=True)
class Utente:
    chiave: str = field(repr=False)
    team: str


def _crea(amministratore: Proxy, percorso: str, corpo: dict[str, object], campo: str) -> str:
    _, contenuto = amministratore.invia(percorso, corpo)
    return str(json.loads(contenuto)[campo])


def crea_utente(url: str, chiave_master: str, nome: str) -> Utente:
    amministratore = Proxy(url, chiave_master)
    team = _crea(amministratore, "/team/new", {"team_alias": nome}, "team_id")
    try:
        richiesta: dict[str, object] = {"user_id": nome, "team_id": team, "duration": DURATA_CHIAVI}
        return Utente(_crea(amministratore, "/key/generate", richiesta, "key"), team)
    except Exception:
        elimina_team(url, chiave_master, [team])
        raise


def elimina_team(url: str, chiave_master: str, team: Sequence[str]) -> None:
    Proxy(url, chiave_master).invia("/team/delete", {"team_ids": list(team)})


@contextmanager
def utente_temporaneo(url: str, chiave_master: str, nome: str) -> Iterator[Utente]:
    utente = crea_utente(url, chiave_master, nome)
    try:
        yield utente
    finally:
        elimina_team(url, chiave_master, [utente.team])


def esiti_diversi(prima: Sequence[Riga], seconda: Sequence[Riga]) -> list[Coppia]:
    return [a.coppia for a, b in zip(prima, seconda, strict=True) if a.hit != b.hit]


def scrivi(misure: dict[str, list[Riga]], cartella: Path) -> None:
    scrivi_coppie("misura", misure.items(), cartella)
    riepilogo = {
        nome: riepiloga(righe) | {"senza_risposte_variabili": riepiloga_senza_risposte_variabili(righe)}
        for nome, righe in misure.items()
    }
    (cartella / "riepilogo.json").write_text(
        json.dumps(riepilogo, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def main(argomenti: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=CARTELLA_DATASET)
    parser.add_argument("--uscita", type=Path, default=CARTELLA_RISULTATI)
    parser.add_argument("--url", default=URL_PROXY)
    opzioni = parser.parse_args(argomenti)

    chiave_master = os.environ["LITELLM_MASTER_KEY"]
    coppie = carica_coppie(opzioni.dataset)
    subprocess.run(["docker", "compose", "-f", str(COMPOSE), "build", "litellm"], env=os.environ | AMBIENTE, check=True)
    avvia(CONFIGURAZIONE, opzioni.url, AMBIENTE)
    with (
        utente_temporaneo(opzioni.url, chiave_master, "misura-condivisa-1") as primo,
        utente_temporaneo(opzioni.url, chiave_master, "misura-condivisa-2") as secondo,
    ):
        chiedi = Proxy(opzioni.url, primo.chiave).chiedi
        un_utente = misura(coppie, chiedi)
        avvia(CONFIGURAZIONE, opzioni.url, AMBIENTE)
        due_utenti = misura(coppie, chiedi, chiedi_seconda=Proxy(opzioni.url, secondo.chiave, "finto-2").chiedi)
    scrivi({"un_utente": un_utente, "due_utenti": due_utenti}, opzioni.uscita)

    diverse = esiti_diversi(un_utente, due_utenti)
    if diverse:
        elenco = ", ".join(f"{c.prima}-{c.seconda}" for c in diverse)
        sys.stdout.write(f"La cache non è condivisa, esiti diversi in {len(diverse)} coppie: {elenco}\n")
        return 1
    sys.stdout.write(f"La cache è condivisa: stessi esiti in {len(coppie)} coppie\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
