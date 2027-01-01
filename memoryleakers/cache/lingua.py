"""Controllo della lingua della cache semantica (Documenti#265).

Una voce trovata sopra la soglia di similarità non si usa se è in un'altra lingua rispetto alla domanda: l'utente
riceverebbe la risposta nella lingua sbagliata. La lingua si riconosce con fastText (modello lid.176 compresso,
incluso in fast-langdetect), ignorando il testo tra virgolette, che è il contenuto da trattare e non la lingua della
richiesta. Se la domanda ha meno di `parole_minime` parole, o nessuna delle lingue ammesse raggiunge
`confidenza_minima`, la lingua è sconosciuta e vale solo la soglia.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, fields
from typing import TypedDict

from fast_langdetect import detect

TESTO_TRA_VIRGOLETTE = re.compile(r"«[^»]*»|\"[^\"]*\"|“[^”]*”")
LINGUE_CANDIDATE = 10


class ParametriControllo(TypedDict, total=False):
    attivo: bool
    lingue: Sequence[str]
    parole_minime: int
    confidenza_minima: float


@dataclass(frozen=True, slots=True)
class ControlloLingua:
    attivo: bool = True
    lingue: tuple[str, ...] = ("it", "en")
    parole_minime: int = 3
    confidenza_minima: float = 0.3

    @classmethod
    def da_configurazione(cls, parametri: ParametriControllo | None) -> "ControlloLingua":
        parametri = parametri or {}
        sconosciuti = set(parametri) - {f.name for f in fields(cls)}
        if sconosciuti:
            raise TypeError(f"Parametri sconosciuti in controllo_lingua: {sorted(sconosciuti)}")
        predefinito = cls()
        return cls(
            attivo=parametri.get("attivo", predefinito.attivo),
            lingue=tuple(parametri.get("lingue", predefinito.lingue)),
            parole_minime=parametri.get("parole_minime", predefinito.parole_minime),
            confidenza_minima=parametri.get("confidenza_minima", predefinito.confidenza_minima),
        )

    def riconosci(self, testo: str) -> str | None:
        richiesta = " ".join(TESTO_TRA_VIRGOLETTE.sub(" ", testo).split())
        if len(richiesta.split()) < self.parole_minime:
            return None
        for candidata in detect(richiesta, model="lite", k=LINGUE_CANDIDATE):
            lingua = str(candidata["lang"])
            if lingua in self.lingue and float(candidata["score"]) >= self.confidenza_minima:
                return lingua
        return None

    def ammette(self, domanda: str, voce: str) -> bool:
        if not self.attivo:
            return True
        lingua_domanda = self.riconosci(domanda)
        lingua_voce = self.riconosci(voce)
        return lingua_domanda is None or lingua_voce is None or lingua_domanda == lingua_voce
