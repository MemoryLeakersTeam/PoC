import asyncio
from typing import Any

import pytest

from litellm.caching.caching import Cache
from litellm.caching.redis_semantic_cache import RedisSemanticCache
from litellm.types.caching import LiteLLMCacheType
from memoryleakers.cache import ENV_FLAG, ControlloLingua, MemoryLeakersSemanticCache

CHIAVE = "chiave-di-prova"
RISPOSTA = '{"risposta": "salvata"}'

controllo = ControlloLingua()


@pytest.mark.parametrize(
    ("testo", "lingua"),
    [
        ("Come reimposto la password di Outlook?", "it"),
        ("How do I reset my Outlook password?", "en"),
        ("come faccio il deploy?", "it"),
        ("Come configuro il proxy LiteLLM con Redis?", "it"),
        ("Translate «La riunione è spostata a giovedì» into English.", "en"),
        ('Traduci in inglese "The meeting has been moved to Thursday".', "it"),
    ],
)
def test_riconosce_la_lingua(testo: str, lingua: str) -> None:
    assert controllo.riconosci(testo) == lingua


@pytest.mark.parametrize(
    "testo",
    [
        "Grazie mille",
        "reset password",
        "ok",
        "",
        "Traduci «The meeting has been moved to Thursday»",
        "Wie setze ich mein Passwort zurück?",
    ],
)
def test_la_lingua_e_sconosciuta(testo: str) -> None:
    assert controllo.riconosci(testo) is None


def test_le_lingue_vengono_dalla_configurazione() -> None:
    assert ControlloLingua(lingue=("it", "en", "de")).riconosci("Wie setze ich mein Passwort zurück?") == "de"


@pytest.mark.parametrize(
    ("domanda", "voce", "ammessa"),
    [
        ("Come reimposto la password di Outlook?", "How do I reset my Outlook password?", False),
        ("How do I reset my Outlook password?", "Come reimposto la password di Outlook?", False),
        ("Come reimposto la password di Outlook?", "Ho dimenticato la password di Outlook: come la cambio?", True),
        ("Outlook password", "Come reimposto la password di Outlook?", True),
        ("How do I reset my Outlook password?", "password Outlook", True),
    ],
)
def test_ammette_la_voce_solo_nella_stessa_lingua(domanda: str, voce: str, ammessa: bool) -> None:
    assert controllo.ammette(domanda, voce) is ammessa


def test_spento_ammette_ogni_voce() -> None:
    assert ControlloLingua(attivo=False).ammette(
        "Come reimposto la password di Outlook?", "How do I reset my Outlook password?"
    )


class RedisFinto:
    def __init__(self, prompt_salvato: str) -> None:
        self.voce = {
            "prompt": prompt_salvato,
            "response": RISPOSTA,
            "vector_distance": "0.05",
            RedisSemanticCache.CACHE_KEY_FIELD_NAME: CHIAVE,
        }

    def check(self, **_: Any) -> list[dict[str, str]]:
        return [dict(self.voce)]

    async def acheck(self, **_: Any) -> list[dict[str, str]]:
        return [dict(self.voce)]


def _cache(
    monkeypatch: pytest.MonkeyPatch, prompt_salvato: str, controllo_lingua: dict[str, Any] | None = None
) -> RedisSemanticCache:
    monkeypatch.setenv(ENV_FLAG, "true")
    monkeypatch.setattr(RedisSemanticCache, "_build_llmcache", lambda self: RedisFinto(prompt_salvato))
    monkeypatch.setattr(RedisSemanticCache, "_get_embedding", lambda self, prompt, metadata=None: [0.0])

    async def embedding_finto(self: RedisSemanticCache, prompt: str, metadata: Any = None) -> list[float]:
        return [0.0]

    monkeypatch.setattr(RedisSemanticCache, "_get_async_embedding", embedding_finto)
    parametri: dict[str, Any] = {}
    if controllo_lingua is not None:
        parametri["controllo_lingua"] = controllo_lingua
    cache = Cache(
        type=LiteLLMCacheType.REDIS_SEMANTIC,
        redis_url="redis://redis-di-prova:6379",
        similarity_threshold=0.85,
        redis_semantic_cache_embedding_model="embedding-di-prova",
        redis_semantic_cache_index_name="indice-di-prova",
        **parametri,
    ).cache
    assert isinstance(cache, MemoryLeakersSemanticCache)
    return cache


def _chiedi(cache: RedisSemanticCache, domanda: str, asincrona: bool) -> Any:
    messaggi = [{"role": "user", "content": domanda}]
    if asincrona:
        return asyncio.run(cache.async_get_cache(CHIAVE, messages=messaggi))
    return cache.get_cache(CHIAVE, messages=messaggi)


@pytest.mark.parametrize("asincrona", [False, True])
def test_una_voce_in_altra_lingua_e_un_miss(monkeypatch: pytest.MonkeyPatch, asincrona: bool) -> None:
    cache = _cache(monkeypatch, "Come reimposto la password di Outlook?")
    assert _chiedi(cache, "How do I reset my Outlook password?", asincrona) is None


@pytest.mark.parametrize("asincrona", [False, True])
def test_una_voce_nella_stessa_lingua_resta_un_hit(monkeypatch: pytest.MonkeyPatch, asincrona: bool) -> None:
    cache = _cache(monkeypatch, "Come reimposto la password di Outlook?")
    assert _chiedi(cache, "Ho dimenticato la password di Outlook: come la cambio?", asincrona) == {
        "risposta": "salvata"
    }


@pytest.mark.parametrize("asincrona", [False, True])
def test_con_la_lingua_sconosciuta_vale_solo_la_soglia(monkeypatch: pytest.MonkeyPatch, asincrona: bool) -> None:
    cache = _cache(monkeypatch, "How do I reset my Outlook password?")
    assert _chiedi(cache, "Outlook password", asincrona) == {"risposta": "salvata"}


@pytest.mark.parametrize("asincrona", [False, True])
def test_con_il_controllo_spento_la_cache_fa_come_prima(monkeypatch: pytest.MonkeyPatch, asincrona: bool) -> None:
    cache = _cache(monkeypatch, "Come reimposto la password di Outlook?", {"attivo": False})
    assert _chiedi(cache, "How do I reset my Outlook password?", asincrona) == {"risposta": "salvata"}


def test_i_parametri_del_controllo_arrivano_dalla_configurazione(monkeypatch: pytest.MonkeyPatch) -> None:
    cache = _cache(
        monkeypatch,
        "",
        {"lingue": ["it", "en", "de"], "parole_minime": 4, "confidenza_minima": 0.5},
    )
    assert isinstance(cache, MemoryLeakersSemanticCache)
    assert cache.controllo_lingua == ControlloLingua(lingue=("it", "en", "de"), parole_minime=4, confidenza_minima=0.5)
    assert cache.similarity_threshold == 0.85


def test_un_parametro_sconosciuto_e_un_errore(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(TypeError):
        _cache(monkeypatch, "", {"lingua": ["it"]})
