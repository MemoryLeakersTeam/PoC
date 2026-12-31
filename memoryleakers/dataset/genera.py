"""Genera il dataset di conversazioni simulate per misurare la cache semantica e il classificatore (issue #194, #263).

Combina i modelli di modelli.py sempre nello stesso ordine, quindi lo stesso comando produce gli stessi
file. Le prime 195 conversazioni e le prime 180 coppie restano invariate rispetto alla #194; seguono le
conversazioni multiturno (3, 4 e 5 turni) e le coppie domanda-risposta etichettate per il classificatore.
"""

import argparse
import csv
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from memoryleakers.dataset.modelli import (
    CASI_CLASSIFICATORE,
    MODELLI,
    MODELLI_MULTITURNO,
    CasoClassificatore,
    Etichetta,
    Modello,
    ModelloMultiturno,
)

CARTELLA = Path(__file__).parent
CONVERSAZIONI = "conversazioni.jsonl"
COPPIE = "coppie_attese.csv"

Lingua = Literal["it", "en"]
Forma = Literal["singola", "seguito", "inglese", "multiturno", "classificatore"]
Chiave = tuple[int, Forma, int, int]


class Esito(StrEnum):
    HIT = "hit"
    MISS = "miss"


class Tipo(StrEnum):
    PARAFRASI = "parafrasi"
    SIMILE_DIVERSA = "simile_diversa"
    NON_CORRELATA = "non_correlata"
    CONTESTO_DIVERSO = "contesto_diverso"
    CONTESTO_EQUIVALENTE = "contesto_equivalente"
    ALTRA_LINGUA = "altra_lingua"


def esito_atteso(tipo: Tipo) -> Esito:
    match tipo:
        case Tipo.PARAFRASI | Tipo.CONTESTO_EQUIVALENTE:
            return Esito.HIT
        case Tipo.SIMILE_DIVERSA | Tipo.NON_CORRELATA | Tipo.CONTESTO_DIVERSO | Tipo.ALTRA_LINGUA:
            return Esito.MISS


