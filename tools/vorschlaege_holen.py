# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "anthropic"]
# ///
"""
Freigegebene Skill-Vorschläge übernehmen
========================================

Holt aus dem Vorschlags-Repo alle offenen Issues mit dem Label „freigegeben",
überträgt sie nach daten/skills/, schliesst die Issues und ruft anschliessend
build.py auf.

Zwei Arten von Vorschlägen:
  • `neu`       – wird als neue Datei daten/skills/<id>.yaml angelegt
  • `aenderung` – ersetzt die Texte des bestehenden Skills (gefunden über Stufe +
                  Kategorie + ursprünglicher Titel). `von` bleibt stehen, die
                  ergänzende Person kommt in `ergaenzt` dazu.

Aufruf:  vorschlaege.bat      (oder `uv run tools/vorschlaege_holen.py`)

Der Push bleibt bewusst von Hand — nach dem Lauf zuerst die Skillsliste
anschauen, dann committen und pushen.

Voraussetzung: das GitHub-CLI `gh` ist installiert und angemeldet
(`gh auth status` muss ein angemeldetes Konto zeigen).
"""

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import duplikat

sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent

# Die URL-Regeln kommen aus build.py – EINE Quelle. Eine Kopie koennte
# auseinanderlaufen: der Worker liesse dann etwas durch, das der Build spaeter
# ablehnt, und der Vorschlag steckte in den Daten fest. build.py liegt im
# Wurzelverzeichnis, dieses Skript in tools/ – daher der Pfad-Eintrag.
# (Die JavaScript-Fassung in worker/validate.js haelt niemand; dort ist beim
# Aendern Handarbeit gefragt.)
sys.path.insert(0, str(ROOT))
import daten  # noqa: E402
from build import MAX_LINKS, pruefe_link  # noqa: E402

# Anfang der Meldung, wenn eine Bezugsquelle die Pruefung nicht besteht.
# Steht als Konstante da, weil die Rueckfrage diesen Fall wiedererkennen muss:
# Er ist der einzige, den der Worker schon geprueft hat, und deshalb der
# einzige, der auf auseinandergelaufene Regeln hindeutet. Ein `startswith` auf
# einen frei getippten Text passte beim naechsten Umformulieren still nicht mehr.
LINK_ABLEHNUNG = "Bezugsquelle abgelehnt: "

DATEN = ROOT / "daten"
BUILD = ROOT / "build.py"
DATEN_JSON = ROOT / "docs" / "skills-daten.json"
REPO = "stayingclean/skills-suggestions"
LABEL = "freigegeben"

# Nur Issues von diesem Konto werden uebernommen. Der Worker legt sie unter dem
# Token dieses Kontos an; von Hand eroeffnete Issues sind nie geprueft worden.
BOT = "eraschle"

# Muessen zu den Grenzen in worker/validate.js passen.
GRENZEN = {
    "titel": 60,
    "beschreibung": 300,
    "tipp": 200,
    "von": 30,
}

# Der Worker zaehlt beim Emoji Graphem-Cluster (sichtbare Zeichen) ueber
# Intl.Segmenter, damit ein zusammengesetztes Emoji wie 🧘‍♀️ (vier Codepunkte,
# aber EIN sichtbares Zeichen) nicht faelschlich abgelehnt wird. Python hat
# keine eingebaute Graphem-Zerlegung, und eine Abhaengigkeit dafuer wollen wir
# nicht – darum hier bewusst nur eine grobe, grosszuegige Schranke in
# Codepunkten: ein einzelnes Emoji bleibt weit darunter, aber beliebig lange
# Ketten werden trotzdem abgelehnt.
EMOJI_CODEPUNKT_GRENZE = 16
FELDNAMEN = {
    "emoji": "Emoji",
    "titel": "Titel",
    "beschreibung": "Beschreibung",
    "tipp": "Tipp",
    "von": "Name",
}
PFLICHT = ["stufe", "kategorie", "emoji", "titel", "beschreibung"]
TEXTFELDER = ["titel", "beschreibung", "tipp", "von"]
# Anzeigename -> Schluessel in docs/skills-daten.json
STUFEN = {"Hoch": "hoch", "Mittel": "mittel", "Tief": "tief"}

# Bei einer Aenderung werden NUR diese Felder ueberschrieben. `stufe` und
# `kategorie` bleiben, weil sie mit dem Titel den Schluessel zum alten Skill
# bilden; `von` bleibt, damit die urspruenglich beitragende Person genannt
# bleibt. Die Links werden eigens behandelt (Beschriftung, siehe skill_aendern).
FELDER_AENDERUNG = [
    ("emoji", "emoji"),
    ("titel", "titel"),
    ("beschreibung", "beschreibung"),
    ("tipp", "tipp"),
    ("ergaenzt", "erg"),
]
# Feld im Skill  <-  Schluessel im Vorschlag (neuer Skill)
FELDER_NEU = [
    ("stufe", "stufe"),
    ("kategorie", "kategorie"),
    ("emoji", "emoji"),
    ("titel", "titel"),
    ("beschreibung", "beschreibung"),
    ("tipp", "tipp"),
    ("von", "von"),
]


class SkillNichtGefunden(Exception):
    """Der zu aendernde Skill steht nicht (mehr) in den Daten."""


class SkillMehrdeutig(Exception):
    """Mehrere Skills passen auf denselben Schluessel – hier wird nicht geraten."""


BLOCK = re.compile(r"<!--\s*vorschlag\s*(\{.*?\})\s*-->", re.DOTALL)

# Unsichtbare Steuerzeichen. Tabulator (\x09), Zeilenumbruch (\x0a) und
# Wagenruecklauf (\x0d) fehlen bewusst in der Liste: sie sind sichtbarer Text.
STEUERZEICHEN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def sauber(wert) -> str:
    """Text ohne unsichtbare Steuerzeichen, aussen getrimmt.

    Wer aus Word oder einem PDF kopiert, schleppt gelegentlich Steuerzeichen
    mit. Sie tragen keine Bedeutung, landeten aber als Escape-Folgen wie
    `\x07` in der YAML-Datei. Darum werden sie still entfernt statt den
    Vorschlag abzulehnen: mit einer Meldung „Steuerzeichen gefunden" koennte
    niemand etwas anfangen, man sieht sie ja nicht.
    """
    return STEUERZEICHEN.sub("", str(wert or "")).strip()


def parse_body(body: str):
    """Liest den maschinenlesbaren Block aus einem Issue-Rumpf.

    Liefert None, wenn kein Block vorhanden ist, das JSON nicht lesbar ist oder
    MEHR ALS EIN Block gefunden wird. Der letzte Fall ist der Abwehrschritt gegen
    einen gefaelschten Block, den jemand in ein Freitextfeld geschrieben hat –
    solche Issues bleiben offen und werden gemeldet.
    """
    treffer = BLOCK.findall(body or "")
    if len(treffer) != 1:
        return None
    try:
        daten = json.loads(treffer[0])
    except json.JSONDecodeError:
        return None
    return daten if isinstance(daten, dict) else None


