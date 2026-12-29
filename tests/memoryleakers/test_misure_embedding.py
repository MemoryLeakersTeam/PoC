import csv
import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from memoryleakers.dataset.genera import CARTELLA as CARTELLA_DATASET
from memoryleakers.misure.embedding.confronto import (
    SENSIBILI,
    Coppia,
    Variante,
    auc,
    carica,
    confronta,
    conteggi,
    coseno,
    percentile,
    senza_altra_lingua,
    senza_sensibili,
    soglia_migliore,
)

PARAFRASI = Coppia("c001", "c002", "parafrasi", "hit")
SIMILE = Coppia("c001", "c004", "simile_diversa", "miss")
LINGUA = Coppia("c001", "c005", "altra_lingua", "miss")
LONTANA = Coppia("c001", "c006", "non_correlata", "miss")


def _similarita(valori: dict[Coppia, float]) -> dict[tuple[str, str], float]:
    return {(c.prima, c.seconda): s for c, s in valori.items()}


def test_carica_le_coppie_a_domanda_singola_del_dataset() -> None:
    domande, coppie = carica(CARTELLA_DATASET)

    assert len(coppie) == 150
    assert sum(c.esito == "hit" for c in coppie) == 90
    assert {c.tipo for c in coppie} == {"parafrasi", "simile_diversa", "altra_lingua", "non_correlata"}
    assert all(c.prima in domande and c.seconda in domande for c in coppie)


def test_la_domanda_e_l_ultimo_turno_della_conversazione(tmp_path: Path) -> None:
    conversazioni = [{"id": "c001", "turni": ["Ciao", "Password di Outlook?"]}, {"id": "c002", "turni": ["Altro"]}]
    (tmp_path / "conversazioni.jsonl").write_text("\n".join(json.dumps(c) for c in conversazioni), encoding="utf-8")
    (tmp_path / "coppie_attese.csv").write_text(
        "prima,seconda,tipo,esito\nc001,c002,parafrasi,hit\nc001,c002,contesto_diverso,miss\n", encoding="utf-8"
    )

    domande, coppie = carica(tmp_path)

    assert domande["c001"] == "Password di Outlook?"
    assert coppie == [Coppia("c001", "c002", "parafrasi", "hit")]


def test_coseno_non_dipende_dalla_lunghezza_dei_vettori() -> None:
    assert coseno([1.0, 0.0], [0.0, 3.0]) == 0.0
    assert coseno([1.0, 1.0], [2.0, 2.0]) == pytest.approx(1.0)
    assert coseno([1.0, 0.0], [-1.0, 0.0]) == pytest.approx(-1.0)


def test_conteggi_a_una_soglia() -> None:
    similarita = _similarita({PARAFRASI: 0.9, SIMILE: 0.85, LINGUA: 0.7})

    risultato = conteggi([PARAFRASI, SIMILE, LINGUA], similarita, 0.85)

    assert risultato == {"soglia": 0.85, "corretti": 1, "sbagliati": 1, "quota": 0.5}


def test_senza_hit_la_quota_e_zero() -> None:
    assert conteggi([PARAFRASI], _similarita({PARAFRASI: 0.5}), 0.9)["quota"] == 0.0


def test_la_soglia_migliore_trova_piu_parafrasi_con_almeno_l_80_per_cento_di_hit_corretti() -> None:
    parafrasi = [Coppia("c001", f"p{n}", "parafrasi", "hit") for n in range(4)]
    coppie = [*parafrasi, SIMILE]
    similarita = _similarita({**dict(zip(parafrasi, [0.95, 0.9, 0.8, 0.6], strict=True)), SIMILE: 0.85})

    migliore = soglia_migliore(coppie, similarita, [0.6, 0.8, 0.9])

    assert migliore == {"soglia": 0.6, "corretti": 4, "sbagliati": 1, "quota": 0.8}


def test_senza_una_soglia_che_raggiunge_l_80_per_cento_non_c_e_soglia_migliore() -> None:
    assert soglia_migliore([PARAFRASI, SIMILE], _similarita({PARAFRASI: 0.7, SIMILE: 0.9}), [0.6, 0.8]) is None


def test_auc_vale_uno_se_ogni_parafrasi_supera_ogni_coppia_da_non_servire() -> None:
    assert auc([PARAFRASI, SIMILE, LINGUA], _similarita({PARAFRASI: 0.9, SIMILE: 0.8, LINGUA: 0.5})) == 1.0


def test_auc_conta_mezzo_punto_per_i_pareggi() -> None:
    assert auc([PARAFRASI, SIMILE, LINGUA], _similarita({PARAFRASI: 0.8, SIMILE: 0.8, LINGUA: 0.9})) == 0.25


