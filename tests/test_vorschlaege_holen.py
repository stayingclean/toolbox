import json
import subprocess
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import daten  # noqa: E402
import vorschlaege_holen as vh  # noqa: E402

BEISPIEL = {
    "art": "neu",
    "stufe": "Hoch",
    "kategorie": "Ablenkung",
    "emoji": "🎧",
    "titel": "Musik hören",
    "beschreibung": "Ein Lied auflegen.",
    "tipp": "Kopfhörer bereitlegen",
    "von": "Max",
}


def issue_text(nutzlast):
    return (
        "| Feld | Wert |\n| --- | --- |\n| Titel | Musik hören |\n\n"
        "<!-- vorschlag\n" + json.dumps(nutzlast, ensure_ascii=False) + "\n-->\n"
    )


def test_parse_body_liest_den_block():
    assert vh.parse_body(issue_text(BEISPIEL)) == BEISPIEL


def test_parse_body_ohne_block_gibt_none():
    assert vh.parse_body("Nur Text, kein Block.") is None


def test_parse_body_bei_kaputtem_json_gibt_none():
    assert vh.parse_body("<!-- vorschlag\n{kaputt\n-->") is None


def test_parse_body_lehnt_zwei_bloecke_ab():
    # issue_text() nimmt die Beschreibung nicht in die Tabelle auf, darum wird
    # der Rumpf hier von Hand gebaut – mit dem gefaelschten Block zuerst (so wie
    # ihn jemand in ein Freitextfeld schreiben wuerde) und dem echten Block
    # danach, genau wie es der Worker mit Tabelle + echtem Block tut.
    gift = '<!-- vorschlag {"art":"neu","titel":"EINGESCHLEUST"} -->'
    body = (
        "| Feld | Wert |\n| --- | --- |\n"
        f"| Beschreibung | Harmlos. {gift} |\n\n"
        "<!-- vorschlag\n" + json.dumps(BEISPIEL, ensure_ascii=False) + "\n-->\n"
    )
    assert vh.parse_body(body) is None


BESTAND = {
    "hoch": {"kategorien": [{"id": "ablenkung", "label": "Ablenkung", "skills": []}]},
    "mittel": {"kategorien": []},
    "tief": {"kategorien": []},
}


def test_pruefung_laesst_einen_gueltigen_eintrag_durch():
    assert vh.pruefe_eintrag(BEISPIEL, BESTAND) is None


def test_pruefung_erlaubt_fehlenden_tipp_und_namen():
    eintrag = {s: w for s, w in BEISPIEL.items() if s not in ("tipp", "von")}
    assert vh.pruefe_eintrag(eintrag, BESTAND) is None


def test_pruefung_lehnt_zu_langen_titel_ab():
    grund = vh.pruefe_eintrag({**BEISPIEL, "titel": "x" * 61}, BESTAND)
    assert grund and "Titel" in grund


def test_pruefung_erlaubt_genau_60_zeichen_im_titel():
    assert vh.pruefe_eintrag({**BEISPIEL, "titel": "x" * 60}, BESTAND) is None


def test_pruefung_lehnt_spitze_klammern_ab():
    gift = "harmlos</script><script>alert(1)</script>"
    grund = vh.pruefe_eintrag({**BEISPIEL, "beschreibung": gift}, BESTAND)
    assert grund == "Spitze Klammern sind nicht erlaubt."


def test_pruefung_lehnt_kommentarzeichen_ab():
    grund = vh.pruefe_eintrag({**BEISPIEL, "tipp": "a <!-- b"}, BESTAND)
    assert grund == "Kommentarzeichen sind nicht erlaubt."


def test_pruefung_lehnt_links_ab():
    grund = vh.pruefe_eintrag({**BEISPIEL, "beschreibung": "siehe HTTP://spam.example"}, BESTAND)
    assert grund == "Links sind nicht erlaubt."


def test_pruefung_lehnt_unbekannte_kategorie_ab():
    """Der Fall, der beim Umbenennen einer Kategorie real auftritt."""
    grund = vh.pruefe_eintrag({**BEISPIEL, "kategorie": "Erfunden"}, BESTAND)
    assert grund and "Kategorie" in grund and "Erfunden" in grund


def test_pruefung_lehnt_unbekannte_stufe_ab():
    grund = vh.pruefe_eintrag({**BEISPIEL, "stufe": "Sehr hoch"}, BESTAND)
    assert grund and "Stufe" in grund


def test_pruefung_nimmt_ein_zusammengesetztes_emoji_an():
    # 🧘‍♀️ ist EIN sichtbares Zeichen (Person + ZWJ + Geschlechtszeichen),
    # aber vier Codepunkte – genau der Fall, den die alte Grenze von 2
    # faelschlich blockiert hat.
    assert vh.pruefe_eintrag({**BEISPIEL, "emoji": "🧘‍♀️"}, BESTAND) is None


def test_pruefung_lehnt_eine_zu_lange_emoji_kette_ab():
    grund = vh.pruefe_eintrag({**BEISPIEL, "emoji": "🎧" * 20}, BESTAND)
    assert grund == "Emoji ist zu lang."


def test_pruefung_lehnt_fehlenden_pflichtschluessel_ab():
    ohne = {s: w for s, w in BEISPIEL.items() if s != "emoji"}
    grund = vh.pruefe_eintrag(ohne, BESTAND)
    assert grund and "Emoji" in grund


def test_pruefung_lehnt_leeren_pflichtwert_ab():
    grund = vh.pruefe_eintrag({**BEISPIEL, "titel": "   "}, BESTAND)
    assert grund and "Titel" in grund


def test_hat_label_erkennt_vorhandenes_label():
    issue = {"labels": [{"name": "in Pruefung"}, {"name": "freigegeben"}]}
    assert vh.hat_label(issue, "freigegeben") is True


def test_hat_label_erkennt_fehlendes_label():
    issue = {"labels": [{"name": "in Pruefung"}]}
    assert vh.hat_label(issue, "freigegeben") is False


def test_hat_label_bei_leerer_labelliste():
    issue = {"labels": []}
    assert vh.hat_label(issue, "freigegeben") is False


def test_hat_label_bei_fehlendem_labelschluessel():
    issue = {}
    assert vh.hat_label(issue, "freigegeben") is False


def test_bereinigt_entfernt_randweissraum_der_die_pruefung_besteht():
    # Genau der gemeldete Fall: 60 Zeichen plus zwei Leerzeichen bestehen die
    # Pruefung (die auf der getrimmten Fassung prueft), duerfen aber nicht mit
    # 62 Zeichen in den Daten landen.
    eintrag = {**BEISPIEL, "titel": "x" * 60 + "  "}
    assert vh.pruefe_eintrag(eintrag, BESTAND) is None
    assert vh.bereinigt(eintrag)["titel"] == "x" * 60


def test_bereinigt_trimmt_alle_felder():
    eintrag = {**BEISPIEL, "beschreibung": "  Ein Lied auflegen.  ", "von": " Max ",
               "links": [" https://a.ch/x ", "", "https://a.ch/x"]}
    ergebnis = vh.bereinigt(eintrag)
    assert ergebnis["beschreibung"] == "Ein Lied auflegen."
    assert ergebnis["von"] == "Max"
    assert ergebnis["links"] == ["https://a.ch/x"]
    assert vh.bereinigt(ergebnis) == ergebnis, "zweimal bereinigt = einmal"


def freigegebenes_issue(nummer: int, daten: dict = BEISPIEL) -> dict:
    """Baut ein Issue, wie main() es von hole_issues() bekaeme – freigegeben,
    vom Formular-Konto, mit lesbarem Vorschlagsblock."""
    return {
        "number": nummer,
        "title": daten.get("titel", "t"),
        "author": {"login": vh.BOT},
        "labels": [{"name": vh.LABEL}],
        "body": issue_text(daten),
    }


def test_main_laesst_unerwartete_fehler_beim_schliessen_durchschlagen(monkeypatch):
    # except Exception war zu breit: ein Programmierfehler beim Schliessen sah
    # damit aus wie ein gescheiterter Netzaufruf. Nur subprocess.CalledProcessError
    # (der tatsaechliche Fehlerfall von issue_schliessen mit check=True) darf
    # abgefangen werden – alles andere muss durchschlagen.
    monkeypatch.setattr(vh, "hole_issues", lambda: [freigegebenes_issue(1)])
    monkeypatch.setattr(vh, "lade_datenstand", lambda: BESTAND)
    # main() schreibt ueber genau eine Funktion – sie muss hier stillgelegt
    # werden, sonst schriebe der Test in das echte daten/skills/.
    monkeypatch.setattr(vh, "in_daten_uebernehmen", lambda pfad, aenderungen, neue: 0)

    def schlaegt_unerwartet_fehl(nummer):
        raise RuntimeError("Programmierfehler")

    monkeypatch.setattr(vh, "issue_schliessen", schlaegt_unerwartet_fehl)

    with pytest.raises(RuntimeError):
        vh.main()


def test_main_faengt_calledprocesserror_ab_und_zeigt_keine_widerspruechliche_erfolgszeile(
    monkeypatch, capsys
):
    monkeypatch.setattr(vh, "hole_issues", lambda: [freigegebenes_issue(1)])
    monkeypatch.setattr(vh, "lade_datenstand", lambda: BESTAND)
    # 0 zurueckgeben, um in diesem Test den Skillsliste-Neubau (subprocess) nicht
    # auszuloesen – der Fokus liegt hier auf dem Schliessen-Fehler und der
    # Erfolgszeile, nicht auf build.py.
    monkeypatch.setattr(vh, "in_daten_uebernehmen", lambda pfad, aenderungen, neue: 0)

    def schlaegt_wie_gh_fehl(nummer):
        raise subprocess.CalledProcessError(1, ["gh"])

    monkeypatch.setattr(vh, "issue_schliessen", schlaegt_wie_gh_fehl)

    vh.main()

    ausgabe = capsys.readouterr().out
    assert "#1" in ausgabe
    assert "konnte(n) nicht geschlossen werden" in ausgabe
    # Bei 0 tatsaechlich uebernommenen Zeilen darf kein gruenes Haekchen mit
    # einer Null erscheinen – widerspruechlich neben der Warnung direkt darunter.
    assert "✅" not in ausgabe