def pruefe_eintrag(eintrag: dict, daten: dict):
    """Prueft einen Vorschlag gegen den aktuellen Datenbestand.

    Liefert None, wenn alles stimmt, sonst eine verstaendliche Meldung.
    Der Worker prueft dasselbe – hier geht es um Issues, die nicht ueber das
    Formular kamen, und um Vorschlaege, deren Kategorie inzwischen weg ist.
    """
    art = str(eintrag.get("art") or "neu").strip()
    if art not in ("neu", "aenderung"):
        return f"Unbekannte Art: {art!r}."

    for schluessel in PFLICHT:
        wert = eintrag.get(schluessel)
        if not isinstance(wert, str) or not sauber(wert):
            name = FELDNAMEN.get(schluessel, schluessel.capitalize())
            return f"Pflichtfeld fehlt oder ist leer: {name}."

    # Tipp und Von duerfen fehlen und gelten dann als leer.
    felder = {s: sauber(eintrag.get(s)) for s in GRENZEN}
    felder["emoji"] = sauber(eintrag.get("emoji"))
    felder.update({s: sauber(eintrag.get(s)) for s in ("stufe", "kategorie")})

    # Bei einer Aenderung traegt `erg` den Namen. Er nimmt hier den Platz von
    # `von` ein, damit die Laengen-, Link- und Zeichenpruefungen darunter
    # unveraendert gelten – die Meldung nennt in beiden Faellen „Name".
    if art == "aenderung":
        felder["von"] = sauber(eintrag.get("erg"))

    # Emoji steht nicht in GRENZEN: eigenstaendige, groebere Pruefung (siehe
    # Kommentar bei EMOJI_CODEPUNKT_GRENZE) an der Stelle, an der zuvor die
    # Laengenpruefung fuer Emoji lief.
    if len(felder["emoji"]) > EMOJI_CODEPUNKT_GRENZE:
        return "Emoji ist zu lang."

    for schluessel, grenze in GRENZEN.items():
        if len(felder[schluessel]) > grenze:
            return (
                f"Zu lang: {FELDNAMEN[schluessel]} "
                f"({len(felder[schluessel])} statt hoechstens {grenze} Zeichen)."
            )

    for schluessel in TEXTFELDER:
        if "http" in felder[schluessel].lower():
            return "Links sind nicht erlaubt."

    for schluessel in TEXTFELDER + ["emoji"]:
        wert = felder[schluessel]
        if "<!--" in wert or "-->" in wert:
            return "Kommentarzeichen sind nicht erlaubt."
        if "<" in wert or ">" in wert:
            return "Spitze Klammern sind nicht erlaubt."

    stufe = felder["stufe"]
    if stufe not in STUFEN:
        return f"Unbekannte Stufe: '{stufe}' (erlaubt sind Hoch, Mittel, Tief)."

    stufen_daten = daten.get(STUFEN[stufe]) or {}
    kategorien = [k.get("label") for k in stufen_daten.get("kategorien", [])]
    if felder["kategorie"] not in kategorien:
        return (
            f"Unbekannte Kategorie: '{felder['kategorie']}' "
            f"gibt es in der Stufe '{stufe}' nicht (mehr)."
        )

    if art == "aenderung":
        original = sauber(eintrag.get("original"))
        if not original:
            return "Pflichtfeld fehlt: urspruenglicher Titel."
        kat = next(
            (
                k
                for k in stufen_daten.get("kategorien", [])
                if k.get("label") == felder["kategorie"]
            ),
            None,
        )
        if not any(s.get("t") == original for s in (kat or {}).get("skills", [])):
            return (
                f"Der Skill '{original}' steht nicht mehr in der Stufe "
                f"'{stufe}', Kategorie '{felder['kategorie']}' – vermutlich "
                f"inzwischen umbenannt oder entfernt."
            )

    rohe = eintrag.get("links")
    rohe = rohe if isinstance(rohe, list) else []
    gesehen = []
    for roh in rohe:
        url = sauber(roh)
        if not url:
            continue
        geprueft, meldung = pruefe_link(url)
        if meldung:
            return f"{LINK_ABLEHNUNG}{meldung}."
        if geprueft not in gesehen:
            gesehen.append(geprueft)
    if len(gesehen) > MAX_LINKS:
        return f"Hoechstens {MAX_LINKS} Bezugsquellen je Skill."

    return None


def bereinigt(eintrag: dict) -> dict:
    """Liefert eine Kopie mit getrimmten Werten fuer alle Felder.

    pruefe_eintrag() prueft Laengen und Inhalte auf der getrimmten Fassung
    (`.strip()`), aber der rohe Eintrag enthaelt noch den Randweissraum. Ohne
    diesen Schritt wuerde z. B. ein Titel aus 60 Zeichen plus zwei Leerzeichen
    die Pruefung bestehen und trotzdem mit 62 Zeichen in den Daten landen.

    `links` wird zur Liste getrimmter, nicht leerer, eindeutiger Adressen.
    Idempotent: zweimal bereinigt ist dasselbe wie einmal.
    """
    ergebnis = dict(eintrag)
    for schluessel in {s for _, s in FELDER_NEU} | {s for _, s in FELDER_AENDERUNG}:
        ergebnis[schluessel] = sauber(eintrag.get(schluessel))

    rohe = eintrag.get("links")
    rohe = rohe if isinstance(rohe, list) else []
    liste = []
    for roh in rohe:
        url = sauber(roh)
        if url and url not in liste:
            liste.append(url)
    ergebnis["links"] = liste
    return ergebnis


