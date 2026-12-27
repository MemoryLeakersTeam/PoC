# Dataset di conversazioni simulate

Conversazioni ripetibili per misurare la cache semantica del PoC partendo da cache vuota (issue [MemoryLeakersTeam/Documenti#194](https://github.com/MemoryLeakersTeam/Documenti/issues/194)). Le usa il confronto tra cache esatta e cache semantica (issue #195).

## Provenienza

- I testi li ha scritti il gruppo Memory Leakers il 2026-12-22, in [`modelli.py`](modelli.py).
- Il numero di conversazioni segue la richiesta di Var Group (DE30, verbale esterno del 2026-12-18): da 100 a 200 unità, generate o reperite online. Non è un tetto: se un dataset è più grande, si scelgono le coppie migliori. Le chat devono avere lunghezze diverse, fino a 5 domande; per ora qui arrivano a 2 (vedi «Limiti»).
- Nessuna conversazione viene da utenti reali e nessun testo è generato da un modello linguistico.
- I testi non contengono dati personali. Un test cerca comunque email, numeri di telefono e IBAN.

## Rigenerare

Dalla radice del repository:

```bash
.venv/bin/python -m memoryleakers.dataset.genera
```

Il comando riscrive `conversazioni.jsonl` e `coppie_attese.csv` in questa cartella. Le combinazioni si enumerano sempre nello stesso ordine e non c'è niente di casuale, quindi il risultato è sempre identico, byte per byte. Con `--uscita <cartella>` i file si scrivono altrove.

Per lanciare i test:

```bash
.venv/bin/pytest tests/memoryleakers -q
```

## Contenuto

| | Quante |
|---|---|
| Conversazioni | 195: 135 di un solo turno, 45 di due turni, 15 in inglese |
| Coppie | 180 |
| Argomenti | helpdesk, programmazione, finops, dati, scrittura |

Ogni modello di `modelli.py` ha tre domande con lo stesso significato e tre valori che cambiano il significato. Da un modello nascono:

- 9 conversazioni di un turno: ogni domanda con ogni valore;
- 3 conversazioni di due turni: la prima domanda con ogni valore, seguita dalla stessa domanda di seguito;
- 1 conversazione in inglese.

### `conversazioni.jsonl`

Una conversazione per riga:

```json
{"id":"c010","argomento":"helpdesk","lingua":"it","turni":["Come reimposto la password di Outlook?","E se lo devo fare dal telefono?"],"risposta_variabile":false}
```

I turni sono solo quelli dell'utente. `risposta_variabile` è `true` per le conversazioni dei modelli la cui risposta giusta cambia con la data o con chi chiede, non solo con il testo: si imposta nel modello, in `modelli.py`.

### `coppie_attese.csv`

```csv
prima,seconda,tipo,esito
c001,c002,parafrasi,hit
c001,c004,simile_diversa,miss
```

L'esito dipende solo dal tipo:

| Tipo | Che cosa unisce | Esito atteso |
|---|---|---|
| `parafrasi` | due domande con lo stesso significato e testo diverso | hit |
| `simile_diversa` | la stessa domanda con un valore diverso (Outlook e GitHub) | miss |
| `contesto_diverso` | lo stesso ultimo turno dopo un primo turno diverso | miss |
| `altra_lingua` | la stessa domanda in italiano e in inglese: la risposta in cache sarebbe nella lingua sbagliata | miss |
| `non_correlata` | due domande di argomenti diversi | miss |

## Regola d'uso

1. **Ogni coppia si misura da cache vuota.** Si invia la prima conversazione, che riempie la cache, poi la seconda. Si registra se la seconda è un hit o un miss.
2. **Si confronta l'esito con quello atteso.** Un hit su una coppia `hit` è un hit corretto. Un hit su una coppia `miss` è un **hit sbagliato**: la cache restituirebbe la risposta di un'altra domanda.
3. **Nelle conversazioni a più turni** le risposte ai turni precedenti le produce il modello usato nella misura, simulato o reale. Si scrive nei risultati quale modello è stato usato.
4. **Gli id si leggono sempre da `coppie_attese.csv`**, mai scritti a mano nel codice: cambiano quando si aggiunge un modello.
5. **I file generati non si modificano a mano.** Si cambia `modelli.py` e si rigenera. Se i file non corrispondono ai modelli, il test `test_i_file_nel_repository_sono_rigenerati` fallisce.

### Che cosa si misura per ora

- **Solo le domande singole.** Le 30 coppie `contesto_diverso` si escludono, quindi la misura usa 150 coppie. La cache di base di LiteLLM unisce tutti i messaggi della conversazione, comprese le risposte, e le risposte del modello simulato sono tutte uguali; in più il dataset non ha ancora hit a più turni. Il risultato sulle chat a più turni sarebbe quindi falsato. Quando si misureranno, si conterà l'ultimo turno.
- **Due conteggi per le parafrasi.** Le 6 coppie `parafrasi` del modello sulla spesa («Quanto abbiamo speso in modelli AI negli ultimi … giorni?») e le 6 del modello sui riassunti («Riassumi in tre punti …») sono hit per significato. Nel prodotto però la risposta dipende dalla data, dall'utente e dai suoi permessi. La misura si riporta con e senza queste 12 coppie, che si riconoscono da `risposta_variabile` delle loro conversazioni.
- **Due numeri, non uno.** Oltre alla quota di hit corretti sul totale degli hit (obiettivo dell'80%, D94), si riporta quanti hit si trovano sulle 90 coppie `parafrasi`. Senza il secondo numero non si vede quanti hit la cache perde.

## Limiti

- Le parafrasi sono vicine al testo originale: cambiano poche parole e l'ordine.
- Le negazioni («attivo» e «disattivo») non sono provate.
- I 15 modelli li ha scritti il gruppo: coprono pochi argomenti e un solo stile.
- Ogni coppia mette in cache una sola voce prima della ricerca, mentre nel prodotto le voci sono molte.
- Non ci sono utenti diversi né system prompt.

Chat da 3 a 5 domande, hit a più turni, risposte diverse tra loro e negazioni vanno in una issue a parte.

## Aggiungere un modello

Un modello nuovo in `modelli.py` deve avere:

- tre domande con lo stesso significato, tutte con `{valore}`;
- tre valori che cambiano davvero la risposta;
- una domanda di seguito che ha senso dopo ognuno dei valori;
- la prima domanda tradotta in inglese, con il primo valore.

Poi si rigenera, si lanciano i test e si chiede a una seconda persona di controllare a campione le coppie nuove.

## Controllo a campione

Nessun test può dire se due frasi hanno davvero lo stesso significato. Per questo una seconda persona del gruppo legge almeno 30 coppie, prese da tutti i tipi, e scrive nella issue quali ha controllato e quali esiti non la convincono.
