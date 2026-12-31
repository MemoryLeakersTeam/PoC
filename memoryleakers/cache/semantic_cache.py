import os

from litellm._logging import verbose_logger
from litellm.caching.redis_semantic_cache import RedisSemanticCache

ENV_FLAG = "MEMORYLEAKERS_CACHE_ENABLED"


def is_memoryleakers_cache_enabled() -> bool:
    """Ritorna True solo se la cache Memory Leakers è esplicitamente attivata."""
    return os.getenv(ENV_FLAG, "").strip().lower() in {"1", "true", "yes", "on"}


class MemoryLeakersSemanticCache(RedisSemanticCache):
    """Punto di aggancio della cache semantica di Memory Leakers.

    In questa issue si comporta esattamente come RedisSemanticCache di LiteLLM.
    """


def memoryleakers_cache_class() -> type[MemoryLeakersSemanticCache] | None:
    """La classe della cache nostra se il flag è attivo, altrimenti None."""
    if not is_memoryleakers_cache_enabled():
        return None
    # warning e non info: si deve vedere nei log anche con il livello predefinito
    verbose_logger.warning("cache semantica di Memory Leakers attiva")
    return MemoryLeakersSemanticCache
