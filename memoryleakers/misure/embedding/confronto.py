"""Confronta i modelli di embedding open source serviti da Ollama sul dataset della issue #194 (Documenti#193).

Per ogni variante (modello, con o senza prefisso) calcola la similarità del coseno delle 150 coppie a domanda
singola di coppie_attese.csv. Da qui ricava, per ogni soglia, gli hit corretti e sbagliati; la soglia che trova
più parafrasi con almeno l'80% di hit corretti (D94), anche senza le parafrasi su spesa e riassunti, la cui
risposta nel prodotto cambia con la data e con chi chiede; l'AUC, che non dipende dalla soglia; gli stessi
indicatori senza le coppie altra_lingua, con obiettivi più severi. Per le varianti senza prefisso, cioè come le
usa la cache di LiteLLM, misura anche la latenza di un embedding. Scrive i dati grezzi, il riepilogo e i digest
dei modelli usati, così la misura si può ripetere con gli stessi modelli.
"""

import argparse
import csv
import json
import math
import statistics
import sys
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from urllib.request import Request, urlopen

from memoryleakers.dataset.genera import CARTELLA as CARTELLA_DATASET

CARTELLA_RISULTATI = Path(__file__).parent / "risultati"
URL_OLLAMA = "http://127.0.0.1:11434"
TIMEOUT_RICHIESTA = 600
RIPETIZIONI_LATENZA = 3
TIPI_ESCLUSI = {"contesto_diverso", "contesto_equivalente"}
QUOTA_MINIMA = 0.80
QUOTE_SEVERE = (0.80, 0.90, 0.95)
PARAFRASI_DA_TROVARE = 80
SOGLIE = [round(0.50 + passo / 100, 2) for passo in range(50)]
SOGLIE_FINI = [round(0.50 + passo / 2000, 4) for passo in range(1000)]
SENSIBILI = {f"c{numero:03d}" for numero in (*range(79, 88), *range(170, 179))}
ISTRUZIONE_QWEN = "Instruct: Given a question, retrieve questions that are semantically equivalent\nQuery: "


@dataclass(frozen=True)
class Variante:
    modello: str
    prefisso: str = ""


VARIANTI = (
    Variante("bge-m3"),
    Variante("paraphrase-multilingual"),
    Variante("granite-embedding:278m"),
    Variante("nomic-embed-text-v2-moe"),
    Variante("nomic-embed-text-v2-moe", "search_query: "),
    Variante("snowflake-arctic-embed2"),
    Variante("snowflake-arctic-embed2", "query: "),
    Variante("qwen3-embedding:0.6b"),
    Variante("qwen3-embedding:0.6b", ISTRUZIONE_QWEN),
)


@dataclass(frozen=True)
class Coppia:
    prima: str
    seconda: str
    tipo: str
    esito: str


Similarita = dict[tuple[str, str], float]
Embedding = Callable[[str, Sequence[str]], list[list[float]]]


def chiedi_ollama(modello: str, testi: Sequence[str]) -> list[list[float]]:
    corpo = json.dumps({"model": modello, "input": list(testi)}).encode()
    richiesta = Request(f"{URL_OLLAMA}/api/embed", corpo, {"Content-Type": "application/json"})
    with urlopen(richiesta, timeout=TIMEOUT_RICHIESTA) as risposta:
        return json.load(risposta)["embeddings"]


def digest_ollama() -> dict[str, str]:
    with urlopen(f"{URL_OLLAMA}/api/tags", timeout=TIMEOUT_RICHIESTA) as risposta:
        return {m["name"].removesuffix(":latest"): m["digest"][:12] for m in json.load(risposta)["models"]}


