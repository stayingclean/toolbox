"""
Ablage der Skill-Daten
======================

    daten/stufen.yaml        die drei Stufen samt ihren Kategorien
    daten/skills/<id>.yaml   ein Skill pro Datei

Dieses Modul kennt nur die DATEIEN: lesen, Aufbau prüfen, schreiben. Ob eine
Stufe gültig ist, eine Kategorie existiert oder ein Link taugt, prüft
build.py — dort steht die eine Schranke vor der Website.

**Der Dateiname ist die ID des Skills.** Er wird beim Anlegen einmal aus dem
Titel gebildet und danach nie mehr geändert, auch wenn der Titel sich ändert.
In der Datei selbst steht die ID bewusst nicht: zwei Stellen liefen sonst
auseinander.
"""

import os
import re
import unicodedata
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
DATEN = ROOT / "daten"
STUFEN_DATEI = "stufen.yaml"
SKILLS_ORDNER = "skills"

# Reihenfolge = Reihenfolge in der Datei. Fehlt ein Feld, gilt es als leer.
SKILL_FELDER = (
    "stufe", "kategorie", "emoji", "titel", "beschreibung", "tipp",
    "von", "ergaenzt", "links", "rezepte",
)
LINK_FELDER = ("url", "text")
REZEPT_FELDER = (
    "titel", "dauer", "haltbar", "hinweis", "zutaten", "schritte",
    "quelle", "quelle_link",
)
LISTEN_IM_REZEPT = ("zutaten", "schritte")
STUFE_FELDER = (
    "stufe", "bezeichnung", "bereich", "icon", "intro",
    "farbe", "farbe2", "hell", "kategorien",
)
KATEGORIE_FELDER = ("name", "icon")

ID_MUSTER = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

# Der C-Parser ist rund sechsmal schneller; fehlt er, tut es der in Python.
_LADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


class DatenFehler(Exception):
    """Eine oder mehrere verständliche Meldungen zum Aufbau der Dateien."""

    def __init__(self, messages):
        self.messages = messages if isinstance(messages, list) else [messages]
        super().__init__("\n".join(self.messages))


def slug(label: str) -> str:
    """Kleinbuchstaben, Ziffern und Bindestriche — für IDs und Dateinamen."""
    text = label.lower()
    text = text.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
    text = text.replace("ß", "ss")
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or "kat"


def neue_id(titel: str, vergeben) -> str:
    """ID für einen neuen Skill: aus dem Titel, bei Kollision mit -2, -3 …"""
    basis = slug(titel)
    if basis == "kat":  # Titel ohne einen einzigen Buchstaben
        basis = "skill"
    kandidat, n = basis, 2
    while kandidat in vergeben:
        kandidat, n = f"{basis}-{n}", n + 1
    return kandidat


def anzeigepfad(pfad: Path) -> str:
    """Pfad für Meldungen: relativ zum Projekt, mit Schrägstrichen."""
    try:
        return pfad.relative_to(ROOT).as_posix()
    except ValueError:
        return pfad.as_posix()


# ── Lesen ────────────────────────────────────────────────────
def _lade_yaml(pfad: Path, fehler: list):
    try:
        text = pfad.read_text(encoding="utf-8-sig")
    except OSError as e:
        fehler.append(f"{anzeigepfad(pfad)}: nicht lesbar ({e.strerror or e}).")
        return None
    try:
        return yaml.load(text, Loader=_LADER)
    except yaml.YAMLError as e:
        stelle = getattr(e, "problem_mark", None)
        wo = f" (Zeile {stelle.line + 1})" if stelle else ""
        fehler.append(f"{anzeigepfad(pfad)}{wo}: kein gültiges YAML.")
        return None


def _text(wert, wo: str, fehler: list) -> str:
    """Ein Feldwert als Text. Leer ist erlaubt, Zahl oder ja/nein nicht.

    YAML liest `ja`, `no` oder `42` ohne Anführungszeichen als Wahrheitswert
    bzw. Zahl. Still in Text umzuwandeln hiesse, aus «No» ein «False» zu
    machen — darum eine Meldung statt eines Rateversuchs.
    """
    if wert is None:
        return ""
    if not isinstance(wert, str):
        fehler.append(f"{wo}: muss Text sein — bitte in Anführungszeichen setzen.")
        return ""
    return wert.strip()


def _felder(roh, erlaubt, wo: str, fehler: list) -> dict | None:
    if not isinstance(roh, dict):
        fehler.append(f"{wo}: erwartet werden Felder der Form «name: wert».")
        return None
    unbekannt = [str(k) for k in roh if k not in erlaubt]
    if unbekannt:
        fehler.append(
            f"{wo}: unbekanntes Feld {', '.join(unbekannt)} "
            f"(erlaubt: {', '.join(erlaubt)})."
        )
    return roh


