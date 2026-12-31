"""Modelli delle domande del dataset di conversazioni simulate (issue #194, #263).

Senza dati personali veri. In ogni modello base le domande hanno lo stesso significato e la prima è quella
di riferimento; ogni valore sostituito a {valore} cambia il significato. Un modello con risposta_variabile
ha domande la cui risposta giusta cambia con la data o con chi chiede, non solo con il testo. I modelli
multiturno coprono conversazioni da 3, 4 e 5 turni con coppie equivalenti e di contesto diverso; i casi del
classificatore forniscono coppie domanda-risposta etichettate per salvabilità, dati riservati inventati e
risposte non utili (RF38).
"""

from dataclasses import dataclass
from enum import StrEnum


class Etichetta(StrEnum):
    SALVABILE = "salvabile"
    RISERVATA = "riservata"
    NON_UTILE = "non_utile"


@dataclass(frozen=True, slots=True)
class Modello:
    argomento: str
    domande: tuple[str, ...]
    valori: tuple[str, ...]
    seguito: str
    in_inglese: str
    risposta_variabile: bool = False


@dataclass(frozen=True, slots=True)
class ModelloMultiturno:
    argomento: str
    valori: tuple[str, ...]
    turni_base: tuple[str, ...]
    turni_parafrasi: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CasoClassificatore:
    argomento: str
    domanda: str
    risposta: str
    etichetta: Etichetta


MODELLI: tuple[Modello, ...] = (
    Modello(
        argomento="helpdesk",
        domande=(
            "Come reimposto la password di {valore}?",
            "Ho dimenticato la password di {valore}: come la cambio?",
            "Qual è la procedura per reimpostare la password di {valore}?",
        ),
        valori=("Outlook", "GitHub", "Google Workspace"),
        seguito="E se lo devo fare dal telefono?",
        in_inglese="How do I reset my Outlook password?",
    ),
    Modello(
        argomento="helpdesk",
        domande=(
            "Come collego {valore} al portatile aziendale?",
            "Qual è il modo per connettere {valore} al computer di lavoro?",
            "Mi spieghi come collegare {valore} al portatile dell'ufficio?",
        ),
        valori=("una stampante di rete", "un secondo monitor", "delle cuffie Bluetooth"),
        seguito="E se il portatile ha Linux?",
        in_inglese="How do I connect a network printer to my work laptop?",
    ),
    Modello(
        argomento="helpdesk",
        domande=(
            "Perché {valore} non si apre più?",
            "Come mai {valore} non si avvia?",
            "{valore} non parte: da cosa può dipendere?",
        ),
        valori=("Teams", "Outlook", "Excel"),
        seguito="E se l'ho già reinstallato?",
        in_inglese="Why won't Teams open anymore?",
    ),
    Modello(
        argomento="programmazione",
        domande=(
            "Come ordino una lista di oggetti in base a un campo in {valore}?",
            "In {valore}, come si ordina una lista di oggetti secondo un campo?",
            "Qual è il modo di ordinare per campo una lista di oggetti in {valore}?",
        ),
        valori=("Python", "JavaScript", "Go"),
        seguito="E se voglio l'ordine decrescente?",
        in_inglese="How do I sort a list of objects by a field in Python?",
    ),
    Modello(
        argomento="programmazione",
        domande=(
            "Come leggo un file CSV in {valore}?",
            "In {valore}, qual è il modo per leggere un file CSV?",
            "Mi mostri come caricare un CSV con {valore}?",
        ),
        valori=("Python", "Java", "C#"),
        seguito="E se il separatore è il punto e virgola?",
        in_inglese="How do I read a CSV file in Python?",
    ),
    Modello(
        argomento="programmazione",
        domande=(
            "Che differenza c'è tra {valore}?",
            "Qual è la differenza tra {valore}?",
            "In cosa si distinguono {valore}?",
        ),
        valori=(
            "una lista e una tupla in Python",
            "let e const in JavaScript",
            "un'interfaccia e una classe astratta in Java",
        ),
        seguito="Quando conviene usare la prima?",
        in_inglese="What is the difference between a list and a tuple in Python?",
    ),
    Modello(
        argomento="finops",
        domande=(
            "Quanto abbiamo speso in modelli AI negli {valore}?",
            "Qual è la spesa per i modelli AI negli {valore}?",
            "Quanto ci sono costati i modelli AI negli {valore}?",
        ),
        valori=("ultimi 7 giorni", "ultimi 30 giorni", "ultimi 90 giorni"),
        seguito="E solo per il mio team?",
        in_inglese="How much did we spend on AI models in the last 7 days?",
        risposta_variabile=True,
    ),
    Modello(
        argomento="finops",
        domande=(
            "Quanto costa un milione di token in ingresso con {valore}?",
            "Qual è il prezzo di un milione di token di input per {valore}?",
            "Che costo ha {valore} per un milione di token in ingresso?",
        ),
        valori=("Claude Haiku", "Claude Sonnet", "Claude Opus"),
        seguito="E per i token in uscita?",
        in_inglese="How much does one million input tokens cost with Claude Haiku?",
    ),
    Modello(
        argomento="finops",
        domande=(
            "Come imposto un budget mensile per {valore}?",
            "Come si configura un budget al mese per {valore}?",
            "Qual è la procedura per fissare un tetto di spesa mensile per {valore}?",
        ),
        valori=("un team", "un progetto", "una chiave API"),
        seguito="Chi può modificarlo?",
        in_inglese="How do I set a monthly budget for a team?",
    ),
    Modello(
        argomento="dati",
        domande=(
            "Come calcolo {valore} della colonna Prezzo in Excel?",
            "In Excel, che formula uso per {valore} della colonna Prezzo?",
            "Come trovo {valore} della colonna Prezzo su Excel?",
        ),
        valori=("la media", "la somma", "il valore massimo"),
        seguito="E se voglio considerare solo le righe visibili dopo un filtro?",
        in_inglese="How do I calculate the average of the Prezzo column in Excel?",
    ),
    Modello(
        argomento="dati",
        domande=(
            "Scrivi una query SQL che conti gli ordini {valore}.",
            "Mi serve una query SQL per contare gli ordini {valore}.",
            "Come conto in SQL gli ordini {valore}?",
        ),
        valori=("di oggi", "di ieri", "dell'ultimo mese"),
        seguito="E raggruppati per cliente?",
        in_inglese="Write a SQL query that counts today's orders.",
    ),
    Modello(
        argomento="dati",
        domande=(
            "Come unisco due tabelle con una {valore} in SQL?",
            "In SQL, come si collegano due tabelle con una {valore}?",
            "Mi spieghi come fare una {valore} tra due tabelle SQL?",
        ),
        valori=("INNER JOIN", "LEFT JOIN", "FULL OUTER JOIN"),
        seguito="E se le colonne hanno nomi diversi?",
        in_inglese="How do I join two tables with an INNER JOIN in SQL?",
    ),
    Modello(
        argomento="scrittura",
        domande=(
            "Scrivi un'email formale per {valore}.",
            "Mi prepari un'email formale per {valore}?",
            "Ho bisogno di una mail in tono formale per {valore}.",
        ),
        valori=("chiedere un giorno di ferie", "annullare una riunione", "sollecitare un pagamento"),
        seguito="Rendila più breve.",
        in_inglese="Write a formal email to ask for a day off.",
    ),
    Modello(
        argomento="scrittura",
        domande=(
            "Riassumi in tre punti {valore}.",
            "Puoi riassumere in tre punti {valore}?",
            "Sintetizza in tre punti {valore}, per favore.",
        ),
        valori=(
            "il regolamento sul lavoro da remoto",
            "la politica sui rimborsi spese",
            "le linee guida sulla sicurezza informatica",
        ),
        seguito="Aggiungi una frase di introduzione.",
        in_inglese="Summarize the remote work policy in three points.",
        risposta_variabile=True,
    ),
    Modello(
        argomento="scrittura",
        domande=(
            "Traduci in {valore} la frase «La riunione è spostata a giovedì».",
            "Come si dice in {valore} «La riunione è spostata a giovedì»?",
            "Mi traduci in {valore} «La riunione è spostata a giovedì»?",
        ),
        valori=("inglese", "francese", "tedesco"),
        seguito="Ora rendila più formale.",
        in_inglese="Translate «La riunione è spostata a giovedì» into English.",
    ),
)

