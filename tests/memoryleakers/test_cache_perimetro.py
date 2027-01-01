import asyncio
import re
from collections.abc import AsyncIterator
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
import yaml
from redisvl.query.filter import FilterExpression, Tag

import litellm
from litellm.caching.caching import Cache
from litellm.caching.redis_semantic_cache import RedisSemanticCache
from litellm.types.caching import LiteLLMCacheType
from litellm.types.utils import EmbeddingResponse
from memoryleakers.cache import ENV_FLAG
from memoryleakers.misure.cache import COMPOSE

CONFIGURAZIONE: Path = COMPOSE.parent / "config-cache-memoryleakers.yaml"
PARAMETRI_DEI_PROVIDER = "enable_caching_on_provider_specific_optional_params"
SOGLIA = 0.85
ATTESA_MASSIMA = 30

DOMANDA = "Come reimposto la password di Outlook?"
PARAFRASI = "Ho perso la password di Outlook, come la cambio?"
ALTRA_DOMANDA = "Quante ferie mi restano?"
# Vettori di norma 1: la parafrasi ha similarità 0,96 con la domanda, l'altra domanda 0
VETTORI = {DOMANDA: [1.0, 0.0], PARAFRASI: [0.96, 0.28], ALTRA_DOMANDA: [0.0, 1.0]}

PRIMA_RISPOSTA = "Risposta alla prima richiesta."
SECONDA_RISPOSTA = "Risposta alla seconda richiesta."


@dataclass(frozen=True)
class Identita:
    """Chi fa la richiesta, come lo scrive il proxy nei metadata."""

    chiave: str
    team: str
    organizzazione: str | None

    def metadata(self) -> dict[str, object]:
        return {
            "user_api_key": self.chiave,
            "user_api_key_team_id": self.team,
            "user_api_key_org_id": self.organizzazione,
        }


ANNA = Identita("hash-anna", "vendite", "org-a")
BRUNO = Identita("hash-bruno", "acquisti", "org-a")


@dataclass(frozen=True)
class Voce:
    prompt: str
    risposta: str
    vettore: list[float]
    filtri: dict[str, str]


class IndiceFinto:
    """Sta al posto dell'indice di redisvl: applica davvero il filtro e la soglia di similarità."""

    def __init__(self) -> None:
        self.voci: list[Voce] = []
        self._salvata = asyncio.Event()

    def store(self, prompt: str, response: str, vector: list[float], filters: dict[str, str], ttl: int = 0) -> None:
        self.voci.append(Voce(prompt, response, vector, filters))
        self._salvata.set()

    async def astore(
        self, prompt: str, response: str, vector: list[float], filters: dict[str, str], ttl: int = 0
    ) -> None:
        self.store(prompt, response, vector, filters, ttl)

    def check(self, prompt: str, vector: list[float], filter_expression: FilterExpression) -> list[dict[str, object]]:
        trovate = [
            (1 - sum(a * b for a, b in zip(voce.vettore, vector)), voce)
            for voce in self.voci
            if self._rispetta(voce, filter_expression)
        ]
        return [
            {"prompt": voce.prompt, "response": voce.risposta, "vector_distance": distanza, **voce.filtri}
            for distanza, voce in sorted(trovate, key=lambda trovata: trovata[0])
            if distanza <= 1 - SOGLIA
        ]

    async def acheck(
        self, prompt: str, vector: list[float], filter_expression: FilterExpression
    ) -> list[dict[str, object]]:
        return self.check(prompt, vector, filter_expression)

    async def aspetta_il_salvataggio(self) -> None:
        await asyncio.wait_for(self._salvata.wait(), ATTESA_MASSIMA)

    @staticmethod
    def _rispetta(voce: Voce, filtro: FilterExpression) -> bool:
        # str() dà la sintassi di Redis, @campo:{valore}, con i caratteri speciali del valore già protetti:
        # si confronta con la stessa espressione costruita dal valore salvato
        clausole = re.findall(r"@(\w+):\{.*?\}", str(filtro))
        assert clausole, f"filtro non riconosciuto: {filtro}"
        return all(campo in voce.filtri and str(Tag(campo) == voce.filtri[campo]) in str(filtro) for campo in clausole)


def _crea_cache() -> Cache:
    return Cache(
        type=LiteLLMCacheType.REDIS_SEMANTIC,
        host="redis-di-prova",
        port="6380",
        password="finta",  # pragma: allowlist secret
        similarity_threshold=SOGLIA,
        redis_semantic_cache_embedding_model="embedding-di-prova",
    )


@pytest.fixture(autouse=True)
def _callback_ripristinati(monkeypatch: pytest.MonkeyPatch) -> None:
    # Cache() aggiunge "cache" a queste liste globali
    for nome in ("input_callback", "success_callback", "_async_success_callback"):
        monkeypatch.setattr(litellm, nome, list(getattr(litellm, nome)))


