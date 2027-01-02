# Istruzioni per gli agenti

Questo repository è il Proof of Concept del gruppo **Memory Leakers** (Ingegneria del Software, Università di Padova): una cache e una dashboard FinOps costruite su un fork di LiteLLM 1.91.2. Queste istruzioni valgono per qualsiasi agente. `CLAUDE.md` e `GEMINI.md` le richiamano: si modifica solo questo file.

## Prima di scrivere codice
- Si parte da una issue di `MemoryLeakersTeam/Documenti` con problema, comportamento atteso, casi limite, test e Definition of Done. Se manca, fermati e dillo.
- Cerca i fatti nel codice. Le decisioni chiedile alla persona, prima di cominciare.
- Un compito piccolo per sessione, su un ramo nuovo: `git switch --no-track -c <tipo>/<numero issue>-<descrizione> origin/develop`. I tipi sono quelli dei commit.

## Il gate
```bash
make gate
```

Il gate è l'unico controllo che decide se il codice è a posto: lo stesso comando gira sulla pull request.

1. Prima il test che fallisce, poi il codice che lo fa passare.
2. Lancia il gate. Se è rosso, correggi il codice e rilancialo finché è verde. L'uscita completa è in `.gate.log`.
3. Puoi dire «finito» solo dopo un gate verde sull'ultima versione dei file. Riporta la riga che ha stampato.

Se non riesci a renderlo verde, fermati e riporta l'esito com'è. Un test si corregge solo se è sbagliato il test, e va detto: indebolirlo, saltarlo o cancellarlo per farlo passare non è una correzione.