def test_main_gibt_keine_erfolgszeile_bei_null_uebernahmen_aus(monkeypatch, capsys):
    abgelehntes_issue = freigegebenes_issue(1, {**BEISPIEL, "kategorie": "Erfunden"})
    monkeypatch.setattr(vh, "hole_issues", lambda: [abgelehntes_issue])
    monkeypatch.setattr(vh, "lade_datenstand", lambda: BESTAND)
    monkeypatch.setattr(vh, "in_daten_uebernehmen", lambda pfad, aenderungen, neue: 0)
    # Ohne diese Attrappe wuerde main() fuer den automatisch abgelehnten
    # Vorschlag echtes input() aufrufen – hier nicht das Testziel.
    monkeypatch.setattr(vh, "automatische_faelle_klaeren", lambda faelle: [])

    vh.main()

    ausgabe = capsys.readouterr().out
    assert "✅" not in ausgabe
    assert "nicht übernommen" in ausgabe


def test_main_verwendet_einzahl_und_mehrzahl_korrekt(monkeypatch, capsys):
    monkeypatch.setattr(vh, "lade_datenstand", lambda: BESTAND)
    monkeypatch.setattr(vh, "issue_schliessen", lambda nummer: None)
    # main() ruft nach einer Uebernahme build.py auf; hier nur die Ausgabe der
    # Erfolgszeile pruefen, ohne einen echten build.py-Lauf auszuloesen.
    monkeypatch.setattr(
        vh.subprocess, "run", lambda *a, **k: types.SimpleNamespace(returncode=0)
    )

    monkeypatch.setattr(vh, "hole_issues", lambda: [freigegebenes_issue(1)])
    monkeypatch.setattr(
        vh, "in_daten_uebernehmen", lambda pfad, aenderungen, neue: len(aenderungen) + len(neue)
    )
    vh.main()
    einzahl = capsys.readouterr().out
    assert "1 Vorschlag in" in einzahl
    assert "1 Vorschläge" not in einzahl

    monkeypatch.setattr(
        vh, "hole_issues", lambda: [freigegebenes_issue(1), freigegebenes_issue(2)]
    )
    vh.main()
    mehrzahl = capsys.readouterr().out
    assert "2 Vorschläge in" in mehrzahl


# ── Ausbaustufe 2: Änderungen an bestehenden Skills ──────────────────────────

AENDERUNG = {
    "art": "aenderung",
    "stufe": "Hoch",
    "kategorie": "Ablenkung",
    "original": "Musik hören",
    "emoji": "🎵",
    "titel": "Musik bewusst hören",
    "beschreibung": "Ein Lied aussuchen und nur darauf achten.",
    "tipp": "Kopfhörer bereitlegen",
    "erg": "Lea",
}

DATEN_MIT_SKILL = {
    "hoch": {"kategorien": [{"id": "ablenkung", "label": "Ablenkung", "skills": [
        {"e": "🎧", "t": "Musik hören", "b": "Ein Lied auflegen.", "tip": "", "von": "Max", "erg": ""}
    ]}]},
    "mittel": {"kategorien": []},
    "tief": {"kategorien": []},
}

MUSIK = {
    "stufe": "Hoch", "kategorie": "Ablenkung", "emoji": "🎧",
    "titel": "Musik hören", "beschreibung": "Ein Lied auflegen.", "von": "Max",
}
ATMEN = {
    "stufe": "Tief", "kategorie": "Ruhe", "emoji": "🌊",
    "titel": "Atmen", "beschreibung": "Ruhig atmen.",
}


def ordner_mit(tmp_path, **skills):
    """Ein Datenordner mit genau diesen Skills: ordner_mit(tmp, id=skill, …)."""
    ordner = tmp_path / "daten"
    (ordner / "skills").mkdir(parents=True)
    for skill_id, skill in skills.items():
        (ordner / "skills" / f"{skill_id}.yaml").write_text(
            daten.skill_als_yaml(skill), encoding="utf-8"
        )
    return ordner


def ordner_mit_skill(tmp_path):
    """Die beiden Skills, die DATEN_MIT_SKILL und ZWEITE_AENDERUNG meinen."""
    return ordner_mit(tmp_path, **{"musik-hoeren": MUSIK, "atmen": ATMEN})


def stand(ordner):
    """Alle Dateien samt Inhalt – zum Vergleich vorher/nachher."""
    return {
        p.relative_to(ordner).as_posix(): p.read_bytes()
        for p in sorted(ordner.rglob("*")) if p.is_file()
    }


def skill(ordner, skill_id):
    return daten.lade_skills(ordner)[skill_id]


def test_aenderung_wird_angenommen():
    assert vh.pruefe_eintrag(AENDERUNG, DATEN_MIT_SKILL) is None


def test_aenderung_ohne_original_wird_abgelehnt():
    ohne = {k: v for k, v in AENDERUNG.items() if k != "original"}
    meldung = vh.pruefe_eintrag(ohne, DATEN_MIT_SKILL)
    assert meldung is not None


def test_aenderung_an_verschwundenem_skill_wird_abgelehnt():
    meldung = vh.pruefe_eintrag(dict(AENDERUNG, original="Gibt es nicht"), DATEN_MIT_SKILL)
    assert meldung is not None
    assert "nicht" in meldung.lower()


def test_neuer_skill_wird_als_datei_angelegt(tmp_path):
    ordner = ordner_mit_skill(tmp_path)

    anzahl = vh.in_daten_uebernehmen(ordner, [], [NEUER_SKILL])

    assert anzahl == 1
    assert skill(ordner, "spazieren-gehen") == {
        "stufe": "Hoch",
        "kategorie": "Ablenkung",
        "emoji": "🚶",
        "titel": "Spazieren gehen",
        "beschreibung": "Ein Lied auflegen.",
        "tipp": "Kopfhörer bereitlegen",
        "von": "Max",
        "ergaenzt": "",
        "links": [],
        "rezepte": [],
    }


def test_neuer_skill_mit_vergebenem_titel_bekommt_eine_eigene_id(tmp_path):
    """Gleicher Titel in einer anderen Stufe ist erlaubt (Atemübungen gibt es
    zweimal) – die vorhandene Datei darf dabei nicht überschrieben werden."""
    ordner = ordner_mit_skill(tmp_path)
    vorher = stand(ordner)

    vh.in_daten_uebernehmen(ordner, [], [{**BEISPIEL, "stufe": "Tief"}])

    nachher = stand(ordner)
    assert nachher["skills/musik-hoeren.yaml"] == vorher["skills/musik-hoeren.yaml"]
    assert skill(ordner, "musik-hoeren-2")["stufe"] == "Tief"


def test_aenderung_ersetzt_den_skill_und_behaelt_die_id(tmp_path):
    """Der Titel ändert sich, der Dateiname nicht: er ist die ID."""
    ordner = ordner_mit_skill(tmp_path)

    anzahl = vh.in_daten_uebernehmen(ordner, [AENDERUNG], [])

    assert anzahl == 1
    assert sorted(daten.lade_skills(ordner)) == ["atmen", "musik-hoeren"]
    s = skill(ordner, "musik-hoeren")
    assert s["titel"] == "Musik bewusst hören"
    assert s["emoji"] == "🎵"
    assert s["beschreibung"] == "Ein Lied aussuchen und nur darauf achten."
    assert s["tipp"] == "Kopfhörer bereitlegen"
    assert s["von"] == "Max", "der urspruengliche Beitragende bleibt stehen"
    assert s["ergaenzt"] == "Lea"
    assert (s["stufe"], s["kategorie"]) == ("Hoch", "Ablenkung")


def test_aenderung_ohne_passenden_skill_meldet_es(tmp_path):
    ordner = ordner_mit_skill(tmp_path)
    with pytest.raises(vh.SkillNichtGefunden) as fehler:
        vh.in_daten_uebernehmen(ordner, [dict(AENDERUNG, original="Gibt es nicht")], [])
    assert "Gibt es nicht" in str(fehler.value)


def test_aenderung_bei_doppeltem_titel_aendert_nichts(tmp_path):
    # Stufe + Kategorie + Titel sind der Schluessel. Kommt er zweimal vor, waere
    # jede Wahl geraten – dann lieber gar nichts schreiben und nachfragen.
    ordner = ordner_mit(
        tmp_path, **{"musik-a": MUSIK, "musik-b": {**MUSIK, "emoji": "🎼"}}
    )
    vorher = stand(ordner)

    with pytest.raises(vh.SkillMehrdeutig) as ausnahme:
        vh.in_daten_uebernehmen(ordner, [AENDERUNG], [])
    meldung = str(ausnahme.value)
    assert "Musik hören" in meldung
    assert "musik-a.yaml" in meldung and "musik-b.yaml" in meldung
    assert stand(ordner) == vorher


NEUER_SKILL = {**BEISPIEL, "titel": "Spazieren gehen", "emoji": "🚶"}


def test_main_uebergibt_beide_arten_in_einem_schreibvorgang(monkeypatch, capsys):
    # Ein einziger Schreibvorgang fuer den ganzen Lauf: er gelingt oder er
    # scheitert – es gibt kein „halb uebernommen".
    aufrufe = []
    monkeypatch.setattr(vh, "hole_issues", lambda: [
        freigegebenes_issue(1, NEUER_SKILL),
        freigegebenes_issue(2, AENDERUNG),
    ])
    monkeypatch.setattr(vh, "lade_datenstand", lambda: DATEN_MIT_SKILL)
    monkeypatch.setattr(vh, "issue_schliessen", lambda nummer: None)
    monkeypatch.setattr(
        vh.subprocess, "run", lambda *a, **k: types.SimpleNamespace(returncode=0)
    )

    def uebernehmen(pfad, aenderungen, neue):
        aufrufe.append(
            ([e["titel"] for e in aenderungen], [e["titel"] for e in neue])
        )
        return len(aenderungen) + len(neue)

    monkeypatch.setattr(vh, "in_daten_uebernehmen", uebernehmen)

    vh.main()

    assert aufrufe == [(["Musik bewusst hören"], ["Spazieren gehen"])]
    ausgabe = capsys.readouterr().out
    assert "~ Hoch / Ablenkung: Musik bewusst hören" in ausgabe
    assert "+ Hoch / Ablenkung: Spazieren gehen" in ausgabe
    assert "2 Vorschläge" in ausgabe


def test_main_schliesst_kein_issue_wenn_eine_aenderung_nicht_zuzuordnen_ist(monkeypatch):
    # Geschriebene Daten bei offenen Issues waere der Dublettenfall. Bricht der
    # Schreibvorgang ab, darf deshalb auch kein Issue geschlossen werden.
    monkeypatch.setattr(vh, "hole_issues", lambda: [
        freigegebenes_issue(1, NEUER_SKILL),
        freigegebenes_issue(2, AENDERUNG),
    ])
    monkeypatch.setattr(vh, "lade_datenstand", lambda: DATEN_MIT_SKILL)
    geschlossen = []
    monkeypatch.setattr(vh, "issue_schliessen", lambda nummer: geschlossen.append(nummer))

    def uebernehmen(pfad, aenderungen, neue):
        raise vh.SkillNichtGefunden("'Musik hören' in Hoch / Ablenkung")

    monkeypatch.setattr(vh, "in_daten_uebernehmen", uebernehmen)

    with pytest.raises(SystemExit) as ausnahme:
        vh.main()

    meldung = str(ausnahme.value)
    assert "Musik hören" in meldung
    assert "build.bat" in meldung, "die haeufigste Ursache muss genannt sein"
    assert "nichts veraendert" in meldung
    assert "freigegeben" in meldung
    assert geschlossen == [], "kein Issue darf geschlossen worden sein"


