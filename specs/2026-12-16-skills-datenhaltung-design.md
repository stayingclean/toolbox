# Skills: Datenhaltung ohne Excel, Rezepte, breitere Zielgruppe

**Datum:** 2026-12-16
**Betrifft:** `skills_daten.xlsx`, `build.py`, `tools/vorschlaege_holen.py`,
`template.html`, `template-vorschlag.html`, `worker/`
**Stand:** Phase 1 umgesetzt (dieser Branch). Phasen 2–4 entschieden in der
Richtung, nicht im Detail.

---

## Woher das kommt

Die Skillsliste wurde ursprünglich für die Suchtbehandlung zusammengestellt.
Skills nach DBT werden aber in vielen Settings eingesetzt, etwa in
tagesklinischen Gruppen, und nicht nur bei Suchterkrankungen. Die Liste soll
deshalb breiter ansprechen. Dazu kommt die Idee, Skills zu ergänzen, die man
**zu Hause selber herstellt** (Beispiel: ein Hand-Peeling nach Rezept, wie es in
Skills-Gruppen hergestellt wird), mit einem oder mehreren Rezepten neben den
Shop-Links.

Die Excel-Mappe trägt das nicht mehr gut:

- binär: kein Diff in Git, keine Zusammenführung
- `insert_cols()` liess Hyperlinks liegen; `read_only`- und Normalmodus lasen
  Verschiedenes (`CLAUDE.md`, «Spalten von Hand in die Mappe einfügen»)
- verschachtelte Daten (mehrere Rezepte mit Zutaten und Schritten) passen nicht
  in Zeilen und Spalten
- der Schlüssel eines Skills ist **Stufe + Kategorie + Titel** — genau die
  Felder, die man ändern möchte

**Der Preis:** Excel war die Oberfläche für Laien (`ANLEITUNG.md` richtet sich
an Personen ohne Programmierkenntnisse). Textdateien sind dafür schlechter.
Bewusst in Kauf genommen (Benutzer, 2026-12-16). Ob ausser dem Benutzer
jemand die Daten von Hand pflegt, ist offen; das Vorschlags-Repo hatte bis
2026-12-16 **kein einziges Issue**.

## Entscheide

| Frage | Entscheid | Grund |
|---|---|---|
| Format | YAML, **eine Datei pro Skill** | lesbare Diffs, verschachtelte Rezepte möglich |
| Schlüssel | **Dateiname = ID**, einmal vergeben, nie geändert | Titel, Stufe, Kategorie werden änderbar |
| ID in der Datei? | **nein** | sonst zwei Stellen, die auseinanderlaufen |
| Auslieferung | weiterhin **eingebettet** in `skillsliste.html` | Offline-Fähigkeit in der Krise; Wechsel später nur im Build |
| «Nur online» / PWA / Datenbank | **nicht jetzt** | siehe «Bewusst nicht» |
| Breitere Zielgruppe | **Texte**, kein Datenfeld `sucht` | 95 von 116 Skills sind schon allgemein; ein Filter verteilt Etiketten |

## Phasen

```
0 Spec ─► 1 Excel → YAML ─► 2 ID als Schlüssel ─► 3 Texte verbreitern ─► 4 Rezepte
```

Jede Phase ist für sich fertig und online nutzbar.

### Phase 1 — Excel → YAML (umgesetzt)

Ablage:

```
daten/
  stufen.yaml          Stufen mit ihren Kategorien (Reihenfolge = Anzeige)
  skills/<id>.yaml     ein Skill pro Datei
```

```yaml
# daten/skills/chilischote.yaml
stufe: Hoch
kategorie: Anti-Craving
emoji: 🌶️
titel: Chilischote
beschreibung: …
tipp: …
links:
- url: https://skills-king.ch/…
- url: https://www.migros.ch/…
  text: …
```

- Leere Felder fehlen in der Datei. Unbekannte Schlüssel brechen den Build ab
  (Tippfehler wie `beschriebung` sollen auffallen).
- Werte müssen Text sein. YAML liest `ja`/`no`/`42` sonst als Wahrheitswert
  oder Zahl; der Build verlangt dann Anführungszeichen.
- **Abnahme:** `docs/skillsliste.html`, `docs/skill-vorschlagen.html` und
  `docs/skills-daten.json` sind vor und nach dem Umbau **byte-gleich**.
- Das Übernahme-Skript sucht in Phase 1 weiterhin über Stufe + Kategorie +
  Titel (der Worker bleibt unverändert). Neue Skills bekommen ihre ID aus dem
  Titel (`slug`, bei Kollision `-2`, `-3` …).
- **«Bricht der Lauf ab, ist nichts geschrieben» bleibt zugesichert:** alles
  wird im Speicher berechnet und geprüft, dann werden alle Dateien als
  `.neu`-Nachbarn geschrieben und erst danach umgelegt. Scheitert das
  Schreiben, werden die `.neu`-Dateien entfernt, und nichts ist verändert.
  Nicht mehr ganz atomar ist das Umlegen mehrerer Dateien — ein Abbruch genau
  dazwischen ist sehr unwahrscheinlich und mit `git restore daten/` behoben.
- Weg: `skills_daten.xlsx`, `tools/seed_excel.py`, die Dropdown-Prüfung
  (damit stehen die Stufen-Namen noch an vier statt sechs Stellen im Code).

### Phase 2 — ID als Schlüssel

`skills-daten.json` liefert die ID je Skill. Formular, Worker
(`validate.js`) und Übernahme arbeiten mit der ID. Dadurch:

