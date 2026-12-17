"""Rezepte zum Selbermachen: Ablage (daten.py), Prüfung (build.py), Übernahme."""

import json
import sys
from pathlib import Path

import pytest

import build
import daten
from conftest import daten_schreiben

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import vorschlaege_holen as vh  # noqa: E402

REZEPT = {
    "titel": "Zucker-Öl-Peeling",
    "dauer": "10 Min.",
    "hinweis": "Nicht auf offener Haut.",
    "zutaten": ["2 EL Zucker", "1 EL Öl"],
    "schritte": ["Mischen.", "Einmassieren."],
    "quelle": "Gängige Grundrezeptur. Nicht von uns getestet.",
}
SKILL = {
    "stufe": "Hoch", "kategorie": "Ablenkung", "emoji": "🤲",
    "titel": "Hand-Peeling", "beschreibung": "Hände spüren.",
}


def bauen(tmp_path, monkeypatch, *rezepte):
    ordner = daten_schreiben(tmp_path / "daten", [{**SKILL, "rezepte": list(rezepte)}])
    monkeypatch.setattr(build, "DATEN", ordner)
    return build.load_data()


def meldung(tmp_path, monkeypatch, *rezepte):
    with pytest.raises(build.BuildError) as fehler:
        bauen(tmp_path, monkeypatch, *rezepte)
    return "\n".join(fehler.value.messages)


def erster_skill(data):
    return data["hoch"]["kategorien"][0]["skills"][0]


# ── Ablage ─────────────────────────────────────────────────
def test_rezept_uebersteht_schreiben_und_lesen(tmp_path):
    (tmp_path / "skills").mkdir()
    pfad = tmp_path / "skills" / "hand-peeling.yaml"
    pfad.write_text(daten.skill_als_yaml({**SKILL, "rezepte": [REZEPT]}), encoding="utf-8")

    rezept = daten.lade_skills(tmp_path)["hand-peeling"]["rezepte"][0]

    assert rezept["zutaten"] == REZEPT["zutaten"]
    assert rezept["schritte"] == REZEPT["schritte"]
    assert rezept["haltbar"] == ""  # leer statt fehlend


def test_skill_ohne_rezepte_hat_eine_leere_liste_und_keine_zeile_dafuer(tmp_path):
    assert "rezepte" not in daten.skill_als_yaml(SKILL)
    (tmp_path / "skills").mkdir()
    (tmp_path / "skills" / "x.yaml").write_text(daten.skill_als_yaml(SKILL), encoding="utf-8")
    assert daten.lade_skills(tmp_path)["x"]["rezepte"] == []


def test_unbekanntes_feld_im_rezept_bricht_ab(tmp_path):
    (tmp_path / "skills").mkdir()
    text = daten.skill_als_yaml(SKILL) + "rezepte:\n- titel: X\n  zutat: Zucker\n"
    (tmp_path / "skills" / "x.yaml").write_text(text, encoding="utf-8")
    with pytest.raises(daten.DatenFehler) as fehler:
        daten.lade_skills(tmp_path)
    assert "Rezept 1: unbekanntes Feld zutat" in str(fehler.value)


def test_zutaten_als_text_statt_liste_bricht_ab(tmp_path):
    """Häufiger Fehler beim Abtippen: das «- » vor den Zeilen vergessen."""
    (tmp_path / "skills").mkdir()
    text = daten.skill_als_yaml(SKILL) + "rezepte:\n- titel: X\n  zutaten: 2 EL Zucker\n"
    (tmp_path / "skills" / "x.yaml").write_text(text, encoding="utf-8")
    with pytest.raises(daten.DatenFehler) as fehler:
        daten.lade_skills(tmp_path)
    assert "Feld 'zutaten': erwartet wird eine Liste" in str(fehler.value)


def test_zahl_als_zutat_bricht_ab(tmp_path):
    (tmp_path / "skills").mkdir()
    text = daten.skill_als_yaml(SKILL) + "rezepte:\n- titel: X\n  zutaten:\n  - 42\n"
    (tmp_path / "skills" / "x.yaml").write_text(text, encoding="utf-8")
    with pytest.raises(daten.DatenFehler) as fehler:
        daten.lade_skills(tmp_path)
    assert "Eintrag 1: muss Text sein" in str(fehler.value)