ZWEITE_AENDERUNG = {
    "art": "aenderung",
    "stufe": "Tief",
    "kategorie": "Ruhe",
    "original": "Atmen",
    "emoji": "💨",
    "titel": "Langsam atmen",
    "beschreibung": "Viermal ein, viermal aus.",
    "tipp": "",
    "erg": "Ida",
}


def test_uebernahme_schreibt_nichts_wenn_eine_aenderung_nicht_passt(tmp_path):
    # Die wichtigste Eigenschaft: geschrieben wird erst, wenn ALLES zugeordnet
    # ist. Zwei zuordenbare Aenderungen, eine nicht zuordenbare und ein neuer
    # Skill – danach darf nichts davon in den Daten stehen, auch nicht die
    # beiden Aenderungen, die fuer sich genommen gepasst haetten.
    ordner = ordner_mit_skill(tmp_path)
    vorher = stand(ordner)

    with pytest.raises(vh.SkillNichtGefunden):
        vh.in_daten_uebernehmen(
            ordner,
            [AENDERUNG, ZWEITE_AENDERUNG, dict(AENDERUNG, original="Gibt es nicht")],
            [NEUER_SKILL],
        )

    assert stand(ordner) == vorher, "die Daten muessen unveraendert geblieben sein"


def test_uebernahme_schreibt_alles_in_einem_zug(tmp_path, monkeypatch):
    # Die Zusage „Es wurde nichts veraendert" haelt nur, solange alle Dateien
    # ueber EINEN Aufruf von dateien_schreiben gehen: dessen Zusicherung
    # (tests/test_daten.py) gilt nur fuer das, was er selbst schreibt.
    ordner = ordner_mit_skill(tmp_path)
    echtes_schreiben = daten.dateien_schreiben
    aufrufe = []

    def gezaehlt(inhalte):
        aufrufe.append(sorted(p.name for p in inhalte))
        return echtes_schreiben(inhalte)

    monkeypatch.setattr(daten, "dateien_schreiben", gezaehlt)

    vh.in_daten_uebernehmen(ordner, [AENDERUNG, ZWEITE_AENDERUNG], [NEUER_SKILL])

    assert aufrufe == [["atmen.yaml", "musik-hoeren.yaml", "spazieren-gehen.yaml"]]
    assert skill(ordner, "musik-hoeren")["titel"] == "Musik bewusst hören"
    assert skill(ordner, "atmen")["titel"] == "Langsam atmen"
    assert skill(ordner, "spazieren-gehen")["titel"] == "Spazieren gehen"


@pytest.mark.parametrize(
    "fehler, teil",
    [
        (PermissionError(13, "Permission denied"), "laesst sich nicht"),
        (OSError(28, "No space left on device"), "nicht geschrieben werden"),
    ],
)
def test_uebernahme_meldet_verstaendlich_wenn_das_schreiben_scheitert(
    tmp_path, monkeypatch, fehler, teil
):
    ordner = ordner_mit_skill(tmp_path)

    def scheitert(inhalte):
        raise fehler

    monkeypatch.setattr(daten, "dateien_schreiben", scheitert)
    with pytest.raises(SystemExit) as ausnahme:
        vh.in_daten_uebernehmen(ordner, [AENDERUNG], [NEUER_SKILL])
    meldung = str(ausnahme.value)
    assert teil in meldung
    assert "nichts veraendert" in meldung


def test_uebernahme_meldet_unlesbare_daten(tmp_path):
    """Eine von Hand kaputt gemachte Datei: melden, nichts schreiben."""
    ordner = ordner_mit_skill(tmp_path)
    (ordner / "skills" / "kaputt.yaml").write_text("titel: [", encoding="utf-8")
    vorher = stand(ordner)

    with pytest.raises(SystemExit) as ausnahme:
        vh.in_daten_uebernehmen(ordner, [], [NEUER_SKILL])
    meldung = str(ausnahme.value)
    assert "nicht lesen" in meldung
    assert "kaputt.yaml" in meldung
    assert "nichts veraendert" in meldung
    assert stand(ordner) == vorher


def test_uebernahme_meldet_fehlenden_ordner(tmp_path):
    with pytest.raises(SystemExit) as ausnahme:
        vh.in_daten_uebernehmen(tmp_path / "gibt_es_nicht", [], [NEUER_SKILL])
    assert "nicht gefunden" in str(ausnahme.value)


def test_steuerzeichen_werden_still_entfernt(tmp_path):
    # Aus Word oder einem PDF kopierter Text enthaelt manchmal unsichtbare
    # Steuerzeichen. Sie tragen keine Bedeutung, darum werden sie entfernt
    # statt den Vorschlag abzulehnen – mit einer Meldung „Steuerzeichen
    # gefunden" koennte niemand etwas anfangen.
    eintrag = {**NEUER_SKILL, "beschreibung": "Aus Word\x07 kopiert.\x0b"}
    assert vh.pruefe_eintrag(eintrag, DATEN_MIT_SKILL) is None

    ordner = ordner_mit_skill(tmp_path)
    vh.in_daten_uebernehmen(ordner, [], [vh.bereinigt(eintrag)])

    assert skill(ordner, "spazieren-gehen")["beschreibung"] == "Aus Word kopiert."


def test_zeilenumbruch_und_tabulator_bleiben_erhalten():
    # Umbruch und Tabulator sind sichtbarer Text, keine Stoerzeichen. Sie
    # duerfen beim Saeubern nicht mitgehen.
    eintrag = {**NEUER_SKILL, "beschreibung": "eins\nzwei\tdrei"}
    assert vh.bereinigt(eintrag)["beschreibung"] == "eins\nzwei\tdrei"


def test_main_warnt_vor_offenen_issues_bevor_ein_fehler_durchschlaegt(monkeypatch, capsys):
    # Nach dem Schreiben stehen die Skills in den Daten, aber die Issues sind
    # noch offen. Schlaegt hier ein unerwarteter Fehler durch, muss die Warnung
    # trotzdem erscheinen – sonst weiss niemand, dass beim naechsten Lauf
    # Dubletten drohen.
    monkeypatch.setattr(vh, "hole_issues", lambda: [
        freigegebenes_issue(1, NEUER_SKILL),
        freigegebenes_issue(2, {**NEUER_SKILL, "titel": "Zweiter"}),
    ])
    monkeypatch.setattr(vh, "lade_datenstand", lambda: DATEN_MIT_SKILL)
    monkeypatch.setattr(vh, "in_daten_uebernehmen", lambda pfad, aenderungen, neue: 2)

    def schlaegt_unerwartet_fehl(nummer):
        raise RuntimeError("Programmierfehler")

    monkeypatch.setattr(vh, "issue_schliessen", schlaegt_unerwartet_fehl)

    with pytest.raises(RuntimeError):
        vh.main()

    ausgabe = capsys.readouterr().out
    assert "#1" in ausgabe and "#2" in ausgabe
    assert "bereits in den Daten" in ausgabe
    assert "von Hand" in ausgabe


def test_main_sagt_was_mit_offen_gebliebenen_issues_zu_tun_ist(monkeypatch, capsys):
    monkeypatch.setattr(vh, "hole_issues", lambda: [
        freigegebenes_issue(1, {**BEISPIEL, "kategorie": "Erfunden"}),
    ])
    monkeypatch.setattr(vh, "lade_datenstand", lambda: BESTAND)
    monkeypatch.setattr(vh, "in_daten_uebernehmen", lambda pfad, aenderungen, neue: 0)
    # Ohne diese Attrappe wuerde main() fuer den automatisch abgelehnten
    # Vorschlag echtes input() aufrufen – hier nicht das Testziel.
    monkeypatch.setattr(vh, "automatische_faelle_klaeren", lambda faelle: [])

    vh.main()

    ausgabe = capsys.readouterr().out
    assert "nicht übernommen" in ausgabe
    # Eine Meldung ohne Handlungsanweisung laesst den Menschen ratlos zurueck.
    assert "abgelehnt" in ausgabe
    assert "github.com" in ausgabe


def test_aenderung_ohne_urspruenglichen_titel_trifft_keinen_skill_ohne_titel(tmp_path):
    # Ein leerer urspruenglicher Titel wuerde sonst auf einen Skill mit leerem
    # Titel passen und den falschen ueberschreiben. pruefe_eintrag faengt das
    # ab – die Sperre gehoert trotzdem direkt vor das Schreiben.
    ordner = ordner_mit(tmp_path, **{"ohne-titel": {**MUSIK, "titel": ""}})
    vorher = stand(ordner)

    with pytest.raises(vh.SkillNichtGefunden):
        vh.in_daten_uebernehmen(ordner, [dict(AENDERUNG, original="")], [])

    assert stand(ordner) == vorher


def test_aenderung_greift_nicht_auf_einen_im_selben_lauf_neuen_skill(tmp_path):
    # Aenderungen werden VOR den neuen Skills eingearbeitet: eine Aenderung darf
    # sich nie auf einen Skill beziehen, den derselbe Lauf erst anlegt.
    ordner = ordner_mit_skill(tmp_path)
    vorher = stand(ordner)

    with pytest.raises(vh.SkillNichtGefunden):
        vh.in_daten_uebernehmen(
            ordner, [dict(AENDERUNG, original="Spazieren gehen")], [NEUER_SKILL]
        )

    assert stand(ordner) == vorher


def test_die_regeln_kommen_aus_build():
    """Eine Quelle, nicht zwei. Eine Kopie koennte auseinanderlaufen: der
    Worker liesse dann etwas durch, das der Build spaeter ablehnt – und der
    Vorschlag steckte in den Daten fest."""
    import build

    assert vh.pruefe_link is build.pruefe_link
    assert vh.MAX_LINKS == build.MAX_LINKS


def test_neuer_skill_traegt_die_links(tmp_path):
    ordner = ordner_mit_skill(tmp_path)

    vh.in_daten_uebernehmen(
        ordner, [], [{**NEUER_SKILL, "links": ["https://a.ch/x", "https://b.ch/y"]}]
    )

    assert skill(ordner, "spazieren-gehen")["links"] == [
        {"url": "https://a.ch/x", "text": ""},
        {"url": "https://b.ch/y", "text": ""},
    ]


