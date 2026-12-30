import os
from typing import Any, Optional

from litellm.caching.redis_semantic_cache import RedisSemanticCache

ENV_FLAG = "MEMORYLEAKERS_CACHE_ENABLED"


def is_memoryleakers_cache_enabled() -> bool:
    """Ritorna True solo se la cache Memory Leakers è esplicitamente attivata."""
    raw = os.getenv(ENV_FLAG, "")
    return raw.strip().lower() in {"1", "true", "yes", "on"}


class MemoryLeakersSemanticCache(RedisSemanticCache):
    """Punto di aggancio della cache semantica di Memory Leakers.

    In questa issue si comporta esattamente come RedisSemanticCache di LiteLLM.
    """


def build_memoryleakers_cache(
    host: Optional[str] = None,
    port: Optional[str] = None,
    password: Optional[str] = None,
    similarity_threshold: Optional[float] = None,
    embedding_model: str = "text-embedding-ada-002",
    index_name: Optional[str] = None,
    **kwargs: Any,
) -> Optional[MemoryLeakersSemanticCache]:
    """Crea la cache nostra se il flag è attivo, altrimenti ritorna None."""
    if not is_memoryleakers_cache_enabled():
        return None

    return MemoryLeakersSemanticCache(
        host=host,
        port=port,
        password=password,
        similarity_threshold=similarity_threshold,
        embedding_model=embedding_model,
        index_name=index_name,
        **kwargs,
    )