def lade_datenstand() -> dict:
    """Liest docs/skills-daten.json – den Stand, gegen den geprueft wird."""
    if not DATEN_JSON.exists():
        raise SystemExit(
            f"❌ {DATEN_JSON.name} fehlt.\n\n"
            "   Ohne diese Datei laesst sich nicht pruefen, welche Stufen und\n"
            "   Kategorien es gibt. Bitte zuerst build.bat ausfuehren."
        )
    try:
        return json.loads(DATEN_JSON.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        raise SystemExit(
            f"❌ {DATEN_JSON.name} ist nicht lesbar.\n\n"
            "   Bitte zuerst build.bat ausfuehren."
        )


def hole_issues():
    """Fragt alle offenen Issues über das GitHub-CLI ab (ungefiltert).

    Der serverseitige Label-Filter von GitHub (`--label`) ist nicht sofort
    aktuell: ein frisch gesetztes Label taucht dort erst nach einigen Sekunden
    auf. Darum werden hier alle offenen Issues samt Labels geholt und das
    Filtern nach `hat_label()` in Python erledigt.
    """
    try:
        ergebnis = subprocess.run(
            ["gh", "issue", "list", "--repo", REPO,
             "--state", "open", "--limit", "100",
             "--json", "number,title,body,author,labels"],
            capture_output=True, text=True, encoding="utf-8",
        )
    except FileNotFoundError:
        raise SystemExit(
            "❌ Das GitHub-Programm `gh` wurde nicht gefunden.\n\n"
            "   Lade es von https://cli.github.com herunter, installiere es und\n"
            "   melde dich danach einmal mit  gh auth login  an.\n"
            "   Ohne `gh` kann dieses Skript die Vorschlaege nicht abholen."
        )
    if ergebnis.returncode != 0:
        raise SystemExit(
            "❌ Konnte die Vorschläge nicht abrufen:\n"
            + ergebnis.stderr.strip()
            + "\n\nIst `gh` installiert und angemeldet? Prüfe mit: gh auth status"
        )
    return json.loads(ergebnis.stdout or "[]")


def hat_label(issue: dict, name: str) -> bool:
    """Prueft das Label in Python statt ueber den Server.

    Der serverseitige Label-Filter von GitHub ist nicht sofort aktuell: ein
    frisch gesetztes Label taucht dort erst nach einigen Sekunden auf. Wer
    freigibt und sofort startet, bekaeme sonst faelschlich „nichts zu tun".
    """
    return any(l.get("name") == name for l in issue.get("labels", []))


def finde_skill(skills: dict, e: dict) -> str:
    """ID des Skills, den eine Aenderung meint (Stufe + Kategorie + alter Titel)."""
    original = sauber(e.get("original"))
    if not original:
        # Ohne diese Sperre wuerde ein leerer Titel auf einen Skill mit leerem
        # Titel passen und den falschen ueberschreiben. pruefe_eintrag faengt
        # den Fall ebenfalls ab – hier steht er noch einmal, direkt vor dem
        # Schreiben.
        raise SkillNichtGefunden(
            f"ohne urspruenglichen Titel ({e['stufe']} / {e['kategorie']})"
        )
    treffer = [
        skill_id
        for skill_id, s in skills.items()
        if s["stufe"] == e["stufe"]
        and s["kategorie"] == e["kategorie"]
        and s["titel"] == original
    ]
    if not treffer:
        raise SkillNichtGefunden(f"'{original}' in {e['stufe']} / {e['kategorie']}")
    if len(treffer) > 1:
        # Nicht den ersten nehmen: dann wuerde womoeglich der falsche Skill
        # geaendert, ohne dass es jemand merkt.
        dateien = ", ".join(f"{t}.yaml" for t in treffer)
        raise SkillMehrdeutig(
            f"'{original}' in {e['stufe']} / {e['kategorie']} steht in {dateien}"
        )
    return treffer[0]


def skill_aendern(skill: dict, e: dict) -> dict:
    """Neue Fassung eines Skills nach einer Aenderung (das Original bleibt).

    Eine Beschriftung bleibt nur, wenn ihre Adresse bleibt: sonst beschriebe
    sie ein anderes Produkt, und das faellt niemandem auf, weil im Knopf nur
    die Beschriftung steht. Verschiebt die Aenderung nur die Reihenfolge,
    wandert die Beschriftung mit ihrer Adresse mit.
    """
    neu = dict(skill)
    for feld, schluessel in FELDER_AENDERUNG:
        neu[feld] = e.get(schluessel, "")
    beschriftung = {l["url"]: l["text"] for l in skill.get("links", []) if l.get("url")}
    neu["links"] = [{"url": u, "text": beschriftung.get(u, "")} for u in e["links"]]
    return neu


def skill_anlegen(e: dict) -> dict:
    skill = {feld: e.get(schluessel, "") for feld, schluessel in FELDER_NEU}
    skill["ergaenzt"] = ""
    skill["links"] = [{"url": u, "text": ""} for u in e["links"]]
    return skill


def in_daten_uebernehmen(ordner: Path, aenderungen: list, neue: list) -> int:
    """Traegt Aenderungen und neue Skills in daten/skills/ ein.

    Erst wird ALLES im Speicher berechnet und zugeordnet; scheitert dabei
    etwas (Skill nicht gefunden, mehrdeutig, Daten unlesbar), ist noch keine
    Datei angefasst. Geschrieben wird erst danach, in einem Zug ueber
    daten.dateien_schreiben: misslingt dort das Schreiben einer Datei, bleiben
    auch alle anderen unveraendert. Bei jedem Abbruch also: nichts geschrieben,
    der Lauf laesst sich gefahrlos wiederholen.

    Erst die Aenderungen, dann die neuen Skills: eine Aenderung darf sich nie
    auf einen Skill beziehen, den derselbe Lauf erst angelegt hat.

    Liefert die Anzahl der geschriebenen Skills.
    """
    if not aenderungen and not neue:
        return 0
    try:
        skills = daten.lade_skills(ordner)
    except daten.DatenFehler as fehler:
        raise SystemExit(
            "❌ Die Daten lassen sich nicht lesen:\n\n"
            + "\n".join(f"   • {m}" for m in fehler.messages)
            + "\n\n   Bitte zuerst korrigieren (build.bat zeigt dieselben Meldungen)\n"
            "   und vorschlaege.bat noch einmal starten.\n\n"
            "   Es wurde nichts veraendert – die Vorschlaege bleiben freigegeben."
        )

    ordner_skills = ordner / daten.SKILLS_ORDNER
    inhalte = {}
    for eintrag in aenderungen:
        e = bereinigt(eintrag)
        skill_id = finde_skill(skills, e)
        inhalte[ordner_skills / f"{skill_id}.yaml"] = daten.skill_als_yaml(
            skill_aendern(skills[skill_id], e)
        )

    vergeben = set(skills)
    for eintrag in neue:
        e = bereinigt(eintrag)
        skill_id = daten.neue_id(e["titel"], vergeben)
        vergeben.add(skill_id)
        inhalte[ordner_skills / f"{skill_id}.yaml"] = daten.skill_als_yaml(
            skill_anlegen(e)
        )

    try:
        daten.dateien_schreiben(inhalte)
    except PermissionError:
        raise SystemExit(
            f"❌ Eine Datei in {daten.anzeigepfad(ordner_skills)} laesst sich nicht\n"
            f"   speichern – vermutlich ist sie gerade in einem anderen Programm\n"
            f"   geoeffnet. Bitte schliessen und vorschlaege.bat noch einmal starten.\n\n"
            f"   Es wurde nichts veraendert – die Vorschlaege bleiben freigegeben\n"
            f"   und werden beim naechsten Lauf uebernommen."
        )
    except OSError as fehler:
        raise SystemExit(
            f"❌ Die Daten konnten nicht geschrieben werden.\n\n"
            f"   Der Computer meldet: {fehler.strerror or fehler}\n\n"
            f"   Meist ist die Festplatte voll, oder der Ordner liegt auf einem\n"
            f"   Laufwerk (USB-Stick, Netzlaufwerk), das gerade nicht erreichbar\n"
            f"   ist. Bitte Platz schaffen bzw. das Laufwerk pruefen und\n"
            f"   vorschlaege.bat noch einmal starten.\n\n"
            f"   Es wurde nichts veraendert – die Vorschlaege bleiben freigegeben."
        )
    return len(aenderungen) + len(neue)


def issue_schliessen(nummer: int):
    subprocess.run(
        ["gh", "issue", "close", str(nummer), "--repo", REPO,
         "--comment", "Übernommen – erscheint mit dem nächsten Build in der Skillsliste."],
        check=True, capture_output=True, text=True, encoding="utf-8",
    )


def issue_kommentieren(nummer: int, text: str):
    subprocess.run(
        ["gh", "issue", "comment", str(nummer), "--repo", REPO, "--body", text],
        check=True, capture_output=True, text=True, encoding="utf-8",
    )


def issue_ablehnen(nummer: int, grund: str):
    """Begruendung als Kommentar, Label `abgelehnt`, Issue schliessen.

    Reihenfolge mit Absicht: Erst der Kommentar. Scheitert das Schliessen
    danach, steht die Begruendung wenigstens schon da – umgekehrt waere das
    Issue zu, ohne dass jemand erfaehrt, warum.
    """
    issue_kommentieren(nummer, grund)
    subprocess.run(
        ["gh", "issue", "edit", str(nummer), "--repo", REPO,
         "--add-label", "abgelehnt", "--remove-label", LABEL],
        check=True, capture_output=True, text=True, encoding="utf-8",
    )
    subprocess.run(
        ["gh", "issue", "close", str(nummer), "--repo", REPO],
        check=True, capture_output=True, text=True, encoding="utf-8",
    )


def ablehnung_ausfuehren(nummer: int, grund: str) -> bool:
    """Lehnt ein Issue ab und meldet einen Fehlschlag verstaendlich.

    Liefert True, wenn das Issue tatsaechlich geschlossen wurde - nur dann
    darf die Schlussuebersicht es nicht mehr als "bleibt offen" fuehren.

    Steht als eigene Funktion da, weil zwei Wege hierher fuehren: die
    Rueckfrage zur Duplikatpruefung und die zu den aussortierten
    Vorschlaegen. Zwei Kopien wuerden mit der Zeit auseinanderlaufen, und der
    Hinweistext unten ist heikel - er haengt daran, dass issue_ablehnen()
    ZUERST kommentiert.
    """
    try:
        issue_ablehnen(nummer, grund)
    except subprocess.CalledProcessError:
        # issue_ablehnen() kommentiert ZUERST und labelt danach: bei einem
        # Fehlschlag steht die Begruendung womoeglich schon oeffentlich im
        # Issue. Wer sie hier blind noch einmal hineinschreibt, postet
        # denselben Text zweimal.
        print(
            f"\n⚠ Issue #{nummer} konnte nicht abgelehnt werden.\n"
            f"   Bitte von Hand auf github.com/{REPO}/issues/{nummer}\n"
            f"   das Label `abgelehnt` setzen und schliessen.\n"
            f"   Die Begruendung wird als Erstes geschrieben – sie steht\n"
            f"   dort moeglicherweise schon als Kommentar. Bitte zuerst\n"
            f"   nachschauen und nur nachtragen, falls sie fehlt:\n"
            f"   {grund}"
        )
        return False
    print(f"  ✗ Issue #{nummer} abgelehnt und geschlossen.")
    return True


def warne_offene_issues(nummern: list):
    """Warnt vor Vorschlaegen, die in den Daten stehen, deren Issue aber offen ist."""
    if not nummern:
        return
    liste = ", ".join(f"#{n}" for n in nummern)
    print(
        f"\n⚠ ACHTUNG: {liste} konnte(n) nicht geschlossen werden.\n"
        f"   Die Vorschlaege sind bereits in den Daten. Schliesse diese Issues\n"
        f"   von Hand auf github.com/{REPO}/issues, sonst versucht der naechste\n"
        f"   Lauf sie noch einmal zu uebernehmen: ein neuer Skill stuende dann\n"
        f"   doppelt in der Liste, und eine Aenderung liesse sich nicht mehr\n"
        f"   zuordnen."
    )


def treffer_je_issue(treffer: list, uebernehmen: list) -> dict:
    """Ordnet die Treffer der Duplikatpruefung den Issues zu, aus denen sie
    stammen: `{Issue-Nummer: Treffer}`. Treffer ohne passenden Vorschlag
    fallen weg.

    Zwei Dinge sind dabei tragend:

    1. **Nur neue Skills kommen ueberhaupt in Frage.** Geprueft werden ohnehin
       nur neue Skills (eine Aenderung zeigt schon ueber Stufe/Kategorie/Titel
       auf einen bestimmten vorhandenen Skill). Eine Aenderung darf durch eine
       Rueckfrage deshalb NIEMALS herausfallen. Frueher lief die Zuordnung
       ueber ganz `uebernehmen` und allein ueber den Titel – und der Titel
       einer Aenderung bleibt im Regelfall unveraendert. Trafen ein neuer
       Skill und eine Aenderung auf denselben Titel, gewann im dict der
       letzte: eingetragen wurde die Dublette, herausgeworfen die Aenderung.
       Das Gegenteil dessen, was der Mensch angewiesen hatte.
    2. **Der Titel allein ist kein Schluessel.** Zwei neue Vorschlaege koennen
       denselben Titel tragen. Stufe und Kategorie stehen im Treffer und
       machen die Zuordnung eindeutig.

    Rueckfallweg ueber den Titel allein: Laut `tools/duplikat_prompt.md`
    beziehen sich `stufe`/`kategorie` im Treffer auf den EINGEREICHTEN
    Vorschlag. Erzwingen laesst sich das nicht – das Antwortschema kennt nur
    „Zeichenkette". Nennt das Modell stattdessen die Werte des aehnlichen
    Bestandsskills, faende der Dreier-Schluessel nichts und die Rueckfrage
    entfiele lautlos (fail-open: die Dublette liefe durch). Deshalb greift
    dann der Titel – aber nur, wenn er unter den neuen Vorschlaegen genau
    einmal vorkommt, sonst waere er wieder mehrdeutig.
    """
    kandidaten = [(i, d) for i, d in uebernehmen if d.get("art") != "aenderung"]
    # Bei zwei voellig gleichen neuen Vorschlaegen (gleiche Stufe, Kategorie
    # UND Titel) bleibt der Schluessel mehrdeutig; dann gewinnt der letzte.
    # Das ist hier vertretbar: Solche Vorschlaege sind Dubletten voneinander,
    # der Mensch wird einmal gefragt, und der uebrige bleibt sichtbar in der
    # Liste stehen.
    nach_schluessel = {
        (d.get("stufe"), d.get("kategorie"), d.get("titel")): i["number"]
        for i, d in kandidaten
    }
    haeufigkeit = Counter(d.get("titel") for _, d in kandidaten)
    nach_titel = {
        d.get("titel"): i["number"]
        for i, d in kandidaten
        if haeufigkeit[d.get("titel")] == 1
    }

    zuordnung = {}
    for t in treffer:
        if not isinstance(t, dict):
            continue
        schluessel = (t.get("stufe"), t.get("kategorie"), t.get("titel"))
        # Bei falsch getypten Feldern kaeme es hier zu `TypeError: unhashable
        # type`. duplikat.pruefe_duplikate filtert sie bereits weg; das hier
        # ist die zweite Schutzebene, damit ein einzelner unbrauchbarer
        # Treffer nicht die Rueckfrage zu den uebrigen mitreisst.
        if not all(isinstance(w, str) for w in schluessel):
            continue
        nummer = nach_schluessel.get(schluessel)
        if nummer is None:
            nummer = nach_titel.get(t.get("titel"))
        if nummer is None:
            continue  # kein passender Vorschlag – nichts zu fragen
        zuordnung.setdefault(nummer, t)
    return zuordnung


def skill_im_bestand(bestand: dict, titel: str):
    """Sucht einen vorhandenen Skill ueber ALLE Stufen und Kategorien.

    Bewusst nicht ueber Stufe und Kategorie aus dem Treffer: die beziehen sich
    laut Prompt auf den EINGEREICHTEN Vorschlag, nicht auf den gefundenen
    Bestandsskill. Wer danach suchte, faende oft nichts.
    """
    for stufe in bestand.values():
        for kategorie in stufe.get("kategorien", []):
            for skill in kategorie.get("skills", []):
                if skill.get("t") == titel:
                    return skill
    return None


def gegenueberstellung(neu: dict, alt, t: dict, nummer=None) -> str:
    """Stellt den eingereichten und den vorhandenen Eintrag untereinander.

    Untereinander, nicht nebeneinander: Beschreibungen sind zu lang fuer zwei
    Spalten in einem Konsolenfenster, und umgebrochener Text laesst sich
    schlechter vergleichen als zwei ganze Absaetze.

    `nummer` (die Issue-Nummer) ist optional und rein kosmetisch: steht sie
    dabei, kann der Mensch am Bildschirm einen Fehltreffer sofort dem
    richtigen Issue zuordnen, statt nur zwei Titel vor sich zu haben.
    """
    wie_sicher = (
        "SICHER dieselbe Handlung" if t.get("sicherheit") == "sicher"
        else "unsicher – bitte selbst beurteilen"
    )
    kennung = f"Issue #{nummer}: " if nummer is not None else ""
    zeilen = [
        f'\n⚠ {kennung}Moegliche Dublette ({wie_sicher})',
        f'   Einschaetzung: {t["begruendung"]}',
        "",
        f'   NEU eingereicht  ({t["stufe"]} / {t["kategorie"]}):',
        f'     {neu.get("emoji", "")} {neu["titel"]}',
        f'     {neu["beschreibung"]}',
    ]
    if neu.get("tipp"):
        zeilen.append(f'     Tipp: {neu["tipp"]}')
    zeilen.append("")
    if alt is None:
        zeilen.append(f'   VORHANDEN: „{t["aehnlich_zu"]}" – im Bestand nicht gefunden.')
    else:
        zeilen += [
            "   VORHANDEN bereits:",
            f'     {alt.get("e", "")} {alt.get("t", "")}',
            f'     {alt.get("b", "")}',
        ]
        if alt.get("tip"):
            zeilen.append(f'     {alt["tip"]}')
    return "\n".join(zeilen)


def nachfragen(treffer: list, uebernehmen: list, bestand: dict, eingabe=input):
    """Legt jeden Verdacht vor und sammelt die Entscheidungen.

    Liefert `(ueberspringen, ablehnungen)`:
      ueberspringen — Issue-Nummern, die NICHT eingetragen werden
      ablehnungen   — Liste von (Nummer, Begruendung)

    Diese Funktion schreibt NICHTS auf GitHub. Sie sammelt nur. Ausgefuehrt wird
    erst nach dem erfolgreichen Schreiben in die Daten – sonst hinterliesse ein
    Abbruch geschlossene Issues bei ungeschriebenen Daten.
    """
    nach_nummer = {i["number"]: d for i, d in uebernehmen}
    ueberspringen, ablehnungen = [], []
    for nummer, t in treffer_je_issue(treffer, uebernehmen).items():
        neu = nach_nummer[nummer]
        alt = skill_im_bestand(bestand, t.get("aehnlich_zu"))
        print(gegenueberstellung(neu, alt, t, nummer))
        while True:
            try:
                wahl = eingabe(
                    "   [ü]bernehmen  [w]eiter (spaeter entscheiden)  "
                    "[a]blehnen (mit Begruendung)  ? "
                )
            except EOFError:
                # Kein Mensch am Bildschirm: nicht raten und nichts schreiben.
                print("   Keine Eingabe moeglich – wird uebersprungen.")
                ueberspringen.append(nummer)
                break
            wahl = wahl.strip().lower()
            if wahl in ("ü", "u", "ue"):
                break
            if wahl == "w":
                ueberspringen.append(nummer)
                break
            if wahl == "a":
                grund = begruendung_erfragen(eingabe)
                if grund is None:
                    # Abbruch waehrend der Begruendung: nicht ablehnen, nur
                    # ueberspringen. Eine Ablehnung ohne Begruendung waere fuer
                    # die einreichende Person wertlos.
                    ueberspringen.append(nummer)
                    break
                ueberspringen.append(nummer)
                ablehnungen.append((nummer, grund))
                break
            print("   Bitte ü, w oder a eingeben.")
    return ueberspringen, ablehnungen


def begruendung_erfragen(eingabe=input):
    """Fragt nach einer Begruendung. Liefert None, wenn keine kommt.

    Der Text wird als Kommentar im Issue veroeffentlicht und ist fuer die
    einreichende Person ueber ihren Statuslink sichtbar. Deshalb wird nicht
    stillschweigend eine leere Begruendung akzeptiert.
    """
    print("   Die Begruendung erscheint im Issue und ist fuer die einreichende")
    print("   Person sichtbar. Bitte kurz und freundlich.")
    while True:
        try:
            grund = eingabe("   Begruendung: ")
        except EOFError:
            return None
        grund = grund.strip()
        if grund:
            return grund
        print("   Bitte eine kurze Begruendung eingeben (oder Strg+C zum Abbrechen).")


LINK_HINWEIS = (
    "   Diese Ablehnung kann es eigentlich nicht geben: Der Worker prueft\n"
    "   dieselbe Regel und hat den Link durchgelassen. Zwei Ursachen kommen\n"
    "   in Frage:\n"
    "     • worker/validate.js ist nicht mehr auf dem Stand von build.py.\n"
    "       Von Hand nachzuziehen sind dort VERKUERZER, LINK_MAX_LAENGE und\n"
    "       MAX_LINKS. Wahrscheinlich, wenn es mehrere Vorschlaege trifft.\n"
    "     • Das Issue ist aelter als eine Verschaerfung der Regel. Dann ist\n"
    "       die Ablehnung richtig und betrifft nur diesen Vorschlag."
)


def automatische_faelle_klaeren(faelle: list, eingabe=input) -> list:
    """Legt jeden aussortierten Vorschlag vor und sammelt die Entscheidung.

    Liefert `[(Nummer, Aktion, Text), …]` mit Aktion "ablehnen" (Kommentar,
    Label `abgelehnt`, schliessen) oder "kommentieren" (Kommentar, Issue
    bleibt offen). Wer weitergeht, taucht gar nicht auf.

    KEIN Vorschlag wird allein aufgrund einer Codepruefung abgelehnt: Der
    Code sortiert nur aus und schlaegt eine Begruendung vor, entschieden wird
    hier - ueber das Ob UND den Wortlaut. Der technische Grund taugt selten
    als Rueckmeldung an eine fremde Person.

    Diese Funktion schreibt NICHTS auf GitHub. Sie sammelt nur, genau wie
    nachfragen(). Ausgefuehrt wird erst nach dem erfolgreichen Schreiben in
    die Daten - sonst hinterliesse ein Abbruch geschlossene Issues bei
    ungeschriebenen Daten.
    """
    entscheidungen = []
    if not faelle:
        return entscheidungen
    print("\nDiese Vorschlaege konnten nicht uebernommen werden. Du entscheidest,")
    print("was mit ihnen geschieht. Ein Kommentar ist fuer die einreichende")
    print("Person ueber ihren Statuslink sichtbar.")
    for issue, grund in faelle:
        vorschlag = f"Nicht uebernommen: {grund}"
        print(f'\n   Issue #{issue["number"]} „{issue["title"]}"')
        print(f"   Grund: {grund}")
        if grund.startswith(LINK_ABLEHNUNG):
            print(LINK_HINWEIS)
        try:
            wahl = eingabe(
                "   [a]blehnen und schliessen  [k]ommentieren, offen lassen  "
                "[w]eiter  ? "
            )
        except EOFError:
            print("   Keine Eingabe moeglich – es wird nichts entschieden.")
            return entscheidungen
        wahl = wahl.strip().lower()
        if wahl in ("a", "ablehnen"):
            aktion = "ablehnen"
        elif wahl in ("k", "kommentieren"):
            aktion = "kommentieren"
        else:
            # Alles andere heisst weiter: Der Vorschlag bleibt offen und der
            # naechste Lauf legt ihn wieder vor. Eine unklare Eingabe darf
            # niemals als Ablehnung durchgehen.
            continue
        print(f"   Vorgeschlagener Text: {vorschlag}")
        try:
            text = eingabe("   Anderer Wortlaut (Enter übernimmt den Vorschlag): ")
        except EOFError:
            print("   Keine Eingabe moeglich – es wird nichts entschieden.")
            return entscheidungen
        entscheidungen.append((issue["number"], aktion, text.strip() or vorschlag))
    return entscheidungen


def main():
    alle_offenen = hole_issues()
    issues = [i for i in alle_offenen if hat_label(i, LABEL)]
    if not issues:
        print("Keine freigegebenen Vorschläge offen. Nichts zu tun.")
        if alle_offenen:
            print(f"({len(alle_offenen)} Vorschlaege warten noch auf deine Freigabe.)")
        return

    bestand = lade_datenstand()

    uebernehmen, uebersprungen, abgelehnt = [], [], []
    for issue in issues:
        # Herkunft zuerst: das Repo ist oeffentlich, jede Person mit GitHub-Konto
        # kann dort ein Issue eroeffnen – solche Rumpfe hat nie jemand geprueft.
        konto = (issue.get("author") or {}).get("login", "")
        if konto != BOT:
            abgelehnt.append(
                (issue, f"stammt von '{konto or 'unbekannt'}', nicht vom Formular")
            )
            continue
        daten = parse_body(issue.get("body", ""))
        if daten is None or daten.get("art") not in ("neu", "aenderung"):
            uebersprungen.append(issue)
            continue
        # Erst pruefen, dann schreiben: ein Abbruch nach dem Speichern wuerde
        # beim naechsten Lauf Dubletten erzeugen (Daten geschrieben, Issue offen).
        grund = pruefe_eintrag(daten, bestand)
        if grund:
            abgelehnt.append((issue, grund))
            continue
        uebernehmen.append((issue, bereinigt(daten)))

    aenderungen = [d for _, d in uebernehmen if d.get("art") == "aenderung"]
    neue = [d for _, d in uebernehmen if d.get("art") != "aenderung"]

    # Optionale Duplikatpruefung. Ohne Schluessel entfaellt sie kommentarlos;
    # scheitert sie, laeuft die Uebernahme unveraendert weiter. Geprueft werden
    # nur neue Skills – eine Aenderung zeigt schon ueber Stufe/Kategorie/Titel
    # auf einen bestimmten vorhandenen Skill, "aehnelt einem vorhandenen Skill"
    # ist dort keine sinnvolle Frage.
    #
    # `raus` und `ablehnungen` werden HIER (ausserhalb des folgenden if) auf
    # leer gesetzt, nicht erst darin: weiter unten, nach dem Schreiben in die
    # Daten, wird `raus` gebraucht, um die automatischen Ablehnungen von den
    # gerade erst beim Nachfragen beantworteten zu trennen. Ohne diese Faelle
    # gaebe es unten ein UnboundLocalError, sobald kein Schluessel hinterlegt
    # ist oder kein neuer Skill dabei ist – also im ganz gewoehnlichen Fall
    # ohne Duplikatpruefung. (UnboundLocalError, nicht NameError: die
    # Zuweisung im `if`-Block macht den Namen fuer den ganzen Funktionskoerper
    # lokal – ohne diese Vorbelegung waere er bekannt, aber noch nicht
    # gesetzt.)
    raus, gruende, ablehnungen = [], {}, []
    schluessel = duplikat.schluessel_finden(ROOT)
    if schluessel and neue:
        print("\nPruefe die neuen Vorschlaege auf Dubletten …")
        # Vor dem try festgelegt: Platzt es mitten im Block, gilt das, was bis
        # dahin feststand. `raus` wird deshalb ZUERST gefuellt (die Antwort des
        # Menschen darf eine spaetere Panne nicht wieder aufheben), die
        # Begruendungen danach.
        try:
            client = duplikat.client_bauen(schluessel)
            treffer = duplikat.pruefe_duplikate(neue, bestand, client)
            # Das VERARBEITEN der Antwort steht mit im try, nicht nur ihr
            # Beschaffen. Genau das war die dritte Bruchstelle derselben
            # Fehlerklasse: `nachfragen()` lag dahinter im Freien, und ein
            # unbrauchbarer Treffer riss mit `TypeError: unhashable type` den
            # ganzen Uebernahmelauf mit. Die Pruefung ist eine Zutat, keine
            # Voraussetzung – aus diesem Block darf nichts entkommen.
            raus, ablehnungen = nachfragen(treffer, uebernehmen, bestand)
            gruende = {
                nummer: (
                    f'aehnelt vorhandenem Skill „{t["aehnlich_zu"]}" – beim '
                    f"Nachfragen uebersprungen"
                )
                for nummer, t in treffer_je_issue(treffer, uebernehmen).items()
            }
        except Exception as fehler:
            # client_bauen() wird HIER aufgerufen, nicht als Argument innerhalb
            # des Aufrufs von pruefe_duplikate() (das war der Fehler): dessen
            # eigene Absicherung (siehe duplikat.py) greift nur INNERHALB ihres
            # eigenen try-Blocks, also erst NACHDEM der Client schon fertig
            # gebaut ist. Scheitert schon der Bau (ungueltiger Schluessel,
            # fehlendes Paket `anthropic`, …), liegt das ausserhalb dieser
            # Absicherung. Ohne dieses eigene Sicherheitsnetz wuerde main()
            # abstuerzen, obwohl die Pruefung nur eine Zutat ist und der Rest
            # der Uebernahme normal weiterlaufen soll. Nur der Typname erscheint
            # in der Meldung, nie str(fehler) – dieselbe Begruendung wie in
            # duplikat.pruefe_duplikate: eine Fehlermeldung koennte den
            # Schluessel mitfuehren.
            print(
                f"\n⚠ Die Duplikatpruefung wurde uebersprungen: {type(fehler).__name__}.\n"
                "   Die Uebernahme laeuft normal weiter – sie haengt nicht daran."
            )
        # Ab hier nur noch Umsortieren – reine Listenarbeit, die nicht platzen
        # kann. Alles Fehleranfaellige liegt oben im try.
        if raus:
            # In `abgelehnt` statt in `uebersprungen` einsortiert: `uebersprungen`
            # druckt weiter unten woertlich "kein lesbarer Vorschlagsblock oder
            # andere Art" – das waere hier schlicht falsch. `abgelehnt` druckt den
            # mitgegebenen Grund und den ohnehin passenden Hinweis, dass das Label
            # `freigegeben` stehen bleiben kann und der naechste Lauf es erneut
            # anbietet.
            for issue, _ in uebernehmen:
                if issue["number"] not in raus:
                    continue
                # Der Rueckfall greift, wenn die Begruendungen oben nicht mehr
                # zustande kamen: Die Antwort des Menschen gilt trotzdem.
                abgelehnt.append((issue, gruende.get(
                    issue["number"],
                    "beim Nachfragen zur Duplikatpruefung uebersprungen",
                )))
            uebernehmen = [(i, d) for i, d in uebernehmen if i["number"] not in raus]
            aenderungen = [d for _, d in uebernehmen if d.get("art") == "aenderung"]
            neue = [d for _, d in uebernehmen if d.get("art") != "aenderung"]

    # Ein einziger Schreibvorgang fuer den ganzen Lauf: er gelingt ganz oder gar
    # nicht. Bricht er ab, sind die Daten unveraendert und kein Issue
    # geschlossen – der Lauf laesst sich gefahrlos wiederholen.
    try:
        anzahl = in_daten_uebernehmen(DATEN, aenderungen, neue)
    except SkillNichtGefunden as fehler:
        raise SystemExit(
            f"❌ Eine Aenderung liess sich nicht zuordnen: {fehler}\n\n"
            f"   Meist fehlt nur ein Zwischenschritt: Wurden die Daten von Hand\n"
            f"   geaendert, ohne danach build.bat zu starten, sucht das Programm\n"
            f"   noch nach dem alten Titel. Dann zuerst build.bat doppelklicken\n"
            f"   und vorschlaege.bat noch einmal starten.\n\n"
            f"   Steht der Skill gar nicht mehr in der Liste, wurde er inzwischen\n"
            f"   umbenannt oder entfernt: dann dem betroffenen Issue das Label\n"
            f"   `freigegeben` wegnehmen.\n\n"
            f"   Es wurde nichts veraendert – alle Vorschlaege bleiben freigegeben."
        )
    except SkillMehrdeutig as fehler:
        raise SystemExit(
            f"❌ Eine Aenderung passt auf mehrere Skills: {fehler}\n\n"
            f"   Derselbe Titel steht mehrfach in derselben Stufe und Kategorie.\n"
            f"   Welcher Skill gemeint ist, kann das Programm nicht wissen. Bitte\n"
            f"   einen der Titel aendern (oder den doppelten Skill loeschen) und\n"
            f"   vorschlaege.bat noch einmal starten.\n\n"
            f"   Es wurde nichts veraendert – alle Vorschlaege bleiben freigegeben."
        )

    nicht_geschlossen = []
    geschlossen = set()

    def erfolg_melden():
        """Die Erfolgszeile – gebraucht auf zwei Wegen (regulaerer Abschluss und
        Abbruch nach dem Schreiben), darum nur einmal formuliert."""
        if anzahl:
            wort = "Vorschlag" if anzahl == 1 else "Vorschläge"
            print(f"\n✅ {anzahl} {wort} in daten/skills/ übernommen.")

    # Ab hier steht die Uebernahme in den Daten. ALLES, was danach kommt und
    # abbrechen kann, gehoert in diesen einen try-Block: das Schliessen, die
    # Ablehnungen und die Rueckfrage zu den automatisch aussortierten Faellen
    # (die ein interaktives input() enthaelt – Strg+C ist dort jederzeit
    # moeglich, und die Begruendungs-Rueckfrage bringt es dem Menschen sogar
    # ausdruecklich bei). Schlaegt hier irgendetwas durch, muessen Erfolgszeile
    # und Warnung trotzdem erscheinen: sonst endet der Lauf im rohen Traceback,
    # niemand erfaehrt, dass die Daten bereits geschrieben sind und Issues offen
    # sind – und der naechste Lauf traegt dieselben Skills ein zweites Mal ein.
    # Bewusst EIN gemeinsamer Block statt zweier gleichlautender Wachposten:
    # ein zweiter waere eine Kopie, die beim naechsten Umbau auseinanderlaeuft.
    try:
        for issue, daten in uebernehmen:
            kennung = "~" if daten.get("art") == "aenderung" else "+"
            print(f"  {kennung} {daten['stufe']} / {daten['kategorie']}: {daten['titel']}")
            try:
                issue_schliessen(issue["number"])
                geschlossen.add(issue["number"])
            except subprocess.CalledProcessError:
                nicht_geschlossen.append(issue["number"])

        # Ab hier weitere GitHub-Schreibvorgaenge – wie das Schliessen oben
        # duerfen auch sie erst NACH dem erfolgreichen Schreiben in die Daten
        # passieren. Ein einzelner Fehlschlag bricht den Lauf nicht ab: die
        # Uebernahme steht schon in den Daten, ein Absturz hinterliesse nur
        # einen halben Zustand auf GitHub, den niemand einordnen koennte.
        # Stattdessen wird gemeldet, was von Hand nachzuholen ist – genau wie
        # beim Schliessen oben.
        # `erledigt_durch_ablehnen` merkt sich, welche Issues hier tatsaechlich
        # geschlossen wurden: die spaetere "bleibt offen"-Ausgabe (weiter unten,
        # `for issue, grund in abgelehnt_offen`) darf fuer genau diese Nummern
        # nicht mehr erscheinen – sonst behauptet das Programm im selben Lauf
        # zweimal etwas Gegenteiliges ueber denselben Vorgang.
        erledigt_durch_ablehnen = set()
        for nummer, grund in ablehnungen:
            if ablehnung_ausfuehren(nummer, grund):
                erledigt_durch_ablehnen.add(nummer)

        # `abgelehnt` enthaelt NICHT nur die automatisch aussortierten
        # Vorschlaege (falscher Absender, gescheiterte Pruefung): weiter oben
        # landen dort auch die beim Nachfragen zur Duplikatpruefung
        # uebersprungenen Issues – sowohl das „weiter, spaeter entscheiden" als
        # auch das „ablehnen" (Letzteres ist gerade eben ueber die Schleife oben
        # abgearbeitet worden). Fuer all diese Faelle hat der Mensch die Frage
        # schon beantwortet. Wuerde die ganze Liste an
        # automatische_faelle_klaeren() gehen, bekaeme er fuer genau diese
        # Issues eine ZWEITE Rueckfrage. `raus` traegt exakt die Issue-Nummern,
        # die aus der Rueckfrage stammen – deshalb hier NICHT vereinfachen zu
        # "ganz abgelehnt uebergeben".
        aus_rueckfrage = {n for n in raus}
        automatisch = [(i, g) for i, g in abgelehnt if i["number"] not in aus_rueckfrage]
        for nummer, aktion, text in automatische_faelle_klaeren(automatisch):
            if aktion == "ablehnen":
                if ablehnung_ausfuehren(nummer, text):
                    erledigt_durch_ablehnen.add(nummer)
                continue
            try:
                issue_kommentieren(nummer, text)
            except subprocess.CalledProcessError:
                print(
                    f"⚠ Der Kommentar zu Issue #{nummer} konnte nicht geschrieben werden.\n"
                    f"   Nicht weiter schlimm: das Issue bleibt ohnehin offen und wird\n"
                    f"   beim naechsten Lauf erneut angeboten – dann kannst du es noch\n"
                    f"   einmal versuchen."
                )
    except BaseException:
        erfolg_melden()
        warne_offene_issues(
            [i["number"] for i, _ in uebernehmen if i["number"] not in geschlossen]
        )
        raise

    erfolg_melden()
    warne_offene_issues(nicht_geschlossen)

    for issue in uebersprungen:
        print(
            f'⚠ Issue #{issue["number"]} „{issue["title"]}" übersprungen '
            f'(kein lesbarer Vorschlagsblock oder andere Art) – bleibt offen.'
        )

    # Wer gerade eben ueber issue_ablehnen() erfolgreich geschlossen wurde,
    # darf hier nicht nochmal als "bleibt offen" auftauchen – das waere eine
    # falsche Aussage ueber einen Vorgang, den der Lauf selbst schon erledigt
    # hat (siehe erledigt_durch_ablehnen oben). Alle anderen Faelle in
    # `abgelehnt` (automatisch aussortiert, oder beim Nachfragen mit „weiter"
    # zurueckgestellt) sind tatsaechlich noch offen.
    abgelehnt_offen = [(i, g) for i, g in abgelehnt if i["number"] not in erledigt_durch_ablehnen]

    for issue, grund in abgelehnt_offen:
        print(
            f'⚠ Issue #{issue["number"]} „{issue["title"]}" nicht übernommen: '
            f"{grund} – bleibt offen."
        )

    if uebersprungen or abgelehnt_offen:
        print(
            f"\n   Was tun? Diese Issues auf github.com/{REPO}/issues anschauen.\n"
            f"   Taugt ein Vorschlag nichts, gib ihm das Label `abgelehnt` mit\n"
            f"   einer kurzen Begruendung als Kommentar und schliesse ihn. Soll er\n"
            f"   doch hinein: Meist genuegt es, den oben genannten Punkt zu beheben\n"
            f"   (z. B. die Kategorie in daten/stufen.yaml anlegen) und\n"
            f"   vorschlaege.bat noch einmal zu starten – bei einer wegen einer\n"
            f"   moeglichen Dublette uebersprungenen Vorschlag genuegt es, beim\n"
            f"   naechsten Lauf einfach anders zu antworten. Das Label\n"
            f"   `freigegeben` kann in jedem Fall stehen bleiben."
        )

    if anzahl:
        print("\nSkillsliste wird neu gebaut …\n")
        ergebnis = subprocess.run([sys.executable, str(BUILD)], check=False)
        if ergebnis.returncode != 0:
            print(
                "\n⚠ ACHTUNG: Der Neubau der Skillsliste ist gescheitert.\n"
                "   Was zu korrigieren ist, steht in der Meldung weiter oben.\n"
                "   Die Vorschlaege stehen bereits in daten/skills/ – nach der\n"
                "   Korrektur genuegt ein Doppelklick auf build.bat, ein erneuter\n"
                "   Lauf von vorschlaege.bat ist nicht noetig."
            )
            return
        print(
            "\nJetzt anschauen: docs/skillsliste.html\n"
            "Wenn es passt:  git add -A && git commit -m \"Neue Skills übernommen\" && git push"
        )


if __name__ == "__main__":
    main()
