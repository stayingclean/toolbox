import base64
import json
import re

import pytest

import build

SKILLS_HEADER = ["Stufe", "Kategorie", "Emoji", "Titel", "Beschreibung", "Tipp"]
SKILLS_ROW = ["Hoch", "Ablenkung", "🎧", "Musik hören", "Ein Lied auflegen", "Kopfhörer"]


def js_funktion(quelltext: str, name: str) -> str:
    """Schneidet eine JavaScript-Funktion über passende Klammerzählung heraus.

    Verlässlicher als ein Regex, der am nächsten `}` am Zeilenanfang abbricht:
    das hinge an der Einrückung. Geschweifte Klammern in Zeichenketten oder
    Kommentaren zählt diese einfache Zählung allerdings mit — für die geprüften
    Funktionen kommen dort keine vor.
    """
    start = quelltext.index(f"function {name}(")
    tiefe = 0
    for i in range(quelltext.index("{", start), len(quelltext)):
        if quelltext[i] == "{":
            tiefe += 1
        elif quelltext[i] == "}":
            tiefe -= 1
            if tiefe == 0:
                return quelltext[start : i + 1]
    raise AssertionError(f"Funktion {name} wird nicht geschlossen")


def ohne_umbrueche(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def test_von_wird_gelesen_wenn_spalte_vorhanden(datenordner, monkeypatch):
    pfad = datenordner(SKILLS_HEADER + ["Von"], [SKILLS_ROW + ["Max"]])
    monkeypatch.setattr(build, "DATEN", pfad)
    daten = build.load_data()
    assert daten["hoch"]["kategorien"][0]["skills"][0]["von"] == "Max"


def test_von_ist_leer_wenn_spalte_fehlt(datenordner, monkeypatch):
    pfad = datenordner(SKILLS_HEADER, [SKILLS_ROW])
    monkeypatch.setattr(build, "DATEN", pfad)
    daten = build.load_data()
    assert daten["hoch"]["kategorien"][0]["skills"][0]["von"] == ""


def test_pflichtfeld_fehlt_bricht_ab(datenordner, monkeypatch):
    pfad = datenordner(["Stufe", "Kategorie", "Emoji", "Titel"], [SKILLS_ROW[:4]])
    monkeypatch.setattr(build, "DATEN", pfad)
    with pytest.raises(build.BuildError) as fehler:
        build.load_data()
    meldung = str(fehler.value)
    assert "'beschreibung' darf nicht leer sein" in meldung
    # Die Meldung nennt die Datei, sonst sucht man in 116 Dateien.
    assert "skills/musik-hoeren.yaml" in meldung


def test_vorlage_enthaelt_namenszeile():
    vorlage = build.TEMPLATE.read_bytes().decode("utf-8-sig")
    assert 'id="m-von"' in vorlage
    assert "modal-von" in vorlage

    # Nicht nur "s.von"/"s.erg" irgendwo suchen (koennte ein Kommentar sein),
    # sondern den zusammenhaengenden Anzeige-Block aus openModal pruefen: er
    # muss die Namenszeile bei vorhandenem "von" und/oder "erg" zusammensetzen
    # UND bei beiden fehlend wieder verstecken/leeren (sonst bliebe der Name
    # eines fruehreren Skills stehen).
    treffer = re.search(r"var teile=\[\];.*?else\s*\{.*?\}", vorlage, re.DOTALL)
    assert treffer, "Anzeige-Block fuer s.von/s.erg in openModal nicht gefunden"
    block = re.sub(r"\s+", " ", treffer.group(0)).strip()
    assert block == (
        "var teile=[]; if(s.von){ teile.push('Vorgeschlagen von '+s.von); } "
        "if(s.erg){ teile.push('Ergänzt von '+s.erg); } "
        "if(teile.length){ mVon.textContent=teile.join(' · '); mVon.hidden=false; } "
        "else { mVon.textContent=''; mVon.hidden=true; }"
    )


def test_daten_json_wird_geschrieben(datenordner, monkeypatch, tmp_path):
    pfad = datenordner(SKILLS_HEADER + ["Von"], [SKILLS_ROW + ["Max"]])
    ziel = tmp_path / "skills-daten.json"
    monkeypatch.setattr(build, "DATEN", pfad)
    monkeypatch.setattr(build, "DATEN_JSON", ziel)

    build.write_daten_json(build.load_data())

    roh = ziel.read_bytes()
    assert not roh.startswith(b"\xef\xbb\xbf"), "JSON darf kein BOM haben"
    daten = json.loads(roh.decode("utf-8"))
    assert set(daten) == {"hoch", "mittel", "tief"}
    skill = daten["hoch"]["kategorien"][0]["skills"][0]
    assert skill["t"] == "Musik hören"
    assert skill["von"] == "Max"


def test_vorschlagsseite_wird_erzeugt(datenordner, monkeypatch, tmp_path):
    pfad = datenordner(SKILLS_HEADER + ["Von"], [SKILLS_ROW + ["Max"]])
    ziel = tmp_path / "skill-vorschlagen.html"
    monkeypatch.setattr(build, "DATEN", pfad)
    monkeypatch.setattr(build, "OUTPUT_VORSCHLAG", ziel)

    build.render_vorschlag(build.load_data())

    roh = ziel.read_bytes()
    assert roh.startswith(b"\xef\xbb\xbf")
    html = roh.decode("utf-8-sig")
    assert "var DATEN = {" in html
    assert "Ablenkung" in html
    assert "/*__BUILD_DATA__*/" not in html


def test_script_block_kann_nicht_verlassen_werden(datenordner, monkeypatch, tmp_path):
    """Ein </script> im Freitext darf das Skriptelement nicht beenden."""
    gift = "</script><script>alert(1)</script>"
    zeile = SKILLS_ROW[:4] + [gift, "Kopfhörer"]
    pfad = datenordner(SKILLS_HEADER, [zeile])
    ziel = tmp_path / "skillsliste.html"
    monkeypatch.setattr(build, "DATEN", pfad)
    monkeypatch.setattr(build, "OUTPUT", ziel)

    build.render(build.load_data(), {})

    html = ziel.read_bytes().decode("utf-8-sig")
    assert gift not in html, "die Zeichenfolge darf nicht wörtlich im Erzeugnis stehen"
    assert "\\u003c/script\\u003e" in html
    assert "<script>alert(1)" not in html

    # Der Wert selbst bleibt unverändert – der Browser (bzw. json.loads) setzt
    # die Escapes beim Parsen zurück.
    # Die Datenzeile ist eine einzige Zeile: bis zum Zeilenende lesen, ohne ";".
    roh = html.split("var DATA = ", 1)[1].split("\n", 1)[0].rstrip().rstrip(";")
    wieder = json.loads(roh)
    assert wieder["hoch"]["kategorien"][0]["skills"][0]["b"] == gift


def test_daten_json_endet_mit_zeilenumbruch(datenordner, monkeypatch, tmp_path):
    """Feste Zeilenenden, sonst gibt es plattformabhängige Scheinunterschiede."""
    pfad = datenordner(SKILLS_HEADER, [SKILLS_ROW])
    ziel = tmp_path / "skills-daten.json"
    monkeypatch.setattr(build, "DATEN", pfad)
    monkeypatch.setattr(build, "DATEN_JSON", ziel)

    build.write_daten_json(build.load_data())

    roh = ziel.read_bytes()
    assert roh.endswith(b"\n")
    assert b"\r\n" not in roh


def test_vorschlagsvorlage_hat_pflichtbestandteile():
    vorlage = build.TEMPLATE_VORSCHLAG.read_bytes().decode("utf-8-sig")
    for baustein in ['name="falle"', "cf-turnstile", "footer-credit", "WORKER_URL"]:
        assert baustein in vorlage, baustein


def test_vorschlagsvorlage_hat_keine_platzhalter_mehr():
    """Fängt ab, dass die Seite mit unersetzter Worker-Adresse veröffentlicht wird."""
    vorlage = build.TEMPLATE_VORSCHLAG.read_bytes().decode("utf-8-sig")
    for platzhalter in ("WORKER_URL_HIER_EINSETZEN", "TURNSTILE_SITEKEY_HIER_EINSETZEN"):
        assert platzhalter not in vorlage, platzhalter
    assert "https://" in vorlage.split('var WORKER_URL = "')[1][:60]


def test_vorschlagsvorlage_setzt_die_turnstile_aktion():
    """Ohne data-action lehnt der Worker jede Einreichung ab."""
    vorlage = build.TEMPLATE_VORSCHLAG.read_bytes().decode("utf-8-sig")
    assert 'data-action="skill-vorschlag"' in vorlage


def test_vorschlagsvorlage_emojifeld_hat_kein_maxlength_und_bietet_auswahl():
    """maxlength="2" zaehlt UTF-16-Einheiten und blockiert zusammengesetzte
    Emoji (z. B. 🧘‍♀️) stumm. Stattdessen muss die Vorlage eine eingebettete
    Emoji-Auswahl anbieten (kein Nachladen, keine fremde Bibliothek)."""
    vorlage = build.TEMPLATE_VORSCHLAG.read_bytes().decode("utf-8-sig")
    emoji_feld = re.search(r'<input[^>]*id="emoji"[^>]*>', vorlage)
    assert emoji_feld, "Emoji-Eingabefeld nicht gefunden"
    assert "maxlength" not in emoji_feld.group(0)
    assert "Intl.Segmenter" in vorlage
    assert "Schon verwendet" in vorlage


def test_vorschlagsvorlage_emoji_pruefung_hat_notbremse_und_rueckfallweg():
    """Die Client-Pruefung muss dieselbe 16-Codepunkt-Notbremse haben wie
    worker/validate.js – sonst weist der Worker eine sehr lange, aber als EIN
    Graphem zaehlende ZWJ-Kette ab, obwohl das Formular sie durchliess (die
    Person sieht dann eine unerklaerliche Meldung nach dem Absenden). Fehlt
    Intl.Segmenter (aeltere Firefox-Fassungen), darf das Absenden nicht mit
    einem unbehandelten Fehler abbrechen."""
    vorlage = build.TEMPLATE_VORSCHLAG.read_bytes().decode("utf-8-sig")
    assert "EMOJI_CODEPUNKT_GRENZE" in vorlage
    assert "typeof Intl.Segmenter" in vorlage
    assert "Array.from(wert).length" in vorlage


def test_vorschlagsvorlage_themengruppen_stehen_vor_schon_verwendet():
    """'Schon verwendet' kann viele Eintraege haben und darf die kuratierten
    Themengruppen darum nicht unter die Scroll-Kante schieben."""
    vorlage = build.TEMPLATE_VORSCHLAG.read_bytes().decode("utf-8-sig")
    erste_themengruppe = vorlage.index("Körper & Bewegung")
    schon_verwendet_literal = vorlage.index("'Schon verwendet'")
    assert erste_themengruppe < schon_verwendet_literal


def test_erg_wird_gelesen_wenn_spalte_vorhanden(datenordner, monkeypatch):
    pfad = datenordner(SKILLS_HEADER + ["Von", "Ergaenzt"], [SKILLS_ROW + ["Max", "Lea"]])
    monkeypatch.setattr(build, "DATEN", pfad)
    daten = build.load_data()
    skill = daten["hoch"]["kategorien"][0]["skills"][0]
    assert skill["von"] == "Max"
    assert skill["erg"] == "Lea"


def test_erg_ist_leer_wenn_spalte_fehlt(datenordner, monkeypatch):
    pfad = datenordner(SKILLS_HEADER, [SKILLS_ROW])
    monkeypatch.setattr(build, "DATEN", pfad)
    skill = build.load_data()["hoch"]["kategorien"][0]["skills"][0]
    assert skill["erg"] == ""


def test_vorlage_nennt_beide_beitragenden():
    vorlage = build.TEMPLATE.read_bytes().decode("utf-8-sig")
    assert 'id="m-von"' in vorlage
    assert "s.erg" in vorlage
    assert "Ergänzt von" in vorlage


def test_vorschlagsvorlage_hat_zwei_reiter():
    vorlage = build.TEMPLATE_VORSCHLAG.read_bytes().decode("utf-8-sig")
    assert 'id="reiter-neu"' in vorlage
    assert 'id="reiter-aenderung"' in vorlage
    assert 'role="tab"' in vorlage


def test_vorschlagsvorlage_sendet_die_aenderungsart():
    """Ohne art und original kann der Worker eine Aenderung nicht zuordnen."""
    vorlage = build.TEMPLATE_VORSCHLAG.read_bytes().decode("utf-8-sig")
    # Einfache Anführungszeichen: die Vorlage schreibt JavaScript durchgängig so.
    assert "art:'aenderung'" in vorlage
    assert "original:el('original').value" in vorlage

    # Der bestehende Weg bleibt unverändert. Nicht auf "art:" prüfen — das wäre
    # ein Teilwort und ginge an einem künftigen "start:" grundlos kaputt.
    # Stattdessen die Schlüssel des Zweigs vollständig festnageln.
    neuer_zweig = vorlage.split("} : {", 1)[1].split("})", 1)[0]
    assert re.findall(r"^\s*(\w+):", neuer_zweig, re.M) == [
        "stufe", "kategorie", "emoji", "titel", "beschreibung", "tipp",
        "von", "links", "falle", "turnstile",
    ]


def test_vorschlagsvorlage_bewahrt_den_entwurf_beim_reiterwechsel():
    """Ein schon getippter Text darf durch einen Blick in den anderen Reiter
    nicht verloren gehen — wer etwas Persönliches beschrieben hat, tippt es kein
    zweites Mal. Zugleich darf der vorausgefüllte Text einer Änderung NIE in den
    Entwurf für einen neuen Skill geraten, sonst wird ein bestehender Skill als
    neuer eingereicht. Beides hängt daran, dass gesichert wird, solange `modus`
    noch der alte ist."""
    vorlage = build.TEMPLATE_VORSCHLAG.read_bytes().decode("utf-8-sig")
    assert "var ENTWURF_FELDER=['emoji','titel','beschreibung','tipp','von'];" in vorlage

    rumpf = ohne_umbrueche(js_funktion(vorlage, "modusSetzen"))
    # Ein Klick auf den ohnehin aktiven Reiter (oder Pos1/Ende) darf gar nichts
    # anfassen — sonst füllt er den schon bearbeiteten Text neu vor.
    assert rumpf.index("if(neuerModus===modus){ return; }") < rumpf.index("entwurfSichern();")
    assert rumpf.index("entwurfSichern();") < rumpf.index("modus=neuerModus;")
    assert "felderSetzen(entwuerfe.neu);" in rumpf
    assert "value=''" not in rumpf, "beim Rückwechsel wird zurückgeschrieben, nicht geleert"


def test_vorschlagsvorlage_haelt_beide_entwuerfe_getrennt():
    """Beide Reiter haben einen Entwurf, und sie dürfen sich nicht vermischen.
    Zum Änderungs-Entwurf gehört die getroffene Skill-Auswahl dazu: wer
    'Scharfer Senf' gewählt und bearbeitet hat, muss beides zurückbekommen und
    nicht wieder den ersten Eintrag der Liste."""
    vorlage = build.TEMPLATE_VORSCHLAG.read_bytes().decode("utf-8-sig")
    assert "var entwuerfe={neu:null,aenderung:null};" in vorlage

    sichern = ohne_umbrueche(js_funktion(vorlage, "entwurfSichern"))
    # Unter dem gerade aktiven Modus ablegen, nie unter einem festen Schlüssel.
    assert "entwuerfe[modus]=e;" in sichern
    assert "if(modus==='aenderung'){ e.original=el('original').value; }" in sichern

    betreten = ohne_umbrueche(js_funktion(vorlage, "aenderungBetreten"))
    assert "el('original').value=e.original;" in betreten
    # Stufe/Kategorie können sich zwischendurch geändert haben: eine Auswahl,
    # die es nicht mehr gibt, darf nicht zurückgeschrieben werden.
    assert "skillsDerKategorie()" in betreten
    assert "entwuerfe.neu" not in betreten, "die beiden Puffer bleiben getrennt"


def test_vorschlagsvorlage_holt_den_namen_auch_beim_rueckfall_zurueck():
    """Gibt es den gemerkten Skill in der eingestellten Stufe/Kategorie nicht
    mehr, bleiben die Skillfelder frisch vorausgefüllt — der Name gehört aber der
    Person und nicht dem Skill. Käme er nur auf dem Normalweg zurück, stünde im
    Änderungs-Reiter plötzlich der Name aus dem Neu-Reiter, und abgeschickt würde
    ein Name, den die Person in diesem Reiter nie eingetragen hat."""
    vorlage = build.TEMPLATE_VORSCHLAG.read_bytes().decode("utf-8-sig")
    betreten = ohne_umbrueche(js_funktion(vorlage, "aenderungBetreten"))
    assert betreten.index("feldSetzen('von', e.von);") < betreten.index(
        "if(!vorhanden){ return; }"
    ), "der Name muss zurückkommen, bevor der Rückfall aussteigt"


def test_vorschlagsvorlage_reiterleiste_ist_vollstaendig_ausgezeichnet():
    """role=tab ohne zugehörigen tabpanel kündigt einem Screenreader einen
    Bereich an, den es nicht gibt. Und ohne Pfeiltasten samt rollendem tabindex
    ist eine Reiterleiste mit der Tastatur nicht wie erwartet bedienbar."""
    vorlage = build.TEMPLATE_VORSCHLAG.read_bytes().decode("utf-8-sig")
    assert 'role="tabpanel"' in vorlage
    assert 'aria-labelledby="reiter-neu"' in vorlage
    assert "el('formular').setAttribute('aria-labelledby'" in vorlage
    assert "el('reiter-neu').tabIndex=" in vorlage
    assert "el('reiter-aenderung').tabIndex=" in vorlage
    assert "ArrowLeft" in vorlage and "ArrowRight" in vorlage

    # Nach dem Absenden verschwindet das Formular. Bleibt die Leiste stehen,
    # zeigen zwei Reiter auf einen unsichtbaren Bereich und tun sichtbar nichts.
    assert "el('reiterleiste').hidden=true;" in vorlage
    # display:flex schlägt das [hidden] des Browsers — ohne diese Regel bliebe
    # die Leiste trotz hidden sichtbar.
    assert ".reiter[hidden]{display:none}" in vorlage


def test_skills_werden_innerhalb_der_kategorie_alphabetisch_sortiert(datenordner, monkeypatch):
    """Damit die Liste unabhaengig von den Dateinamen gleich aussieht."""
    pfad = datenordner(
        SKILLS_HEADER,
        [
            ["Hoch", "Ablenkung", "🎧", "Zitrone", "Sauer.", ""],
            ["Hoch", "Ablenkung", "🎵", "Ammoniak", "Scharf.", ""],
            ["Hoch", "Ablenkung", "🌶️", "Musik hören", "Laut.", ""],
        ],
    )
    monkeypatch.setattr(build, "DATEN", pfad)
    daten = build.load_data()
    titel = [s["t"] for s in daten["hoch"]["kategorien"][0]["skills"]]
    assert titel == ["Ammoniak", "Musik hören", "Zitrone"]


def test_umlaute_sortieren_wie_im_woerterbuch(datenordner, monkeypatch):
    """Ohne Sonderbehandlung stuende 'Duftoele' hinter 'Duftzone' – das oe liegt
    im Zeichensatz hinter dem z."""
    pfad = datenordner(
        SKILLS_HEADER,
        [
            ["Hoch", "Ablenkung", "🎧", "Duftzone", "Text.", ""],
            ["Hoch", "Ablenkung", "🎵", "Duftöle", "Text.", ""],
            ["Hoch", "Ablenkung", "🌶️", "Duftbaum", "Text.", ""],
        ],
    )
    monkeypatch.setattr(build, "DATEN", pfad)
    daten = build.load_data()
    titel = [s["t"] for s in daten["hoch"]["kategorien"][0]["skills"]]
    assert titel == ["Duftbaum", "Duftöle", "Duftzone"]


def test_sortierung_haengt_nicht_an_der_zeilenfolge(datenordner, monkeypatch):
    """Dieselben Skills in umgekehrter Zeilenfolge ergeben dieselbe Liste."""
    zeilen = [
        ["Hoch", "Ablenkung", "🎧", "Aal", "Text.", ""],
        ["Hoch", "Ablenkung", "🎵", "Ärger", "Text.", ""],
        ["Hoch", "Ablenkung", "🌶️", "Aber", "Text.", ""],
    ]
    monkeypatch.setattr(build, "DATEN", datenordner(SKILLS_HEADER, zeilen))
    vorwaerts = [s["t"] for s in build.load_data()["hoch"]["kategorien"][0]["skills"]]
    monkeypatch.setattr(build, "DATEN", datenordner(SKILLS_HEADER, list(reversed(zeilen))))
    rueckwaerts = [s["t"] for s in build.load_data()["hoch"]["kategorien"][0]["skills"]]
    assert vorwaerts == rueckwaerts
    assert vorwaerts == ["Aal", "Aber", "Ärger"]


def test_kategorien_behalten_ihre_reihenfolge(datenordner, monkeypatch):
    """Sortiert wird NUR innerhalb einer Kategorie – die Gruppierung bleibt."""
    pfad = datenordner(
        SKILLS_HEADER,
        [
            ["Hoch", "Ablenkung", "🎧", "Zitrone", "Text.", ""],
            ["Hoch", "Anti-Craving", "🎵", "Ammoniak", "Text.", ""],
        ],
        kategorien_rows=[["Hoch", "Ablenkung", "🎧"], ["Hoch", "Anti-Craving", "🌶️"]],
    )
    monkeypatch.setattr(build, "DATEN", pfad)
    kategorien = build.load_data()["hoch"]["kategorien"]
    assert [k["label"] for k in kategorien] == ["Ablenkung", "Anti-Craving"]
    assert [s["t"] for s in kategorien[0]["skills"]] == ["Zitrone"]


LINK_HEADER = SKILLS_HEADER + ["Link1", "Link2", "Link3"]


def erste_skills(daten):
    return daten["hoch"]["kategorien"][0]["skills"][0]


def test_links_werden_gelesen(datenordner, monkeypatch):
    pfad = datenordner(LINK_HEADER, [SKILLS_ROW + ["https://www.skillsbox.ch/p/1", "", ""]])
    monkeypatch.setattr(build, "DATEN", pfad)
    assert erste_skills(build.load_data())["links"] == [
        {"u": "https://www.skillsbox.ch/p/1", "t": ""}
    ]


def test_links_sind_leer_ohne_links(datenordner, monkeypatch):
    pfad = datenordner(SKILLS_HEADER, [SKILLS_ROW])
    monkeypatch.setattr(build, "DATEN", pfad)
    assert erste_skills(build.load_data())["links"] == []


def test_doppelte_url_faellt_weg(datenordner, monkeypatch):
    pfad = datenordner(LINK_HEADER, [SKILLS_ROW + ["https://a.ch/x", "https://a.ch/x", ""]])
    monkeypatch.setattr(build, "DATEN", pfad)
    assert erste_skills(build.load_data())["links"] == [{"u": "https://a.ch/x", "t": ""}]


@pytest.mark.parametrize(
    "url, teil",
    [
        ("http://a.ch/x", "https://"),
        ("https://bit.ly/abc", "Linkverkürzer"),
        ("https://192.168.0.1/x", "IP-Adresse"),
        ("https://a.ch:8080/x", "Portnummer"),
        ("https://wer:was@a.ch/x", "Benutzerangabe"),
        ("https://ohnepunkt/x", "Hostnamen"),
        ("https://a.ch/<script>", "Klammern"),
        ("ftp://a.ch/x", "https://"),
    ],
)
def test_ungueltiger_link_bricht_ab(datenordner, monkeypatch, url, teil):
    pfad = datenordner(LINK_HEADER, [SKILLS_ROW + [url, "", ""]])
    monkeypatch.setattr(build, "DATEN", pfad)
    with pytest.raises(build.BuildError) as fehler:
        build.load_data()
    meldung = str(fehler.value)
    assert teil in meldung
    # Die Meldung muss Datei UND Link nennen, sonst sucht man lange.
    assert "skills/musik-hoeren.yaml, Link 1" in meldung


def test_zu_langer_link_bricht_ab(datenordner, monkeypatch):
    lang = "https://a.ch/" + "x" * 300
    pfad = datenordner(LINK_HEADER, [SKILLS_ROW + [lang, "", ""]])
    monkeypatch.setattr(build, "DATEN", pfad)
    with pytest.raises(build.BuildError) as fehler:
        build.load_data()
    assert "zu lang" in str(fehler.value).lower()


def test_links_stehen_in_der_json(datenordner, monkeypatch, tmp_path):
    pfad = datenordner(LINK_HEADER, [SKILLS_ROW + ["https://a.ch/x", "", ""]])
    monkeypatch.setattr(build, "DATEN", pfad)
    ziel = tmp_path / "skills-daten.json"
    monkeypatch.setattr(build, "DATEN_JSON", ziel)
    build.write_daten_json(build.load_data())
    daten = json.loads(ziel.read_text(encoding="utf-8"))
    assert daten["hoch"]["kategorien"][0]["skills"][0]["links"] == [
        {"u": "https://a.ch/x", "t": ""}
    ]


def test_vorlage_zeigt_bezugsquellen():
    vorlage = build.TEMPLATE.read_bytes().decode("utf-8-sig")
    assert 'id="m-links"' in vorlage
    assert 'id="m-links-liste"' in vorlage
    assert "Von Besuchern vorgeschlagen · keine Empfehlung, keine Provision" in vorlage

    block = ohne_umbrueche(js_funktion(vorlage, "openModal"))
    # Ohne Links bleibt der ganze Bereich verborgen – keine leere Überschrift.
    assert "mLinks.hidden = !(s.links && s.links.length);" in block
    # Ohne nofollow/ugc wäre die Seite ein lohnendes Ziel für Link-Spam.
    assert "a.rel='noopener noreferrer nofollow ugc';" in block
    # Der Bereich muss bei jedem Öffnen geleert werden, sonst stehen die
    # Quellen des zuvor angesehenen Skills noch da.
    assert "mLinksListe.textContent='';" in block


def test_gastgeber_kuerzt_www():
    vorlage = build.TEMPLATE.read_bytes().decode("utf-8-sig")
    rumpf = ohne_umbrueche(js_funktion(vorlage, "gastgeber"))
    # Exakte Fassung statt nur "catch" in rumpf: sonst koennte der catch-Rumpf
    # klanglos leer werden (z. B. "return '';") und der Dialog zeigte leere
    # Knöpfe, ohne dass dieser Test es merkt.
    assert rumpf == (
        "function gastgeber(u){ "
        "try{ return new URL(u).hostname.replace(/^www\\./,''); } "
        "catch(e){ return u; } "
        "}"
    )


def vorschlagsvorlage():
    return build.TEMPLATE_VORSCHLAG.read_bytes().decode("utf-8-sig")


def test_formular_hat_dynamische_linkliste():
    vorlage = vorschlagsvorlage()
    assert 'id="links-liste"' in vorlage
    assert 'id="link-plus"' in vorlage
    assert "var MAX_LINKS = 3;" in vorlage
    # type=url braucht dieselbe Gestaltung wie die uebrigen Felder, sonst
    # steht ein nacktes Eingabefeld mitten im Formular.
    assert "input[type=text],input[type=url],textarea,select{" in vorlage


def test_letzte_linkzeile_wird_geleert_statt_entfernt():
    vorlage = vorschlagsvorlage()
    rumpf = ohne_umbrueche(js_funktion(vorlage, "linkZeileBauen"))
    assert "if(el('links-liste').children.length>1){ zeile.remove(); }" in rumpf
    assert "else { feld.value=''; }" in rumpf


def test_entwurf_traegt_die_links_mit():
    vorlage = vorschlagsvorlage()
    # Ohne diese beiden Zeilen verlieren die Links beim Reiterwechsel ihren
    # Inhalt – genau der Fehler, gegen den es die Entwuerfe ueberhaupt gibt.
    assert "e.links=linksLesen();" in ohne_umbrueche(js_funktion(vorlage, "entwurfSichern"))
    assert "linksSetzen(e?e.links:[]);" in ohne_umbrueche(js_funktion(vorlage, "felderSetzen"))


def test_ergaenzen_fuellt_die_bestehenden_links_vor():
    vorlage = vorschlagsvorlage()
    rumpf = ohne_umbrueche(js_funktion(vorlage, "originalUebernehmen"))
    # Traegt das Vorausfuellen die Links nicht mit, wuerde eine Ergaenzung sie
    # loeschen: das Uebernahme-Skript ersetzt die Spalten vollstaendig. Das
    # Formular schickt weiterhin nur Adressen (l.u), die Beschriftung pflegt
    # allein die betreuende Person in den Daten.
    assert "linksSetzen((s.links||[]).map(function(l){ return l.u||l; }));" in rumpf


def test_beide_absende_ruempfe_schicken_links():
    assert vorschlagsvorlage().count("links:linksLesen(),") == 2


TEXT_HEADER = SKILLS_HEADER + ["Link1", "Text1", "Link2", "Text2", "Link3", "Text3"]


def test_beschriftung_wird_gelesen(datenordner, monkeypatch):
    pfad = datenordner(TEXT_HEADER, [SKILLS_ROW + ["https://a.ch/x", "Igelball", "", "", "", ""]])
    monkeypatch.setattr(build, "DATEN", pfad)
    assert erste_skills(build.load_data())["links"] == [
        {"u": "https://a.ch/x", "t": "Igelball"}
    ]


def test_beschriftung_ohne_adresse_bricht_ab(datenordner, monkeypatch):
    """Sonst staende eine Beschriftung ohne Ziel in den Daten und niemand saehe es."""
    pfad = datenordner(TEXT_HEADER, [SKILLS_ROW + ["", "Igelball", "", "", "", ""]])
    monkeypatch.setattr(build, "DATEN", pfad)
    with pytest.raises(build.BuildError) as fehler:
        build.load_data()
    meldung = str(fehler.value)
    assert "skills/musik-hoeren.yaml, Link 1: Beschriftung ohne Adresse" in meldung


@pytest.mark.parametrize(
    "text, teil",
    [
        ("x" * 31, "zu lang"),
        ("<b>Igelball", "Klammern"),
        ("Siehe http://a.ch", "Adresse"),
    ],
)
def test_ungueltige_beschriftung_bricht_ab(datenordner, monkeypatch, text, teil):
    pfad = datenordner(TEXT_HEADER, [SKILLS_ROW + ["https://a.ch/x", text, "", "", "", ""]])
    monkeypatch.setattr(build, "DATEN", pfad)
    with pytest.raises(build.BuildError) as fehler:
        build.load_data()
    assert teil in str(fehler.value)
    assert "Link 1, Feld 'text'" in str(fehler.value)


def test_genau_dreissig_zeichen_sind_erlaubt(datenordner, monkeypatch):
    pfad = datenordner(TEXT_HEADER, [SKILLS_ROW + ["https://a.ch/x", "x" * 30, "", "", "", ""]])
    monkeypatch.setattr(build, "DATEN", pfad)
    assert erste_skills(build.load_data())["links"][0]["t"] == "x" * 30


def test_doppelte_adresse_mit_gleicher_beschriftung_faellt_weg(datenordner, monkeypatch):
    """Genuine Redundanz (z. B. dreimal derselbe skills-box.ch-Knopf mit
    derselben Beschriftung) faellt weiterhin still weg."""
    pfad = datenordner(
        TEXT_HEADER,
        [SKILLS_ROW + ["https://a.ch/x", "Igelball", "https://a.ch/x", "Igelball", "", ""]],
    )
    monkeypatch.setattr(build, "DATEN", pfad)
    assert erste_skills(build.load_data())["links"] == [
        {"u": "https://a.ch/x", "t": "Igelball"}
    ]


def test_doppelte_adresse_mit_unterschiedlicher_beschriftung_bricht_ab(datenordner, monkeypatch):
    """Sonst verschluckte der Build wortlos eine der beiden Beschriftungen -
    genau der Fall, den die Beschriftung ueberhaupt erst ermoeglicht (z. B.
    dieselbe Adresse aus Versehen zweimal eingefuegt, mit je einem eigenen
    Text)."""
    pfad = datenordner(
        TEXT_HEADER,
        [SKILLS_ROW + ["https://a.ch/x", "Igelball", "https://a.ch/x", "Massagerolle", "", ""]],
    )
    monkeypatch.setattr(build, "DATEN", pfad)
    with pytest.raises(build.BuildError) as fehler:
        build.load_data()
    meldung = str(fehler.value)
    assert "skills/musik-hoeren.yaml" in meldung
    assert "Link 1 und Link 2" in meldung
    assert "Igelball" in meldung and "Massagerolle" in meldung


def test_doppelte_adresse_mit_leerer_beschriftung_faellt_weg(datenordner, monkeypatch):
    """Fehlt bei einer der beiden Fundstellen die Beschriftung, ist das kein
    Widerspruch, sondern faellt wie bisher still weg."""
    pfad = datenordner(
        TEXT_HEADER,
        [SKILLS_ROW + ["https://a.ch/x", "Igelball", "https://a.ch/x", "", "", ""]],
    )
    monkeypatch.setattr(build, "DATEN", pfad)
    assert erste_skills(build.load_data())["links"] == [
        {"u": "https://a.ch/x", "t": "Igelball"}
    ]


def test_favicon_wird_eingebettet(datenordner, monkeypatch, tmp_path):
    ordner = tmp_path / "favicons"
    ordner.mkdir()
    # Kleinstes gueltiges PNG (1x1, transparent) - als base64, damit man es
    # nicht Byte fuer Byte pruefen muss.
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
        "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
    )
    (ordner / "a.ch.png").write_bytes(png)
    monkeypatch.setattr(build, "FAVICON_DIR", ordner)
    pfad = datenordner(LINK_HEADER, [SKILLS_ROW + ["https://a.ch/x", "", ""]])
    monkeypatch.setattr(build, "DATEN", pfad)
    icons = build.lade_favicons(build.load_data())
    assert list(icons) == ["a.ch"]
    assert icons["a.ch"].startswith("data:image/png;base64,")