- Stufe und Kategorie werden in einer Ergänzung änderbar
- die Abbruchgründe «Titel nicht gefunden» und «Titel mehrdeutig» entfallen
- Sonderfall «neu und geändert im selben Lauf» entfällt

**Voraussetzung:** keine offenen Vorschläge beim Wechsel (Worker und Seite
werden getrennt deployt). Optional: `schema.json` als gemeinsame Quelle der
Prüfregeln für Python und Worker.

### Phase 3 — Texte verbreitern

- Kategorie «Anti-Craving» umbenennen (Vorschlag: «Starke Reize»)
- Stufentext «Hoch»: «…den Druck — auch den Suchtdruck…»
- die 21 suchtspezifischen Skills: neutraler Grundtext, Suchtbezug als Zusatz
- fachliche Entscheidung beim Benutzer, Vorschläge von Claude

### Phase 4 — Rezepte (umgesetzt, 2026-12-17)

**Anzeige (Mobile zuerst):** Der Detail-Dialog bekommt den Abschnitt
«Besorgen» mit *kaufen* (Shop-Links) und *selbst machen* (Rezepte). Ein Rezept
öffnet sich als zweite Ebene im selben Dialog, auf voller Höhe:

```
┌─────────────────────────┐        ┌─────────────────────────┐
│ 🧴 Hand-Peeling      ✕  │        │ ← Hand-Peeling           │
│ Beschreibung, Tipp      │  tap   │ Zucker-Öl-Peeling        │
│ BESORGEN                │ ────►  │ ⚠ Hinweis (zuerst)       │
│ 🛒 skills-king.ch       │        │ ZUTATEN  ☐ abhakbar      │
│ 📝 Zucker-Öl-Peeling  › │        │ SO GEHT'S  1. 2. 3.      │
│    3 Zutaten · 5 Min    │        │                          │
└─────────────────────────┘        └─────────────────────────┘
```

- `#<id>/<rezept>` in der Adresse (`history.pushState`): die Zurück-Taste des
  Handys führt zum Skill zurück, und das Rezept ist teilbar
- Wake Lock, solange ein Rezept offen ist (ölige Finger)
- Hinweis/Sicherheit ist Pflichtfeld und steht oben
- Schritte kurz halten (redaktionelle Regel)

**Umgesetzt** mit folgenden Abweichungen vom Entwurf:

- Kein gemeinsamer Abschnitt «Besorgen»: «Selbst machen» steht als eigener
  Block über den Bezugsquellen. So sieht ein Skill ohne Rezept genau aus wie
  vorher.
- Zutaten als einfache Textliste, nicht als `menge`/`zutat`.
- Der Link «Ausprobiert? Erzähl, wie es war» aus dem Entwurf fehlt: Das
  Formular kann eine Rückmeldung zu einem Rezept nicht sauber annehmen (es
  kennt nur neue Skills und Ergänzungen). Wieder anschauen, wenn Rückmeldungen
  gewünscht sind.

Erste Rezepte (Stand 2026-12-17): neuer Skill Hand-Peeling (zwei Peelings),
dazu Brausepulver, Ingwer-Zitronen-Eiswürfel, Minz-Eiswürfel,
Riechfläschchen, Reissocke und Badesalz, Stressball. Bewusst nicht: Ammoniak
selbst ansetzen (gefährlich), Kühlpack mit Brennsprit (giftig, verwechselbar),
Kochrezepte (ohne Ende).

Bei den Skills der Stufe «Hoch» ist ein Rezept eine **Vorbereitung auf
Vorrat**: Gemacht wird es in ruhigen Zeiten, gebraucht in der Krise.

**Woher die Rezepte kommen (entschieden):** Grundrezepturen, aus mehreren
Anleitungen zusammengestellt und als «nicht von uns getestet» gekennzeichnet
(Option c unten); Pflicht-Hinweis je Rezept. Gegenlesen der Hinweise durch
eine Fachperson empfohlen, nicht Voraussetzung.

Die ursprünglich erwogenen Optionen:

| | Aufwand | Vertrauen | Bemerkung |
|---|---|---|---|
| a) Link auf ein gutes Rezept anderswo | sehr klein | so gut wie die Quelle | geht **heute schon** als Link; Seiten können verschwinden |
| b) Rezepte von Nutzenden über das Formular | mittel (Worker, Formular) | «erprobt von …» | Nutzende geben einander Tipps; Formular bisher ungenutzt |
| c) Claude stellt aus mehreren Quellen zusammen | klein | «nicht von uns getestet» kennzeichnen | Gegenlesen durch Fachperson (Ergotherapie) wünschenswert |

Vorschlag: mit **a** beginnen (kein Code), **c** für eine Handvoll einfacher
Grundrezepte mit Quellenangabe, **b** erst, wenn das Formular überhaupt genutzt
wird. Jedes Rezept trägt eine **Quelle** (Link oder «erprobt von …»).

Urheberrecht: Zutatenlisten sind kaum geschützt, Anleitungstexte schon —
immer in eigenen Worten.

## Bewusst nicht

| Was | Wann wieder anschauen |
|---|---|
| Nur online / Nachladen / PWA | wenn `skillsliste.html` über ~500 KB wächst |
| Datenbank mit Editor | wenn mehrere Personen regelmässig direkt bearbeiten |
| Merkmal `sucht: true` | wenn neutrale Texte nachweislich nicht reichen |