@pytest.fixture
def cache_del_gruppo(monkeypatch: pytest.MonkeyPatch) -> Cache:
    monkeypatch.setenv(ENV_FLAG, "true")
    impostazioni = yaml.safe_load(CONFIGURAZIONE.read_text(encoding="utf-8"))["litellm_settings"]
    monkeypatch.setattr(litellm, PARAMETRI_DEI_PROVIDER, impostazioni.get(PARAMETRI_DEI_PROVIDER, False))
    return _crea_cache()


@pytest.fixture
def cache_di_litellm(monkeypatch: pytest.MonkeyPatch) -> Cache:
    monkeypatch.setenv(ENV_FLAG, "false")
    return _crea_cache()


@pytest.fixture
def indice(monkeypatch: pytest.MonkeyPatch, cache_del_gruppo: Cache) -> IndiceFinto:
    async def embedding_finto(model: str, input: str, **_: object) -> EmbeddingResponse:
        return EmbeddingResponse(model=model, data=[{"embedding": VETTORI[input], "index": 0, "object": "embedding"}])

    finto = IndiceFinto()
    assert isinstance(cache_del_gruppo.cache, RedisSemanticCache)
    cache_del_gruppo.cache.llmcache = finto
    monkeypatch.setattr(litellm, "cache", cache_del_gruppo)
    monkeypatch.setattr(litellm, "aembedding", embedding_finto)
    return finto


async def _chiedi(
    testo: str,
    risposta_del_modello: str,
    chi: Identita = ANNA,
    utente: str = "anna",
    modello: str = "openai/finto",
    stream: bool = False,
) -> str:
    """Manda la richiesta e restituisce il testo ricevuto: quello della voce in cache se è un hit."""
    risposta = await litellm.acompletion(
        model=modello,
        messages=[{"role": "user", "content": testo}],
        mock_response=risposta_del_modello,
        api_key="chiave-finta",  # pragma: allowlist secret
        user=utente,
        metadata=chi.metadata(),
        **({"stream": True} if stream else {}),
    )
    if not stream:
        return risposta.choices[0].message.content
    assert isinstance(risposta, AsyncIterator)
    return "".join([pezzo.choices[0].delta.content or "" async for pezzo in risposta])


@pytest.mark.parametrize(
    ("testo", "attesa"),
    [(DOMANDA, PRIMA_RISPOSTA), (PARAFRASI, PRIMA_RISPOSTA), (ALTRA_DOMANDA, SECONDA_RISPOSTA)],
    ids=["identica", "parafrasi", "altra_domanda"],
)
async def test_lo_stesso_utente_riceve_la_voce_solo_se_la_domanda_e_simile(
    indice: IndiceFinto, testo: str, attesa: str
) -> None:
    assert await _chiedi(DOMANDA, PRIMA_RISPOSTA) == PRIMA_RISPOSTA
    await indice.aspetta_il_salvataggio()

    assert await _chiedi(testo, SECONDA_RISPOSTA) == attesa


async def test_una_parafrasi_di_un_altro_utente_e_team_della_stessa_organizzazione_e_un_hit(
    indice: IndiceFinto,
) -> None:
    await _chiedi(DOMANDA, PRIMA_RISPOSTA, ANNA, utente="anna")
    await indice.aspetta_il_salvataggio()

    assert await _chiedi(PARAFRASI, SECONDA_RISPOSTA, BRUNO, utente="bruno") == PRIMA_RISPOSTA


async def test_la_stessa_domanda_a_un_altro_modello_e_un_hit(indice: IndiceFinto) -> None:
    await _chiedi(DOMANDA, PRIMA_RISPOSTA, modello="openai/finto")
    await indice.aspetta_il_salvataggio()

    assert await _chiedi(DOMANDA, SECONDA_RISPOSTA, modello="openai/finto-2") == PRIMA_RISPOSTA


@pytest.mark.parametrize("salvata_con_stream", [True, False])
async def test_una_voce_si_trova_con_e_senza_stream(indice: IndiceFinto, salvata_con_stream: bool) -> None:
    assert await _chiedi(DOMANDA, PRIMA_RISPOSTA, stream=salvata_con_stream) == PRIMA_RISPOSTA
    await indice.aspetta_il_salvataggio()

    assert await _chiedi(DOMANDA, SECONDA_RISPOSTA, stream=not salvata_con_stream) == PRIMA_RISPOSTA


@pytest.mark.parametrize(
    ("prima", "seconda"),
    [("org-a", "org-b"), ("org-a", None), (None, "org-a"), (None, "None")],
    ids=["altra_organizzazione", "seconda_senza_organizzazione", "prima_senza_organizzazione", "chiamata_None"],
)
async def test_la_voce_di_un_altra_organizzazione_non_si_trova(
    indice: IndiceFinto, prima: str | None, seconda: str | None
) -> None:
    await _chiedi(DOMANDA, PRIMA_RISPOSTA, replace(ANNA, organizzazione=prima))
    await indice.aspetta_il_salvataggio()

    assert await _chiedi(DOMANDA, SECONDA_RISPOSTA, replace(ANNA, organizzazione=seconda)) == SECONDA_RISPOSTA


