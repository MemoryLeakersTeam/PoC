import csv
import json
import subprocess
import time
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError

import pytest
import yaml

from memoryleakers.misure.cache import COMPOSE, Coppia, Esito, Riga, misura
from memoryleakers.misure.condivisa import Utente, crea_utente, elimina_team, esiti_diversi, main, scrivi

CONFIGURAZIONE = "config-cache-memoryleakers.yaml"
CHIAVE_MASTER = "chiave-master-di-prova"  # pragma: allowlist secret
OUTLOOK = Coppia("c001", "c002", "parafrasi", "hit", "Password di Outlook?", "Ho perso la password di Outlook")
GITHUB = Coppia("c001", "c004", "simile_diversa", "miss", "Password di Outlook?", "Password di GitHub?")


@dataclass(frozen=True)
class Richiesta:
    percorso: str
    autorizzazione: str
    corpo: dict[str, object]


class ProxyFinto:
    """Un proxy locale con le API usate dallo script e una cache che si svuota a ogni avvio.

    Ogni domanda in uno spazio già usato è un hit. Se la cache non è condivisa, lo è solo per la stessa chiave e
    lo stesso modello.
    """

    def __init__(self) -> None:
        self.condivisa = True
        self.guasto = False
        self.rifiuta_le_chiavi = False
        self.richieste: list[Richiesta] = []
        self.avvii: list[tuple[Sequence[str], dict[str, str]]] = []
        self._voci: set[tuple[object, ...]] = set()
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._gestore())
        self.url = f"http://127.0.0.1:{self._server.server_port}"
        Thread(target=self._server.serve_forever, daemon=True).start()

    def chiudi(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    def avvia(self, comando: Sequence[str], env: dict[str, str], check: bool) -> None:
        self.avvii.append((comando, env))
        self._voci.clear()

    def verso(self, percorso: str) -> list[Richiesta]:
        return [r for r in self.richieste if r.percorso == percorso]

    def rispondi(self, richiesta: Richiesta) -> tuple[int, dict[str, str], dict[str, object]]:
        self.richieste.append(richiesta)
        if richiesta.percorso == "/team/new":
            return 200, {}, {"team_id": f"id-di-{richiesta.corpo['team_alias']}"}
        if richiesta.percorso == "/key/generate":
            if self.rifiuta_le_chiavi:
                return 500, {}, {}
            return 200, {}, {"key": f"chiave-di-{richiesta.corpo['user_id']}"}
        if richiesta.percorso == "/v1/chat/completions":
            return self._completa(richiesta)
        return 200, {}, {}

    def _completa(self, richiesta: Richiesta) -> tuple[int, dict[str, str], dict[str, object]]:
        if self.guasto:
            return 500, {}, {}
        spazio = json.dumps(richiesta.corpo["cache"])
        voce = (spazio,) if self.condivisa else (spazio, richiesta.corpo["model"], richiesta.autorizzazione)
        hit = voce in self._voci
        self._voci.add(voce)
        return 200, {"x-litellm-cache-key": "voce"} if hit else {}, {}

    def _gestore(self) -> type[BaseHTTPRequestHandler]:
        proxy = self

        class Gestore(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self._invia(200, {}, {})

            def do_POST(self) -> None:
                corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                self._invia(*proxy.rispondi(Richiesta(self.path, self.headers["Authorization"] or "", corpo)))

            def _invia(self, stato: int, intestazioni: dict[str, str], corpo: dict[str, object]) -> None:
                contenuto = json.dumps(corpo).encode()
                self.send_response(stato)
                for nome, valore in {**intestazioni, "Content-Length": str(len(contenuto))}.items():
                    self.send_header(nome, valore)
                self.end_headers()
                self.wfile.write(contenuto)

            def log_message(self, format: str, *args: object) -> None:
                return None

        return Gestore


@pytest.fixture
def proxy() -> Iterator[ProxyFinto]:
    finto = ProxyFinto()
    yield finto
    finto.chiudi()


def test_con_chiedi_seconda_solo_la_seconda_domanda_passa_da_li() -> None:
    prime: list[str] = []
    seconde: list[str] = []

    def chiedi(testo: str, spazio: str) -> bool:
        prime.append(testo)
        return False

    def chiedi_seconda(testo: str, spazio: str) -> bool:
        seconde.append(testo)
        return True

    righe = misura([OUTLOOK], chiedi, lambda: None, chiedi_seconda=chiedi_seconda)

    assert (prime, seconde) == ([OUTLOOK.testo_prima], [OUTLOOK.testo_seconda])
    assert righe == [Riga(OUTLOOK, True, Esito.HIT_CORRETTO)]


def test_crea_utente_crea_un_team_e_una_chiave_di_quel_team(proxy: ProxyFinto) -> None:
    utente = crea_utente(proxy.url, CHIAVE_MASTER, "anna")

    assert utente == Utente(chiave="chiave-di-anna", team="id-di-anna")
    autorizzazione = f"Bearer {CHIAVE_MASTER}"
    assert proxy.richieste == [
        Richiesta("/team/new", autorizzazione, {"team_alias": "anna"}),
        Richiesta("/key/generate", autorizzazione, {"user_id": "anna", "team_id": "id-di-anna", "duration": "1h"}),
    ]


def test_crea_utente_elimina_il_team_se_la_chiave_non_si_crea(proxy: ProxyFinto) -> None:
    proxy.rifiuta_le_chiavi = True

    with pytest.raises(HTTPError):
        crea_utente(proxy.url, CHIAVE_MASTER, "anna")

    assert [r.corpo for r in proxy.verso("/team/delete")] == [{"team_ids": ["id-di-anna"]}]


def test_elimina_team_manda_gli_id_con_la_chiave_master(proxy: ProxyFinto) -> None:
    elimina_team(proxy.url, CHIAVE_MASTER, ["t1", "t2"])

    assert proxy.richieste == [Richiesta("/team/delete", f"Bearer {CHIAVE_MASTER}", {"team_ids": ["t1", "t2"]})]


def test_esiti_diversi_elenca_le_coppie_con_hit_o_miss_diverso() -> None:
    un_utente = [Riga(OUTLOOK, True, Esito.HIT_CORRETTO), Riga(GITHUB, False, Esito.MISS_CORRETTO)]
    due_utenti = [Riga(OUTLOOK, True, Esito.HIT_CORRETTO), Riga(GITHUB, True, Esito.HIT_SBAGLIATO)]

    assert esiti_diversi(un_utente, un_utente) == []
    assert esiti_diversi(un_utente, due_utenti) == [GITHUB]


def test_scrivi_salva_le_righe_e_il_riepilogo_di_ogni_misura(tmp_path: Path) -> None:
    scrivi(
        {
            "prima_misura": [Riga(OUTLOOK, True, Esito.HIT_CORRETTO)],
            "seconda_misura": [Riga(OUTLOOK, False, Esito.MISS_SBAGLIATO)],
        },
        tmp_path,
    )

    with open(tmp_path / "coppie.csv", encoding="utf-8") as file_coppie:
        assert list(csv.reader(file_coppie)) == [
            ["misura", "prima", "seconda", "tipo", "risposta_variabile", "atteso", "ottenuto", "esito"],
            ["prima_misura", "c001", "c002", "parafrasi", "no", "hit", "hit", "hit_corretto"],
            ["seconda_misura", "c001", "c002", "parafrasi", "no", "hit", "miss", "miss_sbagliato"],
        ]
    riepilogo = json.loads((tmp_path / "riepilogo.json").read_text(encoding="utf-8"))
    assert {nome: voce["hit"] for nome, voce in riepilogo.items()} == {"prima_misura": 1, "seconda_misura": 0}


@pytest.fixture
def argomenti(monkeypatch: pytest.MonkeyPatch, proxy: ProxyFinto, tmp_path: Path) -> list[str]:
    """Le opzioni di main, le stesse di cache.py, con un dataset di una coppia e Docker sostituito dal proxy finto."""
    monkeypatch.setenv("LITELLM_MASTER_KEY", CHIAVE_MASTER)
    monkeypatch.setattr(subprocess, "run", proxy.avvia)
    monkeypatch.setattr(time, "sleep", lambda _: None)
    conversazioni = [
        {"id": "c001", "turni": [OUTLOOK.testo_prima], "risposta_variabile": False},
        {"id": "c002", "turni": [OUTLOOK.testo_seconda], "risposta_variabile": False},
    ]
    (tmp_path / "conversazioni.jsonl").write_text("\n".join(map(json.dumps, conversazioni)), encoding="utf-8")
    (tmp_path / "coppie_attese.csv").write_text("prima,seconda,tipo,esito\nc001,c002,parafrasi,hit\n", encoding="utf-8")
    return ["--url", proxy.url, "--dataset", str(tmp_path), "--uscita", str(tmp_path / "risultati")]


def _team_creati(proxy: ProxyFinto) -> list[str]:
    return sorted(f"id-di-{r.corpo['team_alias']}" for r in proxy.verso("/team/new"))


def _team_eliminati(proxy: ProxyFinto) -> list[str]:
    eliminati: list[str] = []
    for richiesta in proxy.verso("/team/delete"):
        team = richiesta.corpo["team_ids"]
        assert isinstance(team, list)
        eliminati.extend(team)
    return sorted(eliminati)


def test_main_ripete_le_coppie_con_un_altro_utente_e_un_altro_modello(
    proxy: ProxyFinto, argomenti: list[str], tmp_path: Path
) -> None:
    assert main(argomenti) == 0

    domande = proxy.verso("/v1/chat/completions")
    assert len(domande) == 4
    un_utente, due_utenti = domande[:2], domande[2:]
    assert [r.corpo["model"] for r in un_utente] == ["finto", "finto"]
    assert un_utente[0].autorizzazione == un_utente[1].autorizzazione
    assert [r.corpo["model"] for r in due_utenti] == ["finto", "finto-2"]
    assert due_utenti[0].autorizzazione != due_utenti[1].autorizzazione
    riepilogo = json.loads((tmp_path / "risultati" / "riepilogo.json").read_text(encoding="utf-8"))
    assert [voce["hit"] for voce in riepilogo.values()] == [1, 1]


def test_main_avvia_il_proxy_con_la_cache_del_gruppo_attiva(proxy: ProxyFinto, argomenti: list[str]) -> None:
    main(argomenti)

    assert proxy.avvii
    for comando, ambiente in proxy.avvii:
        assert str(COMPOSE) in comando
        assert ambiente["POC_CONFIG"] == CONFIGURAZIONE
        assert ambiente["MEMORYLEAKERS_CACHE_ENABLED"] == "true"


def test_main_segnala_gli_esiti_diversi_ed_elimina_i_team(proxy: ProxyFinto, argomenti: list[str]) -> None:
    proxy.condivisa = False

    assert main(argomenti) == 1

    assert _team_creati(proxy)
    assert _team_eliminati(proxy) == _team_creati(proxy)


def test_main_elimina_i_team_anche_se_la_misura_fallisce(proxy: ProxyFinto, argomenti: list[str]) -> None:
    proxy.guasto = True

    with pytest.raises(HTTPError):
        main(argomenti)

    assert _team_creati(proxy)
    assert _team_eliminati(proxy) == _team_creati(proxy)


def test_la_configurazione_ha_due_modelli_simulati_con_risposte_diverse() -> None:
    configurazione = yaml.safe_load((COMPOSE.parent / CONFIGURAZIONE).read_text(encoding="utf-8"))

    risposte = {m["model_name"]: m["litellm_params"].get("mock_response") for m in configurazione["model_list"]}
    assert risposte["finto"]
    assert risposte["finto-2"]
    assert risposte["finto"] != risposte["finto-2"]
