# Skillsliste pflegen — Anleitung

Diese Anleitung erklärt, wie man die Inhalte der Skillsliste ändert **ohne
Programmierkenntnisse**. Bearbeitet werden kleine Textdateien im Ordner
`daten/`; die fertige Webseite wird danach per Doppelklick neu erzeugt.

## Überblick

| Datei | Wofür |
|---|---|
| Ordner **`daten/`** | Hier werden die Inhalte bearbeitet (das ist der einzige Ordner, den du anfasst). |
| `daten/skills/` | **Ein Skill pro Datei**, z. B. `daten/skills/chilischote.yaml`. |
| `daten/stufen.yaml` | Die drei Stufen und ihre Kategorien (selten ändern). |
| **`build.bat`** | Doppelklick → erzeugt die Webseite neu. |
| Ordner **`docs/`** | Das **Ergebnis** (die fertige Webseite, `docs/skillsliste.html`). Wird automatisch erzeugt/überschrieben und online veröffentlicht — **nicht von Hand bearbeiten.** |
| `template.html`, `build.py`, `daten.py`, Ordner `tools/` | Technik dahinter (für Entwickler) — bitte nicht verändern. |

> **Aufteilung:** Im Hauptordner liegt die **Quelle** (das, was du bearbeitest);
> im Ordner `docs/` liegt nur das fertige **Ergebnis**, das online geht.

## Einmalig: „uv“ installieren

Das Erzeugen der Webseite braucht das kleine Hilfsprogramm **uv** (nur **einmal**
installieren, danach nie wieder).

1. Windows-Startmenü → **PowerShell** öffnen.
2. Diesen Befehl einfügen und Enter drücken:

   ```powershell
   powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

3. PowerShell schliessen. Fertig.

> Die allererste Ausführung von `build.bat` lädt danach noch ein kleines
> Zusatzpaket nach — das dauert wenige Sekunden und passiert nur einmal.

## Womit öffnen?

Die Dateien enden auf **`.yaml`** und sind gewöhnlicher Text. Jeder Texteditor
geht:

- **Windows-Editor** (Rechtsklick auf die Datei → „Öffnen mit" → Editor).
  Speichert seit Windows 10 richtig, auch mit Emoji.
- Bequemer ist **Visual Studio Code** (kostenlos): Es färbt die Felder ein und
  zeigt Tippfehler schon beim Schreiben.

**Nicht** mit Word oder Excel öffnen — die speichern ein anderes Format.

## So änderst du Inhalte

1. Die Datei des Skills in `daten/skills/` öffnen.
2. Den Text ändern und **speichern**.
3. **`build.bat` doppelklicken.** Es erscheint kurz ein schwarzes Fenster mit
   `✅ docs/skillsliste.html wurde neu erstellt.`
4. `docs/skillsliste.html` im Browser öffnen und prüfen.

### So sieht ein Skill aus

```yaml
stufe: Hoch
kategorie: Anti-Craving
emoji: 🌶️
titel: Chilischote
beschreibung: Das intensive Brennen der Chilischote aktiviert starke Schmerzrezeptoren …
tipp: Einfach ein kleines Stück abbeissen und kurz im Mund lassen.
links:
- url: https://skills-king.ch/c/skills-zum-essen/chili-scharf-sussigkeit/
- url: https://www.migros.ch/de/search?query=chilis
```

Jede Zeile ist **`name: wert`**. Die Felder:

| Feld | Bedeutung |
|---|---|
| **stufe** | `Hoch`, `Mittel` oder `Tief`. |
| **kategorie** | Name der Kategorie, z. B. `Anti-Craving`. Muss in `daten/stufen.yaml` bei dieser Stufe stehen. |
| **emoji** | Ein Emoji, z. B. 🌶️ (Emoji-Auswahl mit Tastenkombination **Windows-Taste + .** (Punkt)). |
| **titel** | Kurzer Name des Skills. |
| **beschreibung** | Der erklärende Text. |
| **tipp** | Optionaler Zusatztipp. Die Glühbirne **💡 wird automatisch** vorangestellt – also **nicht** selbst eintippen, nur den Text. |
| **von** | Name der Person, die den Skill vorgeschlagen hat. |
| **ergaenzt** | Name der Person, die den Skill später ergänzt hat. Das Feld heisst wirklich so – **ohne Umlaut**. |
| **links** | Bis zu drei Bezugsquellen, siehe Abschnitt „Bezugsquellen" weiter unten. |

**Ein Feld, das nichts enthält, lässt du einfach weg** — die ganze Zeile. Nur
`stufe`, `kategorie`, `emoji`, `titel` und `beschreibung` müssen da sein.

> **Zu `von` und `ergaenzt`:** Beide Namen erscheinen auf der Webseite, wenn man
> einen Skill antippt – als Zeile „Vorgeschlagen von … · Ergänzt von …". Sie
> werden normalerweise automatisch gefüllt, wenn du Vorschläge von anderen
> übernimmst (siehe unten). Von Hand musst du hier nichts eintragen.

### Drei Stolperfallen

1. **Doppelpunkt oder `#` im Text → Anführungszeichen um den ganzen Text.**
   Ein Doppelpunkt mit Leerzeichen danach sieht sonst aus wie ein neues Feld,
   und ab einem `#` mit Leerzeichen davor wird der Rest der Zeile **still
   weggelassen** (er gilt als Kommentar):

   ```yaml
   tipp: 'Laut zählen verstärkt den Effekt: nochmals von vorne beginnen.'
   ```

   Steht im Text selbst ein `'`, nimm stattdessen `"` aussen herum.
