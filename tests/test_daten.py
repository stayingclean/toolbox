"""Ablage der Skill-Daten (daten.py): Lesen, Aufbau prüfen, Schreiben."""

import pytest

import daten


def skill_datei(ordner, name, text):
    (ordner / "skills").mkdir(parents=True, exist_ok=True)
    pfad = ordner / "skills" / name
    pfad.write_text(text, encoding="utf-8")
    return pfad


GUELTIG = "stufe: Hoch\nkategorie: Ablenkung\nemoji: 🎧\ntitel: Musik\nbeschreibung: b\n"


def meldungen(ordner):
    with pytest.raises(daten.DatenFehler) as fehler:
        daten.lade_skills(ordner)
    return "\n".join(fehler.value.messages)


def test_dateiname_ist_die_id(tmp_path):
    skill_datei(tmp_path, "musik-hoeren.yaml", GUELTIG)
    skills = daten.lade_skills(tmp_path)
    assert list(skills) == ["musik-hoeren"]
    assert skills["musik-hoeren"]["titel"] == "Musik"
    # Fehlende Felder sind leer, nicht abwesend: build.py greift ohne .get zu.
    assert skills["musik-hoeren"]["tipp"] == ""
    assert skills["musik-hoeren"]["links"] == []


def test_unbekanntes_feld_bricht_ab(tmp_path):
    """Ein Tippfehler im Feldnamen liesse das Feld sonst still leer."""
    skill_datei(tmp_path, "a.yaml", GUELTIG + "beschriebung: x\n")
    assert "unbekanntes Feld beschriebung" in meldungen(tmp_path)


@pytest.mark.parametrize("wert", ["42", "no", "true", "2026-12-16"])
def test_wert_der_kein_text_ist_bricht_ab(tmp_path, wert):
    """YAML liest no/true/42/Datum ohne Anführungszeichen nicht als Text."""
    skill_datei(tmp_path, "a.yaml", GUELTIG.replace("titel: Musik", f"titel: {wert}"))
    assert "muss Text sein" in meldungen(tmp_path)


def test_ungueltiger_dateiname_bricht_ab(tmp_path):
    skill_datei(tmp_path, "Musik Hören.yaml", GUELTIG)
    assert "Dateiname nur aus Kleinbuchstaben" in meldungen(tmp_path)


def test_falsche_endung_bricht_ab(tmp_path):
    skill_datei(tmp_path, "musik.yml", GUELTIG)
    assert ".yml geht nicht" in meldungen(tmp_path)


def test_leere_datei_bricht_ab(tmp_path):
    skill_datei(tmp_path, "a.yaml", "")
    assert "Datei ist leer" in meldungen(tmp_path)


def test_kaputtes_yaml_nennt_die_zeile(tmp_path):
    """Der häufigste Fehler von Hand: ein Doppelpunkt ohne Anführungszeichen."""
    skill_datei(tmp_path, "a.yaml", GUELTIG + "tipp: So: geht es nicht\n")
    meldung = meldungen(tmp_path)
    assert "skills/a.yaml (Zeile 6): kein gültiges YAML" in meldung


def test_alle_fehler_auf_einmal(tmp_path):
    skill_datei(tmp_path, "a.yaml", GUELTIG + "x: 1\n")
    skill_datei(tmp_path, "b.yaml", "")
    meldung = meldungen(tmp_path)
    assert "a.yaml" in meldung and "b.yaml" in meldung


def test_rest_eines_abgebrochenen_schreibens_wird_ignoriert(tmp_path):
    skill_datei(tmp_path, "a.yaml", GUELTIG)
    skill_datei(tmp_path, "a.yaml.neu", "kaputt: [")
    assert list(daten.lade_skills(tmp_path)) == ["a"]


@pytest.mark.parametrize(
    "titel",
    [
        "Einfach",
        "Mit: Doppelpunkt",
        "# beginnt wie ein Kommentar",
        "no",
        "42",
        "«Anführung» und 15\u202f–\u202f30 Sekunden",
        "Zwei\nZeilen",
        "🧘\u200d♀️ Emoji mit ZWJ",
    ],
)
def test_schreiben_und_lesen_ergibt_dasselbe(tmp_path, titel):
    skill = {
        "stufe": "Hoch", "kategorie": "Ablenkung", "emoji": "🎧", "titel": titel,
        "beschreibung": "b", "tipp": "", "von": "", "ergaenzt": "",
        "links": [{"url": "https://a.ch/x", "text": "Igelball"},
                  {"url": "https://b.ch/y", "text": ""}],
        "rezepte": [],
    }
    skill_datei(tmp_path, "a.yaml", daten.skill_als_yaml(skill))
    assert daten.lade_skills(tmp_path)["a"] == skill


def test_leere_felder_fehlen_in_der_datei():
    text = daten.skill_als_yaml({"titel": "T", "tipp": "", "links": [{"url": "https://a.ch", "text": ""}]})
    assert text == "titel: T\nlinks:\n- url: https://a.ch\n"


def test_neue_id_weicht_kollisionen_aus():
    assert daten.neue_id("Hand-Peeling", set()) == "hand-peeling"
    assert daten.neue_id("Hand-Peeling", {"hand-peeling"}) == "hand-peeling-2"
    assert daten.neue_id("Hand Peeling!", {"hand-peeling", "hand-peeling-2"}) == "hand-peeling-3"
    assert daten.neue_id("Übung für Öl", set()) == "uebung-fuer-oel"
    assert daten.neue_id("🧘", set()) == "skill"


def test_schreiben_aendert_nichts_wenn_eine_datei_scheitert(tmp_path, monkeypatch):
    """Zusage an vorschlaege_holen: bricht das Schreiben ab, ist nichts geändert."""
    a = skill_datei(tmp_path, "a.yaml", "alt a")
    b = skill_datei(tmp_path, "b.yaml", "alt b")
    echtes_open = open
    aufrufe = []

    def scheitert_beim_zweiten(pfad, *args, **kwargs):
        if str(pfad).endswith(".neu"):
            aufrufe.append(pfad)
            if len(aufrufe) == 2:
                raise OSError(28, "No space left on device")
        return echtes_open(pfad, *args, **kwargs)

    monkeypatch.setattr("builtins.open", scheitert_beim_zweiten)
    with pytest.raises(OSError):
        daten.dateien_schreiben({a: "neu a", b: "neu b"})
    monkeypatch.undo()

    assert a.read_text(encoding="utf-8") == "alt a"
    assert b.read_text(encoding="utf-8") == "alt b"
    assert sorted(p.name for p in a.parent.iterdir()) == ["a.yaml", "b.yaml"]


def test_schreiben_legt_neue_dateien_an(tmp_path):
    (tmp_path / "skills").mkdir()
    ziel = tmp_path / "skills" / "neu.yaml"
    daten.dateien_schreiben({ziel: "titel: T\n"})
    assert ziel.read_bytes() == b"titel: T\n"  # Unix-Zeilenenden, kein BOM


def test_echte_daten_sind_lesbar():
    """Die Daten im Repo laden ohne Meldung — sonst bräche der Deploy."""
    assert daten.lade_stufen()
    assert len(daten.lade_skills()) > 100
