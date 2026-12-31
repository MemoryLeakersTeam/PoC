import logging

import pytest

from litellm.caching.caching import Cache
from litellm.caching.redis_semantic_cache import RedisSemanticCache
from litellm.types.caching import LiteLLMCacheType
from memoryleakers.cache import ENV_FLAG, MemoryLeakersSemanticCache

RIGA_DI_LOG = "cache semantica di Memory Leakers attiva"


def _cache() -> RedisSemanticCache:
    cache = Cache(
        type=LiteLLMCacheType.REDIS_SEMANTIC,
        host="redis-di-prova",
        port="6380",
        password="finta",  # pragma: allowlist secret
        similarity_threshold=0.85,
        redis_semantic_cache_embedding_model="embedding-di-prova",
        redis_semantic_cache_index_name="indice-di-prova",
    ).cache
    assert isinstance(cache, RedisSemanticCache)
    return cache


@pytest.mark.parametrize("valore", ["true", "1", " TRUE "])
def test_con_il_flag_attivo_usa_la_cache_nostra(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, valore: str
) -> None:
    monkeypatch.setenv(ENV_FLAG, valore)
    with caplog.at_level(logging.WARNING, logger="LiteLLM"):
        assert type(_cache()) is MemoryLeakersSemanticCache
    assert RIGA_DI_LOG in caplog.text


@pytest.mark.parametrize("valore", ["false", "", "altro", None])
def test_con_il_flag_spento_o_assente_usa_la_cache_di_litellm(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, valore: str | None
) -> None:
    if valore is None:
        monkeypatch.delenv(ENV_FLAG, raising=False)
    else:
        monkeypatch.setenv(ENV_FLAG, valore)
    with caplog.at_level(logging.WARNING, logger="LiteLLM"):
        assert type(_cache()) is RedisSemanticCache
    assert RIGA_DI_LOG not in caplog.text


@pytest.mark.parametrize("valore", ["true", "false"])
def test_i_parametri_arrivano_alla_cache(monkeypatch: pytest.MonkeyPatch, valore: str) -> None:
    monkeypatch.setenv(ENV_FLAG, valore)
    cache = _cache()
    assert cache.similarity_threshold == 0.85
    assert cache.embedding_model == "embedding-di-prova"
    assert cache._index_name == "indice-di-prova"
    assert cache._redis_url == "redis://:finta@redis-di-prova:6380"  # pragma: allowlist secret