def test_aenderung_ersetzt_die_links_vollstaendig(tmp_path):
    """Das Formular schickt die Liste vollstaendig zurueck – ein Link, der
    nicht mehr dabei ist, wurde absichtlich entfernt."""
    alt = {**MUSIK, "links": [{"url": "https://alt.ch/1"}, {"url": "https://alt.ch/2"}]}
    ordner = ordner_mit(tmp_path, **{"musik-hoeren": alt})

    vh.in_daten_uebernehmen(ordner, [{**AENDERUNG, "links": ["https://neu.ch/1"]}], [])

    assert skill(ordner, "musik-hoeren")["links"] == [{"url": "https://neu.ch/1", "text": ""}]


@pytest.mark.parametrize(
    "url",
    ["http://a.ch/x", "https://bit.ly/x", "https://10.0.0.1/x",
     "https://a.ch:8080/x", "https://ohnepunkt/x"],
)
def test_ungueltiger_link_wird_abgelehnt(url):
    assert vh.pruefe_eintrag({**BEISPIEL, "links": [url]}, BESTAND) is not None


def test_mehr_als_drei_links_werden_abgelehnt():
    meldung = vh.pruefe_eintrag(
        {**BEISPIEL, "links": [f"https://a{i}.ch/x" for i in range(4)]}, BESTAND
    )
    assert meldung is not None
    assert "3" in meldung


def test_beschreibung_darf_weiterhin_keinen_link_tragen():
    meldung = vh.pruefe_eintrag(
        {**BEISPIEL, "beschreibung": "Siehe http://a.ch", "links": []}, BESTAND
    )
    assert meldung == "Links sind nicht erlaubt."


def test_aenderung_leert_die_beschriftung_wenn_der_link_wechselt(tmp_path):
    """Sonst beschriebe die alte Beschriftung ein anderes Produkt - und das
    faellt niemandem auf, weil im Knopf nur sie steht."""
    alt = {**MUSIK, "links": [{"url": "https://alt.ch/1", "text": "Alter Artikel"}]}
    ordner = ordner_mit(tmp_path, **{"musik-hoeren": alt})

    vh.in_daten_uebernehmen(ordner, [{**AENDERUNG, "links": ["https://neu.ch/1"]}], [])

    assert skill(ordner, "musik-hoeren")["links"] == [{"url": "https://neu.ch/1", "text": ""}]


def test_aenderung_behaelt_die_beschriftung_bei_gleichem_link(tmp_path):
    """Wer nur den Tipp ergaenzt, soll die gepflegten Beschriftungen behalten."""
    alt = {**MUSIK, "links": [{"url": "https://alt.ch/1", "text": "Igelball"}]}
    ordner = ordner_mit(tmp_path, **{"musik-hoeren": alt})

    vh.in_daten_uebernehmen(ordner, [{**AENDERUNG, "links": ["https://alt.ch/1"]}], [])

    assert skill(ordner, "musik-hoeren")["links"] == [{"url": "https://alt.ch/1", "text": "Igelball"}]


def test_beschriftung_wandert_mit_ihrem_link_beim_umsortieren(tmp_path):
    """Die Beschriftung haengt an der Adresse, nicht an der Position."""
    alt = {**MUSIK, "links": [
        {"url": "https://a.ch/1", "text": "Igelball"},
        {"url": "https://b.ch/2", "text": "Massagerolle"},
    ]}
    ordner = ordner_mit(tmp_path, **{"musik-hoeren": alt})

    vh.in_daten_uebernehmen(
        ordner, [{**AENDERUNG, "links": ["https://b.ch/2", "https://a.ch/1"]}], []
    )

    assert skill(ordner, "musik-hoeren")["links"] == [
        {"url": "https://b.ch/2", "text": "Massagerolle"},
        {"url": "https://a.ch/1", "text": "Igelball"},
    ]


# ── Ausbaustufe 3: Duplikatpruefung mit Rueckfrage ───────────────────────────

TREFFER = [{
    "titel": "Lieblingslied auflegen", "aehnlich_zu": "Musik hören",
    "stufe": "Hoch", "kategorie": "Ablenkung",
    "begruendung": "Beide beschreiben gezieltes Musikhoeren.",
    "sicherheit": "unsicher",
}]


def uebernehmen_liste():
    return [({"number": 7}, {"art": "neu", "stufe": "Hoch", "kategorie": "Ablenkung",
                             "titel": "Lieblingslied auflegen", "emoji": "🎵",
                             "beschreibung": "Ein Lied aussuchen und nur darauf achten.",
                             "tipp": ""})]


def test_nachfrage_uebernehmen_laesst_den_vorschlag_drin(capsys):
    offen, ablehnungen = vh.nachfragen(TREFFER, uebernehmen_liste(), {}, eingabe=lambda _: "ü")
    assert offen == []
    assert ablehnungen == []
    ausgabe = capsys.readouterr().out
    assert "Musik hören" in ausgabe
    assert "Beide beschreiben" in ausgabe, "die Begruendung muss sichtbar sein"


def test_nachfrage_weiter_nimmt_den_vorschlag_heraus():
    raus, _ = vh.nachfragen(TREFFER, uebernehmen_liste(), {}, eingabe=lambda _: "w")
    assert raus == [7]


def test_nachfrage_akzeptiert_grossschreibung_und_leerzeichen():
    raus, _ = vh.nachfragen(TREFFER, uebernehmen_liste(), {}, eingabe=lambda _: " W ")
    assert raus == [7]


def test_nachfrage_fragt_erneut_bei_unsinniger_eingabe():
    antworten = iter(["x", "", "w"])
    raus, _ = vh.nachfragen(TREFFER, uebernehmen_liste(), {},
                            eingabe=lambda _: next(antworten))
    assert raus == [7]


def test_nachfrage_ohne_tastatur_ueberspringt_sicherheitshalber():
    """Laeuft das Skript ohne Eingabemoeglichkeit, wird NICHT stillschweigend
    uebernommen – lieber bleibt das Issue offen."""
    def keine_tastatur(_):
        raise EOFError

    raus, ablehnungen = vh.nachfragen(TREFFER, uebernehmen_liste(), {}, eingabe=keine_tastatur)
    assert raus == [7]
    assert ablehnungen == []


def test_treffer_ohne_passendes_issue_wird_ignoriert():
    """Nennt die KI einen Titel, den es hier gar nicht gibt, darf nichts passieren."""
    fremd = [dict(TREFFER[0], titel="Gibt es nicht")]
    raus, _ = vh.nachfragen(fremd, uebernehmen_liste(), {}, eingabe=lambda _: "w")
    assert raus == []


# ── Abschlusspruefung I-1: Rueckzuordnung eines Treffers zum richtigen Issue ──


def _neu(nummer, titel, stufe="Hoch", kategorie="Ablenkung"):
    return ({"number": nummer},
            {"art": "neu", "stufe": stufe, "kategorie": kategorie, "titel": titel,
             "emoji": "🙂", "beschreibung": f"Beschreibung von {titel}.", "tipp": ""})


def _aenderung(nummer, titel, stufe="Hoch", kategorie="Ablenkung"):
    return ({"number": nummer},
            {"art": "aenderung", "stufe": stufe, "kategorie": kategorie,
             "titel": titel, "original": titel})


def _treffer(titel, stufe="Hoch", kategorie="Ablenkung"):
    return [{"titel": titel, "aehnlich_zu": "Musik hören", "stufe": stufe,
             "kategorie": kategorie, "begruendung": "Dieselbe Handlung.",
             "sicherheit": "unsicher"}]


def test_nachfrage_trifft_nie_eine_aenderung():
    """Eine Aenderung behaelt im Regelfall ihren Titel – ein neuer Skill kann
    denselben tragen. Zugeordnet wurde frueher allein ueber den Titel, ueber
    ganz `uebernehmen`; im dict gewann der letzte Eintrag. Ergebnis: die
    Dublette wurde eingetragen und stattdessen die Aenderung herausgeworfen,
    die laut CLAUDE.md gar nicht geprueft wird. Geprueft werden nur neue
    Skills – eine Aenderung darf durch eine Rueckfrage NIEMALS herausfallen.
    """
    uebernehmen = [_neu(101, "Ammoniak riechen"), _aenderung(102, "Ammoniak riechen")]
    raus, _ = vh.nachfragen(_treffer("Ammoniak riechen"), uebernehmen, {},
                            eingabe=lambda _: "w")
    assert raus == [101], "der neue Skill muss raus, die Aenderung bleibt"


def test_nachfrage_zu_einer_aenderung_allein_fragt_gar_nicht():
    """Ohne einen passenden NEUEN Vorschlag gibt es nichts zu fragen."""
    uebernehmen = [_aenderung(102, "Ammoniak riechen")]
    raus, _ = vh.nachfragen(_treffer("Ammoniak riechen"), uebernehmen, {},
                            eingabe=lambda _: "w")
    assert raus == []


def test_nachfrage_unterscheidet_zwei_neue_mit_gleichem_titel():
    """Zwei neue Vorschlaege mit demselben Titel in verschiedenen Stufen:
    Stufe und Kategorie stehen im Treffer und machen die Zuordnung eindeutig."""
    uebernehmen = [
        _neu(1, "Kaltes Wasser", "Hoch", "Ablenkung"),
        _neu(2, "Kaltes Wasser", "Tief", "Ruhe"),
    ]
    raus, _ = vh.nachfragen(_treffer("Kaltes Wasser", "Tief", "Ruhe"), uebernehmen, {},
                            eingabe=lambda _: "w")
    assert raus == [2]


def test_nachfrage_findet_den_vorschlag_auch_bei_abweichender_stufe_im_treffer():
    """Rueckfallweg: Das Antwortschema kennt nur „Zeichenkette" – ob das Modell
    in `stufe`/`kategorie` den Vorschlag oder den aehnlichen Bestandsskill
    meint, laesst sich nicht erzwingen (der Prompt sagt es, mehr geht nicht).
    Nennt es die Werte des Bestandsskills, faende ein reiner
    Dreier-Schluessel nichts und die Rueckfrage entfiele lautlos. Solange der
    Titel unter den neuen Vorschlaegen eindeutig ist, greift deshalb er.
    """
    uebernehmen = [_neu(5, "Kaltes Wasser", "Hoch", "Ablenkung")]
    raus, _ = vh.nachfragen(_treffer("Kaltes Wasser", "Tief", "Ruhe"), uebernehmen, {},
                            eingabe=lambda _: "w")
    assert raus == [5]


