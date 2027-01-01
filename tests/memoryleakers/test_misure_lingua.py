import csv
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from memoryleakers.misure import lingua
from memoryleakers.misure.cache import Coppia, Esito, Riga
from memoryleakers.misure.lingua import VARIANTI, Variante, configurazione, scrivi, tempi

OUTLOOK_EN = Coppia(
    "c001",
    "c013",
    "altra_lingua",
    "miss",
    "Come reimposto la password di Outlook?",
    "How do I reset my Outlook password?",
)


def test_le_varianti_sono_almeno_quattro_soglie_con_il_controllo_e_una_senza() -> None:
    con_controllo = {v.soglia for v in VARIANTI if v.controllo_lingua}
    assert len(con_controllo) >= 4
    assert Variante(0.85, False) in VARIANTI


def test_il_nome_della_variante_dice_soglia_e_controllo() -> None:
    assert Variante(0.87, True).nome == "soglia-0.87-con-controllo"
    assert Variante(0.85, False).nome == "soglia-0.85-senza-controllo"


def test_la_configurazione_cambia_solo_soglia_e_controllo() -> None:
    base = yaml.safe_load(lingua.CONFIGURAZIONE_BASE.read_text(encoding="utf-8"))

    generata = configurazione(Variante(0.9, False))

    parametri = generata["litellm_settings"]["cache_params"]
    assert parametri["similarity_threshold"] == 0.9
    assert parametri["controllo_lingua"]["attivo"] is False
    del parametri["similarity_threshold"], parametri["controllo_lingua"]
    del base["litellm_settings"]["cache_params"]["similarity_threshold"]
    base["litellm_settings"]["cache_params"].pop("controllo_lingua", None)
    assert generata == base


def test_scrivi_salva_soglia_e_controllo_per_ogni_coppia(tmp_path: Path) -> None:
    misure = {
        Variante(0.85, False): [Riga(OUTLOOK_EN, True, Esito.HIT_SBAGLIATO)],
        Variante(0.85, True): [Riga(OUTLOOK_EN, False, Esito.MISS_CORRETTO)],
    }

    scrivi(misure, tmp_path)

    with open(tmp_path / "coppie.csv", encoding="utf-8") as file_coppie:
        righe = list(csv.DictReader(file_coppie))
    assert [(r["soglia"], r["controllo_lingua"], r["tipo"], r["esito"]) for r in righe] == [
        ("0.85", "no", "altra_lingua", "hit_sbagliato"),
        ("0.85", "sì", "altra_lingua", "miss_corretto"),
    ]
    riepilogo = json.loads((tmp_path / "riepilogo.json").read_text(encoding="utf-8"))
    assert riepilogo["soglia-0.85-senza-controllo"]["esiti"]["hit_sbagliato"] == 1
    assert riepilogo["soglia-0.85-con-controllo"]["esiti"]["hit_sbagliato"] == 0
    assert riepilogo["soglia-0.85-con-controllo"]["soglia"] == 0.85
    assert riepilogo["soglia-0.85-con-controllo"]["controllo_lingua"] is True
    assert "senza_risposte_variabili" in riepilogo["soglia-0.85-con-controllo"]


def test_main_costruisce_una_volta_e_avvia_ogni_variante_con_la_cache_nostra(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    comandi: list[list[str]] = []
    avvii: list[tuple[dict[str, Any], dict[str, str]]] = []

    def avvia(configurazione_relativa: str, url: str, ambiente: dict[str, str]) -> None:
        file_configurazione = lingua.CARTELLA_POC / configurazione_relativa
        avvii.append((yaml.safe_load(file_configurazione.read_text(encoding="utf-8")), ambiente))

    cartella_poc = tmp_path / "poc"
    (cartella_poc / "misure").mkdir(parents=True)
    monkeypatch.setattr(lingua, "CARTELLA_POC", cartella_poc)
    monkeypatch.setenv("LITELLM_MASTER_KEY", "chiave-di-prova")  # pragma: allowlist secret
    monkeypatch.setattr(lingua.subprocess, "run", lambda comando, check: comandi.append(comando))
    monkeypatch.setattr(lingua, "avvia", avvia)
    monkeypatch.setattr(lingua, "carica_coppie", lambda cartella: [OUTLOOK_EN])
    monkeypatch.setattr(lingua.Proxy, "chiedi", lambda self, testo, spazio: False)
    monkeypatch.setattr(lingua.time, "sleep", lambda _: None)

    assert lingua.main(["--uscita", str(tmp_path)]) == 0

    assert comandi == [["docker", "compose", "-f", str(lingua.COMPOSE), "build", "litellm"]]
    assert [a[0]["litellm_settings"]["cache_params"]["similarity_threshold"] for a in avvii] == [
        v.soglia for v in VARIANTI
    ]
    assert all(a[1] == {"MEMORYLEAKERS_CACHE_ENABLED": "true"} for a in avvii)
    assert not (lingua.CARTELLA_POC / lingua.CONFIGURAZIONE_MISURA).exists()
    assert set(json.loads((tmp_path / "riepilogo.json").read_text(encoding="utf-8"))) == {v.nome for v in VARIANTI}


def test_tempi_riporta_p50_p90_e_core() -> None:
    risultato = tempi(["Come reimposto la password di Outlook?", "How do I reset my Outlook password?"], 3)

    assert set(risultato) == {"testi", "ripetizioni", "core", "p50_ms", "p90_ms"}
    assert risultato["testi"] == 2
    assert 0 < risultato["p50_ms"] <= risultato["p90_ms"]


def test_main_con_tempi_stampa_e_non_scrive(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(lingua, "carica_coppie", lambda cartella: [OUTLOOK_EN])

    assert lingua.main(["--tempi", "--uscita", str(tmp_path)]) == 0

    assert json.loads(capsys.readouterr().out)["testi"] == 2
    assert not list(tmp_path.iterdir())