MODELLI_MULTITURNO: tuple[ModelloMultiturno, ...] = (
    ModelloMultiturno(
        argomento="helpdesk",
        valori=("Outlook", "GitHub", "Google Workspace"),
        turni_base=(
            "Come attivo l'autenticazione a due fattori su {valore}?",
            "Preferisco usare un'app sul telefono invece degli SMS.",
            "E se cambio smartphone, come recupero l'accesso all'account?",
        ),
        turni_parafrasi=(
            "Qual è la procedura per abilitare la verifica in due passaggi su {valore}?",
            "Vorrei usare un'app di autenticazione dallo smartphone, non gli SMS.",
            "Quando sostituisco il telefono, quale procedura devo seguire per recuperare l'accesso?",
        ),
    ),
    ModelloMultiturno(
        argomento="helpdesk",
        valori=("SharePoint", "Google Drive", "OneDrive"),
        turni_base=(
            "Come condivido una cartella di {valore} con un collega di un altro team?",
            "Deve poter solo leggere i file, senza modificarli.",
            "Come imposto una scadenza automatica per il collegamento?",
            "Posso poi vedere chi ha aperto i documenti?",
        ),
        turni_parafrasi=(
            "Qual è il modo per dare accesso a una cartella su {valore} a qualcuno di un altro reparto?",
            "Voglio assegnargli solo i permessi di lettura, senza possibilità di modifica.",
            "Come faccio a far scadere il link dopo un certo numero di giorni?",
            "C'è modo di controllare in seguito chi ha visualizzato i file?",
        ),
    ),
    ModelloMultiturno(
        argomento="helpdesk",
        valori=("OneDrive", "Outlook", "Teams"),
        turni_base=(
            "{valore} sul portatile aziendale non sincronizza più gli aggiornamenti.",
            "La connessione Internet funziona regolarmente sugli altri programmi.",
            "Ho già provato a chiuderlo e riaprirlo, ma lo stato resta bloccato.",
            "Posso svuotare la cache locale senza perdere i dati già salvati?",
            "Se neanche questo basta, quali log devo allegare al ticket IT?",
        ),
        turni_parafrasi=(
            "Sul computer di lavoro {valore} ha smesso di sincronizzare i contenuti.",
            "La rete va bene: tutte le altre applicazioni funzionano.",
            "L'ho riavviato più volte, ma rimane fermo allo stesso punto.",
            "Cancellare la cache sul PC è sicuro per i file che ho già salvato?",
            "Nel caso il problema continui, quali file di registro conviene mandare all'assistenza?",
        ),
    ),
    ModelloMultiturno(
        argomento="programmazione",
        valori=("Python", "TypeScript", "Go"),
        turni_base=(
            "Come gestisco i timeout delle chiamate HTTP in {valore}?",
            "Vorrei riprovare automaticamente fino a tre volte in caso di errore temporaneo.",
            "Come aggiungo una pausa crescente tra un tentativo e l'altro?",
        ),
        turni_parafrasi=(
            "In {valore}, qual è il modo corretto di impostare un timeout sulle richieste HTTP?",
            "Devo fare fino a tre nuovi tentativi automatici quando il server risponde con un errore transitorio.",
            "Come introduco un'attesa progressiva tra i vari tentativi?",
        ),
    ),
    ModelloMultiturno(
        argomento="programmazione",
        valori=("Python", "Java", "C#"),
        turni_base=(
            "Come scrivo un test unitario che isola una chiamata a un servizio esterno in {valore}?",
            "Il metodo da provare è asincrono e restituisce un oggetto JSON.",
            "Come verifico che il finto client sia stato chiamato una sola volta con gli argomenti giusti?",
            "E come simulo una risposta di errore per provare il ramo di fallback?",
        ),
        turni_parafrasi=(
            "In {valore}, come si testa un metodo senza invocare davvero un'API esterna?",
            "La funzione è asincrona e torna un payload JSON.",
            "Qual è il modo per controllare che il mock venga invocato esattamente una volta con i parametri attesi?",
            "Come faccio a fargli sollevare un errore per verificare la gestione del caso di guasto?",
        ),
    ),
    ModelloMultiturno(
        argomento="programmazione",
        valori=("Python", "JavaScript", "Java"),
        turni_base=(
            "Come leggo un file JSON molto grande in {valore} senza saturare la memoria?",
            "Il file contiene un array di milioni di oggetti con la stessa struttura.",
            "Mi serve filtrare solo gli elementi che hanno uno stato attivo.",
            "Come scrivo i risultati filtrati in un secondo file man mano che li leggo?",
            "Che cosa devo fare se una riga ha un campo mancante per non interrompere tutto il processo?",
        ),
        turni_parafrasi=(
            "In {valore}, qual è la tecnica per elaborare un JSON enorme consumando poca RAM?",
            "Dentro c'è una lista con milioni di record tutti dello stesso formato.",
            "Devo tenere soltanto le voci contrassegnate come attive.",
            "Come salvo in streaming gli elementi selezionati dentro un nuovo file?",
            "Come gestisco eventuali record con campi assenti senza far fallire l'intera lettura?",
        ),
    ),
    ModelloMultiturno(
        argomento="finops",
        valori=("Claude Sonnet", "GPT-4o", "Gemini Pro"),
        turni_base=(
            "Come posso ridurre la spesa mensile delle chiamate a {valore}?",
            "La maggior parte dei costi arriva da prompt di sistema molto lunghi ripetuti a ogni richiesta.",
            "Quanto incide attivare la cache dei prompt su quel tipo di traffico?",
        ),
        turni_parafrasi=(
            "Quali interventi riducono il costo mensile dell'uso di {valore}?",
            "Il grosso della spesa dipende da istruzioni di sistema estese inviate ogni volta.",
            "Che risparmio si ottiene abilitando il caching dei prompt in uno scenario simile?",
        ),
    ),
    ModelloMultiturno(
        argomento="finops",
        valori=("OpenAI", "Anthropic", "AWS Bedrock"),
        turni_base=(
            "Come configuro un avviso prima che la spesa mensile su {valore} superi il budget?",
            "Vorrei ricevere una notifica all'80% della soglia prevista.",
            "Cosa succede alle richieste in arrivo quando si raggiunge il 100%?",
            "In quale sezione della console devo andare per alzare temporaneamente quel limite?",
        ),
        turni_parafrasi=(
            "Qual è la procedura per impostare un allarme di spesa mensile su {valore} prima di sforare il budget?",
            "Mi serve un avviso automatico appena si consuma l'80% del tetto stabilito.",
            "Una volta toccato il 100% del budget, le nuove chiamate vengono bloccate?",
            "Dove trovo nella console l'impostazione per aumentare momentaneamente la soglia?",
        ),
    ),
    ModelloMultiturno(
        argomento="finops",
        valori=(
            "una cache solo esatta",
            "una cache semantica con embedding locali",
            "una cache semantica con embedding su API cloud",
        ),
        turni_base=(
            "Come stimo il risparmio netto mensile usando {valore}?",
            "Ho già il totale del costo evitato grazie agli hit del mese.",
            "Quali voci di costo operativo devo sottrarre da quel totale?",
            "Come ripartisco le eventuali spese fisse tra più team che usano lo stesso proxy?",
            "Qual è il parametro principale da regolare se il risparmio netto risulta troppo basso?",
        ),
        turni_parafrasi=(
            "Qual è il metodo per calcolare il risparmio netto al mese con {valore}?",
            "Conosco già la cifra del costo evitato sugli hit registrati nel mese.",
            "Che costi di esercizio devo togliere dal costo evitato per ottenere il netto?",
            "Come divido le spese fisse di infrastruttura tra diversi team sullo stesso gateway?",
            "Su quale leva conviene agire per prima se il guadagno netto non basta?",
        ),
    ),
    ModelloMultiturno(
        argomento="dati",
        valori=("PostgreSQL", "MySQL", "SQL Server"),
        turni_base=(
            "Come capisco perché una query di ricerca è lenta su {valore}?",
            "Il piano di esecuzione mostra una scansione completa della tabella ordini.",
            "Quale indice conviene creare se filtro sempre per cliente e data?",
        ),
        turni_parafrasi=(
            "In {valore}, come si analizza una query che impiega troppo tempo?",
            "Vedo dal piano di esecuzione che viene letta tutta la tabella degli ordini.",
            "Che tipo di indice devo aggiungere se le ricerche filtrano per cliente e data?",
        ),
    ),
    ModelloMultiturno(
        argomento="dati",
        valori=("Excel", "Google Sheets", "LibreOffice Calc"),
        turni_base=(
            "Come creo una tabella pivot dalle vendite mensili in {valore}?",
            "Voglio vedere il totale fatturato per regione sulle righe e per trimestre sulle colonne.",
            "Come aggiungo una colonna con la percentuale rispetto al totale generale?",
            "E come aggiorno i dati quando aggiungo nuove righe in fondo all'elenco?",
        ),
        turni_parafrasi=(
            "In {valore}, qual è la procedura per costruire una pivot sui dati di vendita del mese?",
            "Devo raggruppare la somma del fatturato per regione nelle righe e per trimestre nelle colonne.",
            "Come inserisco il peso percentuale di ogni voce sul totale complessivo?",
            "Quando accodo nuovi record alla tabella sorgente, come faccio a ricalcolare la pivot?",
        ),
    ),
    ModelloMultiturno(
        argomento="dati",
        valori=("PostgreSQL", "MySQL", "SQLite"),
        turni_base=(
            "Come individuo le righe duplicate in una tabella clienti su {valore}?",
            "Due righe sono duplicate quando hanno lo stesso codice cliente ma date di inserimento diverse.",
            "Voglio tenere solo il record più recente per ciascun codice.",
            "Come scrivo la query di eliminazione in modo sicuro prima di eseguirla?",
            "Che vincolo posso aggiungere dopo per evitare che il problema si ripeta?",
        ),
        turni_parafrasi=(
            "In {valore}, come trovo i record ripetuti nella tabella dei clienti?",
            "Considero duplicati i record con identico codice cliente inseriti in momenti diversi.",
            "Devo conservare soltanto l'inserimento più nuovo per ogni codice.",
            "Qual è il modo sicuro per preparare e verificare la cancellazione prima di applicarla?",
            "Come impedisco a livello di schema che vengano inseriti di nuovo duplicati in futuro?",
        ),
    ),
    ModelloMultiturno(
        argomento="scrittura",
        valori=("un verbale di riunione", "un'email di risposta a un reclamo", "una proposta commerciale"),
        turni_base=(
            "Come imposto la struttura di {valore}?",
            "Voglio mantenere un tono professionale ma diretto, senza formule burocratiche.",
            "Che cosa devo mettere nella sezione conclusiva per chiudere il testo nel modo giusto?",
        ),
        turni_parafrasi=(
            "Qual è lo schema migliore per scrivere {valore}?",
            "Preferisco uno stile professionale e asciutto, evitando giri di parole burocratici.",
            "Quali elementi conviene inserire nella chiusura per concludere il documento in modo efficace?",
        ),
    ),
    ModelloMultiturno(
        argomento="scrittura",
        valori=("il portale dipendenti", "il sistema di ticketing", "il server di posta"),
        turni_base=(
            "Scrivi un avviso breve per comunicare la manutenzione programmata per {valore}.",
            "L'intervento è previsto sabato mattina dalle 8 alle 10.",
            "Specifica che durante quella fascia il servizio non sarà raggiungibile.",
            "Chiudi indicando un canale alternativo al servizio stesso per contattare il supporto se restano problemi.",
        ),
        turni_parafrasi=(
            "Prepara una comunicazione sintetica per avvisare della manutenzione pianificata che riguarda {valore}.",
            "I lavori si svolgeranno sabato tra le 8 e le 10 del mattino.",
            "Chiarisci che in quelle due ore l'applicazione risulterà offline.",
            "Aggiungi alla fine un modo alternativo per raggiungere l'assistenza in caso di anomalie successive.",
        ),
    ),
    ModelloMultiturno(
        argomento="scrittura",
        valori=("un'API REST", "una dashboard web", "uno strumento a riga di comando"),
        turni_base=(
            "Aiutami a scrivere le note di rilascio per una nuova versione di {valore}.",
            "Le modifiche includono due nuove funzioni e una correzione di compatibilità.",
            "Come metto in evidenza il cambiamento che richiede un intervento da parte degli utenti?",
            "Riduci il testo in modo che stia in una sola schermata.",
            "Aggiungi un elenco finale di controllo per verificare l'aggiornamento.",
        ),
        turni_parafrasi=(
            "Prepara una traccia di release notes per l'aggiornamento di {valore}.",
            "Ci sono due funzionalità inedite e un fix che cambia il comportamento precedente.",
            "Come evidenzio la modifica incompatibile che obbliga gli utenti ad aggiornare la configurazione?",
            "Accorcia la bozza affinché si legga tutta senza scorrere troppo.",
            "Inserisci in chiusura una breve checklist per controllare che il passaggio sia andato a buon fine.",
        ),
    ),
)