def carica(cartella: Path) -> tuple[dict[str, str], list[Coppia]]:
    with open(cartella / "conversazioni.jsonl", encoding="utf-8") as righe:
        conversazioni = [json.loads(riga) for riga in righe if riga.strip()]
    domande = {c["id"]: c["turni"][-1] for c in conversazioni}
    with open(cartella / "coppie_attese.csv", encoding="utf-8") as file:
        coppie = [Coppia(**riga) for riga in csv.DictReader(file) if riga["tipo"] not in TIPI_ESCLUSI]
    return domande, coppie


def coseno(primo: Sequence[float], secondo: Sequence[float]) -> float:
    prodotto = math.fsum(a * b for a, b in zip(primo, secondo, strict=True))
    return prodotto / (math.sqrt(math.fsum(a * a for a in primo)) * math.sqrt(math.fsum(b * b for b in secondo)))


def conteggi(coppie: Sequence[Coppia], similarita: Similarita, soglia: float) -> dict[str, float]:
    servite = [c for c in coppie if similarita[c.prima, c.seconda] >= soglia]
    corretti = sum(c.esito == "hit" for c in servite)
    sbagliati = len(servite) - corretti
    return {
        "soglia": soglia,
        "corretti": corretti,
        "sbagliati": sbagliati,
        "quota": corretti / len(servite) if servite else 0.0,
    }


def soglia_migliore(
    coppie: Sequence[Coppia], similarita: Similarita, soglie: Sequence[float] = SOGLIE, quota: float = QUOTA_MINIMA
) -> dict[str, float] | None:
    valide = [r for r in (conteggi(coppie, similarita, s) for s in soglie) if r["corretti"] and r["quota"] >= quota]
    return max(valide, key=lambda r: (r["corretti"], -r["sbagliati"])) if valide else None


def auc(coppie: Sequence[Coppia], similarita: Similarita) -> float:
    hit = [similarita[c.prima, c.seconda] for c in coppie if c.esito == "hit"]
    miss = [similarita[c.prima, c.seconda] for c in coppie if c.esito == "miss"]
    punti = sum(1.0 if h > m else 0.5 if h == m else 0.0 for h in hit for m in miss)
    return punti / (len(hit) * len(miss))


def senza_sensibili(coppie: Sequence[Coppia]) -> list[Coppia]:
    return [c for c in coppie if not (c.tipo == "parafrasi" and c.prima in SENSIBILI)]


def senza_altra_lingua(coppie: Sequence[Coppia], similarita: Similarita) -> dict[str, object]:
    rimaste = [c for c in coppie if c.tipo != "altra_lingua"]
    trovate = {}
    for quota in QUOTE_SEVERE:
        migliore = soglia_migliore(rimaste, similarita, SOGLIE_FINI, quota)
        trovate[f"{quota:.2f}"] = int(migliore["corretti"]) if migliore else 0
    parafrasi = sorted((similarita[c.prima, c.seconda] for c in rimaste if c.tipo == "parafrasi"), reverse=True)
    simili = None
    if len(parafrasi) >= PARAFRASI_DA_TROVARE:
        soglia = parafrasi[PARAFRASI_DA_TROVARE - 1]
        simili = sum(similarita[c.prima, c.seconda] >= soglia for c in rimaste if c.tipo == "simile_diversa")
    return {
        "coppie": len(rimaste),
        "auc": auc(rimaste, similarita),
        "trovate_per_quota": trovate,
        f"simile_diversa_servite_con_{PARAFRASI_DA_TROVARE}_parafrasi": simili,
    }


def percentile(valori: Sequence[float], quota: int) -> float:
    return statistics.quantiles(valori, n=100, method="inclusive")[quota - 1]


def _latenza(variante: Variante, testi: Sequence[str], chiedi: Embedding, orologio: Callable[[], float]) -> list[float]:
    tempi = []
    for _ in range(RIPETIZIONI_LATENZA):
        for testo in testi:
            inizio = orologio()
            chiedi(variante.modello, [testo])
            tempi.append((orologio() - inizio) * 1000)
    return tempi