2. **Nur Zahl, `ja`/`nein`, `yes`/`no` oder `true`/`false`** → ebenfalls in
   Anführungszeichen (`titel: '42'`), sonst liest das Programm keinen Text.
3. **Die Feldnamen klein und genau so schreiben** wie in der Tabelle oben.
   `beschriebung:` statt `beschreibung:` meldet `build.bat` als unbekanntes Feld.

`build.bat` findet all das und sagt dir, in welcher Datei (und wo möglich in
welcher Zeile) es steht.

### Neuen Skill anlegen, Skill entfernen

- **Neuer Skill:** eine bestehende Datei kopieren, umbenennen und anpassen.
  Der **Dateiname** besteht nur aus Kleinbuchstaben, Ziffern und Bindestrichen,
  ohne Umlaute, und endet auf `.yaml`: `hand-peeling.yaml`, `uebung-fuer-oel.yaml`.
- **Skill entfernen:** die Datei löschen.
- **Den Dateinamen später nicht mehr ändern**, auch wenn sich der Titel ändert.
  Er ist die feste Kennung des Skills — ein Skill „Chilischote", der später
  „Scharfe Chilischote" heisst, bleibt in `chilischote.yaml`.
- **Reihenfolge:** Auf der Webseite stehen die Skills innerhalb einer Kategorie
  **alphabetisch nach Titel** — der Dateiname spielt dafür keine Rolle. Umlaute
  werden wie im Wörterbuch einsortiert (ä bei a, ö bei o, ü bei u).
  Die Reihenfolge der **Kategorien** kommt aus `daten/stufen.yaml`.

### Die Datei `daten/stufen.yaml` (selten ändern)

Die drei Anspannungs-Stufen mit Überschrift (`bezeichnung`), Bereich, Icon,
Einleitungstext und Farben — und darunter je Stufe die Liste ihrer
**Kategorien** mit Name und Icon, in der Reihenfolge der Tabs auf der Webseite.
Die drei Stufen bitte **nicht löschen**.

