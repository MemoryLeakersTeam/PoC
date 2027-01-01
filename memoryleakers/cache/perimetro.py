"""Che cosa entra nella chiave della cache del gruppo, cioè tra quali richieste si condivide una voce."""

from collections.abc import Mapping

# Un elenco di esclusioni: un parametro non previsto resta nella chiave e dà un miss, non una risposta sbagliata
PARAMETRI_ESCLUSI = frozenset({"user", "safety_identifier", "prompt_cache_key", "model", "stream", "stream_options"})
CAMPO_ORGANIZZAZIONE = "user_api_key_org_id"


def ambito_organizzazione(kwargs: Mapping[str, object]) -> str:
    """L'unica parte della chiave che dice chi chiede: chiave API e team non ci sono."""
    # Solo metadata, che scrive il proxy: LiteLLM guarda anche litellm_params, ma quello può arrivare dal client
    metadata = kwargs.get("metadata")
    organizzazione: object = metadata.get(CAMPO_ORGANIZZAZIONE) if isinstance(metadata, Mapping) else None
    # LiteLLM unisce i parametri senza separatori: se il campo mancasse, un parametro come stop potrebbe imitarlo.
    # Scritto sempre e in fondo, non si imita; repr distingue l'assenza (None) da un'organizzazione chiamata 'None'
    return f"{CAMPO_ORGANIZZAZIONE}: {organizzazione!r}"
