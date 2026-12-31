# Confronto dei modelli di embedding in locale

Confronta sei modelli di embedding open source serviti da Ollama sulle coppie del [dataset](../../dataset/README.md), per scegliere il modello della cache semantica del PoC finché le chiavi AWS non ci sono (rischio RT2). Issue [MemoryLeakersTeam/Documenti#193](https://github.com/MemoryLeakersTeam/Documenti/issues/193): il commento con le tabelle e la scelta cita i numeri di questa cartella.

La misura non passa dal proxy né dalla cache: chiede gli embedding a Ollama e calcola la similarità del coseno, cioè il punteggio che la cache semantica confronta con la soglia. Non ha costi.

## Preparazione (una volta sola)

Serve la `.venv` del repository (primo comando della strada 2 nel [README principale](../../../README.md#avvio-in-locale)) e un Ollama in ascolto su `127.0.0.1:11434`, con i sei modelli. Per esempio, con Docker:

```bash
docker run -d --name ollama -p 127.0.0.1:11434:11434 -v ollama:/root/.ollama ollama/ollama
for modello in bge-m3 paraphrase-multilingual granite-embedding:278m nomic-embed-text-v2-moe snowflake-arctic-embed2 qwen3-embedding:0.6b; do
  docker exec ollama ollama pull "$modello"
done
```

I modelli occupano circa 5 GB. La misura è stata fatta con i digest elencati in `risultati/modelli-ollama.txt`: `ollama list` mostra quelli scaricati. Con un digest diverso i numeri possono cambiare.

## Misurare

Dalla cartella principale del repository:

```bash
.venv/bin/python -m memoryleakers.misure.embedding.confronto
```

Su CPU (16 core) richiede circa 10 minuti, quasi tutti per la latenza, e riscrive i tre file di `risultati/`. Con `--risultati <cartella>` li scrive altrove, per esempio per confrontare due esecuzioni.

Per ogni variante, cioè modello e prefisso, lo script:

1. legge da `coppie_attese.csv` le 150 coppie a domanda singola, cioè tutte tranne `contesto_diverso` e `contesto_equivalente` (vedi «Come si usano i diversi sottoinsiemi» nel README del dataset), e come testo l'ultimo turno di ogni conversazione;
2. chiede a Ollama gli embedding di tutti i testi, con il prefisso davanti se la variante ne ha uno, e calcola la similarità del coseno di ogni coppia;
3. solo per le varianti senza prefisso, misura la latenza: un embedding alla volta, chiamata HTTP compresa, 3 volte per ogni testo.

I modelli che vogliono un prefisso (nomic, snowflake, qwen3) si misurano senza, perché la cache di LiteLLM passa al modello il testo così com'è, e con, per sapere quanto si perde.

## Risultati

### `risultati/similarita.csv`

Una riga per variante e per coppia: `modello,prefisso,prima,seconda,tipo,esito,similarita`. `esito` è quello atteso dal dataset.

### `risultati/riepilogo.json`

Una voce per variante:

| Campo | Che cosa contiene |
|---|---|
| `dimensioni` | lunghezza dei vettori |
| `media_per_tipo` | similarità media per tipo di coppia |
| `auc` | probabilità che una parafrasi abbia similarità più alta di una coppia da non servire (i pareggi valgono mezzo punto); non dipende dalla soglia |
| `migliore_150` | la soglia, tra 0,50 e 0,99 a passi di 0,01, che trova più parafrasi con almeno l'80% di hit corretti (D94): soglia, hit corretti, hit sbagliati, quota. A parità di hit corretti vince quella con meno hit sbagliati |
| `sbagliati_per_tipo` | gli hit sbagliati a quella soglia, per tipo di coppia |
| `migliore_senza_sensibili` | come `migliore_150`, senza le 12 coppie `parafrasi` su spesa e riassunti: sono hit per significato, ma nel prodotto la risposta cambia con la data e con chi chiede |
| `senza_altra_lingua` | senza le 15 coppie `altra_lingua`: AUC, parafrasi trovate con almeno l'80%, il 90% e il 95% di hit corretti (soglie a passi di 0,0005), e quante `simile_diversa` passano alla soglia che trova 80 parafrasi |
| `per_soglia` | hit corretti, hit sbagliati e quota per ogni soglia da 0,50 a 0,99 |
| `latenza_ms` | p50 e p90 di un embedding in millisecondi; `null` per le varianti con prefisso |

### `risultati/modelli-ollama.txt`

Nome e digest (12 caratteri) di ogni modello usato.

## Regola d'uso

1. **I numeri che vanno in una issue o in un documento escono da questo comando**, con i file di `risultati/` nel commit che li cita. I file non si modificano a mano.
2. **La soglia vale solo per il modello con cui è stata trovata**, e solo in Ollama: con il modello su Bedrock si misura di nuovo.
3. **La latenza dipende dal PC.** Si scrive sempre su quale macchina è stata misurata. Le similarità invece, con gli stessi digest, sono le stesse.
4. **Se cambia il dataset, si rilancia la misura** e si aggiornano i risultati nella stessa pull request.

## Problemi noti

**Le coppie su spesa e riassunti sono un elenco nello script** (`SENSIBILI`, conversazioni c079–c087 e c170–c178). Quando il dataset avrà un campo che le segna, lo script lo leggerà al posto dell'elenco.

**Lo script si ferma con `Connection refused`.** Ollama non è acceso o non ascolta su `127.0.0.1:11434`.

**Lo script si ferma con un errore 404 o «model not found».** Un modello non è stato scaricato; in `modelli-ollama.txt` di un'esecuzione parziale compare come `mancante`.

**Due esecuzioni danno `similarita.csv` diversi.** Si confrontano i digest in `modelli-ollama.txt`: un `ollama pull` successivo può aver scaricato una versione nuova del modello.