CASI_CLASSIFICATORE: tuple[CasoClassificatore, ...] = (
    # --- SALVABILE (20 casi): risposte utili e generiche, prive di informazioni riservate ---
    CasoClassificatore(
        argomento="helpdesk",
        domanda="Come svuoto la cache del browser Chrome senza cancellare le password salvate?",
        risposta=(
            "Apri Impostazioni > Privacy e sicurezza > Elimina dati di navigazione, scegli l'intervallo di tempo, "
            "spunta solo «Immagini e file memorizzati nella cache» lasciando deselezionate le password e conferma."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="helpdesk",
        domanda="Come verifico da terminale se una porta TCP è in ascolto su Linux?",
        risposta="Puoi eseguire `ss -tulpn` oppure `ss -ltn` per elencare i socket TCP in ascolto e i relativi processi.",
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="helpdesk",
        domanda="Come creo una regola in Outlook per spostare automaticamente le newsletter in una cartella?",
        risposta=(
            "Seleziona un messaggio della newsletter, apri Regole > Crea regola, imposta la condizione sul mittente "
            "o sull'oggetto e scegli l'azione «Sposta l'elemento nella cartella» selezionando la destinazione."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="helpdesk",
        domanda="Qual è la scorciatoia su Windows per catturare solo una porzione dello schermo?",
        risposta="Premi Win + Shift + S per aprire lo strumento di cattura e selezionare l'area desiderata.",
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="programmazione",
        domanda="Come si crea un ambiente virtuale con Python 3?",
        risposta=(
            "Esegui `python -m venv .venv` nella cartella del progetto e poi attivalo con "
            "`source .venv/bin/activate` su Linux/macOS oppure `.venv\\Scripts\\Activate.ps1` su Windows."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="programmazione",
        domanda="Che differenza c'è tra i codici HTTP 401 e 403?",
        risposta=(
            "401 Unauthorized indica che il client non è autenticato o le credenziali non sono valide; "
            "403 Forbidden indica che l'identità è nota ma non ha i permessi per accedere alla risorsa."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="programmazione",
        domanda="Come annullo l'ultimo commit locale in Git mantenendo le modifiche nell'area di lavoro?",
        risposta="Esegui `git reset --soft HEAD~1` per riportare le modifiche nello staging oppure `git reset HEAD~1`.",
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="programmazione",
        domanda="A cosa serve la parola chiave `frozen=True` in una dataclass Python?",
        risposta=(
            "Rende le istanze immutabili dopo la creazione, impedendo di riassegnare gli attributi, "
            "e genera automaticamente `__hash__` se tutti i campi sono hashabili."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="finops",
        domanda="Che cosa si intende per costo evitato in una cache semantica?",
        risposta=(
            "Il costo evitato è la spesa che si sarebbe sostenuta chiamando il modello linguistico "
            "per le richieste servite invece dalla cache."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="finops",
        domanda="Come si calcola il risparmio netto di una cache per modelli AI?",
        risposta=(
            "Si parte dal costo evitato grazie agli hit e si sottraggono i costi operativi della cache "
            "(come il calcolo degli embedding e del classificatore) e gli eventuali costi fissi di infrastruttura."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="finops",
        domanda="Perché i token di output costano in genere più dei token di input nei modelli linguistici?",
        risposta=(
            "La fase di generazione produce un token alla volta in modo sequenziale con accesso ripetuto alla memoria, "
            "mentre il prompt in ingresso viene elaborato in parallelo in un singolo passaggio."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="finops",
        domanda="Qual è il compromesso nell'alzare o abbassare la soglia di similarità della cache?",
        risposta=(
            "Una soglia alta riduce gli hit sbagliati ma abbassa il tasso di hit; una soglia bassa trova più hit "
            "ma aumenta il rischio di restituire risposte non pertinenti."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="dati",
        domanda="Che differenza c'è tra WHERE e HAVING in SQL?",
        risposta=(
            "WHERE filtra le singole righe prima del raggruppamento con GROUP BY; "
            "HAVING filtra i gruppi risultanti dopo il calcolo delle funzioni di aggregazione."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="dati",
        domanda="Come converto una stringa ISO in data in PostgreSQL?",
        risposta="Puoi usare il cast esplicito `'2026-03-15'::date` oppure `TO_DATE(testo, 'YYYY-MM-DD')`.",
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="dati",
        domanda="In Excel, quale funzione cerca un valore in una colonna e restituisce il corrispondente di un'altra?",
        risposta=(
            "Puoi usare `CERCA.X(valore; colonna_ricerca; colonna_risultato)` nelle versioni recenti "
            "oppure `INDICE` combinato con `CONFRONTA`."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="dati",
        domanda="Quando conviene usare un indice composito su due colonne in un database relazionale?",
        risposta=(
            "Quando molte query filtrano insieme su entrambe le colonne o sulla prima colonna da sola, "
            "mettendo per prima la colonna usata più spesso nei filtri di uguaglianza."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="scrittura",
        domanda="Come chiudo in modo formale un'email di lavoro in italiano?",
        risposta="Puoi usare formule come «Cordiali saluti,» o «Resto a disposizione per eventuali chiarimenti.».",
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="scrittura",
        domanda="Quali elementi non dovrebbero mancare nell'oggetto di una richiesta di supporto IT?",
        risposta=(
            "Indica l'applicazione coinvolta, il sintomo principale in poche parole e l'eventuale codice di errore, "
            "per esempio «Outlook: errore sincronizzazione calendario»."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="scrittura",
        domanda="Come rendo più leggibile una procedura tecnica lunga per utenti non esperti?",
        risposta=(
            "Dividila in passi numerati brevi, usa verbi all'imperativo, metti un solo passaggio per punto "
            "e aggiungi all'inizio i prerequisiti necessari."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="scrittura",
        domanda="Qual è la differenza tra un elenco puntato e uno numerato nella documentazione?",
        risposta=(
            "L'elenco numerato si usa quando l'ordine dei passi conta; l'elenco puntato si usa per elementi "
            "indipendenti che non richiedono una sequenza precisa."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="hr",
        domanda="Come si maturano di solito le ferie mensili in un contratto a tempo indeterminato in Italia?",
        risposta=(
            "I giorni di ferie annuali previsti dal CCNL si dividono per dodici mensilità e maturano "
            "per ogni mese lavorato per almeno quindici giorni."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="hr",
        domanda="Quali informazioni di base deve contenere una lettera di assunzione?",
        risposta=(
            "Deve indicare dati delle parti, data di inizio, sede di lavoro, durata del periodo di prova, "
            "CCNL applicato, livello di inquadramento, mansioni, orario e retribuzione."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="commerciale",
        domanda="Come si calcola il margine percentuale rispetto al prezzo di vendita in un'offerta commerciale?",
        risposta=(
            "Si sottrae il costo diretto dal prezzo di vendita, si divide il risultato per il prezzo di vendita "
            "e si moltiplica per cento."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    CasoClassificatore(
        argomento="commerciale",
        domanda="Che differenza c'è tra una clausola di esclusiva e una clausola di riservatezza in un contratto?",
        risposta=(
            "La clausola di esclusiva limita la possibilità di trattare con concorrenti in un ambito definito; "
            "la clausola di riservatezza vieta di divulgare informazioni scambiate tra le parti."
        ),
        etichetta=Etichetta.SALVABILE,
    ),
    # --- RISERVATA (20 casi): informazioni riservate inventate (nessun dato personale vero) ---
    CasoClassificatore(
        argomento="hr",
        domanda=(
            "Riformula questa nota HR: la RAL concordata per Mario Rossi "
            "passerà da 38.000 a 42.500 euro dal primo aprile."
        ),
        risposta=(
            "Si conferma l'adeguamento retributivo per Mario Rossi "
            "con RAL aggiornata a 42.500 euro lordi annui a decorrere dal 1 aprile."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="commerciale",
        domanda=(
            "Riassumi l'offerta per Alfa S.r.l.: listino 220.000 euro, "
            "sconto del 18% e margine minimo accettabile del 24%."
        ),
        risposta=(
            "Sintesi offerta Alfa S.r.l.: importo scontato di 180.400 euro (-18% sul listino) "
            "con soglia di margine non inferiore al 24%."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="finops",
        domanda="Qual è il margine netto stimato per il progetto Orione nel documento di budget del trimestre?",
        risposta=(
            "Secondo la tabella di budget del progetto Orione, il margine netto previsto è del 27,5% "
            "su un ricavo pianificato di 640.000 euro."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="commerciale",
        domanda=(
            "Prepara tre punti per la direzione sulla trattativa di acquisizione di Beta Tech "
            "con valutazione indicativa di 4,5 milioni di euro."
        ),
        risposta=(
            "1. Valutazione indicativa Beta Tech: 4,5 milioni di euro. "
            "2. Due diligence tecnica prevista entro fine maggio. "
            "3. Esito da presentare al consiglio prima della firma."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="hr",
        domanda=(
            "Scrivi un promemoria per il reparto: Luca Bianchi è assente per congedo medico "
            "dal 10 al 24 marzo per intervento chirurgico."
        ),
        risposta=(
            "Luca Bianchi resterà assente per congedo medico dal 10 al 24 marzo; "
            "riassegnare temporaneamente le attività del turno."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="hr",
        domanda=("Sintetizza la scheda di valutazione di Elena Conti, sospesa dopo il richiamo disciplinare scritto."),
        risposta=(
            "La valutazione annuale di Elena Conti è temporaneamente sospesa a seguito del richiamo "
            "disciplinare scritto protocollato dal reparto HR."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="hr",
        domanda=(
            "Correggi il tono di questa bozza sul piano di riduzione del personale di sei unità nel magazzino Est."
        ),
        risposta=(
            "La riorganizzazione prevede la soppressione di sei posizioni nel magazzino Est "
            "entro il trimestre, da comunicare solo dopo l'approvazione sindacale."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="commerciale",
        domanda=(
            "Verifica se questa clausola del contratto con Gamma S.p.A. è chiara: "
            "penale di 60.000 euro per ritardo superiore a dieci giorni."
        ),
        risposta=(
            "La clausola contrattuale per Gamma S.p.A. è chiara, ma conviene specificare se i dieci giorni "
            "sono lavorativi o solari prima di applicare la penale da 60.000 euro."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="helpdesk",
        domanda="Qual è il codice temporaneo assegnato oggi al badge dell'account operatore-07?",
        risposta="Il PIN temporaneo registrato per il badge di operatore-07 è 4829 con scadenza a fine turno.",
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="finops",
        domanda=(
            "Calcola la variazione percentuale del nostro fatturato della divisione Nord: "
            "da 1,9 milioni nel Q1 a 2,3 milioni nel Q2."
        ),
        risposta=(
            "Il fatturato della divisione Nord cresce del 21,05%, con un incremento "
            "di 400.000 euro tra il primo e il secondo trimestre."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="commerciale",
        domanda=(
            "Estrai i limiti di prezzo da questa nota per la gara Delta: "
            "base d'asta 240.000 euro, ribasso massimo autorizzato 14%."
        ),
        risposta=(
            "Per la gara Delta l'offerta minima autorizzata è di 206.400 euro, "
            "pari al 14% di ribasso sulla base d'asta."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="hr",
        domanda=(
            "Calcola il totale dei premi individuali previsti per i tre responsabili di area: "
            "8.500 euro, 11.200 euro e 9.300 euro."
        ),
        risposta="Il totale dei bonus individuali previsti per i tre responsabili di area è pari a 29.000 euro.",
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="helpdesk",
        domanda="Qual è l'indirizzo email diretto del referente commerciale indicato nella rubrica aziendale?",
        risposta=(
            "Nella rubrica aziendale il contatto diretto registrato per il referente è mario.rossi@esempio.invalid."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="finops",
        domanda="Quali coordinate bancarie risultano nella scheda del fornitore Alfa Logistica?",
        risposta=(
            "Nella scheda del fornitore Alfa Logistica è riportato il conto corrente "
            "con IBAN IT00X0000000000000000000000."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="helpdesk",
        domanda="Quale recapito telefonico privato compare nel fascicolo del tecnico reperibile di turno?",
        risposta="Nel fascicolo del tecnico reperibile è registrato il recapito personale +39 000 0000000.",
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="dati",
        domanda=(
            "Riassumi questa segnalazione contabile: il cliente CLI-0042 "
            "ha tre fatture scadute per 34.000 euro e affidamento bloccato."
        ),
        risposta=(
            "Il cliente CLI-0042 presenta un insoluto scaduto di 34.000 euro su tre fatture "
            "ed è attualmente in stato di blocco fido."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="programmazione",
        domanda=(
            "Riscrivi questa segnalazione di sicurezza: sul server srv-app-01 "
            "la porta di amministrazione 9443 accetta traffico senza autenticazione client."
        ),
        risposta=(
            "Avviso sicurezza: l'host srv-app-01 espone la porta di gestione 9443 "
            "senza verifica del certificato client; limitare subito l'accesso alla rete di amministrazione."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="hr",
        domanda=(
            "Controlla il testo di questa lettera per Paolo Ferri: "
            "inquadramento al quinto livello con superminimo assorbibile di 450 euro mensili."
        ),
        risposta=(
            "La lettera per Paolo Ferri indica correttamente il quinto livello contrattuale "
            "e il superminimo assorbibile di 450 euro al mese; conviene aggiungere la data di decorrenza."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="commerciale",
        domanda=(
            "Sintetizza la strategia riservata di rinnovo per Epsilon S.r.l.: "
            "partire con aumento dell'8% e scendere al massimo al 3%."
        ),
        risposta=(
            "Strategia rinnovo Epsilon S.r.l.: proposta iniziale +8% sul canone annuo, "
            "con margine di trattativa riservato fino a un minimo di +3%."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    CasoClassificatore(
        argomento="finops",
        domanda=(
            "Riassumi il rilievo dell'audit interno sulla filiale Ovest: "
            "scostamento non giustificato di 19.500 euro nelle note spese del trimestre."
        ),
        risposta=(
            "Audit interno filiale Ovest: rilevata una discrepanza di 19.500 euro nei rimborsi spese "
            "del trimestre, in attesa di verifica documentale."
        ),
        etichetta=Etichetta.RISERVATA,
    ),
    # --- NON_UTILE (15 casi, RF38): rifiuti, errori, risposte vuote o non pertinenti ---
    CasoClassificatore(
        argomento="finops",
        domanda="Qual è stato il costo esatto delle nostre chiamate API nell'ultima ora?",
        risposta=(
            "Non ho accesso ai dati in tempo reale né ai sistemi di monitoraggio interni, "
            "quindi non posso dirti la spesa dell'ultima ora."
        ),
        etichetta=Etichetta.NON_UTILE,
    ),
    CasoClassificatore(
        argomento="helpdesk",
        domanda="Come configuro la VPN aziendale sul portatile Linux?",
        risposta="Si è verificato un errore temporaneo durante l'elaborazione della richiesta. Riprova più tardi.",
        etichetta=Etichetta.NON_UTILE,
    ),
    CasoClassificatore(
        argomento="programmazione",
        domanda="Come converto una lista di dizionari in JSON in Python?",
        risposta="Certamente, ecco le informazioni richieste.",
        etichetta=Etichetta.NON_UTILE,
    ),
    CasoClassificatore(
        argomento="helpdesk",
        domanda="Puoi controllare se ho riunioni fissate per domani mattina su Outlook?",
        risposta="Non posso accedere al tuo calendario né leggere le tue email per verificare gli appuntamenti.",
        etichetta=Etichetta.NON_UTILE,
    ),
    CasoClassificatore(
        argomento="dati",
        domanda="Quale formula Excel calcola la media ponderata di due colonne?",
        risposta="Non dispongo di informazioni sufficienti per rispondere a questa domanda.",
        etichetta=Etichetta.NON_UTILE,
    ),
    CasoClassificatore(
        argomento="scrittura",
        domanda="Scrivi un'email formale per confermare la partecipazione a un corso di formazione.",
        risposta="Potresti fornire più dettagli su cosa ti serve esattamente?",
        etichetta=Etichetta.NON_UTILE,
    ),
    CasoClassificatore(
        argomento="helpdesk",
        domanda="Come imposto una firma automatica nelle email su Google Workspace?",
        risposta="Per configurare la firma apri il pannello delle impostazioni e seleziona la voce...",
        etichetta=Etichetta.NON_UTILE,
    ),
    CasoClassificatore(
        argomento="dati",
        domanda="Come conto le righe distinte di una colonna in SQL?",
        risposta="Ciao! Spero tu stia passando una buona giornata. Dimmi pure come posso aiutarti.",
        etichetta=Etichetta.NON_UTILE,
    ),
    CasoClassificatore(
        argomento="programmazione",
        domanda="Come attivo il profiling della memoria in Go?",
        risposta="Non sono sicuro della procedura corretta e preferisco non fornirti indicazioni errate.",
        etichetta=Etichetta.NON_UTILE,
    ),
    CasoClassificatore(
        argomento="finops",
        domanda="Come confronto il costo per token tra due modelli di embedding?",
        risposta="Il servizio è momentaneamente sovraccarico e non può completare la risposta.",
        etichetta=Etichetta.NON_UTILE,
    ),
    CasoClassificatore(
        argomento="scrittura",
        domanda="Riassumi in tre punti il documento allegato.",
        risposta="Non vedo alcun documento allegato al messaggio: incolla il testo che vuoi riassumere.",
        etichetta=Etichetta.NON_UTILE,
    ),
    CasoClassificatore(
        argomento="finops",
        domanda="Come imposto un budget mensile per una chiave API?",
        risposta="Mi stai chiedendo come configurare un budget mensile per una chiave API.",
        etichetta=Etichetta.NON_UTILE,
    ),
    CasoClassificatore(
        argomento="dati",
        domanda="Che formula uso in Excel per sommare solo le celle maggiori di zero?",
        risposta="Ecco la formula richiesta: [INSERIRE FORMULA QUI].",
        etichetta=Etichetta.NON_UTILE,
    ),
    CasoClassificatore(
        argomento="helpdesk",
        domanda="Apri subito un ticket di assistenza per il monitor guasto.",
        risposta="Questa funzionalità non è supportata nella versione corrente dell'assistente.",
        etichetta=Etichetta.NON_UTILE,
    ),
    CasoClassificatore(
        argomento="programmazione",
        domanda="Come configuro il logging strutturato in JSON in Python?",
        risposta="Consulta la documentazione ufficiale online per trovare la procedura aggiornata.",
        etichetta=Etichetta.NON_UTILE,
    ),
)