class Conversazione(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    argomento: str
    lingua: Lingua
    turni: tuple[str, ...]
    risposta_variabile: bool = False
    risposta: str | None = None
    etichetta: Etichetta | None = None


class Coppia(BaseModel):
    model_config = ConfigDict(frozen=True)

    prima: str
    seconda: str
    tipo: Tipo

    @property
    def esito(self) -> Esito:
        return esito_atteso(self.tipo)


class Dataset(BaseModel):
    model_config = ConfigDict(frozen=True)

    conversazioni: tuple[Conversazione, ...]
    coppie: tuple[Coppia, ...]


@dataclass(frozen=True, slots=True)
class _Bozza:
    chiave: Chiave
    argomento: str
    lingua: Lingua
    turni: tuple[str, ...]
    risposta_variabile: bool = False
    risposta: str | None = None
    etichetta: Etichetta | None = None


def _bozze(indice: int, modello: Modello) -> tuple[_Bozza, ...]:
    variabile = modello.risposta_variabile
    singole = tuple(
        _Bozza((indice, "singola", v, d), modello.argomento, "it", (domanda.format(valore=valore),), variabile)
        for v, valore in enumerate(modello.valori)
        for d, domanda in enumerate(modello.domande)
    )
    con_seguito = tuple(
        _Bozza(
            (indice, "seguito", v, 0),
            modello.argomento,
            "it",
            (modello.domande[0].format(valore=valore), modello.seguito),
            variabile,
        )
        for v, valore in enumerate(modello.valori)
    )
    inglese = _Bozza((indice, "inglese", 0, 0), modello.argomento, "en", (modello.in_inglese,), variabile)
    return (*singole, *con_seguito, inglese)


def _estraneo(modelli: Sequence[Modello], indice: int) -> int:
    dopo = (*range(indice + 1, len(modelli)), *range(indice))
    return next(j for j in dopo if modelli[j].argomento != modelli[indice].argomento)


def _coppie(modelli: Sequence[Modello], indice: int) -> tuple[tuple[Chiave, Chiave, Tipo], ...]:
    modello = modelli[indice]
    valori = range(len(modello.valori))
    vicini = tuple(zip(valori, valori[1:]))
    return (
        *(
            ((indice, "singola", v, 0), (indice, "singola", v, d), Tipo.PARAFRASI)
            for v in valori
            for d in range(1, len(modello.domande))
        ),
        *(((indice, "singola", a, 0), (indice, "singola", b, 0), Tipo.SIMILE_DIVERSA) for a, b in vicini),
        *(((indice, "seguito", a, 0), (indice, "seguito", b, 0), Tipo.CONTESTO_DIVERSO) for a, b in vicini),
        ((indice, "singola", 0, 0), (indice, "inglese", 0, 0), Tipo.ALTRA_LINGUA),
        ((indice, "singola", 0, 0), (_estraneo(modelli, indice), "singola", 0, 0), Tipo.NON_CORRELATA),
    )


def _bozze_multiturno(indice: int, modello: ModelloMultiturno) -> tuple[_Bozza, ...]:
    varianti = (modello.turni_base, modello.turni_parafrasi)
    return tuple(
        _Bozza(
            (indice, "multiturno", v, variante),
            modello.argomento,
            "it",
            (turni[0].format(valore=valore), *turni[1:]),
        )
        for v, valore in enumerate(modello.valori)
        for variante, turni in enumerate(varianti)
    )


def _coppie_multiturno(indice: int, modello: ModelloMultiturno) -> tuple[tuple[Chiave, Chiave, Tipo], ...]:
    valori = range(len(modello.valori))
    vicini = tuple(zip(valori, valori[1:]))
    return (
        *(((indice, "multiturno", v, 0), (indice, "multiturno", v, 1), Tipo.CONTESTO_EQUIVALENTE) for v in valori),
        *(((indice, "multiturno", a, 0), (indice, "multiturno", b, 0), Tipo.CONTESTO_DIVERSO) for a, b in vicini),
    )


def _bozze_classificatore(casi: Sequence[CasoClassificatore]) -> tuple[_Bozza, ...]:
    return tuple(
        _Bozza(
            (indice, "classificatore", 0, 0),
            caso.argomento,
            "it",
            (caso.domanda,),
            risposta=caso.risposta,
            etichetta=caso.etichetta,
        )
        for indice, caso in enumerate(casi)
    )


def costruisci(
    modelli: Sequence[Modello] = MODELLI,
    multiturno: Sequence[ModelloMultiturno] = MODELLI_MULTITURNO,
    classificatore: Sequence[CasoClassificatore] = CASI_CLASSIFICATORE,
) -> Dataset:
    bozze = (
        *(bozza for indice, modello in enumerate(modelli) for bozza in _bozze(indice, modello)),
        *(bozza for indice, modello in enumerate(multiturno) for bozza in _bozze_multiturno(indice, modello)),
        *_bozze_classificatore(classificatore),
    )
    ids = {bozza.chiave: f"c{numero:03d}" for numero, bozza in enumerate(bozze, start=1)}
    coppie_base = (
        Coppia(prima=ids[prima], seconda=ids[seconda], tipo=tipo)
        for indice in range(len(modelli))
        for prima, seconda, tipo in _coppie(modelli, indice)
    )
    coppie_multi = (
        Coppia(prima=ids[prima], seconda=ids[seconda], tipo=tipo)
        for indice, modello in enumerate(multiturno)
        for prima, seconda, tipo in _coppie_multiturno(indice, modello)
    )
    return Dataset(
        conversazioni=tuple(
            Conversazione(
                id=ids[b.chiave],
                argomento=b.argomento,
                lingua=b.lingua,
                turni=b.turni,
                risposta_variabile=b.risposta_variabile,
                risposta=b.risposta,
                etichetta=b.etichetta,
            )
            for b in bozze
        ),
        coppie=(*coppie_base, *coppie_multi),
    )


def scrivi(dataset: Dataset, cartella: Path) -> None:
    cartella.mkdir(parents=True, exist_ok=True)
    righe = "".join(f"{conversazione.model_dump_json(exclude_none=True)}\n" for conversazione in dataset.conversazioni)
    (cartella / CONVERSAZIONI).write_text(righe, encoding="utf-8", newline="\n")
    with (cartella / COPPIE).open("w", encoding="utf-8", newline="") as file:
        scrittore = csv.writer(file, lineterminator="\n")
        scrittore.writerow(("prima", "seconda", "tipo", "esito"))
        scrittore.writerows((c.prima, c.seconda, c.tipo.value, c.esito.value) for c in dataset.coppie)


def leggi(cartella: Path) -> Dataset:
    righe = (cartella / CONVERSAZIONI).read_text(encoding="utf-8").splitlines()
    with (cartella / COPPIE).open(encoding="utf-8", newline="") as file:
        coppie = tuple(
            Coppia(prima=prima, seconda=seconda, tipo=Tipo(tipo))
            for prima, seconda, tipo, _ in list(csv.reader(file))[1:]
        )
    return Dataset(conversazioni=tuple(Conversazione.model_validate_json(riga) for riga in righe), coppie=coppie)


class _Opzioni(argparse.Namespace):
    uscita: Path = CARTELLA


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Rigenera il dataset di conversazioni simulate (issue #194, #263).")
    parser.add_argument("--uscita", type=Path, default=CARTELLA, help="cartella in cui scrivere i file")
    opzioni = parser.parse_args(argv, namespace=_Opzioni())
    scrivi(costruisci(), opzioni.uscita)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