def test_fehlendes_favicon_bricht_den_build_nicht(datenordner, monkeypatch, tmp_path):
    """Wer eine Bezugsquelle bei einem neuen Haendler eintraegt, darf damit
    nicht die ganze Website blockieren."""
    leer = tmp_path / "leer"
    leer.mkdir()
    monkeypatch.setattr(build, "FAVICON_DIR", leer)
    pfad = datenordner(LINK_HEADER, [SKILLS_ROW + ["https://a.ch/x", "", ""]])
    monkeypatch.setattr(build, "DATEN", pfad)
    assert build.lade_favicons(build.load_data()) == {}


def test_gastgeber_entfernt_www():
    assert build.gastgeber("https://www.skills-box.ch/products/x") == "skills-box.ch"
    assert build.gastgeber("kein link") == ""


def test_vorlage_hat_den_icons_platzhalter():
    vorlage = build.TEMPLATE.read_bytes().decode("utf-8-sig")
    assert build.PLACEHOLDER_ICONS in vorlage


def test_unlesbares_favicon_bricht_den_build_nicht(datenordner, monkeypatch, tmp_path):
    """Vorhanden heisst nicht lesbar. Ein einzelnes kaputtes Symbol darf die
    Website nicht lahmlegen - hier als Ordner statt Datei nachgestellt, das
    verhaelt sich auf jedem Betriebssystem gleich."""
    ordner = tmp_path / "favicons"
    ordner.mkdir()
    (ordner / "a.ch.png").mkdir()
    monkeypatch.setattr(build, "FAVICON_DIR", ordner)
    pfad = datenordner(LINK_HEADER, [SKILLS_ROW + ["https://a.ch/x", "", ""]])
    monkeypatch.setattr(build, "DATEN", pfad)
    assert build.lade_favicons(build.load_data()) == {}