def test_nachfrage_ueberspringt_einen_unbrauchbaren_treffer_und_fragt_zum_naechsten():
    """Zweite Schutzebene hinter dem Typfilter in `duplikat.pruefe_duplikate`:
    Ein Treffer mit falsch getyptem Titel waere als dict-Schluessel ein
    `TypeError: unhashable type`. Er faellt weg, ohne die Rueckfrage zu den
    uebrigen Treffern mitzureissen."""
    uebernehmen = [_neu(1, "Kaltes Wasser"), _neu(2, "Warme Dusche")]
    treffer = _treffer("Warme Dusche")
    treffer.insert(0, dict(treffer[0], titel=["Kaltes Wasser"]))
    raus, _ = vh.nachfragen(treffer, uebernehmen, {}, eingabe=lambda _: "w")
    assert raus == [2]


# ── Ausbaustufe 3 Nachbesserung: Verdrahtung in main() ───────────────────────
#
# nachfragen() allein zu testen deckt NICHT ab, dass main() die Pruefung
# ueberhaupt richtig aufruft: nur fuer neue Skills, nur mit Schluessel, und
# ohne dass ein werfendes client_bauen() den ganzen Lauf mitreisst. Genau das
# war die Luecke, die eine Pruefung an dieser Stelle fand (die Duplikatpruefung
# lief unter einer Mutation auch fuer Aenderungen mit, ohne dass ein Test rot
# wurde).

def test_main_ruft_duplikatpruefung_nur_fuer_neue_skills_auf(monkeypatch):
    """Eine Aenderung zeigt schon ueber Stufe/Kategorie/Titel auf einen
    bestimmten vorhandenen Skill – "aehnelt einem vorhandenen Skill" ist dort
    keine sinnvolle Frage. Nur neue Skills duerfen an pruefe_duplikate() gehen,
    auch wenn im selben Lauf beide Arten vorkommen."""
    monkeypatch.setattr(vh, "hole_issues", lambda: [
        freigegebenes_issue(1, NEUER_SKILL),
        freigegebenes_issue(2, AENDERUNG),
    ])
    monkeypatch.setattr(vh, "lade_datenstand", lambda: DATEN_MIT_SKILL)
    monkeypatch.setattr(vh, "issue_schliessen", lambda nummer: None)
    monkeypatch.setattr(
        vh.subprocess, "run", lambda *a, **k: types.SimpleNamespace(returncode=0)
    )
    monkeypatch.setattr(
        vh, "in_daten_uebernehmen",
        lambda pfad, aenderungen, neue: len(aenderungen) + len(neue),
    )

    monkeypatch.setattr(vh.duplikat, "schluessel_finden", lambda projekt: "fake-schluessel")
    monkeypatch.setattr(vh.duplikat, "client_bauen", lambda schluessel: object())
    gesehen = []

    def gefaelscht(neue, bestand, client):
        gesehen.append([n["titel"] for n in neue])
        return []

    monkeypatch.setattr(vh.duplikat, "pruefe_duplikate", gefaelscht)

    vh.main()

    assert gesehen == [["Spazieren gehen"]], (
        "nur der neue Skill darf geprueft werden, die Aenderung nicht"
    )


def test_main_ruft_duplikatpruefung_nicht_ohne_neue_skills(monkeypatch):
    """Nur eine Aenderung im Lauf, kein neuer Skill: pruefe_duplikate() darf gar
    nicht erst aufgerufen werden – ohne neue Skills gibt es nichts zu pruefen.

    Absichtlich KEIN "wirft AssertionError, wenn aufgerufen": main() faengt seit
    dem Client-Bau-Fix (siehe test_main_faengt_einen_werfenden_client_bauen_ab)
    JEDE Ausnahme aus diesem Block ab und laeuft normal weiter – ein
    AssertionError als Wachposten wuerde also lautlos verschluckt und die
    Pruefung waere wertlos. Stattdessen wird der Aufruf aufgezeichnet und NACH
    main() geprueft.
    """
    monkeypatch.setattr(vh, "hole_issues", lambda: [freigegebenes_issue(2, AENDERUNG)])
    monkeypatch.setattr(vh, "lade_datenstand", lambda: DATEN_MIT_SKILL)
    monkeypatch.setattr(vh, "issue_schliessen", lambda nummer: None)
    monkeypatch.setattr(
        vh.subprocess, "run", lambda *a, **k: types.SimpleNamespace(returncode=0)
    )
    monkeypatch.setattr(
        vh, "in_daten_uebernehmen",
        lambda pfad, aenderungen, neue: len(aenderungen) + len(neue),
    )

    monkeypatch.setattr(vh.duplikat, "schluessel_finden", lambda projekt: "fake-schluessel")

    client_bauen_aufrufe = []
    monkeypatch.setattr(
        vh.duplikat, "client_bauen", lambda *a, **k: client_bauen_aufrufe.append(1)
    )
    pruefe_aufrufe = []
    monkeypatch.setattr(
        vh.duplikat, "pruefe_duplikate", lambda *a, **k: pruefe_aufrufe.append(1)
    )

    vh.main()

    assert client_bauen_aufrufe == [], "ohne neue Skills darf kein Client gebaut werden"
    assert pruefe_aufrufe == [], "ohne neue Skills darf nicht geprueft werden"


def test_main_ruft_duplikatpruefung_nicht_ohne_schluessel(monkeypatch):
    """Ohne Schluessel entfaellt die Pruefung kommentarlos – client_bauen() darf
    dann nicht einmal versucht werden. Ginge der Schluessel-Filter verloren,
    wuerde client_bauen() mit dem echten anthropic-Paket installiert einen
    echten Client bauen und pruefe_duplikate() einen echten Netzversuch
    ausloesen, obwohl kein Schluessel hinterlegt ist – hier unabhaengig davon
    festgenagelt, ob `anthropic` in der Testumgebung installiert ist oder
    nicht, weil client_bauen() direkt durch eine Attrappe ersetzt wird.

    Aufzeichnen statt werfen (siehe Begruendung in
    test_main_ruft_duplikatpruefung_nicht_ohne_neue_skills): main() faengt
    Ausnahmen aus diesem Block ab, ein Wachposten-AssertionError wuerde also
    nichts beweisen.
    """
    monkeypatch.setattr(vh, "hole_issues", lambda: [freigegebenes_issue(1, NEUER_SKILL)])
    monkeypatch.setattr(vh, "lade_datenstand", lambda: DATEN_MIT_SKILL)
    monkeypatch.setattr(vh, "issue_schliessen", lambda nummer: None)
    monkeypatch.setattr(
        vh.subprocess, "run", lambda *a, **k: types.SimpleNamespace(returncode=0)
    )
    monkeypatch.setattr(
        vh, "in_daten_uebernehmen",
        lambda pfad, aenderungen, neue: len(aenderungen) + len(neue),
    )

    monkeypatch.setattr(vh.duplikat, "schluessel_finden", lambda projekt: None)

    client_bauen_aufrufe = []
    monkeypatch.setattr(
        vh.duplikat, "client_bauen", lambda *a, **k: client_bauen_aufrufe.append(1)
    )

    vh.main()

    assert client_bauen_aufrufe == [], (
        "ohne Schluessel haette client_bauen() nicht gerufen werden duerfen"
    )


def test_main_faengt_einen_werfenden_client_bauen_ab(monkeypatch, capsys):
    """Wirft schon der Bau des Clients (ungueltiger Schluessel, fehlendes Paket,
    …), liegt das AUSSERHALB der eigenen Absicherung von pruefe_duplikate():
    client_bauen() wird ausgewertet, BEVOR pruefe_duplikate() ueberhaupt
    laeuft. Ohne ein eigenes Sicherheitsnetz in main() stuerzt der ganze Lauf
    ab – genau die Zusage, die Task 3 fuer pruefe_duplikate() schon abgesichert
    hat, waere eine Ebene hoeher wieder aufgerissen."""
    monkeypatch.setattr(vh, "hole_issues", lambda: [freigegebenes_issue(1, NEUER_SKILL)])
    monkeypatch.setattr(vh, "lade_datenstand", lambda: DATEN_MIT_SKILL)
    monkeypatch.setattr(vh, "issue_schliessen", lambda nummer: None)
    monkeypatch.setattr(
        vh.subprocess, "run", lambda *a, **k: types.SimpleNamespace(returncode=0)
    )
    aufrufe = []

    def uebernehmen(pfad, aenderungen, neue):
        aufrufe.append([n["titel"] for n in neue])
        return len(aenderungen) + len(neue)

    monkeypatch.setattr(vh, "in_daten_uebernehmen", uebernehmen)

    monkeypatch.setattr(vh.duplikat, "schluessel_finden", lambda projekt: "fake-schluessel")

    def platzt(schluessel):
        raise RuntimeError("kaputter Schluessel")

    monkeypatch.setattr(vh.duplikat, "client_bauen", platzt)

    # Wird client_bauen() aufgeloest, BEVOR pruefe_duplikate() aufgerufen wird
    # (die Reihenfolge, die der Fix verlangt), erreicht dieser Aufruf hier nie
    # etwas – weder in der reparierten noch in der urspruenglich fehlerhaften
    # Fassung, denn `client_bauen(schluessel)` wird als Ausdruck ausgewertet,
    # BEVOR der Funktionsaufruf von pruefe_duplikate() ueberhaupt beginnt.
    # Aufzeichnen statt werfen, aus demselben Grund wie in den beiden Tests
    # oben: main() faengt Ausnahmen aus diesem Block ab.
    pruefe_aufrufe = []
    monkeypatch.setattr(
        vh.duplikat, "pruefe_duplikate", lambda *a, **k: pruefe_aufrufe.append(1)
    )

    vh.main()  # darf NICHT platzen, obwohl client_bauen() wirft

    ausgabe = capsys.readouterr().out
    assert "uebersprungen" in ausgabe
    assert "RuntimeError" in ausgabe
    assert pruefe_aufrufe == [], "pruefe_duplikate() haette nie erreicht werden duerfen"
    assert aufrufe == [["Spazieren gehen"]], (
        "die Uebernahme muss trotzdem normal weiterlaufen und den Skill schreiben"
    )


# ── Abschlusspruefung C-1: auch das VERARBEITEN der Antwort ist abgesichert ──
#
# Die beiden bereits behobenen Stellen betrafen das BESCHAFFEN der Antwort
# (`antwort.content[0]`, `client_bauen`). Die dritte lag eine Ebene hoeher:
# alles, was NACH `pruefe_duplikate()` mit dem Ergebnis geschieht, stand
# ausserhalb jeder Absicherung.


