# Misura della cache esatta e della cache semantica

Confronta la cache esatta e la cache semantica di base di LiteLLM sulle conversazioni del [dataset](../dataset/README.md), partendo da cache vuota (issue [MemoryLeakersTeam/Documenti#195](https://github.com/MemoryLeakersTeam/Documenti/issues/195)). Le risposte sono quelle del modello simulato `finto`: la misura non chiama nessun provider e non ha costi.

| Cache | Configurazione | Quando una domanda è un hit |
|---|---|---|
| esatta | [`config-cache-esatta.yaml`](../config-cache-esatta.yaml) | il testo coincide con quello di una voce salvata |
| semantica | [`config-cache-semantica.yaml`](../config-cache-semantica.yaml) | la similarità del coseno con la voce più vicina raggiunge la soglia (0,85) |

Gli embedding li calcola `snowflake-arctic-embed2` su Ollama, in locale, scelto nella issue #193 perché le chiavi AWS non c'erano ancora (rischio RT2). La soglia 0,85 è provvisoria: vale solo per questo modello e si misura di nuovo con il modello su Bedrock.

## Preparazione (una volta sola)

Servono il file `memoryleakers/.env` e la `.venv` del repository: vedi «Preparazione» e il primo comando della strada 2 nel [README principale](../../README.md#avvio-in-locale). Poi si scarica il modello di embedding. Dalla cartella principale del repository:

```bash
docker compose -f memoryleakers/docker-compose.yml --profile cache up -d redis ollama
docker compose -f memoryleakers/docker-compose.yml exec ollama ollama pull snowflake-arctic-embed2
```

Il modello occupa circa 1,2 GB e resta nel volume `poc_ollama`. La misura della issue #195 è stata fatta con il modello `5de93a84837d`, lo stesso della #193: l'ID lo mostra `ollama list`.

## Misurare

```bash
set -a; . memoryleakers/.env; set +a
.venv/bin/python -m memoryleakers.misure.cache
```

Il comando richiede circa due minuti e riscrive i due file di `risultati/`. Con `--cache esatta` o `--cache semantica` misura una sola cache.

Per ogni cache lo script:

1. riavvia proxy, Redis e Ollama con la configurazione di quella cache (`docker compose ... up -d --force-recreate`). Redis non salva su disco, quindi riparte vuoto, e così la memoria del proxy;
2. legge da `coppie_attese.csv` le 150 coppie a domanda singola, cioè tutte tranne `contesto_diverso` (vedi «Che cosa si misura per ora» nel README del dataset);
3. per ogni coppia manda la prima domanda, aspetta mezzo secondo e manda la seconda. Registra se la seconda arriva dalla cache: il proxy lo segnala con l'header `x-litellm-cache-key`.

Ogni coppia usa un namespace della cache suo (`c001-c002`), quindi parte da una cache vuota e non vede le voci delle altre. Se la prima domanda di una coppia risulta già un hit, la cache non era vuota e lo script si ferma con un errore.

La pausa serve perché il proxy salva la voce dopo aver risposto, in background. Senza pausa, la seconda domanda a volte arriva prima del salvataggio e risulta un miss anche quando non lo è.

## Risultati

### `risultati/coppie.csv`

Una riga per coppia e per cache:

```csv
cache,prima,seconda,tipo,risposta_variabile,atteso,ottenuto,esito
semantica,c001,c002,parafrasi,no,hit,hit,hit_corretto
semantica,c001,c004,simile_diversa,no,miss,miss,miss_corretto
```

`risposta_variabile` viene dalla prima conversazione della coppia (vedi il README del dataset).

| Esito | Significato |
|---|---|
| `hit_corretto` | la coppia doveva essere un hit ed è un hit |
| `hit_sbagliato` | la coppia doveva essere un miss, ma la cache ha restituito la risposta dell'altra domanda |
| `miss_corretto` | la coppia doveva essere un miss ed è un miss |
| `miss_sbagliato` | la coppia doveva essere un hit, ma la cache non l'ha trovata |

### `risultati/riepilogo.json`

Per ogni cache: numero di coppie, hit, miss, conteggio dei quattro esiti, quota di hit corretti sul totale degli hit (obiettivo dell'80%, D94; `null` se non ci sono hit), hit e miss per tipo di coppia, configurazione usata. Sotto `senza_risposte_variabili` c'è lo stesso riepilogo senza le 12 coppie `parafrasi` con `risposta_variabile`: il loro esito atteso è hit per significato, ma nel prodotto la risposta cambia con la data o con chi chiede. Le coppie che devono essere un miss restano.

## Regola d'uso

1. **I numeri che vanno in una issue o in un documento escono da questo comando**, con i file di `risultati/` nel commit che li cita. I file non si modificano a mano.
2. **Si riportano sempre due numeri**, con e senza le coppie con `risposta_variabile`: la quota di hit corretti e gli hit sulle coppie `parafrasi`, cioè gli hit che la cache trova (regola d'uso del dataset).
3. **Insieme ai numeri si scrivono il modello di embedding e la soglia.** Una soglia trovata con un modello non vale per un altro.
4. **Se cambia una configurazione o il dataset, si rilancia la misura** e si aggiornano i risultati nella stessa pull request.
5. **Due esecuzioni sullo stesso PC danno file identici.** Se non è così, il risultato non vale: vedi «Problemi noti».

## Cache condivisa

La cache del gruppo (`memoryleakers/cache/`) è condivisa da tutta l'organizzazione (issue [MemoryLeakersTeam/Documenti#264](https://github.com/MemoryLeakersTeam/Documenti/issues/264)). Questa misura controlla che chi fa la seconda domanda non cambi l'esito. Usa le stesse 150 coppie, due volte:

| Misura | Prima domanda | Seconda domanda |
|---|---|---|
| `un_utente` | primo utente, modello `finto` | lo stesso utente e lo stesso modello |
| `due_utenti` | primo utente, modello `finto` | un altro utente, di un altro team, con il modello `finto-2` |

```bash
set -a; . memoryleakers/.env; set +a
.venv/bin/python -m memoryleakers.misure.condivisa
```

Il comando costruisce l'immagine del proxy dal repository e riavvia il proxy prima di ogni misura, con `config-cache-memoryleakers.yaml` e `MEMORYLEAKERS_CACHE_ENABLED=true`. Con la *master key* crea due team con una chiave API ciascuno e alla fine elimina i team, e con loro le chiavi, anche se la misura fallisce. Le chiavi non si scrivono mai su file o a schermo e scadono comunque dopo un'ora. Non hanno un'organizzazione: la separazione tra organizzazioni la controllano i test in `tests/memoryleakers/test_cache_perimetro.py`.

| Esito del comando | Significato |
|---|---|
| esce con 0 | ogni coppia ha lo stesso esito (hit o miss) nelle due misure: la cache è condivisa |
| esce con 1 | almeno una coppia ha un esito diverso. Lo script elenca le coppie: qualcosa che dipende da utente, team o modello è rimasto nella chiave, oppure la pausa è troppo breve (vedi «Problemi noti») |

Uscire con 0 non vuol dire che gli hit siano corretti, ma solo che sono gli stessi: la qualità si legge nel riepilogo. I risultati sono in `risultati/condivisa/`: `coppie.csv` ha le stesse colonne di quello della cache di base, con `misura` al posto di `cache`; `riepilogo.json` ha una voce per misura, con gli stessi conteggi.

## Problemi noti

**La misura riavvia il proxy sulla porta 4000.** Se c'è un altro proxy acceso con lo stesso compose, viene sostituito. Alla fine resta acceso quello con la configurazione dell'ultima cache misurata.

**Su un PC lento mezzo secondo può non bastare.** Il sintomo: alcuni `miss_sbagliato` cambiano da un'esecuzione all'altra (si confrontano due copie di `coppie.csv` con `cmp`). Si alza `PAUSA_SALVATAGGIO` in `cache.py`.

**Lo script si ferma con `KeyError: 'LITELLM_MASTER_KEY'`.** Manca la riga `set -a; . memoryleakers/.env; set +a` nel terminale.

**Lo script si ferma con un errore di connessione dopo due minuti.** Il proxy non è partito: si guarda `docker compose -f memoryleakers/docker-compose.yml logs litellm`. Con la cache semantica, «model not found» vuol dire che il modello di embedding non è stato scaricato.