async def test_le_chiavi_senza_organizzazione_condividono_la_cache(indice: IndiceFinto) -> None:
    await _chiedi(DOMANDA, PRIMA_RISPOSTA, replace(ANNA, organizzazione=None))
    await indice.aspetta_il_salvataggio()

    assert await _chiedi(DOMANDA, SECONDA_RISPOSTA, replace(BRUNO, organizzazione=None)) == PRIMA_RISPOSTA


def _richiesta(chi: Identita = ANNA, gruppo_di_modelli: str = "finto", **parametri: object) -> dict[str, object]:
    return {
        "model": "openai/finto",
        "messages": [{"role": "user", "content": DOMANDA}],
        "metadata": {**chi.metadata(), "model_group": gruppo_di_modelli},
        **parametri,
    }


def _strumento(nome: str) -> list[dict[str, object]]:
    return [{"type": "function", "function": {"name": nome, "parameters": {"type": "object", "properties": {}}}}]


@pytest.mark.parametrize(
    ("prima", "seconda"),
    [
        (_richiesta(user="anna"), _richiesta(user="bruno")),
        (_richiesta(safety_identifier="anna"), _richiesta(safety_identifier="bruno")),
        (_richiesta(prompt_cache_key="a"), _richiesta(prompt_cache_key="b")),
        (_richiesta(user="anna"), _richiesta()),
        (_richiesta(stream=True, stream_options={"include_usage": True}), _richiesta()),
        (_richiesta(gruppo_di_modelli="finto"), _richiesta(gruppo_di_modelli="finto-2")),
    ],
    ids=["user", "safety_identifier", "prompt_cache_key", "user_assente", "stream_options", "gruppo_di_modelli"],
)
def test_i_parametri_fuori_dal_perimetro_non_cambiano_la_chiave(
    cache_del_gruppo: Cache, prima: dict[str, object], seconda: dict[str, object]
) -> None:
    assert cache_del_gruppo.get_cache_key(**prima) == cache_del_gruppo.get_cache_key(**seconda)


@pytest.mark.parametrize(
    ("prima", "seconda"),
    [
        (_richiesta(tools=_strumento("meteo")), _richiesta(tools=_strumento("borsa"))),
        (_richiesta(response_format={"type": "json_object"}), _richiesta(response_format={"type": "text"})),
        (_richiesta(max_tokens=10), _richiesta(max_tokens=100)),
        (_richiesta(temperature=0.0), _richiesta(temperature=1.0)),
        (_richiesta(temperature=0.0), _richiesta()),
        (_richiesta(top_k=1), _richiesta(top_k=50)),
    ],
    ids=["tools", "response_format", "max_tokens", "temperature", "temperature_assente", "top_k_di_un_provider"],
)
def test_i_parametri_che_cambiano_la_risposta_cambiano_la_chiave(
    cache_del_gruppo: Cache, prima: dict[str, object], seconda: dict[str, object]
) -> None:
    assert cache_del_gruppo.get_cache_key(**prima) != cache_del_gruppo.get_cache_key(**seconda)


@pytest.mark.parametrize("organizzazione", ["org-a", "'org-a'"])
def test_un_parametro_non_puo_imitare_l_organizzazione(cache_del_gruppo: Cache, organizzazione: str) -> None:
    # Chi non ha un'organizzazione sceglie i parametri della richiesta, ma non deve poter leggere le voci di org-a
    vera = _richiesta(ANNA, stop="fine")
    imitata = _richiesta(replace(ANNA, organizzazione=None), stop=f"fineuser_api_key_org_id: {organizzazione}")

    assert cache_del_gruppo.get_cache_key(**vera) != cache_del_gruppo.get_cache_key(**imitata)


def test_l_organizzazione_scritta_in_litellm_params_non_conta(cache_del_gruppo: Cache) -> None:
    # Il client può mandare litellm_params: le due richieste lo hanno uguale e cambia solo l'organizzazione vera
    def chiave(organizzazione: str | None) -> str:
        dal_client = {"metadata": {"user_api_key_org_id": "org-a"}}
        richiesta = _richiesta(replace(ANNA, organizzazione=organizzazione), litellm_params=dal_client)
        return cache_del_gruppo.get_cache_key(**richiesta)

    assert chiave("org-a") != chiave(None)


@pytest.mark.parametrize(
    "altra",
    [
        _richiesta(replace(ANNA, chiave="hash-bruno"), user="anna"),
        _richiesta(replace(ANNA, team="acquisti"), user="anna"),
        _richiesta(user="bruno"),
        _richiesta(user="anna", gruppo_di_modelli="finto-2"),
    ],
    ids=["chiave", "team", "user", "modello"],
)
def test_con_la_cache_del_gruppo_spenta_la_chiave_resta_quella_di_litellm(
    cache_di_litellm: Cache, altra: dict[str, object]
) -> None:
    assert cache_di_litellm.get_cache_key(**_richiesta(user="anna")) != cache_di_litellm.get_cache_key(**altra)