def test_senza_sensibili_toglie_solo_le_parafrasi_su_spesa_e_riassunti() -> None:
    sensibile = Coppia(min(SENSIBILI), "c999", "parafrasi", "hit")
    simile_sensibile = Coppia(min(SENSIBILI), "c998", "simile_diversa", "miss")

    assert senza_sensibili([PARAFRASI, sensibile, simile_sensibile]) == [PARAFRASI, simile_sensibile]
    assert len(SENSIBILI) == 18


def test_senza_altra_lingua_misura_auc_obiettivi_severi_e_simili_servite() -> None:
    parafrasi = [Coppia("c001", f"p{n}", "parafrasi", "hit") for n in range(100)]
    simili = [Coppia("c001", f"s{n}", "simile_diversa", "miss") for n in range(10)]
    valori = {c: 0.99 - n * 0.001 for n, c in enumerate(parafrasi)}
    valori |= {c: 0.9505 if n < 6 else 0.5 for n, c in enumerate(simili)}
    valori |= {LINGUA: 0.999}

    risultato = senza_altra_lingua([*parafrasi, *simili, LINGUA], _similarita(valori))

    assert risultato["coppie"] == 110
    assert risultato["auc"] == pytest.approx((6 * 40 + 4 * 100) / 1000)
    assert risultato["trovate_per_quota"] == {"0.80": 100, "0.90": 100, "0.95": 40}
    assert risultato["simile_diversa_servite_con_80_parafrasi"] == 6


def test_percentile_interpola_tra_i_valori() -> None:
    assert percentile([1.0, 2.0, 3.0, 4.0, 5.0], 50) == 3.0
    assert percentile([float(n) for n in range(1, 11)], 90) == pytest.approx(9.1)


class _OllamaFinto:
    def __init__(self, vettori: dict[str, list[float]]) -> None:
        self.vettori = vettori
        self.richieste: list[tuple[str, list[str]]] = []

    def __call__(self, modello: str, testi: Sequence[str]) -> list[list[float]]:
        self.richieste.append((modello, list(testi)))
        return [self.vettori[testo.removeprefix("query: ")] for testo in testi]


def _dataset(cartella: Path) -> None:
    domande = {"c001": "Password di Outlook?", "c002": "Ho perso la password di Outlook", "c004": "Password di GitHub?"}
    righe = [json.dumps({"id": i, "turni": [testo]}) for i, testo in domande.items()]
    (cartella / "conversazioni.jsonl").write_text("\n".join(righe), encoding="utf-8")
    (cartella / "coppie_attese.csv").write_text(
        "prima,seconda,tipo,esito\nc001,c002,parafrasi,hit\nc001,c004,simile_diversa,miss\n", encoding="utf-8"
    )


def test_confronta_scrive_similarita_riepilogo_e_modelli(tmp_path: Path) -> None:
    _dataset(tmp_path)
    ollama = _OllamaFinto(
        {
            "Password di Outlook?": [1.0, 0.0],
            "Ho perso la password di Outlook": [0.9, 0.1],
            "Password di GitHub?": [0.0, 1.0],
        }
    )
    tempi = iter(float(n) / 1000 for n in range(1000))
    risultati = tmp_path / "risultati"

    confronta(
        tmp_path,
        risultati,
        [Variante("finto"), Variante("finto", "query: ")],
        ollama,
        lambda: {"finto": "abc123"},
        lambda: next(tempi),
    )

    with open(risultati / "similarita.csv", encoding="utf-8") as file:
        righe = list(csv.DictReader(file))
    assert [(r["prefisso"], r["prima"], r["seconda"], r["similarita"]) for r in righe] == [
        ("False", "c001", "c002", "0.993884"),
        ("False", "c001", "c004", "0.000000"),
        ("True", "c001", "c002", "0.993884"),
        ("True", "c001", "c004", "0.000000"),
    ]
    riepilogo = json.loads((risultati / "riepilogo.json").read_text(encoding="utf-8"))
    assert [v["prefisso"] for v in riepilogo] == [False, True]
    assert riepilogo[0]["dimensioni"] == 2
    assert riepilogo[0]["auc"] == 1.0
    assert riepilogo[0]["migliore_150"]["corretti"] == 1
    assert riepilogo[0]["latenza_ms"] == pytest.approx({"p50": 1.0, "p90": 1.0})
    assert riepilogo[1]["latenza_ms"] is None
    assert riepilogo[0]["senza_altra_lingua"]["simile_diversa_servite_con_80_parafrasi"] is None
    assert (risultati / "modelli-ollama.txt").read_text(encoding="utf-8") == "finto abc123\n"
    assert any(testi == ["query: Password di Outlook?"] for _, testi in ollama.richieste)
