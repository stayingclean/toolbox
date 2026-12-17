"""Gemeinsame Testhilfen: Repo-Wurzel importierbar machen + Minimal-Daten bauen."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import daten  # noqa: E402

STUFEN = [
    {"stufe": "Hoch", "bezeichnung": "Hohe Anspannung", "bereich": "80-100",
     "icon": "🌶️", "intro": "Intro hoch", "farbe": "#a00", "farbe2": "#c00", "hell": "#fee"},
    {"stufe": "Mittel", "bezeichnung": "Mittlere Anspannung", "bereich": "40-79",
     "icon": "🌤️", "intro": "Intro mittel", "farbe": "#0a0", "farbe2": "#0c0", "hell": "#efe"},
    {"stufe": "Tief", "bezeichnung": "Tiefe Anspannung", "bereich": "0-39",
     "icon": "🌊", "intro": "Intro tief", "farbe": "#00a", "farbe2": "#00c", "hell": "#eef"},
]
KATEGORIEN_ROWS = [["Hoch", "Ablenkung", "🎧"]]

# Kompakte Schreibweise der Tests: eine Tabellenzeile je Skill. Die Kopfzeile
# nennt die Felder; Link1/Text1 … stehen für die Einträge der Liste `links`.
FELD = {
    "Stufe": "stufe", "Kategorie": "kategorie", "Emoji": "emoji",
    "Titel": "titel", "Beschreibung": "beschreibung", "Tipp": "tipp",
    "Von": "von", "Ergaenzt": "ergaenzt",
}


def skill_aus_zeile(kopf, zeile) -> dict:
    werte = dict(zip(kopf, zeile))
    skill = {FELD[k]: v for k, v in werte.items() if k in FELD}
    skill["links"] = []
    for n in range(1, 10):
        url, text = werte.get(f"Link{n}") or "", werte.get(f"Text{n}") or ""
        if url or text:
            skill["links"].append({"url": url, "text": text})
    return skill


def daten_schreiben(ordner: Path, skills, kategorien_rows=None) -> Path:
    """Legt stufen.yaml und skills/<id>.yaml an; liefert den Ordner."""
    stufen = []
    for s in STUFEN:
        kat = [r for r in (kategorien_rows or KATEGORIEN_ROWS) if r[0] == s["stufe"]]
        stufen.append(s | {"kategorien": [{"name": k, "icon": i} for _, k, i in kat]})
    (ordner / "skills").mkdir(parents=True, exist_ok=True)
    (ordner / "stufen.yaml").write_text(daten.als_yaml(stufen), encoding="utf-8")
    vergeben = set()
    for skill in skills:
        skill_id = daten.neue_id(skill.get("titel", ""), vergeben)
        vergeben.add(skill_id)
        (ordner / "skills" / f"{skill_id}.yaml").write_text(
            daten.skill_als_yaml(skill), encoding="utf-8"
        )
    return ordner


@pytest.fixture
def datenordner(tmp_path):
    """Erzeugt einen gültigen Datenordner aus Tabellenzeilen (siehe FELD)."""

    def bauen(kopf, zeilen, kategorien_rows=None):
        skills = [skill_aus_zeile(kopf, z) for z in zeilen]
        return daten_schreiben(tmp_path / "daten", skills, kategorien_rows)

    return bauen