def lade_stufen(ordner: Path = DATEN) -> list[dict]:
    """Liest stufen.yaml: Liste der Stufen, jede mit Liste ihrer Kategorien."""
    pfad = ordner / STUFEN_DATEI
    fehler = []
    if not pfad.exists():
        raise DatenFehler(f"Datei nicht gefunden: {anzeigepfad(pfad)}")
    roh = _lade_yaml(pfad, fehler)
    if fehler:
        raise DatenFehler(fehler)
    if not isinstance(roh, list):
        raise DatenFehler(f"{anzeigepfad(pfad)}: erwartet wird eine Liste von Stufen.")

    stufen = []
    for i, eintrag in enumerate(roh, start=1):
        wo = f"{anzeigepfad(pfad)}, Stufe {i}"
        felder = _felder(eintrag, STUFE_FELDER, wo, fehler)
        if felder is None:
            continue
        stufe = {
            f: _text(felder.get(f), f"{wo}, Feld '{f}'", fehler)
            for f in STUFE_FELDER if f != "kategorien"
        }
        kategorien = felder.get("kategorien") or []
        if not isinstance(kategorien, list):
            fehler.append(f"{wo}, Feld 'kategorien': erwartet wird eine Liste.")
            kategorien = []
        stufe["kategorien"] = []
        for j, kat in enumerate(kategorien, start=1):
            wo_kat = f"{wo}, Kategorie {j}"
            kfelder = _felder(kat, KATEGORIE_FELDER, wo_kat, fehler)
            if kfelder is None:
                continue
            stufe["kategorien"].append({
                f: _text(kfelder.get(f), f"{wo_kat}, Feld '{f}'", fehler)
                for f in KATEGORIE_FELDER
            })
        stufen.append(stufe)
    if fehler:
        raise DatenFehler(fehler)
    return stufen


def _lade_links(roh, wo: str, fehler: list) -> list[dict]:
    if roh is None:
        return []
    if not isinstance(roh, list):
        fehler.append(f"{wo}, Feld 'links': erwartet wird eine Liste.")
        return []
    links = []
    for i, eintrag in enumerate(roh, start=1):
        wo_link = f"{wo}, Link {i}"
        felder = _felder(eintrag, LINK_FELDER, wo_link, fehler)
        if felder is None:
            continue
        links.append({
            f: _text(felder.get(f), f"{wo_link}, Feld '{f}'", fehler)
            for f in LINK_FELDER
        })
    return links


def _lade_textliste(roh, wo: str, fehler: list) -> list[str]:
    """Eine Liste von Texten (Zutaten, Schritte); leere Einträge fallen weg."""
    if roh is None:
        return []
    if not isinstance(roh, list):
        fehler.append(f"{wo}: erwartet wird eine Liste (jede Zeile mit «- »).")
        return []
    texte = [_text(w, f"{wo}, Eintrag {i}", fehler) for i, w in enumerate(roh, 1)]
    return [t for t in texte if t]


def _lade_rezepte(roh, wo: str, fehler: list) -> list[dict]:
    if roh is None:
        return []
    if not isinstance(roh, list):
        fehler.append(f"{wo}, Feld 'rezepte': erwartet wird eine Liste.")
        return []
    rezepte = []
    for i, eintrag in enumerate(roh, start=1):
        wo_rezept = f"{wo}, Rezept {i}"
        felder = _felder(eintrag, REZEPT_FELDER, wo_rezept, fehler)
        if felder is None:
            continue
        rezept = {
            f: _text(felder.get(f), f"{wo_rezept}, Feld '{f}'", fehler)
            for f in REZEPT_FELDER if f not in LISTEN_IM_REZEPT
        }
        for f in LISTEN_IM_REZEPT:
            rezept[f] = _lade_textliste(felder.get(f), f"{wo_rezept}, Feld '{f}'", fehler)
        rezepte.append(rezept)
    return rezepte


def lade_skill(pfad: Path, fehler: list) -> dict | None:
    """Ein Skill als dict mit allen SKILL_FELDER (leer = "", Listen = [])."""
    wo = anzeigepfad(pfad)
    vorher = len(fehler)
    roh = _lade_yaml(pfad, fehler)
    if len(fehler) > vorher:
        return None
    if roh is None:
        fehler.append(f"{wo}: Datei ist leer.")
        return None
    felder = _felder(roh, SKILL_FELDER, wo, fehler)
    if felder is None:
        return None
    skill = {
        f: _text(felder.get(f), f"{wo}, Feld '{f}'", fehler)
        for f in SKILL_FELDER if f not in ("links", "rezepte")
    }
    skill["links"] = _lade_links(felder.get("links"), wo, fehler)
    skill["rezepte"] = _lade_rezepte(felder.get("rezepte"), wo, fehler)
    return skill


