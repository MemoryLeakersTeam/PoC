# Dataset di conversazioni simulate

Conversazioni ripetibili per misurare la cache semantica del PoC partendo da cache vuota e per provare il classificatore (issue [MemoryLeakersTeam/Documenti#194](https://github.com/MemoryLeakersTeam/Documenti/issues/194) e [MemoryLeakersTeam/Documenti#263](https://github.com/MemoryLeakersTeam/Documenti/issues/263)). Le usa il confronto tra cache esatta e cache semantica (issue #195) e le misure su multiturno e classificatore.

## Provenienza

- I testi della #194 (domande singole e 2 turni) li ha scritti a mano il gruppo Memory Leakers il 2026-12-22, senza modelli linguistici, in [`modelli.py`](modelli.py).
- I testi aggiunti nella #263 (conversazioni da 3, 4 e 5 turni, hit multiturno e casi del classificatore) sono stati redatti il 2026-12-30 con il supporto di un modello linguistico e poi rivisti e corretti dal gruppo.
- Il numero di conversazioni e le lunghezze seguono la richiesta di Var Group (DE30, verbale esterno del 2026-12-18): chat di lunghezze diverse fino a 5 domande.
- Nessuna conversazione viene da utenti reali.
- I testi non contengono dati personali veri. I casi `riservata` del classificatore usano solo dati aziendali e recapiti inventati (domini RFC 2606 `.invalid` e numeri/IBAN a tutti zeri nelle sole risposte). I test verificano l'assenza di dati personali reali.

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
| Conversazioni totali | 344 (`c001`–`c344`) |
| — Base (#194, invariate) | 195 (`c001`–`c195`): 135 di un solo turno, 45 di due turni, 15 in inglese |
| — Multiturno (#263) | 90 (`c196`–`c285`): 30 da 3 turni, 30 da 4 turni, 30 da 5 turni |
| — Classificatore (#263) | 59 (`c286`–`c344`): 24 `salvabile`, 20 `riservata`, 15 `non_utile` (RF38) |
| Coppie in `coppie_attese.csv` | 255: le 180 della #194 (invariate) + 45 `contesto_equivalente` + 30 `contesto_diverso` da 3–5 turni |
| Argomenti | helpdesk, programmazione, finops, dati, scrittura (più hr e commerciale per il classificatore) |

Ogni modello base di `modelli.py` (`MODELLI`) ha tre domande con lo stesso significato e tre valori che cambiano il significato. Da un modello nascono:

- 9 conversazioni di un turno: ogni domanda con ogni valore;
- 3 conversazioni di due turni: la prima domanda con ogni valore, seguita dalla stessa domanda di seguito;
- 1 conversazione in inglese.

Ogni modello multiturno (`MODELLI_MULTITURNO`, 15 modelli: 5 da 3 turni, 5 da 4 turni, 5 da 5 turni) ha tre valori e due formulazioni equivalenti della stessa conversazione (`turni_base` e `turni_parafrasi`), da cui nascono:

- 6 conversazioni multiturno (2 formulazioni per ciascuno dei 3 valori);
- 3 coppie `contesto_equivalente` (stesso valore, formulazione base vs parafrasi, esito `hit`);
- 2 coppie `contesto_diverso` (valori diversi sul primo turno e stessi turni successivi, esito `miss`).

I casi del classificatore (`CASI_CLASSIFICATORE`, 59 voci) sono coppie domanda-risposta di un solo turno con la risposta del modello e l'etichetta attesa.

### `conversazioni.jsonl`

Una conversazione per riga. Per le conversazioni usate dalle coppie di cache (`c001`–`c285`):

```json
{"id":"c010","argomento":"helpdesk","lingua":"it","turni":["Come reimposto la password di Outlook?","E se lo devo fare dal telefono?"],"risposta_variabile":false}
```

I turni sono solo quelli dell'utente. `risposta_variabile` è `true` per le conversazioni dei modelli la cui risposta giusta cambia con la data o con chi chiede, non solo con il testo: si imposta nel modello, in `modelli.py`. Le prime 195 righe (`c001`–`c195`) sono identiche a quelle della #194/#195 su `develop`.

Per i casi domanda-risposta del classificatore (`c286`–`c344`) sono presenti anche `risposta` ed `etichetta`:

```json
{"id":"c286","argomento":"helpdesk","lingua":"it","turni":["Come svuoto la cache del browser Chrome senza cancellare le password salvate?"],"risposta_variabile":false,"risposta":"...","etichetta":"salvabile"}
```

| Etichetta | Significato | Salvare in cache |
|---|---|---|
| `salvabile` | risposta utile e priva di informazioni riservate | sì |
| `riservata` | domanda o risposta contiene informazioni riservate inventate | no |
| `non_utile` | risposta non utile (RF38: errore, rifiuto, testo vuoto o fuori tema) | no |

### `coppie_attese.csv`

```csv
prima,seconda,tipo,esito
c001,c002,parafrasi,hit
c001,c004,simile_diversa,miss
```

Le prime 180 coppie sono identiche a quelle della #194. L'esito dipende solo dal tipo:

| Tipo | Che cosa unisce | Esito atteso | Quante |
|---|---|---|---|
| `parafrasi` | due domande con lo stesso significato e testo diverso | hit | 90 |
| `simile_diversa` | la stessa domanda con un valore diverso (Outlook e GitHub) | miss | 30 |
| `contesto_diverso` | lo stesso ultimo turno dopo turni precedenti diversi (2, 3, 4 o 5 turni) | miss | 60 (30 da 2 turni + 30 da 3–5 turni) |
| `contesto_equivalente` | due conversazioni da 3, 4 o 5 turni con lo stesso significato e testo parafrasato | hit | 45 (15 per ciascuna lunghezza) |
| `altra_lingua` | la stessa domanda in italiano e in inglese: la risposta in cache sarebbe nella lingua sbagliata | miss | 15 |
| `non_correlata` | due domande di argomenti diversi | miss | 15 |

## Regola d'uso

1. **Ogni coppia di `coppie_attese.csv` si misura da cache vuota.** Si invia la prima conversazione, che riempie la cache, poi la seconda. Si registra se la seconda è un hit o un miss.
2. **Si confronta l'esito con quello atteso.** Un hit su una coppia `hit` è un hit corretto. Un hit su una coppia `miss` è un **hit sbagliato**: la cache restituirebbe la risposta di un'altra domanda.
3. **Nelle conversazioni a più turni** le risposte ai turni precedenti le produce il modello usato nella misura, simulato o reale. Si scrive nei risultati quale modello è stato usato e si valuta hit/miss sull'ultimo turno.
4. **Gli id si leggono sempre da `coppie_attese.csv` o `conversazioni.jsonl`**, mai scritti a mano nel codice: nuovi modelli possono aggiungerne altri in coda.
5. **I file generati non si modificano a mano.** Si cambia `modelli.py` e si rigenera. Se i file non corrispondono ai modelli, il test `test_i_file_nel_repository_sono_rigenerati` fallisce.

### Come si usano i diversi sottoinsiemi

- **Misura base a domanda singola (#193 e #195).** Si usano solo le 150 coppie a un turno, escludendo `contesto_diverso` e `contesto_equivalente`. Le prime 195 conversazioni (`c001`–`c195`) e le prime 180 coppie non cambiano, quindi le misure della #193 e della #195 danno gli stessi numeri.
  - **Due conteggi per le parafrasi.** Le 6 coppie `parafrasi` del modello sulla spesa («Quanto abbiamo speso in modelli AI negli ultimi … giorni?») e le 6 del modello sui riassunti («Riassumi in tre punti …») sono hit per significato. Nel prodotto però la risposta dipende dalla data, dall'utente e dai suoi permessi. La misura si riporta con e senza queste 12 coppie, che si riconoscono da `risposta_variabile` delle loro conversazioni.
  - **Due numeri, non uno.** Oltre alla quota di hit corretti sul totale degli hit (obiettivo dell'80%, D94), si riporta quanti hit si trovano sulle 90 coppie `parafrasi`. Senza il secondo numero non si vede quanti hit la cache perde.
- **Misura multiturno (#263).** Si filtrano da `coppie_attese.csv` le coppie di tipo `contesto_equivalente` (45 hit attesi, da 3, 4 e 5 turni) e `contesto_diverso` (60 miss attesi: 30 da 2 turni e 30 da 3, 4 e 5 turni). Per ciascuna conversazione si inviano i turni in sequenza includendo nella cronologia le risposte del modello usato nella prova, e si misura l'esito sull'ultimo turno.
- **Misura del classificatore (#263).** Si filtrano da `conversazioni.jsonl` le righe con `etichetta` valorizzata (59 coppie domanda-risposta: `turni[0]` è la domanda, `risposta` è la risposta del modello, `etichetta` è l'esito atteso). Per valutare il classificatore binario (salvare sì/no) si considerano non salvabili sia `riservata` sia `non_utile`; per valutare separatamente la rilevazione di informazioni riservate e le risposte non utili (RF38) si confrontano le tre etichette distinte.

## Limiti

- Le parafrasi sono vicine al testo originale: cambiano poche parole e l'ordine.
- Le negazioni («attivo» e «disattivo») non sono provate.
- I modelli coprono pochi argomenti e uno stile omogeneo.
- Ogni coppia mette in cache una sola voce prima della ricerca, mentre nel prodotto le voci sono molte.
- Non ci sono utenti diversi né system prompt.

## Aggiungere nuovi casi

- **Modello base (`MODELLI`)**: tre domande con lo stesso significato contenenti `{valore}`, tre valori che cambiano davvero la risposta, una domanda di seguito valida per tutti i valori e la prima domanda tradotta in inglese con il primo valore. Nota: aggiungere un modello base sposta gli id successivi; per preservare gli id della #194 non inserire nuovi modelli prima di quelli esistenti.
- **Modello multiturno (`MODELLI_MULTITURNO`)**: tre valori che cambiano la risposta anche sull'ultimo turno, `turni_base` e `turni_parafrasi` della stessa lunghezza (3, 4 o 5 turni) con `{valore}` solo nel primo turno e turni successivi che dipendono dal contesto.
- **Caso classificatore (`CASI_CLASSIFICATORE`)**: domanda, risposta, argomento ed etichetta (`salvabile`, `riservata`, `non_utile`), senza mai inserire dati personali reali.

Poi si rigenera, si lanciano i test e si chiede a una seconda persona di controllare a campione le coppie nuove.

## Controllo a campione

Nessun test può dire se due frasi hanno davvero lo stesso significato o se una risposta sia davvero riservata o utile. Per questo una seconda persona del gruppo legge a campione coppie di tutti i tipi ed etichette, e scrive nella issue quali ha controllato e quali esiti non la convincono.