- Lint, formato e tipi bloccano solo gli errori nuovi: per ogni file modificato e regola non possono essere più di prima. I controlli strict (`ruff-strict.toml` e `basedpyright`) si applicano solo al codice del prodotto (`litellm/` e `memoryleakers/cache/`); `ruff.toml` e `ruff format` restano attivi su tutti i file Python modificati fuori da `tests/`.
- I test eseguiti sono quelli della cache di LiteLLM (`tests/test_litellm/caching/`), quelli del gruppo (`tests/memoryleakers/`), quelli del gate (se cambia un file del gate) e i file di test modificati. Le righe Python nuove in `litellm/`, `memoryleakers/cache/` e `scripts/` vanno coperte almeno al 70%.
- Test instabili esclusi dal blocco (elencati in `FLAKY_TESTS` in `scripts/gate_checks/python.py`, modificabile solo dall'Amministratore; nessun altro test della cache di LiteLLM è escluso):
  - `tests/test_litellm/caching/test_s3_cache.py::test_s3_cache_async_set_cache_pipeline`
  - `tests/test_litellm/caching/test_s3_cache.py::test_s3_cache_concurrent_async_operations`
- Se cambia `ui/litellm-dashboard/`, il gate controlla anche la dashboard e la compila. Servono le dipendenze: `npm ci` in quella cartella.
- Se segnala una chiave che non lo è, aggiungi `pragma: allowlist secret` in un commento sulla riga e dillo alla persona.
- Le regole del gate (`scripts/`, compreso l'elenco dei test instabili, `Makefile`, `.github/`, `.githooks/`, configurazioni di lint e tipi, questo file) le cambia solo l'Amministratore, con una pull request a parte.

## Dove sta il codice
Una richiesta entra dal proxy (`litellm/proxy/`), che controlla chiave e limiti, passa dal router (`litellm/router.py`) e arriva all'SDK. Qui `LLMCachingHandler` (`litellm/caching/caching_handler.py`) cerca una risposta nella cache scelta in `litellm/caching/caching.py`; se non c'è, la richiesta va al modello. Il costo si registra alla fine, in `litellm/proxy/hooks/proxy_track_cost_callback.py`. Lo schema completo è in `ARCHITECTURE.md`.

Quasi tutto il codice è di LiteLLM: non va riscritto né riformattato senza un motivo legato alla issue, e non è detto che sia un buon modello da imitare. Il codice nostro va in file nuovi, così resta riconoscibile; nei file di LiteLLM si aggiunge solo il collegamento.

| Che cosa | Dove |
|---|---|
| cache del gruppo | `memoryleakers/cache/` |
| cache di LiteLLM | `litellm/caching/`: non si modifica, tranne l'aggancio in `caching.py` |
| API per la dashboard FinOps | `litellm/proxy/` |
| dashboard | `ui/litellm-dashboard/` |
| configurazione per l'avvio locale | `memoryleakers/` |
| test | `tests/memoryleakers/` per il codice del gruppo; `tests/test_litellm/`, con la stessa struttura di `litellm/`; quelli del gate in `tests/gate/` |

- La cartella `enterprise/` è stata tolta perché la sua licenza non è open source. Non reintrodurla, non copiarne il codice e non aggiungere la dipendenza `litellm-enterprise`. Gli `import` di `litellm_enterprise` rimasti in `litellm/` sono facoltativi e protetti: senza il pacchetto la funzione viene saltata oppure, se la configurazione la chiede, dà un errore esplicito.
- Lo schema del database è in tre copie, da tenere uguali: `schema.prisma`, `litellm/proxy/schema.prisma` e `litellm-proxy-extras/litellm_proxy_extras/schema.prisma`. Le migrazioni seguono `litellm-proxy-extras/migration_runbook.md`.

## Parole del progetto
Nel codice, nei test e nei commit si usano questi termini. Le definizioni complete sono nell'Analisi dei Requisiti, che prevale su questa tabella.

| Termine | Significato |
|---|---|
| voce in cache | una domanda salvata con la sua risposta |
| voce valida | una voce non scaduta, non invalidata e non eliminata |
| scadenza | 7 giorni dal salvataggio |
| hit esatto | il testo usato per la ricerca coincide con quello di una voce valida |
| hit semantico | il testo non coincide, ma il punteggio di una voce valida raggiunge la soglia |
| miss | nessuna voce valida raggiunge la soglia: la richiesta va al modello |
| soglia di similarità | il punteggio minimo per un hit semantico; la imposta l'Amministratore |
| costo evitato | quanto sarebbe costata la richiesta se l'avesse servita il modello |
| risparmio netto | costo evitato meno il costo delle operazioni della cache e gli eventuali costi fissi |

## Sempre vietato
- Aprire, approvare o unire pull request.
- Fare push su `main` o `develop`.
- Usare push forzato, `git reset --hard` o `--no-verify`.
- Usare API a pagamento senza la conferma di una persona. Le prove si fanno con risposte simulate (`mock_response`).

## Dati
- Non leggere e non chiedere chiavi, dati personali, materiale non pubblico di Var Group, registrazioni e trascrizioni.
- Il repository è pubblico: niente di tutto questo va in codice, commit, test o documenti.

## Commit
- In inglese, secondo i Conventional Commits, con il trailer `Refs: MemoryLeakersTeam/Documenti#<numero>`.
- Commit e push solo dopo che l'autore ha letto le modifiche e sa spiegarle.

## Cache semantica Memory Leakers
- Modulo personalizzato in `memoryleakers/cache/` (`semantic_cache.py`, `__init__.py`), basato su `RedisSemanticCache` e agganciato in modo minimo in `litellm/caching/caching.py`.
- Attivazione tramite `MEMORYLEAKERS_CACHE_ENABLED` (default `false` in `memoryleakers/.env.example` e in `memoryleakers/docker-compose.yml`). Se è spenta o non impostata si usa la cache semantica di LiteLLM. Quando è attiva, nei log del proxy compare `cache semantica di Memory Leakers attiva`.
- Configurazione dedicata in `memoryleakers/config-cache-memoryleakers.yaml`, pensata per l'uso con il profilo `cache` (`redis` + `ollama`).
- Avvio locale in `memoryleakers/docker-compose.yml` configurato con build locale del proxy (`context: ..`, `dockerfile: Dockerfile`) al posto dell'immagine fissa. Dopo una modifica al codice serve `--build`.

### Gate su Windows (PowerShell)
Prima di lanciare il gate in PowerShell, metti la Bash di Git davanti nel `PATH` e forza UTF-8 in Python. Altrimenti molti test di `test_git_hooks.py` falliscono:

```powershell
$env:Path = "C:\Program Files\Git\bin;" + $env:Path
$env:PYTHONUTF8 = "1"
```

Vale solo per la finestra aperta. Possono restare rossi 4 test (collegamenti simbolici e fine riga): non dipendono dal codice, conta il gate su GitHub.