def test_icons_landen_im_gerenderten_html(datenordner, monkeypatch, tmp_path):
    """Ende-zu-Ende: eine befuellte Icon-Tabelle muss auch tatsaechlich in
    der erzeugten Seite ankommen, nicht nur der Platzhalter im Rohtemplate."""
    ordner = tmp_path / "favicons"
    ordner.mkdir()
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
        "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
    )
    (ordner / "a.ch.png").write_bytes(png)
    monkeypatch.setattr(build, "FAVICON_DIR", ordner)
    pfad = datenordner(LINK_HEADER, [SKILLS_ROW + ["https://a.ch/x", "", ""]])
    monkeypatch.setattr(build, "DATEN", pfad)
    ziel = tmp_path / "skillsliste.html"
    monkeypatch.setattr(build, "OUTPUT", ziel)

    data = build.load_data()
    icons = build.lade_favicons(data)
    build.render(data, icons)

    html = ziel.read_bytes().decode("utf-8-sig")
    assert '"a.ch": "data:image/png;base64,' in html
    assert re.search(r'var ICONS = \{"a\.ch": "data:image/png;base64,[^"]+"\};', html)


def test_dialog_zeigt_symbol_und_beschriftung():
    vorlage = build.TEMPLATE.read_bytes().decode("utf-8-sig")
    block = ohne_umbrueche(js_funktion(vorlage, "openModal"))
    # Ohne Beschriftung fällt der Knopf auf den Hostnamen zurück.
    assert "l.t||gastgeber(l.u)" in block
    # Die Domain steht nicht mehr im Text - der title hält die Zusicherung
    # aufrecht, dass man das Ziel vor dem Klick sieht.
    assert "a.title=l.u;" in block
    assert "a.rel='noopener noreferrer nofollow ugc';" in block
    # title muss vor der Icon-Verzweigung gesetzt werden, sonst bekäme nur
    # ein Link mit Icon einen title und die Zusicherung würde stillschweigend
    # löchrig.
    assert block.index("a.title=l.u;") < block.index("if(bild)")
    # Symbol ist Schmuck, die Beschriftung trägt die Bedeutung.
    assert "img.alt='';" in block


