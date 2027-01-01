import os
from typing import Protocol, runtime_checkable

from litellm._logging import verbose_logger
from litellm.caching.redis_semantic_cache import RedisSemanticCache

from .lingua import ControlloLingua, ParametriControllo

ENV_FLAG = "MEMORYLEAKERS_CACHE_ENABLED"


def is_memoryleakers_cache_enabled() -> bool:
    """Ritorna True solo se la cache Memory Leakers è esplicitamente attivata."""
    return os.getenv(ENV_FLAG, "").strip().lower() in {"1", "true", "yes", "on"}


@runtime_checkable
class IndiceRedis(Protocol):
    def check(self, **parametri: object) -> list[dict[str, object]]: ...

    async def acheck(self, **parametri: object) -> list[dict[str, object]]: ...


class VociNellaStessaLingua:
    """Avvolge l'indice Redis e scarta la voce trovata se è in un'altra lingua: per LiteLLM è un miss."""

    def __init__(self, indice: IndiceRedis, controllo: ControlloLingua) -> None:
        self._indice = indice
        self._controllo = controllo

    def _filtra(self, prompt: object, voci: list[dict[str, object]]) -> list[dict[str, object]]:
        return [v for v in voci if self._controllo.ammette(str(prompt), str(v.get("prompt", "")))]

    def check(self, **parametri: object) -> list[dict[str, object]]:
        return self._filtra(parametri["prompt"], self._indice.check(**parametri))

    async def acheck(self, **parametri: object) -> list[dict[str, object]]:
        return self._filtra(parametri["prompt"], await self._indice.acheck(**parametri))

    def __getattr__(self, nome: str) -> object:
        return getattr(self._indice, nome)


class MemoryLeakersSemanticCache(RedisSemanticCache):
    """Cache semantica di Memory Leakers: quella di LiteLLM più il controllo della lingua (Documenti#265).

    I parametri del controllo arrivano da `controllo_lingua` in `cache_params`; senza, il controllo è attivo con i
    valori predefiniti di ControlloLingua. Gli altri parametri sono quelli di RedisSemanticCache.
    """

    def __init__(
        self,
        host: str | None = None,
        port: str | None = None,
        password: str | None = None,
        redis_url: str | None = None,
        similarity_threshold: float | None = None,
        embedding_model: str = "text-embedding-ada-002",
        index_name: str | None = None,
        controllo_lingua: ParametriControllo | None = None,
        **kwargs: object,
    ) -> None:
        self.controllo_lingua = ControlloLingua.da_configurazione(controllo_lingua)
        super().__init__(
            host=host,
            port=port,
            password=password,
            redis_url=redis_url,
            similarity_threshold=similarity_threshold,
            embedding_model=embedding_model,
            index_name=index_name,
            **kwargs,
        )

    def _build_llmcache(self) -> object:
        indice = super()._build_llmcache()
        if not self.controllo_lingua.attivo or not isinstance(indice, IndiceRedis):
            return indice
        return VociNellaStessaLingua(indice, self.controllo_lingua)


def memoryleakers_cache_class() -> type[MemoryLeakersSemanticCache] | None:
    """La classe della cache nostra se il flag è attivo, altrimenti None."""
    if not is_memoryleakers_cache_enabled():
        return None
    # warning e non info: si deve vedere nei log anche con il livello predefinito
    verbose_logger.warning("cache semantica di Memory Leakers attiva")
    return MemoryLeakersSemanticCache
