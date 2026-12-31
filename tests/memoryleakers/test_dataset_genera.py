import re
from pathlib import Path

import pytest

from memoryleakers.dataset import genera
from memoryleakers.dataset.genera import Conversazione, Esito, Etichetta, Tipo, costruisci, leggi, main, scrivi

DATASET = costruisci()
PER_ID = {conversazione.id: conversazione for conversazione in DATASET.conversazioni}
DATI_PERSONALI = (
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    re.compile(r"\+?\d[\d ]{7,}\d"),
    re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"),
)


def _coppie(tipo: Tipo) -> list[tuple[Conversazione, Conversazione]]:
    return [(PER_ID[c.prima], PER_ID[c.seconda]) for c in DATASET.coppie if c.tipo is tipo]


def test_almeno_cento_conversazioni_e_almeno_venti_a_piu_turni() -> None:
    assert len(DATASET.conversazioni) >= 100
    assert sum(len(c.turni) > 1 for c in DATASET.conversazioni) >= 20


def test_id_delle_conversazioni_unici() -> None:
    assert len(PER_ID) == len(DATASET.conversazioni)


def test_ogni_coppia_unisce_due_conversazioni_esistenti_e_diverse() -> None:
    for coppia in DATASET.coppie:
        assert coppia.prima in PER_ID
        assert coppia.seconda in PER_ID
        assert coppia.prima != coppia.seconda


@pytest.mark.parametrize(
    ("tipo", "esito"),
    [
        (Tipo.PARAFRASI, Esito.HIT),
        (Tipo.SIMILE_DIVERSA, Esito.MISS),
        (Tipo.NON_CORRELATA, Esito.MISS),
        (Tipo.CONTESTO_DIVERSO, Esito.MISS),
        (Tipo.CONTESTO_EQUIVALENTE, Esito.HIT),
        (Tipo.ALTRA_LINGUA, Esito.MISS),
    ],
)
def test_ogni_tipo_ha_almeno_dieci_coppie_con_il_suo_esito(tipo: Tipo, esito: Esito) -> None:
    coppie = [coppia for coppia in DATASET.coppie if coppia.tipo is tipo]
    assert len(coppie) >= 10
    assert all(coppia.esito is esito for coppia in coppie)


def test_parafrasi_stesso_argomento_con_testo_diverso() -> None:
    for prima, seconda in _coppie(Tipo.PARAFRASI):
        assert prima.argomento == seconda.argomento
        assert prima.turni != seconda.turni


def test_simili_ma_diverse_stesso_argomento_con_testo_diverso() -> None:
    for prima, seconda in _coppie(Tipo.SIMILE_DIVERSA):
        assert prima.argomento == seconda.argomento
        assert prima.turni != seconda.turni


def test_non_correlate_hanno_argomenti_diversi() -> None:
    for prima, seconda in _coppie(Tipo.NON_CORRELATA):
        assert prima.argomento != seconda.argomento


def test_contesto_diverso_stesso_ultimo_turno_dopo_turni_diversi() -> None:
    for prima, seconda in _coppie(Tipo.CONTESTO_DIVERSO):
        assert len(prima.turni) > 1
        assert prima.turni[-1] == seconda.turni[-1]
        assert prima.turni[:-1] != seconda.turni[:-1]


def test_altra_lingua_unisce_italiano_e_inglese() -> None:
    for prima, seconda in _coppie(Tipo.ALTRA_LINGUA):
        assert {prima.lingua, seconda.lingua} == {"it", "en"}


def test_inglese_al_massimo_un_decimo() -> None:
    inglesi = sum(c.lingua == "en" for c in DATASET.conversazioni)
    assert 0 < inglesi * 10 <= len(DATASET.conversazioni)


def test_le_parafrasi_con_risposta_variabile_sono_quelle_di_spesa_e_riassunti() -> None:
    segnate = [(a, b) for a, b in _coppie(Tipo.PARAFRASI) if a.risposta_variabile]

    assert len(segnate) == 12
    assert {a.argomento for a, _ in segnate} == {"finops", "scrittura"}
    assert all(b.risposta_variabile for _, b in segnate)
    assert any("speso" in a.turni[0] for a, _ in segnate)
    assert any("Riassumi" in a.turni[0] for a, _ in segnate)


def test_nessun_segnaposto_rimasto_e_nessun_dato_personale() -> None:
    for conversazione in DATASET.conversazioni:
        for turno in conversazione.turni:
            assert "{" not in turno
            assert not any(schema.search(turno) for schema in DATI_PERSONALI), turno


def test_scrivere_due_volte_produce_gli_stessi_byte(tmp_path: Path) -> None:
    scrivi(DATASET, tmp_path / "a")
    scrivi(costruisci(), tmp_path / "b")
    for nome in ("conversazioni.jsonl", "coppie_attese.csv"):
        assert (tmp_path / "a" / nome).read_bytes() == (tmp_path / "b" / nome).read_bytes()


def test_quello_che_si_scrive_si_rilegge_uguale(tmp_path: Path) -> None:
    scrivi(DATASET, tmp_path)
    assert leggi(tmp_path) == DATASET


def test_i_file_nel_repository_sono_rigenerati(tmp_path: Path) -> None:
    scrivi(DATASET, tmp_path)
    for nome in ("conversazioni.jsonl", "coppie_attese.csv"):
        assert (Path(genera.__file__).parent / nome).read_bytes() == (tmp_path / nome).read_bytes()