def test_karte_reicht_jedes_feld_weiter_das_der_dialog_liest():
    """Die Karte uebergibt dem Dialog NICHT den Skill aus DATA, sondern eine
    von Hand zusammengesetzte Kopie (`sObj`). Jedes Feld, das `openModal`
    liest, muss dort auftauchen - sonst bleibt es im Dialog stillschweigend
    leer, ohne Fehlermeldung, ohne fehlgeschlagenen Test.

    Genau so verschwanden die Bezugsquellen: `links` wurde beim Bauen in die
    Daten geschrieben und von `openModal` gerendert, aber `sObj` gab es nicht
    weiter. Der Test prueft die Kopie deshalb gegen die gelesenen Felder statt
    gegen eine feste Liste - sonst faellt beim naechsten neuen Feld dieselbe
    Luecke wieder erst dem Benutzer auf.
    """
    vorlage = build.TEMPLATE.read_bytes().decode("utf-8-sig")

    treffer = re.search(r"var sObj=\{([^}]*)\}", vorlage)
    assert treffer, "Kopie sObj in render() nicht gefunden"
    weitergereicht = set(re.findall(r"(\w+)\s*:", treffer.group(1)))

    dialog = js_funktion(vorlage, "openModal")
    # Kleines s: S.level ist die Zustandsvariable, nicht der Skill.
    gelesen = set(re.findall(r"\bs\.(\w+)", dialog))

    fehlend = gelesen - weitergereicht
    assert not fehlend, (
        f"openModal liest {sorted(fehlend)}, aber die Karte reicht diese Felder "
        f"nicht weiter (sObj hat {sorted(weitergereicht)})"
    )


