# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""
Skillsliste-Generator
=====================

Liest die Inhalte aus  daten/  (stufen.yaml und skills/<id>.yaml) und erzeugt
daraus die fertige Webseite  docs/skillsliste.html  (auf Basis von
template.html).

Aufruf:  uv run build.py      (oder einfach build.bat doppelklicken)

Es wird KEIN Code in der HTML-Datei verändert – nur die Inhalte (Texte und
Emoji) werden aus den Daten eingesetzt. Das Layout/Design steckt
unverändert in template.html.
"""

import base64
import ipaddress
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

import daten
from daten import slug

# Konsole auf UTF-8 stellen, sonst scheitert das Drucken von Emoji/Umlauten.
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent
DATEN = ROOT / "daten"
TEMPLATE = ROOT / "template.html"
OUTPUT = ROOT / "docs" / "skillsliste.html"   # generierte Skillsliste-Seite
DATEN_JSON = ROOT / "docs" / "skills-daten.json"   # Datenstand für Formular + Worker
PLACEHOLDER = "var DATA = /*__BUILD_DATA__*/{};"
FAVICON_DIR = ROOT / "assets" / "favicons"
PLACEHOLDER_ICONS = "var ICONS = /*__BUILD_ICONS__*/{};"

TEMPLATE_VORSCHLAG = ROOT / "template-vorschlag.html"
OUTPUT_VORSCHLAG = ROOT / "docs" / "skill-vorschlagen.html"
PLACEHOLDER_VORSCHLAG = "var DATEN = /*__BUILD_DATA__*/{};"

# Anzeige-Name (Daten)  ->  interner Schlüssel (HTML/JS, darf sich NICHT ändern)
STUFE_KEY = {"Hoch": "hoch", "Mittel": "mittel", "Tief": "tief"}
STUFE_ORDER = ["hoch", "mittel", "tief"]

# Umlaute einsortieren wie im Wörterbuch (DIN 5007-1): ä zwischen a und b,
# nicht hinter z. Ohne diese Tabelle stünde „Duftöle" hinter „Duftzone", weil
# das ö im Zeichensatz nach dem z liegt. Das ß erledigt bereits casefold().
UMLAUTE = str.maketrans({"ä": "a", "ö": "o", "ü": "u"})


def sortier_schluessel(titel):
    """Wonach innerhalb einer Kategorie sortiert wird.

    Der zweite Teil ist der unveränderte Titel: Er entscheidet, wenn zwei
    Titel sich nur in Gross-/Kleinschreibung oder Umlauten unterscheiden.
    Damit hängt die Reihenfolge NICHT an der Reihenfolge der Dateien.
    """
    text = str(titel or "")
    return (text.casefold().translate(UMLAUTE), text)


# ── Bezugsquellen ────────────────────────────────────────────
# Dieselben Regeln stehen hier und in worker/validate.js (pruefeLinks).
# tools/vorschlaege_holen.py importiert sie von hier und kann darum nicht
# abweichen. Nur die JavaScript-Fassung muss von Hand nachgezogen werden —
# wird das vergessen, lässt der Worker einen Link durch, den der Build
# später ablehnt, und der Vorschlag steckt in den Daten fest.
MAX_LINKS = 3
LINK_MAX_LAENGE = 300
TEXT_MAX_LAENGE = 30

# Linkverkürzer verbergen das Ziel vor der Freigabe – die Prüfung im Issue
# wäre wertlos – und ergeben als Knopfaufschrift nur "bit.ly" statt eines
# erkennbaren Händlers.
VERKUERZER = frozenset({
    "bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd",
    "buff.ly", "rb.gy", "cutt.ly", "shorturl.at", "s.id", "lnkd.in",
})


def _ist_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def pruefe_link(roh: str) -> tuple[str | None, str | None]:
    """Prüft eine Bezugsquelle aus den Daten.

    Liefert (url, None) bei gültigem Link, sonst (None, Meldung). Der Build ist
    die letzte Schranke vor der Website: eine kaputte Adresse soll hier
    auffallen, nicht später einem Besucher beim Klicken.
    """
    url = str(roh or "").strip()
    if len(url) > LINK_MAX_LAENGE:
        return None, f"Link ist zu lang (höchstens {LINK_MAX_LAENGE} Zeichen)"
    # Spitze Klammern könnten in der erzeugten Skillsliste das <script>-Element
    # beenden. Die Ausgabecodierung in _render fängt das ab; dies ist die
    # zweite Schicht, wie schon bei den Textfeldern im Worker.
    if "<" in url or ">" in url:
        return None, "Link darf keine spitzen Klammern enthalten"
    try:
        teile = urlsplit(url)
    except ValueError:
        return None, "Link ist keine gültige Adresse"
    if teile.scheme != "https":
        return None, "Link muss mit https:// beginnen"
    if teile.username or teile.password:
        return None, "Link darf keine Benutzerangabe (@) enthalten"
    try:
        if teile.port is not None:
            return None, "Link darf keine Portnummer enthalten"
    except ValueError:
        return None, "Link hat eine ungültige Portnummer"
    host = (teile.hostname or "").strip(".")
    if _ist_ip(host):
        return None, "Link darf keine IP-Adresse sein"
    if "." not in host:
        return None, "Link hat keinen gültigen Hostnamen"
    if host.removeprefix("www.") in VERKUERZER:
        return None, "Linkverkürzer sind nicht erlaubt"
    return url, None


def pruefe_text(roh) -> tuple[str | None, str | None]:
    """Prüft die Beschriftung einer Bezugsquelle.

    Liefert (text, None) oder (None, Meldung). Kein `http`: die Domain steht
    nicht mehr im Knopf, darum fiele eine Beschriftung, die eine Adresse
    vortäuscht, kaum auf.
    """
    text = str(roh or "").strip()
    if len(text) > TEXT_MAX_LAENGE:
        return None, f"Beschriftung ist zu lang (höchstens {TEXT_MAX_LAENGE} Zeichen)"
    if "<" in text or ">" in text:
        return None, "Beschriftung darf keine spitzen Klammern enthalten"
    if "http" in text.lower():
        return None, "Beschriftung darf keine Adresse enthalten"
    return text, None


def gastgeber(url: str) -> str:
    """Hostname ohne führendes www. — der Schlüssel der Symboltabelle."""
    try:
        return (urlsplit(url).hostname or "").removeprefix("www.")
    except ValueError:
        return ""


def lade_favicons(data: dict) -> dict:
    """Symbol je Hostname als data:-URI.

    Fehlt eine Datei, kommt der Hostname schlicht nicht vor und der Knopf zeigt
    später den Hostnamen statt eines Bildes. Der Build darf daran NICHT
    scheitern: sonst legte eine neue Bezugsquelle bei einem unbekannten Händler
    die ganze Website lahm.
    """
    hosts = {
        gastgeber(link["u"])
        for stufe in data.values()
        for kat in stufe["kategorien"]
        for skill in kat["skills"]
        for link in skill["links"]
    }
    icons = {}
    for host in sorted(h for h in hosts if h):
        pfad = FAVICON_DIR / f"{host}.png"
        try:
            roh = pfad.read_bytes()
        except OSError:
            # Vorhanden heisst nicht lesbar: gesperrte Datei, oder jemand hat
            # versehentlich einen Ordner mit diesem Namen angelegt. Ein
            # einzelnes kaputtes Symbol darf die Website nicht lahmlegen.
            continue
        icons[host] = "data:image/png;base64," + base64.b64encode(roh).decode("ascii")
    return icons


class BuildError(Exception):
    """Sammelt eine oder mehrere verständliche Fehlermeldungen."""

    def __init__(self, messages):
        self.messages = messages if isinstance(messages, list) else [messages]
        super().__init__("\n".join(self.messages))


# ── Hilfsfunktionen ──────────────────────────────────────────
def format_tip(tip: str) -> str:
    """Stellt der Birne 💡 voran (leerer Tipp bleibt leer).

    Idempotent: eine evtl. schon vorhandene führende Birne wird zuerst
    entfernt, damit nie '💡 💡 …' entsteht.
    """
    tip = tip.strip()
    if not tip:
        return ""
    if tip.startswith("💡"):
        tip = tip[1:].lstrip()
    return f"💡 {tip}"


def pruefe_links(roh_links: list, wo: str, errors: list) -> list:
    """Prüft die Bezugsquellen eines Skills und liefert sie als [{u, t}].

    Dieselbe Adresse zweimal fällt still weg (der häufige Fall: derselbe
    Shop-Knopf doppelt eingefügt). Nur wenn BEIDE Beschriftungen gesetzt und
    verschieden sind, ist es vermutlich ein Tippfehler beim Einfügen – das
    würde sonst eine Beschriftung wortlos verschlucken.
    """
    links = []
    nummer_von = {}  # url -> Nummer der ersten Fundstelle
    for nummer, link in enumerate(roh_links, start=1):
        if not link["url"]:
            errors.append(f"{wo}, Link {nummer}: Beschriftung ohne Adresse.")
            continue
        url, meldung = pruefe_link(link["url"])
        if meldung:
            errors.append(f"{wo}, Link {nummer}: {meldung}.")
            continue
        beschriftung, meldung = pruefe_text(link["text"])
        if meldung:
            errors.append(f"{wo}, Link {nummer}, Feld 'text': {meldung}.")
            continue
        vorhanden = next((v for v in links if v["u"] == url), None)
        if vorhanden is not None:
            if beschriftung and vorhanden["t"] and beschriftung != vorhanden["t"]:
                errors.append(
                    f"{wo}: Dieselbe Adresse steht als Link {nummer_von[url]} "
                    f"und Link {nummer} mit unterschiedlicher Beschriftung "
                    f"('{vorhanden['t']}' und '{beschriftung}')."
                )
            continue
        nummer_von[url] = nummer
        links.append({"u": url, "t": beschriftung})
    if len(roh_links) > MAX_LINKS:
        errors.append(
            f"{wo}: höchstens {MAX_LINKS} Links je Skill "
            f"(gefunden: {len(roh_links)})."
        )
    return links


# ── Daten lesen & prüfen ─────────────────────────────────────
def load_data():
    try:
        stufen_liste = daten.lade_stufen(DATEN)
        skills = daten.lade_skills(DATEN)
    except daten.DatenFehler as fehler:
        raise BuildError(fehler.messages)

    errors = []
    stufen_pfad = daten.anzeigepfad(DATEN / daten.STUFEN_DATEI)

    # Stufen-Metadaten und Kategorien (Reihenfolge je Stufe + Icon)
    stufen = {}
    kat_order = {s: [] for s in STUFE_ORDER}   # key -> [(label, icon)]
    kat_icon = {}                              # (key, label) -> icon
    for nummer, rec in enumerate(stufen_liste, start=1):
        key = STUFE_KEY.get(rec["stufe"])
        if not key:
            errors.append(
                f"{stufen_pfad}, Stufe {nummer}: '{rec['stufe']}' ist ungültig "
                f"– erlaubt sind nur Hoch, Mittel oder Tief."
            )
            continue
        if key in stufen:
            errors.append(f"{stufen_pfad}: Stufe '{rec['stufe']}' steht doppelt.")
            continue
        stufen[key] = rec
        for kat in rec["kategorien"]:
            label = kat["name"]
            if not label:
                errors.append(
                    f"{stufen_pfad}, Stufe '{rec['stufe']}': Kategorie ohne Namen."
                )
                continue
            if (key, label) in kat_icon:
                errors.append(
                    f"{stufen_pfad}: Kategorie '{label}' ist in Stufe "
                    f"'{rec['stufe']}' doppelt."
                )
                continue
            kat_icon[(key, label)] = kat["icon"]
            kat_order[key].append((label, kat["icon"]))
    fehlend = [s for s in STUFE_ORDER if s not in stufen]
    if fehlend:
        namen = ", ".join(k for k, v in STUFE_KEY.items() if v in fehlend)
        errors.append(f"In {stufen_pfad} fehlen die Stufen: {namen}.")

    # Skills den Kategorien zuordnen (sortiert wird weiter unten)
    skills_by = {}  # (key, label) -> [skill-dict]
    for skill_id, rec in skills.items():
        wo = daten.anzeigepfad(DATEN / daten.SKILLS_ORDNER / f"{skill_id}.yaml")
        key = STUFE_KEY.get(rec["stufe"])
        if not key:
            errors.append(
                f"{wo}: Stufe '{rec['stufe']}' ist ungültig – erlaubt sind nur "
                f"Hoch, Mittel oder Tief."
            )
            continue
        label = rec["kategorie"]
        for feld in ("emoji", "titel", "beschreibung"):
            if not rec[feld]:
                errors.append(f"{wo}: Feld '{feld}' darf nicht leer sein.")
        if (key, label) not in kat_icon:
            errors.append(
                f"{wo}: Kategorie '{label}' existiert in Stufe '{rec['stufe']}' "
                f"nicht (bitte zuerst in {stufen_pfad} anlegen)."
            )
            continue
        skills_by.setdefault((key, label), []).append(
            {
                "e": rec["emoji"],
                "t": rec["titel"],
                "b": rec["beschreibung"],
                "tip": format_tip(rec["tipp"]),
                "von": rec["von"],
                "erg": rec["ergaenzt"],
                "links": pruefe_links(rec["links"], wo, errors),
            }
        )

    if errors:
        raise BuildError(errors)

    # Innerhalb jeder Kategorie alphabetisch nach Titel. Die Gruppierung nach
    # Stufe und Kategorie bleibt unberührt — die Reihenfolge der Kategorien
    # kommt weiterhin aus dem Blatt 'Kategorien'.
    # Zweck: Die Liste sieht immer gleich aus, egal wie die Dateien heissen.
    for liste in skills_by.values():
        liste.sort(key=lambda s: sortier_schluessel(s["t"]))

    # DATA-Struktur im erwarteten Schema bauen
    data = {}
    for key in STUFE_ORDER:
        meta = stufen[key]
        kategorien = []
        for label, icon in kat_order[key]:
            kategorien.append(
                {
                    "id": slug(label),
                    "label": label,
                    "icon": icon,
                    "skills": skills_by.get((key, label), []),
                }
            )
        data[key] = {
            "label": meta["bezeichnung"],
            "bereich": meta["bereich"],
            "farbe": meta["farbe"],
            "farbe2": meta["farbe2"],
            "hell": meta["hell"],
            "icon": meta["icon"],
            "intro": meta["intro"],
            "kategorien": kategorien,
        }
    return data


# ── HTML schreiben ───────────────────────────────────────────
def _render(template_path, output_path, ersetzungen):
    """Setzt mehrere Platzhalter in eine Vorlage ein.

    `ersetzungen` ist eine Liste von (Platzhalter, Muster, Daten).
    """
    if not template_path.exists():
        raise BuildError(f"Vorlage nicht gefunden: {template_path.name}")
    html = template_path.read_bytes().decode("utf-8-sig")  # evtl. BOM entfernen
    for platzhalter, muster, inhalt in ersetzungen:
        if platzhalter not in html:
            raise BuildError(
                f"Platzhalter nicht in {template_path.name} gefunden. "
                f"Die Vorlage muss '{platzhalter}' enthalten."
            )
        payload = json.dumps(inhalt, ensure_ascii=False, separators=(", ", ": "))
        # Ausgabecodierung fuer den <script>-Block: sonst beendet ein </script>
        # im Freitext das Skriptelement und der Rest wird als Markup ausgefuehrt.
        payload = (
            payload.replace("<", "\\u003c")
            .replace(">", "\\u003e")
            .replace("&", "\\u0026")
        )
        html = html.replace(platzhalter, muster % payload, 1)
    # gleiche Datei-Konvention wie das Original: UTF-8 mit BOM
    output_path.write_bytes(b"\xef\xbb\xbf" + html.encode("utf-8"))


def render(data: dict, icons: dict):
    # ICONS zuerst, DATA danach: die "Platzhalter nicht gefunden"-Pruefung in
    # _render prueft gegen das schon (teilweise) ersetzte HTML. Stuende DATA
    # zuerst, koennte eine Beschreibung, die zufaellig den Text des
    # ICONS-Platzhalters enthaelt, in die eingesetzte DATA-Zeile geraten und
    # wuerde dann von der zweiten Ersetzung getroffen – die Seite waere
    # verstuemmelt, ohne dass der Build das meldet. Umgekehrt kann die
    # ICONS-Nutzlast (Base64/Hostnamen) den DATA-Platzhalter nicht enthalten,
    # darum ist diese Reihenfolge ohne Spiegelrisiko.
    _render(
        TEMPLATE,
        OUTPUT,
        [
            (PLACEHOLDER_ICONS, "var ICONS = %s;", icons),
            (PLACEHOLDER, "var DATA = %s;", data),
        ],
    )


def render_vorschlag(data: dict):
    _render(
        TEMPLATE_VORSCHLAG,
        OUTPUT_VORSCHLAG,
        [(PLACEHOLDER_VORSCHLAG, "var DATEN = %s;", data)],
    )


def write_daten_json(data: dict):
    """Schreibt den Datenstand für die Vorschlagsseite und den Worker.

    Bewusst OHNE BOM: JSON.parse im Worker stolpert sonst über das erste Zeichen.
    Zeilenenden fest auf Unix-Art und ein Zeilenumbruch am Schluss – sonst
    erzeugt ein Build auf einem anderen Betriebssystem einen Scheinunterschied
    über die ganze Datei.
    """
    DATEN_JSON.write_text(
        json.dumps(data, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def main():
    try:
        data = load_data()
        render(data, lade_favicons(data))
        render_vorschlag(data)
        write_daten_json(data)
    except BuildError as exc:
        print("\n❌ Build abgebrochen – bitte folgendes in daten/ korrigieren:\n")
        for msg in exc.messages:
            print(f"   • {msg}")
        print()
        sys.exit(1)

    total = sum(len(k["skills"]) for d in data.values() for k in d["kategorien"])
    print(f"✅ {OUTPUT.relative_to(ROOT).as_posix()} wurde neu erstellt.")
    print(f"✅ {OUTPUT_VORSCHLAG.relative_to(ROOT).as_posix()} wurde neu erstellt.")
    print(f"✅ {DATEN_JSON.relative_to(ROOT).as_posix()} wurde neu erstellt.")
    print(f"   Stufen: {len(data)} | Kategorien: "
          f"{sum(len(d['kategorien']) for d in data.values())} | Skills: {total}")


if __name__ == "__main__":
    main()