def lade_skills(ordner: Path = DATEN) -> dict[str, dict]:
    """Alle Skills als {id: skill}, nach ID sortiert.

    Sammelt die Meldungen aller Dateien, statt bei der ersten abzubrechen:
    wer fünf Dateien von Hand geändert hat, soll alle Fehler auf einmal sehen.
    """
    verzeichnis = ordner / SKILLS_ORDNER
    if not verzeichnis.is_dir():
        raise DatenFehler(f"Ordner nicht gefunden: {anzeigepfad(verzeichnis)}")
    fehler, skills = [], {}
    for pfad in sorted(verzeichnis.iterdir()):
        if pfad.suffix == ".neu" or pfad.name.startswith("."):
            continue  # Rest eines abgebrochenen Schreibvorgangs, oder versteckt
        if pfad.suffix != ".yaml":
            fehler.append(
                f"{anzeigepfad(pfad)}: im Ordner {SKILLS_ORDNER}/ gehören nur "
                f".yaml-Dateien (Endung prüfen — .yml geht nicht)."
            )
            continue
        if not ID_MUSTER.match(pfad.stem):
            fehler.append(
                f"{anzeigepfad(pfad)}: Dateiname nur aus Kleinbuchstaben, "
                f"Ziffern und Bindestrichen (z. B. hand-peeling.yaml)."
            )
            continue
        skill = lade_skill(pfad, fehler)
        if skill is not None:
            skills[pfad.stem] = skill
    if fehler:
        raise DatenFehler(fehler)
    return skills


# ── Schreiben ────────────────────────────────────────────────
class _Dumper(yaml.SafeDumper):
    """Mehrzeiliger Text als Block (`|`), statt als eine Zeile voller \\n."""


def _text_darstellen(dumper, wert):
    stil = "|" if "\n" in wert else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", wert, style=stil)


_Dumper.add_representer(str, _text_darstellen)


def als_yaml(daten) -> str:
    return yaml.dump(
        daten,
        Dumper=_Dumper,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
        width=10**6,  # nicht umbrechen: eine Zeile je Feld, saubere Diffs
    )


def skill_als_yaml(skill: dict) -> str:
    """Leere Felder fallen weg; die Reihenfolge folgt SKILL_FELDER."""
    aus = {}
    for f in SKILL_FELDER:
        if f == "links":
            links = [
                {k: link[k] for k in LINK_FELDER if link.get(k)}
                for link in skill.get("links") or []
                if link.get("url") or link.get("text")
            ]
            if links:
                aus["links"] = links
        elif f == "rezepte":
            rezepte = [_rezept_ohne_leeres(r) for r in skill.get("rezepte") or []]
            rezepte = [r for r in rezepte if r]
            if rezepte:
                aus["rezepte"] = rezepte
        elif skill.get(f):
            aus[f] = skill[f]
    return als_yaml(aus)


def _rezept_ohne_leeres(rezept: dict) -> dict:
    aus = {}
    for f in REZEPT_FELDER:
        wert = rezept.get(f)
        if f in LISTEN_IM_REZEPT:
            wert = [w for w in wert or [] if w]
        if wert:
            aus[f] = wert
    return aus


def dateien_schreiben(inhalte: dict[Path, str]):
    """Schreibt mehrere Dateien so, dass ein Fehler beim Schreiben nichts ändert.

    Zuerst entstehen ALLE neuen Fassungen als `<name>.neu` daneben, jede bis
    auf die Platte erzwungen (fsync). Scheitert dabei eine, werden die schon
    geschriebenen `.neu` entfernt und der Fehler geht weiter — die alten
    Dateien sind unberührt. Erst wenn alle dastehen, werden sie umgelegt
    (`os.replace`). Ein Abbruch genau zwischen zwei Umlegungen ist der einzige
    verbleibende Fall eines halben Standes; `git restore daten/` behebt ihn.
    """
    neu = []
    try:
        for pfad, text in inhalte.items():
            zwischendatei = pfad.with_name(pfad.name + ".neu")
            neu.append((zwischendatei, pfad))
            with open(zwischendatei, "w", encoding="utf-8", newline="\n") as datei:
                datei.write(text)
                datei.flush()
                os.fsync(datei.fileno())
    except BaseException:
        for zwischendatei, _ in neu:
            try:
                zwischendatei.unlink(missing_ok=True)
            except OSError:
                pass
        raise
    for zwischendatei, pfad in neu:
        os.replace(zwischendatei, pfad)