def test_symbol_schlaegt_in_der_icons_tabelle_nach():
    vorlage = build.TEMPLATE.read_bytes().decode("utf-8-sig")
    rumpf = ohne_umbrueche(js_funktion(vorlage, "symbol"))
    # Exakte Fassung statt nur "catch" in rumpf: sonst koennte der catch-Rumpf
    # klanglos etwas anderes liefern (z. B. den rohen Hostnamen statt ''), und
    # dieser Test wuerde es nicht merken – wie schon bei test_gastgeber_kuerzt_www.
    assert rumpf == (
        "function symbol(u){ "
        "try{ return ICONS[new URL(u).hostname.replace(/^www\\./,'')]||''; } "
        "catch(e){ return ''; } "
        "}"
    )


def test_mehr_als_drei_links_brechen_ab(datenordner, monkeypatch):
    """Excel hatte drei Spalten; eine Liste in YAML kennt keine Obergrenze."""
    kopf = SKILLS_HEADER + ["Link1", "Link2", "Link3", "Link4"]
    links = [f"https://a.ch/{n}" for n in range(4)]
    monkeypatch.setattr(build, "DATEN", datenordner(kopf, [SKILLS_ROW + links]))
    with pytest.raises(build.BuildError) as fehler:
        build.load_data()
    assert "höchstens 3 Links" in str(fehler.value)


def test_kategorie_fehlt_nennt_die_stufendatei(datenordner, monkeypatch):
    zeile = ["Hoch", "Gibtsnicht"] + SKILLS_ROW[2:]
    monkeypatch.setattr(build, "DATEN", datenordner(SKILLS_HEADER, [zeile]))
    with pytest.raises(build.BuildError) as fehler:
        build.load_data()
    assert "daten/stufen.yaml" in str(fehler.value) or "stufen.yaml" in str(fehler.value)
    assert "Gibtsnicht" in str(fehler.value)