> ⛔ **Die drei Stufen heissen `Hoch`, `Mittel` und `Tief`. Diese Namen bitte
> nicht ändern** – sonst funktioniert das Einreichungsformular auf der Website
> nicht mehr, ohne dass man es merkt. Die Namen sind an mehreren Stellen fest
> hinterlegt, und nur eine davon meldet sich: `build.bat` bricht dann mit einer
> Fehlermeldung ab.
>
> Was du gefahrlos ändern kannst, ist die **bezeichnung** (z. B. „Hohe
> Anspannung") – die steht auf der Webseite. Genauso Bereich, Icon,
> Einleitungstext und Farben. Farben stehen in Anführungszeichen (`'#C62828'`),
> weil ein `#` sonst den Rest der Zeile zum Kommentar macht.

- **Neue Kategorie:** zuerst in `daten/stufen.yaml` bei der passenden Stufe
  eintragen (`- name: …` und darunter `icon: …`, gleich eingerückt wie die
  anderen), danach kann sie in den Skills verwendet werden.

## Bezugsquellen (wo man etwas bestellen kann)

Unter `links:` stehen bis zu drei Adressen, wo man das Nötige bekommt — zum
Beispiel ein Shop für einen Zauberwürfel. Auf der Website werden daraus Knöpfe
im Fenster, das aufgeht, wenn man einen Skill antippt.

```yaml
links:
- url: https://www.skills-box.ch/products/igelball
  text: Igelball
- url: https://www.migros.ch/de/search?query=zitronen
```

- Jeder Link beginnt mit **`- url:`** (Bindestrich, Leerzeichen). Eine
  Beschriftung kommt als **`text:`** darunter, genau unter `url` eingerückt.
- **Ohne Links** lässt du `links:` ganz weg. Dann erscheinen keine Knöpfe.
- Die Adresse muss **mit `https://` anfangen** und vollständig sein. Am
  einfachsten: die Seite im Browser öffnen und die Adresse oben kopieren.
- **Kurzlinks werden nicht angenommen** (`bit.ly`, `tinyurl.com` und ähnliche).
  Man sieht ihnen nicht an, wohin sie führen.

Stimmt eine Adresse nicht, hält `build.bat` an und nennt **Datei und Link**
(z. B. `daten/skills/chilischote.yaml, Link 2`). Es wird dann nichts erzeugt;
nach dem Korrigieren einfach nochmals starten.

### Beschriftung der Knöpfe

Was unter `text:` steht, steht auf dem Knopf:

| url | text | Auf dem Knopf steht |
|---|---|---|
| `https://www.skills-box.ch/products/igelball` | `Igelball` | Igelball |
| `https://www.skills-box.ch/products/igelball` | *(weggelassen)* | skills-box.ch |

Höchstens **30 Zeichen**, und keine Internetadresse hineinschreiben.

Manche Knöpfe zeigen zusätzlich ein kleines Shop-Symbol vor dem Text — das
hat mit der Beschriftung nichts zu tun, es hängt allein davon ab, ob für die
Adresse schon ein Symbol hinterlegt ist.

Das lohnt sich vor allem, wenn ein Skill **mehrere Links zum selben Shop** hat —
sonst stehen dort zweimal dieselben Wörter, und niemand weiss, welcher Knopf
wohin führt.

**Wichtig:** Steht ein `text:` ohne `url:`, hält `build.bat` an und sagt es
dir. Das ist Absicht — eine Beschriftung ohne Ziel wäre sonst nie aufgefallen.

## Rezepte (selbst machen)

Ein Skill kann ein oder mehrere **Rezepte** haben. Im Detail-Dialog stehen sie
unter «Selbst machen»; ein Tippen öffnet das Rezept mit Hinweis, Zutaten zum
Abhaken und Schritten. In der Liste zeigt ein 🥣 rechts auf der Karte, dass
der Skill ein Rezept hat. Rezepte trägt nur die Betreuung ein — das Formular
kennt sie nicht.

Ein Rezept steht am Ende der Skill-Datei, unter `rezepte:`:

```yaml
rezepte:
- titel: Zucker-Öl-Peeling
  dauer: 10 Min.
  haltbar: 1 Woche im Glas
  hinweis: Nicht auf offener oder gereizter Haut.
  zutaten:
  - 2 EL Zucker, weiss oder braun
  - 1 EL Öl
  schritte:
  - Zucker und Öl mischen, bis es aussieht wie feuchter Sand.
  - Auf die Hände geben und einmassieren.
  quelle: Gängige Grundrezeptur, aus mehreren Anleitungen zusammengestellt. Nicht von uns getestet.
```

| Feld | Pflicht? | Inhalt |
|---|---|---|
| `titel` | ja | Name des Rezepts; zweimal derselbe im selben Skill geht nicht |
| `hinweis` | **ja** | Was man vorher wissen muss (Allergie, Haut, Hitze …). Steht im Rezept zuoberst |
| `zutaten` | ja | Liste, jede Zeile beginnt mit `- ` |
| `schritte` | ja | Liste, jede Zeile beginnt mit `- `; ein bis zwei Sätze pro Schritt |
| `quelle` | **ja** | Woher das Rezept kommt, und ob es getestet ist |
| `quelle_link` | nein | Adresse der Vorlage (`https://…`), wenn es eine gibt |
| `dauer`, `haltbar` | nein | z. B. `10 Min.` oder `3 Monate tiefgekühlt` |

**Hinweis und Quelle sind Pflicht**, weil die Rezepte öffentlich stehen und
nicht von uns getestet sind. `build.bat` hält an, wenn eines fehlt.

**Rezepttexte immer in eigenen Worten schreiben**, nie aus einer Vorlage
abschreiben: Zutatenlisten sind frei, Anleitungstexte nicht.

Die Stolperfallen von oben gelten auch hier — vor allem der Doppelpunkt:
`- '5 Tropfen Öl: Pfefferminze'` braucht Anführungszeichen.

## Wenn etwas nicht stimmt

`build.bat` prüft die Daten und sagt **genau**, was zu korrigieren ist — z. B.:

```
❌ Build abgebrochen – bitte folgendes in daten/ korrigieren:
   • daten/skills/velofahren.yaml: Kategorie 'Bewegun' existiert in Stufe 'Mittel' nicht ...
```

Öffne die genannte Datei, korrigiere sie, speichere und starte `build.bat`
erneut. **Alle** Fehler werden auf einmal aufgelistet, nicht nur der erste.

**Wenn im Ordner `daten/skills/` eine Datei mit `.neu` am Ende liegt** (z. B.
`chilischote.yaml.neu`): Das ist der Rest eines Durchlaufs von
`vorschlaege.bat`, der mittendrin abgebrochen wurde (zum Beispiel bei einem
Stromausfall). Die Datei ohne `.neu` ist unbeschädigt. **Die `.neu`-Datei
einfach löschen**, nicht umbenennen.

## Wichtige Regeln (kurz)

- ✅ Nur im Ordner **`daten/`** arbeiten.
- ✅ Mit einem **Texteditor** öffnen, nicht mit Word oder Excel.
- ⛔ Feldnamen nicht umbenennen, Dateinamen von Skills nicht ändern.
- ⛔ Die Stufen-Namen **`Hoch`, `Mittel`, `Tief`** nicht umbenennen (siehe oben).
- ⛔ Den Ordner `docs/` sowie `template.html`, `build.py` nicht von Hand ändern.

## Veröffentlichen

Nach dem Bauen liegt das fertige Ergebnis im Ordner `docs/`. Beim Hochladen
(Push) der Änderungen wird `docs/` automatisch via GitHub Pages online gestellt —
am Vorgehen ändert sich für dich nichts.

## Vorschläge von anderen übernehmen

Auf der Website gibt es die Seite „Skill vorschlagen". Wer dort etwas einträgt,
landet als Eintrag in einer Liste, die nur du freigeben kannst.

1. **Anschauen:** Öffne https://github.com/stayingclean/skills-suggestions/issues
   (auf dem Handy geht die GitHub-App). Jeder Eintrag ist ein Vorschlag.
2. **Entscheiden:** Rechts unter „Labels" wählst du
   - `freigegeben` → soll in die Skillsliste
   - `abgelehnt` → nicht übernehmen (schreib kurz dazu, warum)
   - `in Prüfung` → du schaust es dir später nochmal an

   **Es gibt zwei Arten von Vorschlägen.** Beginnt der Titel mit `[Änderung]`,
   will jemand einen **bestehenden** Skill verbessern, statt einen neuen
   anzulegen. Im Eintrag stehen dann zwei Spalten nebeneinander: links, was heute
   in der Liste steht, rechts der Vorschlag. Du siehst also auf einen Blick, was
   sich ändern würde. Entschieden wird gleich wie sonst.

   Bei einer Änderung bleiben Stufe und Kategorie so, wie sie sind – geändert
   werden Emoji, Titel, Beschreibung, Tipp und Links. Der ursprüngliche Name im
   Feld `von` bleibt ebenfalls stehen; die ergänzende Person kommt zusätzlich
   ins Feld `ergaenzt`. Auf der Webseite steht danach „Vorgeschlagen von …
   · Ergänzt von …".
3. **Übernehmen:** Doppelklick auf **`vorschlaege.bat`**. Das Fenster zeigt, was
   übernommen wurde, und baut die Skillsliste neu. Änderungen landen in der
   bestehenden Datei des Skills, neue Skills bekommen eine eigene Datei in
   `daten/skills/` (Name aus dem Titel).
4. **Veröffentlichen:** Schau `docs/skillsliste.html` an. Wenn es passt, wie
   gewohnt committen und pushen. Vorher ist online nichts verändert.

### Dubletten-Warnung (nur wenn eingerichtet)

Wenn ein Anthropic-Schlüssel hinterlegt ist, schaut das Programm vor dem
Übernehmen nach, ob ein neuer Vorschlag einen Skill wiederholt, den es schon
gibt. Gemeldet werden dabei **auch Zweifelsfälle**, nicht nur sichere Treffer —
in der Meldung steht, wie sicher die Einschätzung ist. Du siehst **beide
Einträge vollständig** (Emoji, Beschreibung, Tipp) und entscheidest selbst. So
sieht das dann aus:

```
⚠ Issue #42: Moegliche Dublette (SICHER dieselbe Handlung)
   Einschaetzung: Beide beschreiben das Essen einer scharfen Chilischote als Schmerzreiz gegen Suchtdruck.

   NEU eingereicht  (Hoch / Anti-Craving):
     🌶️ Scharfe Chili essen
     Eine scharfe Chilischote essen, um den Suchtdruck durch den Schmerzreiz zu unterbrechen.

   VORHANDEN bereits:
     🌶️ Chilischote
     Das intensive Brennen der Chilischote aktiviert starke Schmerzrezeptoren und überlagert den Suchtdruck vollständig.
     💡 Einfach ein kleines Stück abbeissen und kurz im Mund lassen. 15 – 30 Sekunden genügen.

   [ü]bernehmen  [w]eiter (spaeter entscheiden)  [a]blehnen (mit Begruendung)  ?
```

Drei Antworten stehen zur Wahl:

- **ü** — trotzdem eintragen. Die Einschätzung war daneben.
- **w** — nicht eintragen. Das Issue bleibt offen und wird beim nächsten Lauf
  wieder vorgelegt. Es geht nichts verloren.
- **a** — ablehnen. Danach fragt das Programm nach einer Begründung.

  **Wichtig:** Diese Begründung wird als Kommentar ins Issue geschrieben und
  ist für die einreichende Person **sichtbar** — sie bekommt beim Absenden
  ihres Vorschlags einen Link auf genau dieses Issue und kann jederzeit
  nachschauen, was daraus geworden ist. Es ist also eine Antwort an jemanden,
  der etwas beitragen wollte, oft in einer schwierigen Lebenslage. Bitte kurz
  und freundlich formulieren. Das Issue wird danach automatisch mit dem Label
  `abgelehnt` versehen und geschlossen — das musst du nicht mehr von Hand tun.

**Ohne Schlüssel entfällt die Dubletten-Warnung komplett**, und das Programm
läuft wie gewohnt. Du musst nichts einrichten, wenn du das nicht möchtest. Die
Rückfrage im nächsten Abschnitt kommt trotzdem — sie hat mit dem Schlüssel
nichts zu tun.

**Einrichten:** Einen Schlüssel auf console.anthropic.com erstellen und dann
entweder einmalig im Terminal `setx ANTHROPIC_API_KEY "sk-ant-..."` ausführen
(danach ein neues Fenster öffnen), oder die Datei `.env.example` zu `.env`
kopieren und den Schlüssel dort eintragen. Ein Durchgang kostet einige Rappen.

### Rückmeldung zu aussortierten Vorschlägen (immer, auch ohne Schlüssel)

**Vorschläge, die das Programm nicht übernehmen kann** (z. B. falscher Absender
oder eine unbekannte Kategorie), lehnt es **nicht von sich aus ab**. Es legt
dir jeden Fall vor, und du entscheidest — auch, was der einreichenden Person
geschrieben wird.

**Das passiert unabhängig vom Schlüssel — also auch dann, wenn du keinen
eingerichtet hast.** War mindestens ein Vorschlag dabei, hält das Programm an
dieser Stelle an und wartet auf deine Antwort:

```
Diese Vorschlaege konnten nicht uebernommen werden. Du entscheidest,
was mit ihnen geschieht. Ein Kommentar ist fuer die einreichende
Person ueber ihren Statuslink sichtbar.

   Issue #102 „Frische Luft"
   Grund: Unbekannte Kategorie: 'Draussen' gibt es in der Stufe 'Hoch' nicht (mehr).
   [a]blehnen und schliessen  [k]ommentieren, offen lassen  [w]eiter  ?
```

- **a** — ablehnen. Das Issue bekommt deine Begründung als Kommentar, das
  Label `abgelehnt` und wird geschlossen.
- **k** — nur eine Rückmeldung schreiben. Das Issue **bleibt offen** und kommt
  beim nächsten Lauf wieder — richtig, wenn der Fall behebbar ist (etwa: erst
  die Kategorie in `daten/stufen.yaml` anlegen).
- **w** (oder Enter) — nichts tun. Das Issue bleibt offen.

Bei **a** und **k** fragt das Programm danach nach dem Wortlaut:

```
   Vorgeschlagener Text: Nicht uebernommen: Unbekannte Kategorie: 'Draussen' …
   Anderer Wortlaut (Enter übernimmt den Vorschlag):
```

Enter nimmt den Vorschlag. Sonst tippst du deinen eigenen Text — meist die
bessere Wahl, denn der technische Grund ist als Antwort an eine fremde Person
selten verständlich.

Waren alle Vorschläge in Ordnung, kommt die Frage gar nicht, und
`vorschlaege.bat` läuft ohne Halt durch.

**Bei einer abgelehnten Bezugsquelle steht zusätzlich ein Hinweis dabei.**
Dieser Fall sollte es eigentlich nicht geben — das Formular prüft dieselbe
Regel. Der Hinweis nennt die beiden möglichen Ursachen; meldet er sich bei
mehreren Vorschlägen auf einmal, ist es ein Fall für die betreuende Person.

### Wenn im Fenster etwas steht

Wenn im Fenster steht „Keine freigegebenen Vorschläge offen", hast du gerade
nichts freigegeben — dann ist alles in Ordnung.

**Wenn im Fenster steht, ein Issue habe nicht geschlossen werden können:** Öffne
das genannte Issue (die Nummer steht in der Meldung, z. B. `#12`) auf GitHub und
schliesse es von Hand mit dem Knopf „Close issue". Der Vorschlag steht dann
bereits in `daten/skills/` — bleibt das Issue offen, wird er beim nächsten Doppelklick
auf `vorschlaege.bat` ein zweites Mal übernommen und erscheint doppelt in der
Skillsliste.

**Wenn in `daten/skills/` Dateien mit `.neu` am Ende liegen:** Das ist der Rest
eines Durchlaufs, der mittendrin abgebrochen wurde (zum Beispiel bei einem
Stromausfall). Die neuen Fassungen werden immer erst daneben geschrieben und
erst am Schluss an die Stelle der alten gelegt; eine Datei mit `.neu` am Ende
ist womöglich nur halb geschrieben: **nicht umbenennen und nicht öffnen —
einfach löschen** und `vorschlaege.bat` noch einmal starten. Kein Eintrag wurde
geschlossen.

Im sehr seltenen Fall, dass der Abbruch genau beim Umlegen der Dateien kam,
kann ein Teil der Vorschläge schon in `daten/skills/` stehen. Am sichersten
setzt du dann den Ordner zurück (GitHub Desktop: Rechtsklick auf die
geänderten Dateien unter „Changes" → „Discard changes") und startest
`vorschlaege.bat` neu.

Steht im Fenster, ein Vorschlag sei **nicht übernommen** worden (mit einer
Begründung wie „Unbekannte Kategorie" oder „stammt von …, nicht vom Formular"),
bleibt das Issue absichtlich offen — da ist nichts zu tun ausser es anzuschauen
und gegebenenfalls das Label `abgelehnt` zu setzen.

**Wenn im Fenster steht, eine Änderung liesse sich nicht zuordnen:** Der Skill,
der geändert werden sollte, steht nicht mehr unter diesem Titel in den Daten.
**Es ist nichts kaputt:** Es wurde nichts gespeichert und kein Eintrag
geschlossen. Meistens fehlt nur ein Zwischenschritt — wurde der Skill von Hand
geändert, ohne danach `build.bat` zu starten, sucht das Programm noch nach dem
alten Titel. Dann zuerst `build.bat` doppelklicken und `vorschlaege.bat` noch
einmal starten. Steht der Skill wirklich nicht mehr in der Liste (umbenannt oder
gelöscht), nimm dem betroffenen Eintrag auf GitHub das Kennzeichen `freigegeben`
weg und starte `vorschlaege.bat` noch einmal — die übrigen Vorschläge werden
dann wie gewohnt übernommen.

**Wenn im Fenster steht, eine Änderung passe auf mehrere Skills:** Derselbe
Titel kommt in zwei Dateien in derselben Stufe und Kategorie vor, und das
Programm rät nicht, welche gemeint ist. Auch hier wurde nichts gespeichert und
nichts geschlossen. Die beiden Dateinamen stehen in der Meldung: lösche die
doppelte Datei oder gib einem der Skills einen anderen Titel, speichere und
starte `vorschlaege.bat` erneut.

**Eine Änderung an einem gerade erst neu aufgenommenen Skill geht noch nicht.**
Kam ein Skill im selben Durchlauf frisch dazu und liegt gleichzeitig eine
Änderung dafür vor, wird die Änderung gemeldet und bleibt offen. Die Meldung sagt
dann, den Skill gebe es nicht (mehr) — das stimmt hier so nicht, gemeint ist: er
ist noch nicht in der gebauten Liste. Kein Fehler und nichts zu reparieren:
Sobald der Durchlauf fertig ist, genügt ein zweiter Doppelklick auf
`vorschlaege.bat`, dann wird auch die Änderung übernommen.