def _misura(
    variante: Variante,
    domande: dict[str, str],
    coppie: Sequence[Coppia],
    chiedi: Embedding,
    orologio: Callable[[], float],
) -> tuple[Similarita, dict[str, object]]:
    usate = sorted({c.prima for c in coppie} | {c.seconda for c in coppie})
    testi = [variante.prefisso + domande[i] for i in usate]
    chiedi(variante.modello, testi[:1])
    vettori = dict(zip(usate, chiedi(variante.modello, testi), strict=True))
    similarita = {(c.prima, c.seconda): coseno(vettori[c.prima], vettori[c.seconda]) for c in coppie}
    migliore = soglia_migliore(coppie, similarita)
    sbagliati_per_tipo = Counter(
        c.tipo
        for c in coppie
        if migliore and c.esito == "miss" and similarita[c.prima, c.seconda] >= migliore["soglia"]
    )
    tempi = [] if variante.prefisso else _latenza(variante, testi, chiedi, orologio)
    riepilogo = {
        "modello": variante.modello,
        "prefisso": bool(variante.prefisso),
        "dimensioni": len(next(iter(vettori.values()))),
        "media_per_tipo": {
            tipo: statistics.mean(similarita[c.prima, c.seconda] for c in coppie if c.tipo == tipo)
            for tipo in sorted({c.tipo for c in coppie})
        },
        "auc": auc(coppie, similarita),
        "migliore_150": migliore,
        "sbagliati_per_tipo": dict(sorted(sbagliati_per_tipo.items())),
        "migliore_senza_sensibili": soglia_migliore(senza_sensibili(coppie), similarita),
        "senza_altra_lingua": senza_altra_lingua(coppie, similarita),
        "per_soglia": [conteggi(coppie, similarita, s) for s in SOGLIE],
        "latenza_ms": {"p50": percentile(tempi, 50), "p90": percentile(tempi, 90)} if tempi else None,
    }
    return similarita, riepilogo


def confronta(
    cartella_dataset: Path,
    cartella_risultati: Path,
    varianti: Sequence[Variante],
    chiedi: Embedding,
    digest: Callable[[], dict[str, str]],
    orologio: Callable[[], float],
) -> None:
    domande, coppie = carica(cartella_dataset)
    cartella_risultati.mkdir(parents=True, exist_ok=True)
    riepiloghi = []
    with open(cartella_risultati / "similarita.csv", "w", encoding="utf-8", newline="") as file:
        grezzo = csv.writer(file, lineterminator="\n")
        grezzo.writerow(["modello", "prefisso", "prima", "seconda", "tipo", "esito", "similarita"])
        for variante in varianti:
            similarita, riepilogo = _misura(variante, domande, coppie, chiedi, orologio)
            for c in coppie:
                valore = f"{similarita[c.prima, c.seconda]:.6f}"
                grezzo.writerow(
                    [variante.modello, bool(variante.prefisso), c.prima, c.seconda, c.tipo, c.esito, valore]
                )
            riepiloghi.append(riepilogo)
            sys.stderr.write(f"{variante.modello} prefisso={bool(variante.prefisso)} auc={riepilogo['auc']:.3f}\n")
    testo = json.dumps(riepiloghi, indent=2, ensure_ascii=False) + "\n"
    (cartella_risultati / "riepilogo.json").write_text(testo, encoding="utf-8")
    modelli = sorted({v.modello for v in varianti})
    disponibili = digest()
    righe = "".join(f"{m} {disponibili.get(m, 'mancante')}\n" for m in modelli)
    (cartella_risultati / "modelli-ollama.txt").write_text(righe, encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Confronta i modelli di embedding di Ollama sul dataset (Documenti#193)."
    )
    parser.add_argument("--risultati", type=Path, default=CARTELLA_RISULTATI)
    argomenti = parser.parse_args(argv)
    confronta(CARTELLA_DATASET, argomenti.risultati, VARIANTI, chiedi_ollama, digest_ollama, time.perf_counter)


if __name__ == "__main__":
    main()