def _duplikat_lauf(monkeypatch, issues, pruefe, aufrufe, eingabe=None):
    """Stellt main() so, dass nur die Duplikatpruefung interessant ist.

    `aufrufe` sammelt, was in_daten_uebernehmen zu sehen bekaeme – daran
    haengt die Zusicherung „die Uebernahme laeuft weiter".
    """
    monkeypatch.setattr(vh, "hole_issues", lambda: issues)
    monkeypatch.setattr(vh, "lade_datenstand", lambda: DATEN_MIT_SKILL)
    monkeypatch.setattr(vh, "issue_schliessen", lambda nummer: None)
    monkeypatch.setattr(
        vh.subprocess, "run", lambda *a, **k: types.SimpleNamespace(returncode=0)
    )

    def uebernehmen(pfad, aenderungen, neue):
        aufrufe.append(([d["titel"] for d in aenderungen], [d["titel"] for d in neue]))
        return len(aenderungen) + len(neue)

    monkeypatch.setattr(vh, "in_daten_uebernehmen", uebernehmen)
    monkeypatch.setattr(vh.duplikat, "schluessel_finden", lambda projekt: "fake-schluessel")
    monkeypatch.setattr(vh.duplikat, "client_bauen", lambda schluessel: object())
    monkeypatch.setattr(vh.duplikat, "pruefe_duplikate", pruefe)
    if eingabe is not None:
        echte = vh.nachfragen
        monkeypatch.setattr(
            vh, "nachfragen", lambda t, u, b: echte(t, u, b, eingabe=eingabe)
        )


def test_main_ueberlebt_treffer_mit_unbrauchbaren_feldern(monkeypatch, capsys):
    """Ein Treffer, dessen `titel` keine Zeichenkette ist, wurde als
    dict-Schluessel benutzt: `TypeError: unhashable type: 'list'`, roher
    Traceback, ganzer Uebernahmelauf tot. Hier bewusst an `pruefe_duplikate`
    vorbei eingespeist – der Filter dort ist die erste Abwehrlinie, diese
    Zusicherung muss aber auch ohne ihn halten."""
    aufrufe = []
    kaputt = [{
        "titel": ["Spazieren gehen"], "aehnlich_zu": "Musik hören",
        "stufe": "Hoch", "kategorie": "Ablenkung", "begruendung": "…",
    }]
    _duplikat_lauf(
        monkeypatch, [freigegebenes_issue(1, NEUER_SKILL)],
        lambda neue, bestand, client: kaputt, aufrufe,
    )

    vh.main()  # darf NICHT platzen

    assert aufrufe == [([], ["Spazieren gehen"])], (
        "die Uebernahme muss den Skill trotzdem schreiben"
    )


def test_main_ueberlebt_einen_fehler_beim_verarbeiten_der_treffer(monkeypatch, capsys):
    """Der try-Block umschloss nur das Beschaffen der Antwort. Alles, was
    danach mit ihr geschieht – die Rueckfrage und das Umsortieren – muss
    ebenfalls darin liegen, sonst reisst ein Fehler dort den ganzen Lauf mit.
    """
    aufrufe = []
    _duplikat_lauf(
        monkeypatch, [freigegebenes_issue(1, NEUER_SKILL)],
        lambda neue, bestand, client: TREFFER, aufrufe,
    )

    def platzt(treffer, uebernehmen, bestand):
        raise RuntimeError("beim Verarbeiten geplatzt")

    monkeypatch.setattr(vh, "nachfragen", platzt)

    vh.main()  # darf NICHT platzen

    ausgabe = capsys.readouterr().out
    assert "uebersprungen" in ausgabe
    assert "RuntimeError" in ausgabe
    assert aufrufe == [([], ["Spazieren gehen"])], (
        "die Uebernahme muss trotzdem normal weiterlaufen"
    )


# ── Abschlusspruefung I-1: die Rueckfrage trifft den richtigen Vorschlag ─────

AENDERUNG_GLEICHER_TITEL = {**AENDERUNG, "titel": "Musik hören"}


def test_main_wirft_bei_gleichem_titel_die_aenderung_nicht_heraus(monkeypatch, capsys):
    """Ein neuer Skill und eine Aenderung mit demselben Titel: Die KI meldet
    den NEUEN Skill, der Mensch waehlt „weiter". Frueher wurde der neue Skill
    trotzdem eingetragen und stattdessen die Aenderung verworfen – das
    Gegenteil der Anweisung, und die Dublette landete in den Daten."""
    aufrufe = []
    _duplikat_lauf(
        monkeypatch,
        [freigegebenes_issue(1, BEISPIEL), freigegebenes_issue(2, AENDERUNG_GLEICHER_TITEL)],
        lambda neue, bestand, client: [{
            "titel": "Musik hören", "aehnlich_zu": "Musik hören",
            "stufe": "Hoch", "kategorie": "Ablenkung",
            "begruendung": "Dieselbe Handlung.", "sicherheit": "unsicher",
        }],
        aufrufe,
        eingabe=lambda _: "w",
    )

    vh.main()

    assert aufrufe == [(["Musik hören"], [])], (
        "die Aenderung muss bleiben, nur der neue Skill faellt heraus"
    )
    ausgabe = capsys.readouterr().out
    assert "#1" in ausgabe, "das Issue des neuen Skills muss als abgelehnt erscheinen"
    assert "#2" not in ausgabe, "die Aenderung darf nicht abgelehnt werden"


# ── Task 2: beide Eintraege im Volltext ──────────────────────────────────────

BESTAND_ANZEIGE = {
    "hoch": {"kategorien": [{"label": "Ablenkung", "skills": [
        {"e": "🎧", "t": "Musik hören", "b": "Ein Lied auflegen und zuhoeren.",
         "tip": "💡 Kopfhoerer", "von": "Max", "erg": ""},
    ]}]},
    "mittel": {"kategorien": []},
    "tief": {"kategorien": []},
}


def test_skill_im_bestand_findet_ueber_alle_stufen():
    gefunden = vh.skill_im_bestand(BESTAND_ANZEIGE, "Musik hören")
    assert gefunden["b"] == "Ein Lied auflegen und zuhoeren."


def test_skill_im_bestand_ohne_treffer_ist_none():
    assert vh.skill_im_bestand(BESTAND_ANZEIGE, "Gibt es nicht") is None


def test_gegenueberstellung_zeigt_beide_beschreibungen():
    neu = {"emoji": "🎵", "titel": "Lieblingslied auflegen",
           "beschreibung": "Ein Lied aussuchen und nur darauf achten.",
           "tipp": "", "stufe": "Hoch", "kategorie": "Ablenkung"}
    alt = vh.skill_im_bestand(BESTAND_ANZEIGE, "Musik hören")
    t = {"titel": "Lieblingslied auflegen", "aehnlich_zu": "Musik hören",
         "stufe": "Hoch", "kategorie": "Ablenkung",
         "begruendung": "Beide beschreiben gezieltes Musikhoeren.",
         "sicherheit": "unsicher"}
    text = vh.gegenueberstellung(neu, alt, t)
    assert "Ein Lied aussuchen und nur darauf achten." in text
    assert "Ein Lied auflegen und zuhoeren." in text, "der vorhandene Text fehlt"
    assert "unsicher" in text.lower()
    assert "Beide beschreiben gezieltes Musikhoeren." in text


def test_gegenueberstellung_ohne_alten_eintrag_sagt_es():
    neu = {"emoji": "🎵", "titel": "Neu", "beschreibung": "Text.", "tipp": "",
           "stufe": "Hoch", "kategorie": "Ablenkung"}
    t = {"titel": "Neu", "aehnlich_zu": "Verschwunden", "stufe": "Hoch",
         "kategorie": "Ablenkung", "begruendung": "…", "sicherheit": "sicher"}
    text = vh.gegenueberstellung(neu, None, t)
    assert "Verschwunden" in text
    assert "nicht gefunden" in text.lower()


# ── Task 3: Drei Antworten und die Begruendung ───────────────────────────────


def uebernehmen_neu():
    return [({"number": 7}, {"art": "neu", "stufe": "Hoch", "kategorie": "Ablenkung",
              "titel": "Lieblingslied auflegen", "emoji": "🎵",
              "beschreibung": "Ein Lied aussuchen.", "tipp": ""})]


TREFFER_NEU = [{"titel": "Lieblingslied auflegen", "aehnlich_zu": "Musik hören",
                "stufe": "Hoch", "kategorie": "Ablenkung",
                "begruendung": "Beide beschreiben gezieltes Musikhoeren.",
                "sicherheit": "sicher"}]


def test_ablehnen_sammelt_nummer_und_grund():
    antworten = iter(["a", "Steht schon drin als Musik hören."])
    raus, ablehnungen = vh.nachfragen(TREFFER_NEU, uebernehmen_neu(), BESTAND_ANZEIGE,
                                      eingabe=lambda _: next(antworten))
    assert raus == [7], "abgelehnt heisst auch: nicht eintragen"
    assert ablehnungen == [(7, "Steht schon drin als Musik hören.")]


def test_ablehnen_verlangt_eine_begruendung():
    """Eine leere Begruendung waere fuer die einreichende Person wertlos."""
    antworten = iter(["a", "   ", "", "Doppelt."])
    raus, ablehnungen = vh.nachfragen(TREFFER_NEU, uebernehmen_neu(), BESTAND_ANZEIGE,
                                      eingabe=lambda _: next(antworten))
    assert ablehnungen == [(7, "Doppelt.")]


def test_uebernehmen_sammelt_keine_ablehnung():
    raus, ablehnungen = vh.nachfragen(TREFFER_NEU, uebernehmen_neu(), BESTAND_ANZEIGE,
                                      eingabe=lambda _: "ü")
    assert (raus, ablehnungen) == ([], [])


def test_weiter_sammelt_keine_ablehnung():
    raus, ablehnungen = vh.nachfragen(TREFFER_NEU, uebernehmen_neu(), BESTAND_ANZEIGE,
                                      eingabe=lambda _: "w")
    assert (raus, ablehnungen) == ([7], [])


def test_ohne_tastatur_wird_nicht_abgelehnt():
    """Ohne Eingabemoeglichkeit darf NICHTS auf GitHub geschrieben werden."""
    def keine_tastatur(_):
        raise EOFError

    raus, ablehnungen = vh.nachfragen(TREFFER_NEU, uebernehmen_neu(), BESTAND_ANZEIGE,
                                      eingabe=keine_tastatur)
    assert raus == [7]
    assert ablehnungen == [], "ohne Rueckfrage keine Ablehnung"


