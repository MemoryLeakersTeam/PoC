import csv
import json
from collections.abc import Callable
from pathlib import Path

import pytest

from memoryleakers.dataset.genera import CARTELLA as CARTELLA_DATASET
from memoryleakers.misure import cache
from memoryleakers.misure.cache import (
    Cache,
    Coppia,
    Esito,
    Proxy,
    Riga,
    carica_coppie,
    esito,
    misura,
    riepiloga,
    scrivi,
)

OUTLOOK = Coppia("c001", "c002", "parafrasi", "hit", "Password di Outlook?", "Ho perso la password di Outlook")
GITHUB = Coppia("c001", "c004", "simile_diversa", "miss", "Password di Outlook?", "Password di GitHub?")
SPESA = Coppia("c079", "c080", "parafrasi", "hit", "Quanto abbiamo speso?", "Qual è la spesa?", risposta_variabile=True)


def _cache_finta(hit_dopo: dict[str, set[str]]) -> tuple[Callable[[str, str], bool], list[tuple[str, str]]]:
    salvate: dict[str, list[str]] = {}
    richieste: list[tuple[str, str]] = []

    def chiedi(testo: str, spazio: str) -> bool:
        richieste.append((spazio, testo))
        voci = salvate.setdefault(spazio, [])
        hit = any(testo == voce or testo in hit_dopo.get(voce, set()) for voce in voci)
        voci.append(testo)
        return hit

    return chiedi, richieste


def test_carica_le_coppie_a_domanda_singola_del_dataset() -> None:
    coppie = carica_coppie(CARTELLA_DATASET)

    assert len(coppie) == 150
    assert {c.tipo for c in coppie} == {"parafrasi", "simile_diversa", "altra_lingua", "non_correlata"}
    assert sum(c.atteso == "hit" for c in coppie) == 90


def test_il_testo_di_una_coppia_e_l_ultimo_turno_della_conversazione(tmp_path: Path) -> None:
    (tmp_path / "conversazioni.jsonl").write_text(
        '{"id":"c001","turni":["Prima domanda?"],"risposta_variabile":true}\n'
        '{"id":"c002","turni":["Contesto","Ultimo turno?"],"risposta_variabile":true}\n',
        encoding="utf-8",
    )
    (tmp_path / "coppie_attese.csv").write_text(
        "prima,seconda,tipo,esito\nc001,c002,parafrasi,hit\nc001,c002,contesto_diverso,miss\n", encoding="utf-8"
    )

    assert carica_coppie(tmp_path) == [
        Coppia("c001", "c002", "parafrasi", "hit", "Prima domanda?", "Ultimo turno?", risposta_variabile=True)
    ]


def test_nel_dataset_dodici_coppie_hanno_una_risposta_variabile() -> None:
    assert sum(c.risposta_variabile and c.atteso == "hit" for c in carica_coppie(CARTELLA_DATASET)) == 12


@pytest.mark.parametrize(
    ("atteso", "hit", "risultato"),
    [
        ("hit", True, Esito.HIT_CORRETTO),
        ("miss", True, Esito.HIT_SBAGLIATO),
        ("miss", False, Esito.MISS_CORRETTO),
        ("hit", False, Esito.MISS_SBAGLIATO),
    ],
)
def test_esito_confronta_l_atteso_con_l_ottenuto(atteso: str, hit: bool, risultato: Esito) -> None:
    assert esito(atteso, hit) is risultato


def test_ogni_coppia_usa_una_porzione_di_cache_sua_e_aspetta_il_salvataggio() -> None:
    chiedi, richieste = _cache_finta({})

    misura([OUTLOOK, GITHUB], chiedi, lambda: richieste.append(("", "attesa")))

    assert richieste == [
        ("c001-c002", OUTLOOK.testo_prima),
        ("", "attesa"),
        ("c001-c002", OUTLOOK.testo_seconda),
        ("c001-c004", GITHUB.testo_prima),
        ("", "attesa"),
        ("c001-c004", GITHUB.testo_seconda),
    ]


def test_misura_registra_se_la_seconda_domanda_e_servita_dalla_cache() -> None:
    chiedi, _ = _cache_finta({OUTLOOK.testo_prima: {OUTLOOK.testo_seconda, GITHUB.testo_seconda}})

    righe = misura([OUTLOOK, GITHUB], chiedi, lambda: None)

    assert [(r.coppia, r.hit, r.esito) for r in righe] == [
        (OUTLOOK, True, Esito.HIT_CORRETTO),
        (GITHUB, True, Esito.HIT_SBAGLIATO),
    ]


def test_misura_si_ferma_se_la_cache_non_era_vuota() -> None:
    with pytest.raises(RuntimeError, match="c001"):
        misura([OUTLOOK], lambda testo, spazio: True, lambda: None)


def test_riepiloga_conta_gli_esiti_e_la_quota_di_hit_corretti() -> None:
    righe = [
        Riga(OUTLOOK, True, Esito.HIT_CORRETTO),
        Riga(OUTLOOK, True, Esito.HIT_CORRETTO),
        Riga(OUTLOOK, False, Esito.MISS_SBAGLIATO),
        Riga(GITHUB, True, Esito.HIT_SBAGLIATO),
        Riga(GITHUB, False, Esito.MISS_CORRETTO),
    ]

    riepilogo = riepiloga(righe)

    assert riepilogo["coppie"] == 5
    assert riepilogo["hit"] == 3
    assert riepilogo["miss"] == 2
    assert riepilogo["esiti"] == {"hit_corretto": 2, "hit_sbagliato": 1, "miss_corretto": 1, "miss_sbagliato": 1}
    assert riepilogo["quota_hit_corretti"] == pytest.approx(2 / 3)
    assert riepilogo["per_tipo"] == {"parafrasi": {"hit": 2, "miss": 1}, "simile_diversa": {"hit": 1, "miss": 1}}


