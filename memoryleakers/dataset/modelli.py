"""Modelli delle domande del dataset di conversazioni simulate (issue #194).

Testi scritti dal gruppo, senza dati personali. In ogni modello le domande hanno lo stesso significato
e la prima è quella di riferimento; ogni valore sostituito a {valore} cambia il significato. Un modello con
risposta_variabile ha domande la cui risposta giusta cambia con la data o con chi chiede, non solo con il testo.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Modello:
    argomento: str
    domande: tuple[str, ...]
    valori: tuple[str, ...]
    seguito: str
    in_inglese: str
    risposta_variabile: bool = False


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
