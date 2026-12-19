# Istruzioni per gli agenti

Questo repository è il Proof of Concept del gruppo **Memory Leakers** (Ingegneria del Software, Università di Padova): una cache e una dashboard FinOps costruite su un fork di LiteLLM 1.91.2. Queste istruzioni valgono per qualsiasi agente. `CLAUDE.md` e `GEMINI.md` le richiamano: si modifica solo questo file.

> Versione provvisoria. Il comando unico di controllo (gate) e le istruzioni definitive arrivano con MemoryLeakersTeam/Documenti#190.

## Prima di scrivere codice
- Si parte da una issue di `MemoryLeakersTeam/Documenti` con problema, comportamento atteso, casi limite, test e Definition of Done. Se manca, fermati e dillo.
- Cerca i fatti nel codice. Le decisioni chiedile alla persona, prima di cominciare.
- Un compito piccolo per sessione, su un branch nuovo creato da `origin/develop`.

## Codice nostro e codice di LiteLLM
- Quasi tutto il codice è di LiteLLM. Non va riscritto né riformattato senza un motivo legato alla issue, e non è detto che sia un buon modello da imitare.
- La cartella `enterprise/` è stata tolta perché la sua licenza non è open source. Non reintrodurla, non copiarne il codice e non aggiungere la dipendenza `litellm-enterprise`. Gli `import` di `litellm_enterprise` rimasti in `litellm/` sono facoltativi e protetti: senza il pacchetto la funzione viene saltata oppure, se la configurazione la chiede, dà un errore esplicito.
- Lo schema del database è in tre copie, da tenere uguali: `schema.prisma`, `litellm/proxy/schema.prisma` e `litellm-proxy-extras/litellm_proxy_extras/schema.prisma`. Le migrazioni seguono `litellm-proxy-extras/migration_runbook.md`.

## Test e controlli
- Prima il test che fallisce, poi il codice. I test stanno in `tests/test_litellm/`, che ricalca la struttura di `litellm/`.
- Un test deve fallire se il comportamento si rompe. Non indebolire, saltare o cancellare un test per farlo passare.
- Non modificare soglie e controlli (`ruff-strict-budget.json`, `basedpyright-code-budget.json`, `type-discipline-budget.json` e gli script in `scripts/`) senza una richiesta esplicita.
- I comandi sono nel [README](README.md). Riporta gli esiti come sono, compresi i test rossi.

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