def test_riepiloga_a_parte_senza_le_parafrasi_con_risposta_variabile() -> None:
    righe = [
        Riga(OUTLOOK, True, Esito.HIT_CORRETTO),
        Riga(SPESA, True, Esito.HIT_CORRETTO),
        Riga(GITHUB, False, Esito.MISS_CORRETTO),
    ]

    senza = cache.riepiloga_senza_risposte_variabili(righe)

    assert senza["coppie"] == 2
    assert senza["per_tipo"] == {"parafrasi": {"hit": 1, "miss": 0}, "simile_diversa": {"hit": 0, "miss": 1}}


def test_senza_hit_la_quota_non_e_definita() -> None:
    assert riepiloga([Riga(GITHUB, False, Esito.MISS_CORRETTO)])["quota_hit_corretti"] is None


def test_scrivi_salva_una_riga_per_coppia_e_il_riepilogo(tmp_path: Path) -> None:
    misure = {
        Cache.ESATTA: [Riga(OUTLOOK, False, Esito.MISS_SBAGLIATO)],
        Cache.SEMANTICA: [Riga(OUTLOOK, True, Esito.HIT_CORRETTO)],
    }

    scrivi(misure, tmp_path)

    with open(tmp_path / "coppie.csv", encoding="utf-8") as file_coppie:
        righe = list(csv.DictReader(file_coppie))
    assert [
        (
            r["cache"],
            r["prima"],
            r["seconda"],
            r["tipo"],
            r["risposta_variabile"],
            r["atteso"],
            r["ottenuto"],
            r["esito"],
        )
        for r in righe
    ] == [
        ("esatta", "c001", "c002", "parafrasi", "no", "hit", "miss", "miss_sbagliato"),
        ("semantica", "c001", "c002", "parafrasi", "no", "hit", "hit", "hit_corretto"),
    ]
    riepilogo = json.loads((tmp_path / "riepilogo.json").read_text(encoding="utf-8"))
    assert riepilogo["esatta"]["hit"] == 0
    assert riepilogo["semantica"]["hit"] == 1
    assert riepilogo["semantica"]["senza_risposte_variabili"]["hit"] == 1


class _Risposta:
    def __init__(self, intestazioni: dict[str, str]) -> None:
        self.headers = intestazioni

    def __enter__(self) -> "_Risposta":
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def read(self) -> bytes:
        return b"{}"


@pytest.mark.parametrize(("intestazioni", "hit"), [({"x-litellm-cache-key": "abc"}, True), ({}, False)])
def test_il_proxy_segnala_un_hit_con_l_header_della_chiave(
    monkeypatch: pytest.MonkeyPatch, intestazioni: dict[str, str], hit: bool
) -> None:
    richieste: list[tuple[str, bytes, str]] = []

    def apri(richiesta: cache.Request, timeout: float) -> _Risposta:
        richieste.append((richiesta.full_url, richiesta.data or b"", richiesta.get_header("Authorization") or ""))
        return _Risposta(intestazioni)

    monkeypatch.setattr(cache, "urlopen", apri)

    assert Proxy("http://proxy", "chiave-di-prova").chiedi("Domanda?", "c001-c002") is hit  # pragma: allowlist secret
    url, corpo, autorizzazione = richieste[0]
    assert url == "http://proxy/v1/chat/completions"
    assert json.loads(corpo)["messages"] == [{"role": "user", "content": "Domanda?"}]
    assert json.loads(corpo)["cache"] == {"namespace": "c001-c002"}
    assert autorizzazione == "Bearer chiave-di-prova"  # pragma: allowlist secret


def test_avvia_il_proxy_con_la_configurazione_della_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    comandi: list[tuple[list[str], str]] = []
    monkeypatch.setattr(
        cache.subprocess, "run", lambda comando, env, check: comandi.append((comando, env["POC_CONFIG"]))
    )
    tentativi = iter([OSError("non ancora"), _Risposta({})])

    def apri(url: str, timeout: float) -> _Risposta:
        risultato = next(tentativi)
        if isinstance(risultato, OSError):
            raise risultato
        return risultato

    monkeypatch.setattr(cache, "urlopen", apri)
    monkeypatch.setattr(cache.time, "sleep", lambda _: None)

    cache.avvia_proxy(Cache.SEMANTICA, "http://proxy")

    assert comandi == [
        (
            ["docker", "compose", "-f", str(cache.COMPOSE), "--profile", "cache", "up", "-d", "--force-recreate"],
            "config-cache-semantica.yaml",
        )
    ]


def test_main_misura_le_cache_scelte_e_scrive_i_risultati(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    avviate: list[Cache] = []
    monkeypatch.setenv("LITELLM_MASTER_KEY", "chiave-di-prova")  # pragma: allowlist secret
    monkeypatch.setattr(cache, "avvia_proxy", lambda scelta, url: avviate.append(scelta))
    monkeypatch.setattr(cache, "carica_coppie", lambda cartella: [OUTLOOK])
    monkeypatch.setattr(cache.Proxy, "chiedi", lambda self, testo, spazio: False)
    monkeypatch.setattr(cache.time, "sleep", lambda _: None)

    assert cache.main(["--cache", "esatta", "--uscita", str(tmp_path)]) == 0

    assert avviate == [Cache.ESATTA]
    assert json.loads((tmp_path / "riepilogo.json").read_text(encoding="utf-8"))["esatta"]["coppie"] == 1
