# PoC Memory Leakers: avvio di LiteLLM 1.91.2 in locale

Questa sezione è del gruppo Memory Leakers. Il resto del file è il README originale di LiteLLM.

I file di prova sono in `memoryleakers/`. Il modello `finto` di `config-finto.yaml` risponde sempre con un testo fisso, senza chiamare nessun provider: non servono chiavi reali.

## Requisiti

- Docker con i plugin `compose` e `buildx`. Su Ubuntu: `sudo apt install docker-buildx docker-compose-v2`.
- Solo per l'avvio dai sorgenti: [uv](https://docs.astral.sh/uv/). Python 3.13 lo scarica uv.
- Porte libere: 4000 (proxy) e 5432 (Postgres).

## Preparazione (una volta sola)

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

## Strada 1: Docker, con l'immagine ufficiale

Serve per provare il proxy. Non compila niente: usa l'immagine `ghcr.io/berriai/litellm:v1.91.2`.

```bash
docker compose -f memoryleakers/docker-compose.yml up -d
```

Il proxy è pronto quando `curl localhost:4000/health/liveliness` risponde `"I'm alive!"`, di solito in meno di un minuto.

Per fermare tutto: `docker compose -f memoryleakers/docker-compose.yml down`. Con `down -v` si cancella anche il database.

## Strada 2: dai sorgenti

Serve per sviluppare, perché usa il codice di questo repository. Il database parte comunque in Docker.

```bash
uv sync --frozen --python 3.13 --extra proxy --extra proxy-runtime --extra extra_proxy --extra semantic-router
uv run --no-sync python -m nodeenv --node=lts --prebuilt ~/.cache/prisma-python/nodeenv
PATH="$PWD/.venv/bin:$PATH" prisma generate --schema=./schema.prisma
docker compose -f memoryleakers/docker-compose.yml up -d db
set -a; . memoryleakers/.env; set +a
uv run --no-sync litellm --config memoryleakers/config-finto.yaml --port 4000
```

I comandi dal primo al terzo si eseguono una volta sola. La seconda riga serve per il terzo problema noto, descritto sotto. L'ultima usa `uv run` perché il proxy, all'avvio, crea le tabelle del database con il comando `prisma` della `.venv`: lanciando `.venv/bin/litellm` direttamente non lo trova, salta la creazione e poi fallisce a ogni richiesta con `The table ... does not exist`.

## Prova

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

## Problemi noti

**La build dell'immagine dal `Dockerfile` di LiteLLM fallisce.** Le cause trovate il 2026-12-16 sono tre, e nascono tutte da componenti senza versione fissata.

1. Senza il plugin `buildx` Docker usa il builder vecchio, che non conosce `$BUILDPLATFORM` né `RUN --mount`. L'errore è `failed to parse platform : "" is an invalid OS component`. Si risolve installando `docker-buildx`.
2. Con `buildx`, `apk add python3` installa oggi Python 3.14, ma LiteLLM 1.91.2 richiede `<3.14` in `pyproject.toml`. L'errore è `The requested interpreter resolved to Python 3.14.4, which is incompatible`.
3. Fissando Python 3.13, si ferma `prisma generate`: scarica l'ultima versione di Node, che oggi è una alpha (`27.0.0-alpha`), e non riesce a leggerne il numero (`ValueError: invalid literal for int() with base 10: '0-alpha'`).

Per questo la strada 1 usa l'immagine ufficiale, già compilata. La correzione del `Dockerfile` è un lavoro a parte.

**`prisma generate` fallisce anche dai sorgenti**, per la causa 3. La seconda riga della strada 2 installa in anticipo Node LTS nella cartella dove `prisma` lo cerca. La variabile `PRISMA_NODEENV_EXTRA_ARGS` non funziona con questa versione.

---

# Memory Leakers: Proof of Concept

Proof of Concept del gruppo **Memory Leakers** per il progetto di Ingegneria del Software (Università di Padova), proposto da Var Group. Parte da un fork di [LiteLLM](https://github.com/BerriAI/litellm) 1.91.2, un proxy che dà un'unica interfaccia a molti modelli di linguaggio.

Documenti, issue e pianificazione stanno in [MemoryLeakersTeam/Documenti](https://github.com/MemoryLeakersTeam/Documenti).

## Avvio
Servono [uv](https://docs.astral.sh/uv/) e Python da 3.10 a 3.13.

```bash
make install-test-deps
```

Per provare il proxy senza chiavi né costi, salva questa configurazione in `config.locale.yaml`, fuori dal repository o senza aggiungerla ai commit:

```yaml
model_list:
  - model_name: modello-simulato
    litellm_params:
      model: openai/simulato
      api_key: non-una-chiave
      mock_response: "risposta simulata"
general_settings:
  master_key: sk-prova-locale
```

```bash
uv run --no-sync litellm --config config.locale.yaml --port 4000
```

La dashboard è su <http://localhost:4000/ui>. Per accedere serve anche un database PostgreSQL.

## Docker
```bash
docker build -t memory-leakers-poc .
docker run --rm -p 4000:4000 -v "$PWD/config.locale.yaml:/app/config.yaml" memory-leakers-poc --config /app/config.yaml --port 4000
```

## Test e controlli
```bash
uv run --no-sync pytest tests/test_litellm/caching
uv run --no-sync pytest tests/test_litellm/proxy -n 4 --dist=loadscope
make lint
```

Non servono chiavi API. Nelle altre cartelle di `tests/` alcuni test chiedono un database, un proxy avviato o un provider reale.

## Cosa contiene
| Percorso | Contenuto |
|---|---|
| `litellm/` | SDK e proxy di LiteLLM; la cache è in `litellm/caching/` |
| `ui/litellm-dashboard/` | sorgente della dashboard (Next.js) |
| `litellm-proxy-extras/`, `schema.prisma`, `db_scripts/` | database: schema, migrazioni e script |
| `tests/test_litellm/` | test unitari, con la stessa struttura di `litellm/` |
| `scripts/` | controlli sul codice |
| `docs/plugin_architecture.md`, `ARCHITECTURE.md` | architettura di LiteLLM |

Dal fork sono stati tolti gli esempi, il gateway in Rust, la distribuzione su cloud, gran parte delle automazioni di BerriAI, i test che usano solo API a pagamento e la cartella `enterprise/`, che ha una licenza non open source. Non sono disponibili quindi le funzioni a pagamento, come la gestione dei progetti (`/project/*`) e il registro di audit.

## Contribuire
Le regole sono in [CONTRIBUTING.md](CONTRIBUTING.md); quelle per gli agenti in [AGENTS.md](AGENTS.md).

## Licenza
LiteLLM è distribuito da Berri AI con licenza MIT: vedi [LICENSE](LICENSE).