# ── Prüfung im Build ───────────────────────────────────────
def test_rezept_kommt_mit_id_auf_die_seite(tmp_path, monkeypatch):
    skill = erster_skill(bauen(tmp_path, monkeypatch, REZEPT))
    assert skill["id"] == "hand-peeling"
    assert skill["rz"][0]["id"] == "zucker-oel-peeling"
    assert skill["rz"][0]["zutaten"] == ["2 EL Zucker", "1 EL Öl"]


@pytest.mark.parametrize("feld", ["titel", "hinweis", "quelle", "zutaten", "schritte"])
def test_pflichtfeld_im_rezept(tmp_path, monkeypatch, feld):
    """Hinweis und Quelle zuerst: ein öffentliches, ungetestetes Rezept ohne
    Warnung fiele niemandem auf."""
    rezept = {k: v for k, v in REZEPT.items() if k != feld}
    assert f"Rezept 1: Feld '{feld}' darf nicht leer sein" in meldung(tmp_path, monkeypatch, rezept)


def test_gleicher_titel_zweimal_im_skill_bricht_ab(tmp_path, monkeypatch):
    """Die Adresse #skill/rezept käme sonst zweimal vor."""
    assert "steht in diesem Skill doppelt" in meldung(tmp_path, monkeypatch, REZEPT, REZEPT)


def test_quelle_link_wird_wie_eine_bezugsquelle_geprueft(tmp_path, monkeypatch):
    rezept = {**REZEPT, "quelle_link": "http://unsicher.ch/rezept"}
    assert "Feld 'quelle_link'" in meldung(tmp_path, monkeypatch, rezept)


def test_skill_ohne_rezept_hat_kein_rz(tmp_path, monkeypatch):
    assert "rz" not in erster_skill(bauen(tmp_path, monkeypatch))


def test_formular_und_worker_bekommen_keine_rezepte(tmp_path, monkeypatch):
    """Rezepte pflegt nur die Betreuung; die Formularseite lüde sie sonst mit."""
    data = bauen(tmp_path, monkeypatch, REZEPT)
    formular = json.dumps(build.ohne_rezepte(data), ensure_ascii=False)
    assert "Zucker-Öl-Peeling" not in formular
    assert '"id"' not in json.dumps(build.ohne_rezepte(data)["hoch"]["kategorien"][0]["skills"])
    assert "rz" in erster_skill(data)  # das Original bleibt unberührt


# ── Übernahme von Vorschlägen ──────────────────────────────
def test_aenderung_am_skill_behaelt_die_rezepte(tmp_path):
    """Das Formular kennt keine Rezepte; eine Ergänzung darf sie nicht löschen."""
    ordner = tmp_path / "daten"
    (ordner / "skills").mkdir(parents=True)
    (ordner / "skills" / "hand-peeling.yaml").write_text(
        daten.skill_als_yaml({**SKILL, "rezepte": [REZEPT]}), encoding="utf-8"
    )
    aenderung = {
        "art": "aenderung",
        "stufe": "Hoch", "kategorie": "Ablenkung", "original": "Hand-Peeling",
        "emoji": "🤲", "titel": "Hand-Peeling", "beschreibung": "Neu.",
        "tipp": "", "erg": "Ana", "links": [],
    }
    vh.in_daten_uebernehmen(ordner, [aenderung], [])

    skill = daten.lade_skills(ordner)["hand-peeling"]
    assert skill["beschreibung"] == "Neu."
    assert skill["rezepte"][0]["titel"] == "Zucker-Öl-Peeling"


# ── Echte Daten ────────────────────────────────────────────
def test_jedes_echte_rezept_nennt_quelle_und_hinweis():
    for skill_id, skill in daten.lade_skills().items():
        for rezept in skill["rezepte"]:
            assert rezept["hinweis"] and rezept["quelle"], f"{skill_id}: {rezept['titel']}"
