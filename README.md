# Memory Leakers: Proof of Concept

Proof of Concept del gruppo **Memory Leakers** per il progetto di Ingegneria del Software (Università di Padova), proposto da Var Group. Parte da un fork di [LiteLLM](https://github.com/BerriAI/litellm) 1.91.2, un proxy che dà un'unica interfaccia a molti modelli di linguaggio.

Documenti, issue e pianificazione stanno in [MemoryLeakersTeam/Documenti](https://github.com/MemoryLeakersTeam/Documenti).

## Avvio in locale

I file di prova sono in `memoryleakers/`. Il modello `finto` di `config-finto.yaml` risponde sempre con un testo fisso, senza chiamare nessun provider: non servono chiavi reali.

### Requisiti

- Docker con i plugin `compose` e `buildx`. Su Ubuntu: `sudo apt install docker-buildx docker-compose-v2`.
- Solo per l'avvio dai sorgenti: [uv](https://docs.astral.sh/uv/). Python 3.13 lo scarica uv.
- Porte libere: 4000 (proxy) e 5432 (Postgres); con la cache anche 6379 (Redis) e 11434 (Ollama).

### Preparazione (una volta sola)

Il proxy ha bisogno di una *master key*: è la chiave con cui si chiamano le sue API ed è anche la password della dashboard. Si tiene nel file `memoryleakers/.env`, che git ignora, quindi non finisce mai nel repository.

Dalla cartella principale del repository:

```bash
cp memoryleakers/.env.example memoryleakers/.env
chiave="sk-$(openssl rand -hex 16)"
sed -i "s/sk-cambiami/$chiave/" memoryleakers/.env
cat memoryleakers/.env
```

1. `cp` crea `memoryleakers/.env` copiando il modello `.env.example`.
2. `openssl rand` genera una chiave casuale che comincia con `sk-`, come vuole LiteLLM, e la mette nella variabile `chiave`.
3. `sed` sostituisce nel file il segnaposto `sk-cambiami` con la chiave appena generata. Su macOS si scrive `sed -i ''` al posto di `sed -i`.
4. `cat` mostra il file: la riga `LITELLM_MASTER_KEY=` deve contenere la nuova chiave. Serve ricordarla, o rileggerla da qui, per entrare nella dashboard.

Più avanti compare la riga `set -a; . memoryleakers/.env; set +a`. Carica nel terminale le variabili scritte in `.env`, così i comandi successivi le vedono. Vale solo per quel terminale: in un terminale nuovo va ripetuta.

### Strada 1: Docker, con tutti i servizi

Serve per provare il codice di questo repository insieme al database e, se serve, alla cache. Costruisce l'immagine dal nostro `Dockerfile`: la prima volta richiede alcuni minuti.

```bash
docker compose -f memoryleakers/docker-compose.yml up -d
```

Dopo una modifica al codice si aggiunge `--build`, altrimenti Docker riusa l'immagine già costruita.

Il proxy è pronto quando `curl localhost:4000/health/liveliness` risponde `"I'm alive!"`, di solito in meno di un minuto dalla fine della build.

Per fermare tutto: `docker compose -f memoryleakers/docker-compose.yml down`. Con `down -v` si cancella anche il database.

### Strada 2: dai sorgenti

Serve per sviluppare, perché usa il codice di questo repository. Il database parte comunque in Docker.

```bash
uv sync --frozen --python 3.13 --extra proxy --extra proxy-runtime --extra extra_proxy --extra semantic-router
uv run --no-sync python -m nodeenv --node=lts --prebuilt ~/.cache/prisma-python/nodeenv
PATH="$PWD/.venv/bin:$PATH" prisma generate --schema=./schema.prisma
docker compose -f memoryleakers/docker-compose.yml up -d db
set -a; . memoryleakers/.env; set +a
uv run --no-sync litellm --config memoryleakers/config-finto.yaml --port 4000
```

I comandi dal primo al terzo si eseguono una volta sola. La seconda riga evita l'errore di `prisma generate` descritto nei problemi noti. L'ultima usa `uv run` perché il proxy, all'avvio, crea le tabelle del database con il comando `prisma` della `.venv`: lanciando `.venv/bin/litellm` direttamente non lo trova, salta la creazione e poi fallisce a ogni richiesta con `The table ... does not exist`.

### Strada 3: Docker, con la nostra immagine

Serve per provare il codice di questo repository nell'immagine costruita dal nostro `Dockerfile`. La prima build richiede alcuni minuti.

```bash
docker build -t memory-leakers-poc .
docker compose -f memoryleakers/docker-compose.yml up -d db
# pragma: allowlist nextline secret
DATABASE_URL=postgresql://llmproxy:dbpassword9090@db:5432/litellm \
  docker run --rm -p 4000:4000 --network poc-memoryleakers_default \
  --env-file memoryleakers/.env \
  -e DATABASE_URL \
  -v "$PWD/memoryleakers/config-finto.yaml:/app/config.yaml:ro" \
  memory-leakers-poc --config /app/config.yaml --port 4000
```

Il secondo comando avvia solo il database. Il terzo avvia il proxy sulla stessa rete: `DATABASE_URL` cambia perché dentro Docker il database si chiama `db`, non `localhost`. Le strade usano tutte la porta 4000, quindi se ne avvia una alla volta.

### Prova

Con il proxy avviato, da un altro terminale:

```bash
set -a; . memoryleakers/.env; set +a
curl -s localhost:4000/v1/chat/completions \
  -H "Authorization: Bearer $LITELLM_MASTER_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model": "finto", "messages": [{"role": "user", "content": "Ciao"}]}'
```

La risposta contiene `"content":"Risposta simulata dal proxy del PoC."`.

Poi aprire <http://localhost:4000/ui/?page=logs> ed entrare con utente `admin` e la *master key* come password. Nella pagina *Logs* la richiesta compare con stato *Success*. Se il browser aveva una sessione di un avvio precedente, la dashboard può mostrare richieste *Failure*: basta uscire e rientrare.

### Cache esatta e semantica

Con la strada 1 il proxy può usare la cache di LiteLLM, salvata su Redis. Le configurazioni sono due: `config-cache-esatta.yaml`, dove una domanda è un hit solo se il testo coincide, e `config-cache-semantica.yaml`, dove basta il significato. Nella seconda gli embedding li calcola Ollama, in locale, con il modello `snowflake-arctic-embed2`.

Il profilo `cache` del compose aggiunge Redis (porta 6379) e Ollama (porta 11434), raggiungibili solo da questo PC. L'immagine di Ollama occupa circa 9 GB e il modello 1,2 GB. La prima volta si scarica il modello:

```bash
docker compose -f memoryleakers/docker-compose.yml --profile cache up -d redis ollama
docker compose -f memoryleakers/docker-compose.yml exec ollama ollama pull snowflake-arctic-embed2
```

Poi si avvia tutto scegliendo la configurazione con `POC_CONFIG`:

```bash
POC_CONFIG=config-cache-semantica.yaml docker compose -f memoryleakers/docker-compose.yml --profile cache up -d
```

Si prova mandando due domande con lo stesso significato, come nella sezione «Prova». La seconda arriva dalla cache: la risposta ha l'header `x-litellm-cache-key`, che `curl -i` mostra. Senza `POC_CONFIG` il proxy usa `config-finto.yaml`, senza cache. Per fermare tutto: `docker compose -f memoryleakers/docker-compose.yml --profile cache down`.

La cache del gruppo sta in `memoryleakers/cache/` e parte da quella semantica. Si attiva con `MEMORYLEAKERS_CACHE_ENABLED`, che di default è `false`:

```bash
MEMORYLEAKERS_CACHE_ENABLED=true POC_CONFIG=config-cache-memoryleakers.yaml docker compose -f memoryleakers/docker-compose.yml --profile cache up -d
```

Se è attiva davvero, `docker compose -f memoryleakers/docker-compose.yml logs litellm` contiene la riga `cache semantica di Memory Leakers attiva`.

Il confronto tra le due cache sul dataset di conversazioni si ripete con un comando: vedi [`memoryleakers/misure/README.md`](memoryleakers/misure/README.md).

La cache del gruppo è condivisa da tutta l'organizzazione: una voce si trova qualunque siano l'utente, il team, la chiave API e il modello, con o senza streaming. L'organizzazione fa parte della chiave: la stessa domanda da un'altra organizzazione è un miss. Le chiavi API senza organizzazione condividono la cache tra loro, separata da quelle delle organizzazioni.

Nella chiave della cache restano l'organizzazione e i parametri che cambiano la risposta, per esempio `temperature`, `max_tokens`, `tools`, `response_format` e `stop`: se sono diversi, è un miss. Ne escono solo quelli elencati in `memoryleakers/cache/perimetro.py`: `model`, `stream`, `stream_options`, `user`, `safety_identifier` e `prompt_cache_key`. I parametri specifici di un provider, come `top_k`, restano nella chiave solo con `enable_caching_on_provider_specific_optional_params: true`, già impostato in `config-cache-memoryleakers.yaml`: una configurazione nuova deve averlo.

**Per ora si usano solo i dati simulati del dataset.** Non c'è ancora il classificatore che riconosce le domande da non condividere (issue [MemoryLeakersTeam/Documenti#267](https://github.com/MemoryLeakersTeam/Documenti/issues/267)): la risposta a una domanda personale arriverebbe anche ai colleghi.

### Problemi noti

**La build dell'immagine si ferma con `failed to parse platform : "" is an invalid OS component`.** Manca il plugin `buildx`: senza, Docker usa il builder vecchio, che non conosce `$BUILDPLATFORM` né `RUN --mount`. Si risolve installando `docker-buildx`.

**`prisma generate` fallisce dai sorgenti** con `ValueError: invalid literal for int() with base 10: '0-alpha'`. Scarica l'ultima versione di Node, che al 2026-12-16 è una alpha (`27.0.0-alpha`), e non riesce a leggerne il numero. La seconda riga della strada 2 installa in anticipo Node LTS nella cartella dove `prisma` lo cerca. La variabile `PRISMA_NODEENV_EXTRA_ARGS` non funziona con questa versione.

## Il gate
```bash
make install-test-deps   # una volta sola
make install-hooks       # una volta sola
make gate
```

Il gate è il comando che dice se una modifica è a posto: controlla chiavi, formato, lint, tipi, import, test e copertura delle righe nuove. Se cambia la dashboard controlla anche quella e la compila; servono Node.js e `npm ci` in `ui/litellm-dashboard/`. Stampa una riga se è verde; se è rosso dice regola, file e riga, e lascia l'uscita completa in `.gate.log`.

**Regola d'uso.** Il gate si lancia prima di ogni pull request, e la pull request si unisce solo se è verde. Lo stesso controllo gira su GitHub, insieme a quello che chiede l'approvazione di un Verificatore diverso dall'autore. Chi trova il gate rosso corregge il codice: le regole del gate le cambia solo l'Amministratore, con una pull request a parte.

Lint, formato e tipi bloccano solo gli errori nuovi: per ogni file modificato e regola, non possono essere più di quelli che c'erano in `develop`. Delle righe Python e TypeScript nuove i test devono eseguirne almeno il 70%.

La ricerca delle chiavi riconosce i formati noti (AWS, GitHub, OpenAI, chiavi private, credenziali negli URL) e le stringhe casuali. Non riconosce una password fatta di parole comuni: quella la vede solo chi rilegge.

## Altri test
```bash
uv run --no-sync pytest tests/test_litellm/caching
uv run --no-sync pytest tests/test_litellm/proxy -n 4 --dist=loadscope
```

Non servono chiavi API. Nelle altre cartelle di `tests/` alcuni test chiedono un database, un proxy avviato o un provider reale.

## Cosa contiene
| Percorso | Contenuto |
|---|---|
| `litellm/` | SDK e proxy di LiteLLM; la cache è in `litellm/caching/` |
| `ui/litellm-dashboard/` | sorgente della dashboard (Next.js) |
| `litellm-proxy-extras/`, `schema.prisma`, `db_scripts/` | database: schema, migrazioni e script |
| `memoryleakers/` | configurazioni per l'avvio in locale, dataset di conversazioni (`dataset/`) e misure della cache (`misure/`) |
| `tests/test_litellm/` | test unitari, con la stessa struttura di `litellm/` |
| `scripts/` | il gate (`gate.py`) e gli altri script |
| `docs/plugin_architecture.md`, `ARCHITECTURE.md` | architettura di LiteLLM |

Dal fork sono stati tolti gli esempi, il gateway in Rust, la distribuzione su cloud, gran parte delle automazioni di BerriAI, i test che usano solo API a pagamento e la cartella `enterprise/`, che ha una licenza non open source. Non sono disponibili quindi le funzioni a pagamento, come la gestione dei progetti (`/project/*`) e il registro di audit.

## Contribuire
Le regole sono in [CONTRIBUTING.md](CONTRIBUTING.md); quelle per gli agenti in [AGENTS.md](AGENTS.md).

## Licenza
LiteLLM è distribuito da Berri AI con licenza MIT: vedi [LICENSE](LICENSE).