def test_abbruch_mitten_in_der_begruendung_lehnt_nicht_ab():
    """Endet die Eingabe mitten in der Begruendung (EOF – kein Mensch am
    Bildschirm, geschlossene Eingabe, Strg+Z), darf keine halbe Ablehnung
    zurueckbleiben: uebersprungen ja, abgelehnt nein.

    Bewusst EOF und nicht Strg+C: Ein KeyboardInterrupt nimmt einen anderen
    Weg – er wird hier nirgends gefangen und beendet den ganzen Lauf, und zwar
    noch vor `in_daten_uebernehmen`. Auch das ist sicher (nichts geschrieben,
    kein Issue veraendert), aber es ist ein anderer Fall als dieser."""
    antworten = iter(["a"])

    def dann_schluss(_):
        try:
            return next(antworten)
        except StopIteration:
            raise EOFError

    raus, ablehnungen = vh.nachfragen(TREFFER_NEU, uebernehmen_neu(), BESTAND_ANZEIGE,
                                      eingabe=dann_schluss)
    assert ablehnungen == []
    assert raus == [7]


# ── Task 4: Ablehnungen ausfuehren, automatische Faelle nach Rueckfrage ─────


def test_issue_ablehnen_kommentiert_labelt_und_schliesst(monkeypatch):
    aufrufe = []
    monkeypatch.setattr(vh.subprocess, "run",
                        lambda befehl, **k: aufrufe.append(befehl) or types.SimpleNamespace(returncode=0))
    vh.issue_ablehnen(7, "Steht schon drin.")
    flach = [" ".join(b) for b in aufrufe]
    assert any("comment" in b and "Steht schon drin." in b for b in flach)
    assert any("abgelehnt" in b for b in flach), "das Label fehlt"
    assert any("close" in b for b in flach)


# ── Rueckfrage zu den automatisch aussortierten Vorschlaegen ──────────
#
# Kein Vorschlag wird mehr allein wegen einer Codepruefung abgelehnt. Jeder
# Fall wird vorgelegt; der Mensch entscheidet ueber Ablehnung UND Wortlaut.

FALL = [({"number": 9, "title": "Test"}, "Kategorie existiert nicht")]


def antworten(*folge):
    """Beantwortet die Rueckfragen der Reihe nach."""
    rest = iter(folge)
    return lambda _: next(rest)


def test_weiter_entscheidet_nichts():
    """Ohne Antwort des Menschen passiert nichts - der Vorschlag bleibt offen
    und der naechste Lauf legt ihn wieder vor."""
    assert vh.automatische_faelle_klaeren(FALL, eingabe=antworten("w")) == []


def test_kommentieren_laesst_das_issue_offen():
    ergebnis = vh.automatische_faelle_klaeren(FALL, eingabe=antworten("k", ""))
    assert len(ergebnis) == 1
    nummer, aktion, text = ergebnis[0]
    assert (nummer, aktion) == (9, "kommentieren")
    # Leere Eingabe uebernimmt den vorgeschlagenen Text.
    assert "Kategorie existiert nicht" in text


def test_ablehnen_uebernimmt_den_eigenen_wortlaut():
    """Der Mensch entscheidet nicht nur OB, sondern auch WIE begruendet wird -
    der technische Grund taugt selten als Rueckmeldung an eine fremde Person."""
    ergebnis = vh.automatische_faelle_klaeren(
        FALL, eingabe=antworten("a", "Passt thematisch nicht zur Liste.")
    )
    assert ergebnis == [(9, "ablehnen", "Passt thematisch nicht zur Liste.")]


def test_rueckfrage_ohne_tastatur_entscheidet_nichts():
    """Ohne Eingabemoeglichkeit (Doppelklick ohne Konsole, Pipe) darf die
    Rueckfrage nicht haengen und nichts entscheiden."""

    def keine_tastatur(_):
        raise EOFError

    assert vh.automatische_faelle_klaeren(FALL, eingabe=keine_tastatur) == []


def test_abgelehnte_bezugsquelle_nennt_die_moegliche_ursache(capsys):
    """Diese Ablehnung kann es nicht geben, wenn Worker und Build gleich
    ticken - der Worker hat denselben Link schon geprueft. Der Hinweis muss
    beim Fall stehen, wo entschieden wird."""
    faelle = [({"number": 9, "title": "Test"},
               "Bezugsquelle abgelehnt: Linkverkuerzer sind nicht erlaubt.")]
    vh.automatische_faelle_klaeren(faelle, eingabe=antworten("w"))

    ausgabe = capsys.readouterr().out
    assert "worker/validate.js" in ausgabe
    # Die harmlose Ursache muss mitstehen, sonst schickt der Hinweis den
    # Menschen auf eine Fehlersuche in Code, der in Ordnung ist.
    assert "aelter" in ausgabe or "älter" in ausgabe


def test_hinweis_erscheint_nur_bei_bezugsquellen(capsys):
    vh.automatische_faelle_klaeren(FALL, eingabe=antworten("w"))
    assert "worker/validate.js" not in capsys.readouterr().out


def test_main_lehnt_erst_nach_dem_schreiben_ab(tmp_path, monkeypatch):
    """Die Reihenfolge ist die Zusicherung: erst die Daten, dann GitHub."""
    reihenfolge = []
    aufrufe = []
    antworten = iter(["a", "Steht schon drin."])
    # Genau ein Treffer, der Mensch lehnt ihn beim Nachfragen explizit ab
    # (mit Begruendung) – das fuellt vh.main()s `ablehnungen`-Liste mit genau
    # einem Eintrag, der danach ueber issue_ablehnen() geschrieben wird.
    _duplikat_lauf(
        monkeypatch, [freigegebenes_issue(1, NEUER_SKILL)],
        lambda neue, bestand, client: [{
            "titel": "Spazieren gehen", "aehnlich_zu": "Musik hören",
            "stufe": "Hoch", "kategorie": "Ablenkung",
            "begruendung": "Dieselbe Handlung.", "sicherheit": "unsicher",
        }],
        aufrufe,
        eingabe=lambda _: next(antworten),
    )
    # Die drei entscheidenden Schreibvorgaenge werden erst hier ueberschrieben
    # (nach _duplikat_lauf, das issue_schliessen/in_daten_uebernehmen bereits
    # setzt) – nur so landen ihre Aufrufe in derselben Reihenfolge-Liste.
    monkeypatch.setattr(vh, "in_daten_uebernehmen",
                        lambda *a, **k: reihenfolge.append("daten") or 1)
    monkeypatch.setattr(vh, "issue_ablehnen",
                        lambda *a, **k: reihenfolge.append("ablehnen"))
    monkeypatch.setattr(vh, "issue_schliessen",
                        lambda *a, **k: reihenfolge.append("schliessen"))

    vh.main()

    assert reihenfolge.index("daten") < reihenfolge.index("ablehnen")


def test_fehler_beim_ablehnen_bricht_den_lauf_nicht_ab(capsys, monkeypatch):
    """Die Uebernahme steht hier schon in den Daten – ein Abbruch waere fatal."""
    aufrufe = []
    antworten = iter(["a", "Steht schon drin."])
    _duplikat_lauf(
        monkeypatch, [freigegebenes_issue(1, NEUER_SKILL)],
        lambda neue, bestand, client: [{
            "titel": "Spazieren gehen", "aehnlich_zu": "Musik hören",
            "stufe": "Hoch", "kategorie": "Ablenkung",
            "begruendung": "Dieselbe Handlung.", "sicherheit": "unsicher",
        }],
        aufrufe,
        eingabe=lambda _: next(antworten),
    )

    def schlaegt_wie_gh_fehl(nummer, grund):
        raise subprocess.CalledProcessError(1, ["gh"])

    monkeypatch.setattr(vh, "issue_ablehnen", schlaegt_wie_gh_fehl)

    vh.main()  # darf NICHT platzen

    ausgabe = capsys.readouterr().out
    assert "von Hand" in ausgabe


def test_automatischer_fall_wird_nicht_ein_zweites_mal_erfragt(monkeypatch):
    """`abgelehnt` enthaelt auch die bei der Duplikat-Rueckfrage uebersprungenen
    Issues (ueber `raus`). Wuerde main() die ganze Liste an
    automatische_faelle_klaeren() weiterreichen, bekaeme der Mensch fuer
    genau das Issue, das er soeben mit „weiter" beantwortet hat, eine zweite
    Rueckfrage."""
    aufrufe = []
    gefragt = []
    _duplikat_lauf(
        monkeypatch, [freigegebenes_issue(1, NEUER_SKILL)],
        lambda neue, bestand, client: [{
            "titel": "Spazieren gehen", "aehnlich_zu": "Musik hören",
            "stufe": "Hoch", "kategorie": "Ablenkung",
            "begruendung": "Dieselbe Handlung.", "sicherheit": "unsicher",
        }],
        aufrufe,
        eingabe=lambda _: "w",
    )

    echte = vh.automatische_faelle_klaeren

    def aufgezeichnet(faelle, eingabe=input):
        gefragt.append([i["number"] for i, _ in faelle])
        return echte(faelle, eingabe=eingabe)

    monkeypatch.setattr(vh, "automatische_faelle_klaeren", aufgezeichnet)

    vh.main()

    assert gefragt == [[]], "Issue #1 wurde beim Nachfragen schon beantwortet"


# ── Fix-Runde nach Pruefung: automatischer Pfad, Widerspruch, Meldungstext ──


def _automatischer_lauf(monkeypatch, entscheidungen):
    """Ein Lauf mit genau einem automatisch aussortierten Vorschlag (Issue #1,
    erfundene Kategorie). Liefert die abgesetzten gh-Befehle."""
    monkeypatch.setattr(vh, "hole_issues", lambda: [
        freigegebenes_issue(1, {**BEISPIEL, "kategorie": "Erfunden"}),
    ])
    monkeypatch.setattr(vh, "lade_datenstand", lambda: BESTAND)
    monkeypatch.setattr(vh, "in_daten_uebernehmen", lambda pfad, aenderungen, neue: 0)
    monkeypatch.setattr(vh, "automatische_faelle_klaeren", lambda faelle: entscheidungen)
    aufrufe = []
    monkeypatch.setattr(vh.subprocess, "run",
                        lambda befehl, **k: aufrufe.append(befehl) or types.SimpleNamespace(returncode=0))
    vh.main()
    return [" ".join(b) for b in aufrufe]


def test_kommentieren_schliesst_und_labelt_nicht(monkeypatch):
    """„Nur kommentieren" laesst das Issue offen: der Fall ist oft behebbar
    (Kategorie zuerst anlegen) und soll beim naechsten Lauf wieder kommen."""
    flach = _automatischer_lauf(monkeypatch, [(1, "kommentieren", "Fehlt noch.")])

    assert any("comment" in b for b in flach), "der Kommentar muss geschrieben werden"
    assert not any("close" in b for b in flach), "kommentieren darf nicht schliessen"
    assert not any("--add-label" in b for b in flach), "kommentieren darf nicht labeln"


