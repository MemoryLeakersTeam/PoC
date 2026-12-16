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