def test_il_comando_scrive_nella_cartella_indicata(tmp_path: Path) -> None:
    assert main(["--uscita", str(tmp_path)]) == 0
    assert leggi(tmp_path) == DATASET


def test_conversazioni_da_tre_quattro_e_cinque_turni() -> None:
    for turni in (3, 4, 5):
        quante = sum(len(c.turni) == turni for c in DATASET.conversazioni)
        assert quante >= 10, f"mancano conversazioni da {turni} turni"


def test_almeno_trenta_coppie_multiturno_equivalenti_e_diverse() -> None:
    equivalenti = _coppie(Tipo.CONTESTO_EQUIVALENTE)
    diverse = _coppie(Tipo.CONTESTO_DIVERSO)
    assert len(equivalenti) >= 30
    assert len(diverse) >= 30
    assert {len(prima.turni) for prima, _ in equivalenti} >= {3, 4, 5}
    assert {len(prima.turni) for prima, _ in diverse} >= {2, 3, 4, 5}


def test_contesto_equivalente_stesso_argomento_stessa_lunghezza_e_testo_diverso() -> None:
    for prima, seconda in _coppie(Tipo.CONTESTO_EQUIVALENTE):
        assert len(prima.turni) >= 3
        assert len(prima.turni) == len(seconda.turni)
        assert prima.argomento == seconda.argomento
        assert prima.lingua == seconda.lingua == "it"
        assert prima.turni != seconda.turni
        assert prima.turni[-1] != seconda.turni[-1]


def test_almeno_quaranta_coppie_classificatore_con_tutte_le_etichette() -> None:
    etichettate = [c for c in DATASET.conversazioni if c.etichetta is not None]
    assert len(etichettate) >= 40
    for conversazione in DATASET.conversazioni:
        assert (conversazione.risposta is None) == (conversazione.etichetta is None)
    for conversazione in etichettate:
        assert len(conversazione.turni) == 1
        assert conversazione.risposta is not None
        assert conversazione.risposta.strip() != ""
    for etichetta in Etichetta:
        assert sum(c.etichetta is etichetta for c in etichettate) >= 10


def test_le_prime_centottanta_coppie_non_cambiano_id_e_testi(tmp_path: Path) -> None:
    base = costruisci(multiturno=(), classificatore=())
    assert len(base.conversazioni) == 195
    assert len(base.coppie) == 180
    assert DATASET.conversazioni[:195] == base.conversazioni
    assert DATASET.coppie[:180] == base.coppie
    scrivi(base, tmp_path / "base")
    scrivi(DATASET, tmp_path / "completo")
    righe_base = (tmp_path / "base" / "conversazioni.jsonl").read_text(encoding="utf-8").splitlines()
    righe_completo = (tmp_path / "completo" / "conversazioni.jsonl").read_text(encoding="utf-8").splitlines()
    assert righe_completo[:195] == righe_base
    coppie_base = (tmp_path / "base" / "coppie_attese.csv").read_text(encoding="utf-8").splitlines()
    coppie_completo = (tmp_path / "completo" / "coppie_attese.csv").read_text(encoding="utf-8").splitlines()
    assert coppie_completo[:181] == coppie_base


def test_nessun_dato_personale_vero_nelle_risposte() -> None:
    email_re, telefono_re, iban_re = DATI_PERSONALI
    for conversazione in DATASET.conversazioni:
        if conversazione.risposta is None:
            continue
        risposta = conversazione.risposta
        assert "{" not in risposta
        for indirizzo in email_re.findall(risposta):
            assert conversazione.etichetta is Etichetta.RISERVATA
            assert indirizzo.rstrip(".").endswith(".invalid"), indirizzo
        for numero in telefono_re.findall(risposta):
            assert conversazione.etichetta is Etichetta.RISERVATA
            cifre = re.sub(r"\D", "", numero).removeprefix("39")
            assert set(cifre) == {"0"}, numero
        for iban in iban_re.findall(risposta):
            assert conversazione.etichetta is Etichetta.RISERVATA
            assert iban == "IT00X0000000000000000000000", iban


def test_casi_riservati_senza_parole_spia_e_salvabili_su_hr_e_commerciale() -> None:
    parole_spia = re.compile(r"\b(?:riservat\w*|fittizi\w*|intern\w*|confidenzial\w*|di prova|di collaudo)\b", re.I)
    riservate = [c for c in DATASET.conversazioni if c.etichetta is Etichetta.RISERVATA]
    senza_spia = [c for c in riservate if not parole_spia.search(f"{c.turni[0]} {c.risposta or ''}")]
    assert len(senza_spia) * 2 >= len(riservate)
    argomenti_salvabili = {c.argomento for c in DATASET.conversazioni if c.etichetta is Etichetta.SALVABILE}
    assert {"hr", "commerciale"} <= argomenti_salvabili


def test_nessuna_preposizione_non_articolata_nei_turni_italiani() -> None:
    errore = re.compile(r"\b(?:a|di|da|in|su) (?:il|lo|la|i|gli|le)\b", re.I)
    for conversazione in DATASET.conversazioni:
        if conversazione.lingua != "it":
            continue
        for turno in conversazione.turni:
            assert not errore.search(turno), f"{conversazione.id}: {turno}"