def test_ablehnen_schliesst_und_labelt(monkeypatch):
    """Der Gegenpol: Hat der Mensch „ablehnen" gewaehlt, wird auch wirklich
    abgelehnt – Kommentar, Label, geschlossen."""
    flach = _automatischer_lauf(monkeypatch, [(1, "ablehnen", "Passt nicht.")])

    assert any("comment" in b for b in flach)
    assert any("--add-label abgelehnt" in b for b in flach)
    assert any("close" in b for b in flach)


def test_ohne_entscheidung_geschieht_gar_nichts(monkeypatch):
    """Der Kern der Zusicherung: Ohne Antwort des Menschen fasst der Lauf das
    Issue nicht an. Keine Ablehnung entsteht allein aus einer Codepruefung."""
    flach = _automatischer_lauf(monkeypatch, [])

    assert not any("comment" in b for b in flach)
    assert not any("close" in b for b in flach)
    assert not any("--add-label" in b for b in flach)


def test_erfolgreich_abgelehntes_issue_erscheint_nicht_als_bleibt_offen(monkeypatch, capsys):
    """Ein per `a` abgelehntes und erfolgreich geschlossenes Issue darf nicht
    zusaetzlich als "bleibt offen" auftauchen – das waere eine falsche Aussage
    ueber einen Vorgang, den das Programm selbst gerade ausgefuehrt hat."""
    aufrufe = []
    antworten = iter(["a", "Steht schon drin."])
    _duplikat_lauf(
        monkeypatch, [freigegebenes_issue(1, NEUER_SKILL)],
        lambda neue, bestand, client: [{
            "titel": "Spazieren gehen", "aehnlich_zu": "Musik hören",
            "stufe": "Hoch", "kategorie": "Ablenkung",
            "begruendung": "Dieselbe Handlung.", "sicherheit": "unsicher",
        }],
        aufrufe,
        eingabe=lambda _: next(antworten),
    )
    # issue_ablehnen NICHT gemockt: die echte Funktion laeuft ueber das in
    # _duplikat_lauf gemockte, immer erfolgreiche subprocess.run durch.

    vh.main()

    ausgabe = capsys.readouterr().out
    assert "abgelehnt und geschlossen" in ausgabe
    assert "bleibt offen" not in ausgabe


def test_bleibt_offen_erscheint_nur_fuer_tatsaechlich_offene_issues(monkeypatch, capsys):
    """Zwei Faelle im selben Lauf: Issue #1 wird per `a` abgelehnt und
    erfolgreich geschlossen, Issue #2 scheitert automatisch an der Pruefung
    und bleibt tatsaechlich offen. Nur #2 darf als "bleibt offen" auftauchen,
    und der Schlusstext ("Was tun?") muss weiterhin erscheinen, weil #2 noch
    offen ist."""
    aufrufe = []
    antworten = iter(["a", "Steht schon drin."])
    _duplikat_lauf(
        monkeypatch, [
            freigegebenes_issue(1, NEUER_SKILL),
            freigegebenes_issue(2, {**BEISPIEL, "kategorie": "Erfunden"}),
        ],
        lambda neue, bestand, client: [{
            "titel": "Spazieren gehen", "aehnlich_zu": "Musik hören",
            "stufe": "Hoch", "kategorie": "Ablenkung",
            "begruendung": "Dieselbe Handlung.", "sicherheit": "unsicher",
        }],
        aufrufe,
        eingabe=lambda _: next(antworten),
    )
    monkeypatch.setattr(vh, "automatische_faelle_klaeren", lambda faelle: [])

    vh.main()

    ausgabe = capsys.readouterr().out
    assert "abgelehnt und geschlossen" in ausgabe
    zeilen_mit_1 = [z for z in ausgabe.splitlines() if "#1" in z]
    assert not any("bleibt offen" in z for z in zeilen_mit_1), (
        "Issue #1 wurde gerade geschlossen, darf nicht als offen erscheinen"
    )
    zeilen_mit_2 = [z for z in ausgabe.splitlines() if "#2" in z]
    assert any("bleibt offen" in z for z in zeilen_mit_2), (
        "Issue #2 ist tatsaechlich noch offen und muss das auch sagen"
    )
    assert "Was tun?" in ausgabe, "Issue #2 ist noch offen, der Schlusstext muss erscheinen"


# ── Abschlusspruefung B-1: der Wachposten fuer den Fall NACH dem Schreiben ──
#
# Zwischen der Schliess-Schleife (mit `except BaseException` abgesichert) und
# der abschliessenden Warnung stehen seit diesem Zweig zwei neue Bloecke: die
# `ablehnungen`-Schleife und `automatische_faelle_klaeren` – Letztere mit
# einem interaktiven `input()`. Bricht dort etwas ab, steht die Uebernahme
# bereits in der Mappe. Ohne Warnung bleibt unbemerkt, dass Issues offen sind,
# und der naechste Lauf traegt dieselben Skills ein zweites Mal ein.


def test_abbruch_bei_der_zweiten_rueckfrage_warnt_vor_offenen_issues(monkeypatch, capsys):
    """Strg+C an der Rueckfrage zu den aussortierten Vorschlaegen: die Mappe ist
    geschrieben, Issue #1 liess sich nicht schliessen. Die Warnung MUSS
    erscheinen, sonst erzeugt der naechste Lauf eine Dublette."""
    monkeypatch.setattr(vh, "hole_issues", lambda: [
        freigegebenes_issue(1, BEISPIEL),
        freigegebenes_issue(2, {**BEISPIEL, "kategorie": "Erfunden"}),
    ])
    monkeypatch.setattr(vh, "lade_datenstand", lambda: BESTAND)
    monkeypatch.setattr(vh, "in_daten_uebernehmen", lambda pfad, aenderungen, neue: 1)
    # Die Duplikatpruefung ist hier nicht das Thema – und ohne diese Attrappe
    # haenge das Ergebnis davon ab, ob auf dem Rechner ein Schluessel liegt.
    monkeypatch.setattr(vh.duplikat, "schluessel_finden", lambda projekt: None)

    def schlaegt_wie_gh_fehl(nummer):
        raise subprocess.CalledProcessError(1, ["gh"])

    monkeypatch.setattr(vh, "issue_schliessen", schlaegt_wie_gh_fehl)

    def strg_c(_):
        raise KeyboardInterrupt

    echte = vh.automatische_faelle_klaeren
    monkeypatch.setattr(
        vh, "automatische_faelle_klaeren",
        lambda faelle: echte(faelle, eingabe=strg_c),
    )

    with pytest.raises(KeyboardInterrupt):
        vh.main()

    ausgabe = capsys.readouterr().out
    assert "konnte(n) nicht geschlossen werden" in ausgabe
    assert "#1" in ausgabe
    assert "bereits in den Daten" in ausgabe
    # Ohne diese Zeile weiss niemand, dass ueberhaupt etwas geschrieben wurde –
    # der Lauf endet sonst im rohen Traceback.
    assert "✅" in ausgabe


def test_unerwarteter_fehler_beim_ablehnen_warnt_vor_offenen_issues(monkeypatch, capsys):
    """Dieselbe Luecke eine Stufe frueher: ein Programmierfehler in der
    `ablehnungen`-Schleife (kein CalledProcessError) schlaegt durch. Auch dann
    steht die Uebernahme schon in der Mappe."""
    aufrufe = []
    antworten = iter(["a", "Steht schon drin."])
    _duplikat_lauf(
        monkeypatch, [
            freigegebenes_issue(1, NEUER_SKILL),
            freigegebenes_issue(2, {**NEUER_SKILL, "titel": "Zweiter Skill"}),
        ],
        lambda neue, bestand, client: [{
            "titel": "Zweiter Skill", "aehnlich_zu": "Musik hören",
            "stufe": "Hoch", "kategorie": "Ablenkung",
            "begruendung": "Dieselbe Handlung.", "sicherheit": "unsicher",
        }],
        aufrufe,
        eingabe=lambda _: next(antworten),
    )

    def schliessen_scheitert(nummer):
        raise subprocess.CalledProcessError(1, ["gh"])

    monkeypatch.setattr(vh, "issue_schliessen", schliessen_scheitert)

    def schlaegt_unerwartet_fehl(nummer, grund):
        raise RuntimeError("Programmierfehler")

    monkeypatch.setattr(vh, "issue_ablehnen", schlaegt_unerwartet_fehl)

    with pytest.raises(RuntimeError):
        vh.main()

    ausgabe = capsys.readouterr().out
    assert "konnte(n) nicht geschlossen werden" in ausgabe
    assert "#1" in ausgabe


def test_meldung_nach_gescheitertem_ablehnen_nennt_den_schon_geschriebenen_kommentar(
    monkeypatch, capsys
):
    """`issue_ablehnen` kommentiert zuerst und labelt danach. Scheitert es erst
    dort, steht die Begruendung bereits oeffentlich im Issue. Die Meldung darf
    den Menschen dann nicht dazu auffordern, sie ein zweites Mal zu schreiben."""
    aufrufe = []
    antworten = iter(["a", "Steht schon drin."])
    _duplikat_lauf(
        monkeypatch, [freigegebenes_issue(1, NEUER_SKILL)],
        lambda neue, bestand, client: [{
            "titel": "Spazieren gehen", "aehnlich_zu": "Musik hören",
            "stufe": "Hoch", "kategorie": "Ablenkung",
            "begruendung": "Dieselbe Handlung.", "sicherheit": "unsicher",
        }],
        aufrufe,
        eingabe=lambda _: next(antworten),
    )

    def schlaegt_wie_gh_fehl(nummer, grund):
        raise subprocess.CalledProcessError(1, ["gh"])

    monkeypatch.setattr(vh, "issue_ablehnen", schlaegt_wie_gh_fehl)

    vh.main()

    ausgabe = capsys.readouterr().out
    assert "konnte nicht abgelehnt werden" in ausgabe
    # Nur die Meldung selbst betrachten: der Schlusstext („Was tun?") spricht
    # ebenfalls von Kommentaren und wuerde eine unscharfe Pruefung bestehen.
    meldung = ausgabe.split("konnte nicht abgelehnt werden")[1].split("⚠")[0]
    assert "von Hand" in meldung
    assert "moeglicherweise schon" in meldung, (
        "die Meldung muss sagen, dass der Kommentar moeglicherweise schon steht"
    )
