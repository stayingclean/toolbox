# Projekt: Sammlung veröffentlichter HTML-Seiten (GitHub Pages)

Statische Website unter **https://stayingclean.github.io/toolbox/**.
Das Repo dient als **Sammlung eigenständiger HTML-Seiten**, die nach und nach
(häufig mit Claudes Hilfe aus bestehenden Vorlagen/Dokumenten digitalisiert)
veröffentlicht werden — z. B. die interaktive Skillsliste und die Budgetvorlage.

Deploy über GitHub Actions (`.github/workflows/deploy.yml`) — veröffentlicht wird
**nur der Ordner `docs/`**. Pages-Quelle ist auf „GitHub Actions" gestellt.

## Aufbau

- **Quelle bleibt im Wurzelverzeichnis**, das **Ergebnis** liegt in `docs/`.
- `docs/index.html` = Startseite (`/toolbox/`) = Übersicht (Hub, verlinkt alle Seiten).
- `docs/skillsliste.html` = die generierte Skillsliste.
- `daten/` = Quelle der Skillsliste (YAML, ein Skill pro Datei; Abschnitt
  «Skillsliste pflegen»).
- `docs/budgetvorlage.html` = eigenständige Budget-Seite (neutrale Vorlage).
- `docs/flyer-editor.html` = Flyer-Editor (self-contained, Bilder eingebettet).
- `docs/skill-vorschlagen.html` = Formular zum Einreichen neuer Skills (generiert).
- `docs/skills-daten.json` = Datenstand für Formular und Worker (generiert).
- `docs/tokens.css` = die gemeinsamen Farben und Schriften der Seiten, die
  sie einbinden (Übersicht, Budgetvorlage, Vorschlagsformular, Anleitung,
  Plakat). Eigener
  Absatz in Punkt 3 unten — **vor einer Änderung dort lesen.**
- `docs/claude-anleitung/` = Mehrseiten-Anleitung „Mit Claude arbeiten",
  Seitenleiste als Navigation. Die Seiten teilen sich `stil.css` und
  `anleitung.js`; ein Teil von ihnen kommt beim Deployment aus einem zweiten
  Repo. Eigener Abschnitt weiter unten — **vor einer Änderung dort lesen.**
  Inhalte sind fiktive Beispiele (Nadja Keller, Marco Brunner) – keine echten
  Personendaten eintragen.
- `docs/kantine/` = Kantinen-Regale, Masse aus Blender (`kantine-src/modell.py`).
  `index.html` ist die Visualisierung (three.js, mitgebündelt in
  `visualisierung.js`, Quelle `kantine-src/visualisierung.mjs`); `ifc/` das
  massgenaue IFC-Modell mit **demselben Viewer** wie `docs/altbau/`
  (`../../altbau/viewer.js`, Unterschiede in `altbau-src/kantine.json`) — wer
  `altbau-src/` ändert, prüft beide Seiten. Ablauf: `kantine-src/README.md`.
  Blender dafür **nie mit `--factory-startup`** starten (räumt die
  Bonsai-Pakete weg).
- Die **leeren Startordner** (Grundgerüst + Aufgabe) liegen im eigenen Repo
  `stayingclean/ki-tasks` und werden dort per Action nach
  `stayingclean.github.io/ki-tasks/<aufgabe>.zip` gebaut. Die Anleitung verlinkt
  über ihre Aufgabenseiten dorthin.
  Der Ablauf selbst wird **nur noch dort** beschrieben (`grundgeruest/CLAUDE.md`
  und `START-HIER.txt`), damit er nicht an zwei Orten auseinanderläuft.
- `docs/plakat.html` = Plakat zur Skillsliste zum Herunterladen (PNG und PDF in
  A5/A4/A3). Das PDF baut die Seite selbst. **Eine** Checkbox «Kleine Datei
  für Email» gilt für alle vier Knöpfe und ist **ab Werk angehakt**. Mit
  Haken liefert der Bild-Knopf ein JPG in voller Grösse (2,6 MB; ein
  verkleinertes PNG bliebe beim gemalten Plakat über 9 MB, darum kein PNG),
  und die PDFs betten ein JPEG ein: A5 und A4 auf 300 dpi verkleinert, A3 hat
  diese schon (im Browser gemessen 1,0 / 1,6 / 2,6 MB statt je 15,5 MB).
  Ohne Haken gibt es das PNG, und seine Bildpunkte wandern unverändert ins
  PDF. Die Beschriftung bleibt bewusst ohne Technik (Benutzer, 2026-11-03):
  wer herunterlädt, will wissen, wozu die Datei taugt, nicht wie sie
  entsteht. Den
  QR-Codes schadet das Verkleinern nicht: beide lasen sich aus allen drei
  kleinen PDFs, und noch bei 150 dpi (die
  gedruckte Modulgrösse bleibt ja dieselbe, nur die Pixel je Modul sinken —
  bei 300 dpi auf A5 rund 10). Das Plakat liegt in **zwei** Dateien daneben:
  `docs/plakat-skillsliste.png` in voller Auflösung (3508 × 4961 px, 300 dpi auf
  A3) für Download und PDF, und `docs/plakat-vorschau.jpg` (~360 KB) nur für die
  Anzeige — sonst lüde jeder Seitenaufruf 14,9 MB. Diese drei Zahlen gelten fürs
  heutige Plakat und sind beim Austausch mit anzupassen.

  **Beim Austausch des Plakats muss die Vorschau neu erzeugt werden:**

  ```
  uv run --with pillow python -c "from PIL import Image; q=Image.open('docs/plakat-skillsliste.png'); q.resize((1200, round(1200*q.height/q.width)), Image.LANCZOS).convert('RGB').save('docs/plakat-vorschau.jpg', quality=80, optimize=True, progressive=True)"
  ```

  Der Auflösungshinweis auf der Seite rechnet sich von selbst neu, und
  `pytest tests` prüft, ob die neue Datei weiterhin verlustfrei ins PDF
  durchgereicht werden kann und ob die Vorschau zum Original passt. Ausserdem
  meldet `pytest tests`, falls `width`/`height` am Vorschaubild in
  `docs/plakat.html` nicht mehr zur neuen Vorschau passen — die beiden Werte
  müssen dann von Hand nachgezogen werden.

Die Übersicht ist **nach Themen gruppiert** (`<section class="group">` je Thema, z. B.
„Werkzeuge", „ADHS").

## Formulare / Fragebögen

- Speichern-Konvention: **„Als HTML speichern"** (Antworten im eingebetteten
  JSON-Block, öffnet gefüllt) **plus JSON-Export/-Import**. Kein localStorage
  (der Benutzer speichert bewusst als Datei).
- **Urheberrecht:** Viele Testinstrumente sind geschützt. Nur **frei lizenzierte**
  Instrumente dürfen öffentlich (z. B. WHO ASRS v1.1 mit Quellenangabe). Geschützte
  Roh-Formulare liegen in **`neue_docs/`** und sind per `.gitignore` **ausgeschlossen**
  (kommen nicht ins öffentliche Repo, bis die Rechte vorliegen).

## Neue HTML-Seite veröffentlichen

Wenn eine neue (oft digitalisierte) HTML-Seite dazukommt:

1. Die fertige HTML-Datei in **`docs/`** ablegen → online unter `/toolbox/<datei>.html`.
2. Sämtliche personen-/organisationsspezifischen Angaben entfernen (neutralisieren),
   da `docs/` **öffentlich** publiziert wird.
3. **Die Seiten sind für den Online-Gebrauch gerechnet** — mit zwei Ausnahmen,
   siehe unten. Benutzt werden sie über `stayingclean.github.io/toolbox/`, nicht
   als herumgeschickte Kopien; damit erreicht eine Korrektur alle beim nächsten
   Laden.

   **Entschieden am 2026-10-23**, nachdem sich zeigte, dass heruntergeladene
   Kopien der Budgetvorlage bei den Beratenden auseinanderliefen — ein
   Versions-Chaos im Werkzeug, das keine Sorgfalt in der Datei verhindern kann.
   Vorher stand hier «CSS muss eingebettet bleiben, damit die Seite lokal ohne
   Internet funktioniert». Diese Begründung gilt nur noch für die beiden
   Ausnahmen unten. (Und sie stimmte schon vorher nur für einen Teil:
   Budgetvorlage, Skillsliste, Übersicht, Vorschlagsformular und Anleitung laden
   alle Schriften von Google Fonts. Nichts von aussen laden nur Flyer-Editor
   und Plakat.)

   Erlaubt ist damit, was vorher nicht ging: Schriften von aussen und ein
   gemeinsames Stylesheet über mehrere Seiten.

   **Fremde Bibliotheken bleiben trotzdem draussen** (bestätigt am 2026-10-23).
   Nicht mehr, weil sie offline fehlten, sondern weil keine gebraucht wird: was
   die Seiten tun, tun sie mit Vanilla-JS und CSS, und jede Bibliothek wäre
   Code, den niemand hier liest und der mit der Zeit gepflegt werden muss. Käme
   je eine dazu, dann **mitgeliefert** (`docs/vendor/`, Lizenzdatei daneben)
   oder in die Datei **eingebettet**, mit genau festgelegter Version — **nie vom
   CDN**: jeder Aufruf meldete einem Dritten, dass jemand diese Seite öffnet,
   bei der Budgetvorlage also, dass jemand ein Budget bearbeitet. Dasselbe
   Argument steht unten bei den Händler-Symbolen.

   **Eingebettetes CSS bleibt, wo es heute steht** — ausser den Farben und
   Schriften, die der Abschnitt gleich darunter in `docs/tokens.css`
   herausgezogen hat. Für alles Übrige gilt: nicht wegen Offline, sondern
   weil es nichts kostet: eine Datei, ein Abruf, kein Cache-Problem beim
   Deploy. Ein eigenes Stylesheet lohnt sich erst, wenn mehrere Seiten es
   teilen, wie in `docs/claude-anleitung/` (eigener Abschnitt unten, dort teilen
   alle Seiten `stil.css` und `anleitung.js`).

   **Farben und Schriften kommen aus `docs/tokens.css`** (entschieden am
   2026-10-23, Hintergrund: `specs/2026-10-23-stil-bibliothek-design.md`).
   Vorher trug jede der vier Seiten Übersicht, Vorschlagsformular, Anleitung
   und Plakat ihre eigene Kopie, bei acht der elf Namen mit demselben Wert;
   wer an einer dieser Farben drehte, musste an vier Orten drehen und merkte
   es nicht, wenn er einen vergass. Bei drei Namen stimmte es nicht:
   `--card-hover` hatten nur Übersicht und Anleitung, und die zwei
   Schrift-Token des Plakats waren immer eigene — darum überschreibt es sie
   bis heute, begründet weiter unten.
   Seither stehen die elf Werte einmal in der Datei (`--bg`, `--card`,
   `--card-hover`, `--border`, `--text`, `--muted`, `--accent`,
   `--accent-dark`, `--accent-tint`, `--font-display`, `--font-body`).

   - **Hinein gehört nur, was Seiten wirklich teilen.** Nicht hinein: die
     Signalfarben (`--warn`, `--ok` und ihre Tönungen), **solange ihre Werte
     auseinandergehen** — Plakat und Anleitung haben verschiedene, und welcher
     gilt, ist offen; ein Wert in `tokens.css` entschiede es stillschweigend
     für beide. Ebenso wenig Radien, Abstände und Übergänge (keine der Seiten
     benutzt solche Token) und das CSS der Fusszeile: entschieden ist «nur
     Tokens», keine Komponenten.
   - **Eine neue Seite bindet die Datei ein, statt eigene Farben zu setzen:**
     `<link rel="stylesheet" href="tokens.css">` im `<head>`, Pfad relativ
     zur Seite, und zwar **vor** dem eigenen `<style>`. Im CSS dann
     `var(--accent)` statt `#008080`. Setzt die Seite einen der elf Token
     selbst, ist das ein Rückfall in den alten Zustand.
   - **`tests/test_tokens.py` meldet, wenn jemand das vergisst:** jede Seite
     in `docs/` (HTML und CSS), die einen der elf Token selbst setzt — in
     welchem Block und unter welchem Selektor auch immer —, muss in
     `MIGRIERT` (eingebunden, Ausnahmen je Token begründet) oder in
     `AUSGENOMMEN` (bewusst draussen, mit Grund) stehen.
   - **Eine Seite, die in keiner der beiden Listen steht, darf auch keine
     der neun Token-Farben als Hex im Text tragen.** Sonst fiele der
     Rückfall nicht auf, der **eigene Namen** bei gleichen Werten vergibt —
     und genau so lief hier bisher alles auseinander. `#fff` statt
     `#FFFFFF` rutscht durch; abgeschrieben wird aus Budgetvorlage und
     Skillsliste, und die schreiben beide sechsstellig. Bei den Seiten in
     `MIGRIERT` zählt nur die Namensprüfung, dort ist jeder Hex-Wert
     angeschaut (`stil.css` setzt `#FFFFFF` für einen Code-Block, das
     Plakat eines als JPEG-Grund im JavaScript).
   - **Dazu prüft derselbe Test:** dass jeder Verweis **aufgelöst** auf die
     Datei zeigt — gefangen wird der ganze Attributwert, nicht der Teil
     `tokens.css` darin, und Kommentare sind vorher weg (`tokens.css.bak`
     und ein auskommentierter `<link>` kamen sonst durch); dass der `<link>`
     vor dem `<style>` steht (bei `stil.css`: dass der `@import` die erste
     Regel ist und die Token holt); dass `deploy.yml` den Ordner hochlädt,
     in dem `tokens.css` liegt; und dass `docs/skill-vorschlagen.html` und
     `docs/skills-daten.json` dem frisch gebauten Stand entsprechen.
   - **Bei einem Wert in `tokens.css` mitziehen:** `TOKENS` in demselben
     Test hält den Satz fest. Das ist Absicht — ein Wert dort verändert das
     Aussehen der halben Website und soll nicht nebenbei geschehen.
   - **Ausnahmen, in `AUSGENOMMEN` mit Grund eingetragen:** `skillsliste.html`
     und `flyer-editor.html` bleiben in sich geschlossen (Gründe: siehe die
     beiden folgenden Ausnahmen); sie setzen ihre Farben weiter selbst.
     `neutral_flyer.html` ist eine blosse Weiterleitung, `docs/altbau/` ein
     fremder Viewer mit eigenem `vendor/` und ganz ausserhalb.
   - **Die Budgetvorlage hängt über eine Alias-Schicht daran** (umgebaut am
     2026-10-25; damit ist der Entscheid vom 2026-10-23 «Budgetvorlage mit
     den warmen Farben» eingelöst). Sie behält ihre eigenen Namen
     `--color-*`, weil sonst über 300 `var(--color-…)` in ihren 2900 Zeilen
     CSS hätten angefasst werden müssen; zehn davon stehen in ihrem `:root`
     als `--color-primary: var(--accent);` und so fort. Die beiden
     Schrift-Token hiessen bei ihr schon immer gleich wie im Satz und
     standen damit doppelt — sie sind ersatzlos weg. Sichtbar geändert hat
     der Umbau drei Farben: `--color-text` `#1a1a1a` → `#1C1C1C`,
     `--color-text-muted` `#6b7280` (kühl, Tailwind `gray-500`) → `#7A7268`,
     `--color-border` `#e5e7eb` (kühl, Tailwind `gray-200`) → `#E8E4DF`.
   - **Die Alias-Schicht trägt bewusst KEINE Ersatzwerte** — `var(--accent)`,
     nicht `var(--accent, #008080)` (Benutzer, 2026-10-25). Ein Ersatzwert
     machte die heruntergeladene Datei ohne `tokens.css` benutzbar
     (nachgemessen: ohne ihn werden die Ränder schwarz, weil `border-color`
     auf `currentColor` zurückfällt, und die Schrift wird Times), wäre aber
     eine zweite Kopie der neun Farben, die still veraltet: **kein Test
     sieht in `var()`-Ersatzwerte hinein.** Die Seiten sind für den
     Online-Gebrauch gerechnet (Punkt 3 oben), und dabei bleibt es. Wer das
     je ändert, braucht zuerst einen Test, der jeden Ersatzwert gegen
     `TOKENS` prüft.
   - **Nicht gedeckt** sind das Signalfarben-Trio der Budgetvorlage
     (`--color-success`, `--color-warning`, `--color-danger`) und ihre zwei
     kühlen Graustufen `--color-text-light` (`#9ca3af`) und
     `--color-border-strong` (`#d1d5db`). Sie bleiben in der Seite, bis
     projektweit entschieden ist, wie die Signalfarben heissen. Die beiden
     Graustufen stehen seit dem Umbau neben warmen Nachbarn —
     `--color-border-strong` ist die kräftigere Linie neben dem jetzt warmen
     `--color-border`; ob sie mitziehen, ist ein eigener Entscheid.
   - **`--spalten-linie` (`#9ca3af`) behält ihre Farbe** (Benutzer,
     2026-10-26). Das ist die senkrechte Trennlinie zwischen den
     Versionsspalten **im Diagramm «Der Weg»** (`line.spalte`). Sie stand
     ursprünglich in `--color-border`, also in derselben Farbe und Breite
     wie die waagrechten Rasterlinien daneben — und war auf dem Schirm kaum
     zu sehen. Wer sie beim Aufräumen in ein Token zurückführt, nimmt genau
     das zurück.
   - **Ihre Fortsetzung im Tabellenkopf nimmt dagegen `--color-border`**
     (`.karte thead th.zahl + th.zahl`, Benutzer, 2026-10-26) und zieht mit
     dem Token-Satz mit. Dass die beiden Hälften derselben Linie **nicht**
     dieselbe Farbe haben, ist Absicht und hängt an der Nachbarschaft: im
     Diagramm steht sie zwischen den Rasterlinien und muss sich von ihnen
     abheben, in der Tabelle zwischen den Zeilenlinien und soll zu ihnen
     passen. **Gestrichelt bleibt sie an beiden Orten** — der Strich sagt
     dort dasselbe (sie trennt Spalten, keine Zeilen), verschieden ist nur
     die Farbe. Eine durchgezogene Linie im Kopf war am 2026-10-26 gebaut
     und wieder verworfen. `test_die_spalten_sind_im_diagramm_sichtbar`
     hält beide Seiten fest.

   **Ausnahme: `docs/skillsliste.html` muss ohne Netz funktionieren.** Auch sie
   lädt wohl niemand herunter, aber sie soll es aushalten — und dort fällt die
   Entscheidung ohnehin aus Datenschutzgründen so: die Händler-Symbole dürfen
   nie vom Händler geladen werden (Abschnitt «Symbole der Händler»), also
   stecken Daten, CSS und Symbole in der Datei. Von aussen kommen nur die
   Schriften; ohne Netz zeichnet die Seite in der Ersatzschrift und bleibt
   vollständig benutzbar.

   **Ausnahme: `docs/flyer-editor.html` muss sich selbst als Datei
   weitergeben lassen.** «Lokal» heisst hier nicht «ohne Internet», sondern:
   **der fertige Flyer wird als HTML-Datei auf einer Festplatte abgelegt und
   muss dort weiter aussehen wie gemeint.** Die Seite exportiert sich dazu
   selbst — `document.documentElement.outerHTML` nach `flyer-ansicht.html`
   (fertiger Flyer ohne Editor) und nach `flyer-bearbeitet.html` (weiter
   bearbeitbar). Was nicht **im Dokument** steht, fehlt in diesen Dateien:
   also CSS eingebettet, JavaScript eingebettet, Bilder als `data:`-URI, keine
   relativen Pfade. Heute lädt die Seite als einzige in `docs/` gar nichts von
   aussen, nicht einmal Schriften — das soll so bleiben.

   Dazu ein zweiter, technischer Grund: der Bild-Export zeichnet die Seite über
   ein SVG mit `foreignObject` auf ein `<canvas>`. Eine fremd geladene Ressource
   verunreinigt den Canvas, und `toBlob()` wirft danach einen `SecurityError` —
   der PNG-Export wäre also nicht nur anders, er wäre kaputt. Die Datei
   dokumentiert das bei `loadSvgImage` für den Fall der Blob-URL.

   **`docs/plakat.html` lädt keine Schrift, aber eine eigene Stilvorlage darf
   es** (entschieden am 2026-10-23). Hier stand vorher, die Seite sei die
   dritte Ausnahme, «weil sie PNG und PDF selbst rendert und eine erst später
   eintreffende Schrift ein anderes Bild ergäbe». **Das war falsch**, am Code
   nachgeprüft:

   - Die Seite **rendert das Plakat nicht**. Sie liefert die fertige Datei
     `docs/plakat-skillsliste.png` aus und holt sie per `fetch`.
   - `pdfAusPng` reicht die **Bildpunkte unverändert** ins PDF durch; der Kern
     sagt es selbst: «Reine Funktionen: kein DOM, kein fetch, kein Canvas.»
   - Die Rückfallebene `pdfAusJpeg` benutzt zwar ein Canvas, zeichnet darauf
     aber `drawImage(bild, 0, 0)` — **die Bilddatei**, nicht die Seite.

   Das Aussehen der Seite hat damit **keinen Einfluss** auf PNG oder PDF, und
   eine Stilvorlage verunreinigt kein Canvas (das tun nur gezeichnete Bilder
   und Medien) — anders als beim Flyer-Editor, der wirklich das DOM zeichnet.

   **Was bleibt, ist der Datenschutz-Grund, und der gilt unverändert:** von
   einem fremden Server darf nichts kommen. Zwei Tests halten das fest
   (`tests/test_plakat.py`): `test_seite_laedt_nichts_von_aussen_ausser_dem_avatar`
   prüft, was die Seite **lädt** (`src`, und `href` an einem `<link>`) — nicht,
   wohin sie verlinkt; `<a href="https://buymeacoffee.com/…">` ist ein Ziel für
   einen Klick und meldet niemandem etwas. `test_eine_stilvorlage_der_seite_kaeme_aus_demselben_ordner`
   verlangt, dass ein `<link rel="stylesheet">` einen relativen Pfad trägt.
   Hintergrund: `specs/2026-10-23-stil-bibliothek-design.md`.

   **Das Plakat muss die beiden Schrift-Token selbst überschreiben.**
   `tokens.css` setzt `--font-body` auf Inter und `--font-display` auf
   Playfair Display. Die Seite lädt keine Schrift von aussen; ohne
   Überschreibung bekäme Inter nur, wer es lokal installiert hat, alle anderen
   die Ersatzschrift dahinter — das Plakat sähe bei jedem anders aus, und
   niemand meldete es, weil es fast niemand sieht. Darum setzt sie beide in
   ihrem eigenen `:root` auf Systemschriften (`test_plakat_ueberschreibt_die_schrift_tokens`;
   in `MIGRIERT` als begründete Ausnahme eingetragen).

   **Dass die Überschreibung gewinnt, entscheidet allein die Reihenfolge:**
   `:root` gegen `:root` hat gleiche Spezifität, also gilt, was später
   kommt. Der `<link>` auf `tokens.css` muss deshalb **vor** dem
   `<style>`-Block stehen. Schöbe jemand ihn dahinter, bliebe jeder andere
   Test grün — die Überschreibung stünde ja weiterhin im `:root` —, und
   die Tokens übersteuerten sie. Festgehalten ist das in
   `test_die_tokens_werden_vor_dem_eigenen_stil_geladen` (belegt rot, wenn
   der `<link>` hinter das `<style>` wandert).

   **Die Budgetvorlage speichert `.json`, nicht HTML** (`saveFile`) — Werkzeug
   und Daten sind getrennt, kein ausgefülltes Budget steckt je in einer
   HTML-Datei. Die Konvention «Als HTML speichern» weiter oben gilt den
   Fragebögen, nicht ihr. Wer offline arbeiten muss, lädt die Datei vorher
   herunter und bekommt die Ersatzschrift; alles Übrige funktioniert.
4. Die Fusszeile muss den Urheber-Credit und den Kaffee-Link enthalten (siehe
   Konvention unten).
5. In `docs/index.html` (Übersicht) eine Karte ergänzen (Link + Kurzbeschreibung).

## Anleitung `docs/claude-anleitung/` — zwei Repos, eine Seitenliste

Die Anleitung entsteht aus **zwei** Repos. Seiten über Claude im Allgemeinen
(Einstieg, Abos, Datenschutz, Prompts, Alternativen) liegen hier. Seiten, die
den **ki-tasks-Ordner** beschreiben, liegen in `stayingclean/ki-tasks` unter
`anleitung/`, weil sie sich mit jenem Ordner zusammen ändern müssen. Beim
Deployment kopiert `.github/workflows/deploy.yml` sie darüber. Die URL
`stayingclean.github.io/toolbox/claude-anleitung/` bleibt dieselbe.

Heute kommen von drüben acht Seiten: **`der-ordner.html`** und
**`platzhalter.html`** (Gruppe „Arbeitsweise") sowie **`aufgaben.html`**,
**`wohnung.html`**, **`stelle.html`**, **`praemienverbilligung.html`**,
**`krankenkasse.html`** und **`gesuch-krankheitskosten.html`** (Gruppe
„Aufgaben" — je eine Seite pro Aufgabenordner, dazu die Übersicht). Die drei
Geld-Aufgaben stehen in der Reihenfolge, in der man sie angeht: erst die
Prämienverbilligung, dann Kasse und Franchise, zuletzt Gesuche für die Kosten,
die danach noch bleiben.
Sie liegen **nicht** in diesem Repo — wer den Ordner `docs/claude-anleitung/`
lokal öffnet, findet sie nicht, und ihre Navigationseinträge zeigen dort ins
Leere. Das ist kein Fehler, sondern der Preis dafür, dass sie sich mit dem
Ordner zusammen ändern. Geprüft wird die Anleitung darum am
**zusammenkopierten** Stand, nicht am Repo allein.

Daraus folgen einige Dinge, die keine Sperre meldet:

- **`stil.css` holt die Token per `@import url("../tokens.css")`, die Seiten
  tragen keinen eigenen Verweis.** Acht der vierzehn Seiten kommen aus
  `stayingclean/ki-tasks`; ein `<link>` auf `tokens.css` müsste in jeder
  davon stehen, also in einem zweiten Repo, und ein verschobener Pfad ginge
  dort niemandem auf. Über `stil.css` steht der Verweis an **einer** Stelle,
  und die ki-tasks-Seiten bekommen die Farben mit, ohne etwas zu wissen.
  Der `@import` muss die **erste** Regel der Datei sein, sonst verwirft ihn
  der Browser — und die ganze Anleitung stünde ohne Farben da, während die
  übrigen Tests grün blieben. Das hält
  `test_die_tokens_werden_vor_dem_eigenen_stil_geladen` fest (nach Abzug der
  Kommentare muss der `@import` an erster Stelle stehen). Der Pfad ist
  relativ zu `stil.css`, nicht zur Seite.
- **`stil.css` und `anleitung.js` gehören der Toolbox.** Die ki-tasks-Seiten
  verweisen nur darauf. Liegt drüben eine gleichnamige Datei, überschreibt das
  `cp` die hiesige — also dort **keine** mitliefern.
- **Die Aufgabenseiten trägt der Deploy selbst ein.** Nach dem `cp` läuft
  `tools/anleitung_aufgaben.py`: Zu jedem `aufgaben/<name>/INFO.md` drüben
  gehört `anleitung/<name>.html`. Daraus ersetzt es in `anleitung.js` den Block
  zwischen `/* AUFGABEN-ANFANG */` und `/* AUFGABEN-ENDE */` (Titel = `<h1>` der
  Seite, Reihenfolge = `reihenfolge:` aus `INFO.md`, dazu `navtitel:` aus
  `INFO.md` als `kurz`) und auf `aufgaben.html`
  die Karten zwischen `<!-- AUFGABEN-KARTEN -->`-Markern (Text = `<p
  class="lead">`). Eine Seite drüben, die danach in keiner Navigation steht,
  bricht den Deploy ab. Der Block im Repo ist nur der Stand für die lokale
  Ansicht; wer ihn von Hand ändert, verliert es beim nächsten Deploy.
- **`SEITEN` in `anleitung.js` ist die einzige Stelle mit der Seitenfolge.**
  Daraus entstehen Seitenleiste und das Zurück/Weiter. Eine Seite
  dort einzutragen, die es nicht gibt, ergibt einen toten Link; eine
  wegzulassen macht sie unerreichbar. Beides fällt sonst niemandem auf — genau
  so waren `md-dateien.html` und `prompts.html` über Monate verwaist, mit einer
  eingefrorenen älteren Navigation.
- **Die Seitenleiste zeigt `kurz`, wo es eines gibt, sonst `titel`.** Das
  Zurück/Weiter nimmt immer den langen `titel`. Die Leiste ist schmal
  (`--sidebar` in `stil.css`), und «Prämienverbilligung beantragen» brach dort
  auf zwei Zeilen um. Bei den Aufgaben steht die Kurzform als `navtitel:` in
  der `INFO.md` drüben; fehlt sie, bleibt der `<h1>`. Nummern stehen bewusst
  keine mehr davor: Aufgaben arbeitet niemand der Reihe nach ab, und jede neue
  hätte alle Nummern dahinter verschoben.
- **Eine Seite aus ki-tasks, die nicht zu einer Aufgabe gehört** (heute
  `der-ordner.html`, `platzhalter.html`, `aufgaben.html`), steht weiterhin von
  Hand in `SEITEN` — und erst, wenn sie drüben existiert.
- **Ein Push in ki-tasks löst hier den Deploy aus.** Nach seinem eigenen Deploy
  schickt ki-tasks ein `repository_dispatch` (Typ `ki-tasks`); das Token stellt
  eine GitHub App aus, die nur auf diesem Repo installiert ist. Fehlt die App
  oder ist das Secret falsch, zieht der `schedule`-Auslöser am nächsten Morgen
  nach. Achtung: GitHub schaltet geplante Läufe in öffentlichen Repos nach 60
  Tagen ohne Commit ab. Wer nicht warten will, startet den Workflow von Hand
  (`workflow_dispatch`).

**Die Startseite `index.html` listet keine Aufgaben auf**, sie verweist nur
auf die Übersicht `aufgaben.html`. Die Aufgaben stehen damit an genau einer
Stelle: den Karten dort, die der Deploy aus den `INFO.md` drüben einsetzt
(`tools/anleitung_aufgaben.py`). Früher holte `anleitung.js` einen zweiten
Katalog aus `aufgaben.json` — mit eigener Reihenfolge und eigenen Texten, die
von der Übersicht abwichen. Keine Aufgabenliste auf der Startseite wieder
einführen.

## Skillsliste pflegen (nicht von Hand editieren!)

`docs/skillsliste.html` wird **generiert** — nicht direkt bearbeiten.

1. Inhalte in **`daten/`** ändern (umgestellt von Excel am 2026-12-16,
   Hintergrund: `specs/2026-12-16-skills-datenhaltung-design.md`):

   - `daten/stufen.yaml` — die drei Stufen samt ihren Kategorien (Reihenfolge
     der Liste = Reihenfolge der Tabs)
   - `daten/skills/<id>.yaml` — **ein Skill pro Datei**

   **Der Dateiname ist die ID des Skills.** Er wird beim Anlegen einmal aus
   dem Titel gebildet (`daten.neue_id`, bei Kollision `-2`, `-3` …) und **nie
   mehr geändert**, auch wenn der Titel sich ändert. In der Datei steht die ID
   bewusst nicht — zwei Stellen liefen sonst auseinander. Die vier Skills mit
   doppeltem Titel tragen die Stufe im Namen (`atemuebungen-mittel`,
   `meditation-hoch` …). Heute dient die ID nur der Ablage; Formular, Worker
   und Übernahme arbeiten noch mit Stufe + Kategorie + Titel (Phase 2 der Spec).

   **Lesen und Schreiben der Dateien liegt allein in `daten.py`** — dort steht
   auch, welche Felder es gibt (`SKILL_FELDER`, `LINK_FELDER`, `STUFE_FELDER`,
   `KATEGORIE_FELDER`). `build.py` prüft die **Inhalte** (Stufe gültig,
   Kategorie vorhanden, Links), `daten.py` den **Aufbau**:

   - Ein unbekanntes Feld bricht ab (`beschriebung:` fiele sonst als leeres
     Feld nicht auf).
   - Ein Wert, der kein Text ist, bricht ab. YAML liest `no`, `true`, `42` oder
     ein Datum ohne Anführungszeichen nicht als Text; still umzuwandeln machte
     aus «No» ein «False».
   - Meldungen nennen die Datei (und bei YAML-Fehlern die Zeile) und werden über
     alle Dateien gesammelt, nicht beim ersten Fehler abgebrochen.
   - Leere Felder fehlen in der Datei; beim Lesen sind sie `""` (bzw. `[]`).
   - Geschrieben wird ohne Zeilenumbruch im Feld (`width=10**6`) — eine Zeile
     je Feld, saubere Diffs. Mehrzeiliger Text wird als Block (`|`) geschrieben.

   `von` und `ergaenzt` nennen die beiden Beitragenden und dürfen fehlen.

   Unter `links:` stehen **Bezugsquellen** (`- url: …`, optional `text: …`) —
   reine `https`-Adressen, höchstens drei. Im Detail-Dialog werden daraus
   Knöpfe; ohne Link erscheint der Bereich gar nicht.

   `text` ist die Beschriftung des Knopfes (höchstens 30 Zeichen, ohne
   `http`). Fehlt sie, zeigt der Knopf den Hostnamen.

   **Die Beschriftung pflegt nur die Betreuung.** Das Formular sendet ausschliesslich
   Adressen — ohne Domain im Knopftext fiele eine irreführende Beschriftung kaum auf.

   **Beschriftet wird dort, wo zwei Knöpfe desselben Skills sonst gleich hiessen.**
   Zeigen zwei Links auf denselben Shop, stünde ohne Text zweimal `skills-king.ch`
   nebeneinander und niemand sähe, was dahinter liegt. Der Shop bleibt am Symbol
   erkennbar, der Text nennt darum das Produkt („Akupressur-Ring", „Massage-Armband").
   Sind die Hostnamen dagegen verschieden, **bleibt die Beschriftung leer** — der
   Hostname ist dann die nützlichere Angabe, weil er die Wahl zwischen den Shops zeigt.

   **Welche Händler verlinkt werden:** zuerst die beiden Skills-Shops
   (`skills-box.ch`, `skills-king.ch`), danach `migros.ch` und `coop.ch` — und
   zwar nur für Alltagsartikel, die kein Skills-Shop führt (Zitronen, Senf,
   Notizhefte, Eiswürfelformen). Denner, Aldi, Lidl und Galaxus sind bewusst
   **nicht** mehr dabei: Galaxus liess sich durchweg ersetzen, und bei Denner
   lieferte die Suche nach „chili" chilenischen Wein.

   **Bei Coop ist die Kategorieseite der Suche vorzuziehen**
   (`/de/lebensmittel/…/c/m_0049`). Die Coop-Suche ist unscharf: „peperoncini"
   bringt Chips, Ketchup und Salami. Die Migros-Suche ist umgekehrt streng —
   alle Wörter müssen passen —, dort führen enge Begriffe zum Ziel. Leerzeichen
   in einer Suchadresse gehören als `%20` hinein; ein `%2B` ist ein wörtliches
   Pluszeichen und findet nichts. **Skills King immer ohne `www.`** schreiben,
   `www.skills-king.ch` leitet sonst um.

   **Bei einer Übernahme bleibt eine Beschriftung nur, wenn ihre Adresse
   bleibt** (`tools/vorschlaege_holen.py`, `skill_aendern`). Sonst beschriebe
   sie ein anderes Produkt, und das sähe niemand. Zugeordnet wird über die
   **Adresse**, nicht die Position: sortiert eine Änderung die Links nur um,
   wandert die Beschriftung mit.

   **Die URL-Regeln stehen an zwei Stellen:**

   - `build.py` → `pruefe_link`, `VERKUERZER`, `LINK_MAX_LAENGE`, `MAX_LINKS`.
     `tools/vorschlaege_holen.py` **importiert** sie von dort — bewusst keine
     Kopie, anders als bei `GRENZEN` (das sind vier Zeilen Daten, dies ist Logik).
   - `worker/validate.js` → `pruefeLinks`, `VERKUERZER`, `LINK_MAX_LAENGE`,
     `MAX_LINKS`.

   Die JavaScript-Fassung hält **niemand** mit der Python-Seite zusammen — wird
   sie beim Ändern vergessen, lässt der Worker etwas durch, das `pruefe_link`
   später ablehnt. **In den Daten landet dabei nichts:**
   `tools/vorschlaege_holen.py` prüft vor dem Schreiben, der Vorschlag wird
   aussortiert und das Issue bleibt offen — bei jedem Lauf aufs Neue, bis
   jemand eingreift. Damit das nicht als gewöhnliche Ablehnung untergeht,
   nennt die Rückfrage bei genau diesem Grund die mögliche Ursache
   (`LINK_ABLEHNUNG`, `LINK_HINWEIS`).

   **Die `http`-Sperre im Worker gilt weiterhin für Titel, Beschreibung, Tipp und
   Name.** Nur das Link-Feld ist ausgenommen. Diese Sperre ist die Spam-Abwehr des
   Formulars — sie darf nicht „vereinheitlicht" werden.

   **Die Höchstzahl drei steht an vier Stellen**, wie schon bei den Stufen-Namen
   oben:

   - `build.py` → `MAX_LINKS`
   - `worker/validate.js` → `MAX_LINKS`
   - `template-vorschlag.html` → `var MAX_LINKS = 3;`
   - der sichtbare Hinweis „(freiwillig, höchstens 3)" in derselben Datei

   Auch hier gibt es keine Sperre, die ein Auseinanderlaufen meldet.

   **Rezepte** (`rezepte:` im Skill, Felder in `daten.REZEPT_FELDER`) pflegt
   nur die Betreuung; Formular und Worker kennen sie nicht.

   - `build.py` → `pruefe_rezepte`: **`hinweis` und `quelle` sind Pflicht**,
     ebenso Titel, Zutaten und Schritte. Die Rezepte stehen öffentlich und
     sind nicht getestet — ein leerer Hinweis fiele sonst niemandem auf.
     `quelle_link` geht durch dieselbe `pruefe_link` wie die Bezugsquellen.
   - Zutaten und Schritte sind **Listen von Texten**, keine Felder `menge`/
     `zutat`: einfacher von Hand zu pflegen, die Ausrichtung der Mengen war
     das nicht wert.
   - Die ID eines Rezepts ist `slug(titel)`, die des Skills sein Dateiname.
     Zusammen ergeben sie die Adresse `#<skill>/<rezept>`
     (`history.pushState`): Die Zurück-Taste des Handys führt vom Rezept zum
     Skill, und ein Rezept lässt sich als Link weitergeben. **Wer einen
     Rezepttitel ändert, bricht geteilte Links darauf** — wie bei den Skills
     gilt: Titel nur ändern, wenn es sein muss.
   - `build.ohne_rezepte` nimmt Rezepte und Skill-IDs aus dem Datenstand für
     `docs/skill-vorschlagen.html` und `docs/skills-daten.json` heraus. Beide
     bleiben damit unverändert, und die Formularseite lädt keine Rezepttexte.
   - `skill_aendern` übernimmt den Skill mit `dict(skill)`; die Rezepte
     überleben so eine Ergänzung aus dem Formular
     (`test_aenderung_am_skill_behaelt_die_rezepte`).
   - Die Abfolge von `build.main()` steht in `build.alles_bauen()`, und der
     Wächter in `tests/test_tokens.py` ruft dieselbe Funktion auf — vorher
     war sie dort kopiert und lief beim Einbau der Rezepte prompt auseinander.
   - In der Liste trägt eine Karte mit Rezept rechts nur das Zeichen 🥣
     (`.sk-rz`), **ohne** Rahmen oder Farbe (Benutzer, 2026-12-17: die
     stärkere Hervorhebung blieb der Vorschau vorbehalten).
   - Die Wischgeste schliesst den Dialog nur noch, wenn sein Inhalt ganz oben
     steht; sonst schloss ein langes Rezept beim Zurückscrollen.
2. **`build.bat`** doppelklicken (bzw. `uv run build.py`) → erzeugt `docs/skillsliste.html`
   aus `template.html` + `daten/`.
3. Das Layout/Design steckt in `template.html` (nur die Datenzeile ist ein Platzhalter).

### Symbole der Händler

`assets/favicons/<hostname>.png` (32 × 32, Hostname ohne `www.`). `build.py`
bettet sie als `data:`-URI ein — **einmal je Hostname** in der Tabelle `ICONS`,
nicht je Link: 40 der heutigen Links zeigen auf denselben Shop.

**Fehlt eine Datei, gibt es kein Symbol und der Build läuft weiter.** Diese
Eigenschaft muss jeder Umbau erhalten: sonst legte eine Bezugsquelle bei einem
unbekannten Händler die ganze Website lahm.

**Die Symbole werden nie vom Händler geladen.** Ein `<img src="https://coop.ch/…">`
meldete beim Öffnen eines Skill-Dialogs an Coop, dass jemand genau diesen Skill
angeschaut hat — ohne Klick. Neues Symbol holen: `uv run tools/favicon_holen.py <domain>`.

**Alle vier heutigen Symbole liegen vor** (`skills-box.ch`, `skills-king.ch`,
`migros.ch`, `coop.ch`). Bei einem Händler, der den Abruf sperrt, gibt
`favicon_holen.py` beim Scheitern die Anleitung von Hand aus. Der Build läuft
unverändert durch, der betroffene Knopf zeigt bis dahin nur den Hostnamen.

Im Ordner liegen ausserdem `denner.ch`, `aldi-suisse.ch`, `lidl.ch` und
`galaxus.ch` — diese Händler werden seit dem Umbau der Bezugsquellen nicht mehr
verlinkt (siehe „Welche Händler verlinkt werden" weiter oben). Die Dateien stören
nicht: `build.py` bettet nur ein, was
in den Daten wirklich vorkommt. `lidl.ch.png` wurde aus `assets/favicons/lidl.svg`
gerendert, weil `lidl.ch` den automatischen Abruf blockiert.

**Aus einem SVG wird ein Symbol so:** gross rendern, dann auf 32 × 32 herunter-
rechnen — direkt auf 32 px gerendert zermatscht die Schrift.

```
uv run --with svglib --with reportlab --with rlPyCairo --with pillow python -c "from svglib.svglib import svg2rlg; from reportlab.graphics import renderPM; from PIL import Image; d=svg2rlg('assets/favicons/lidl.svg'); g=renderPM.drawToPIL(d, dpi=72*512/d.width, bg=0xFFFFFF); g.convert('RGBA').resize((32,32), Image.LANCZOS).save('assets/favicons/lidl.ch.png','PNG',optimize=True)"
```

`rlPyCairo` ist nicht optional — ohne dieses Paket bricht `renderPM` mit
„cannot import desired renderPM backend" ab. Die Vorlage darf im Ordner liegen
bleiben: `build.py` sucht ausschliesslich nach `<hostname>.png` und rührt `.svg`
nicht an. **Der Dateiname muss der Hostname sein** (`lidl.ch.png`, nicht
`lidl.png`) — sonst schaut der Build unter einem Namen nach, den es nicht gibt,
und das fällt niemandem auf.

**Die Reihenfolge der Dateien bestimmt die Anzeige NICHT:** `build.py`
sortiert die Skills innerhalb jeder Kategorie alphabetisch nach Titel
(`sortier_schluessel`, Umlaute nach DIN 5007-1 — sonst stünde „Duftöle" hinter
„Duftzone"). Zweite Sortierstufe ist der unveränderte Titel, damit das Ergebnis
nicht von den Dateinamen abhängt. Die Reihenfolge der **Kategorien** kommt
aus `daten/stufen.yaml`, die der **Stufen** aus `STUFE_ORDER`.
Hintergrund (noch aus der Excel-Zeit): Ein gespeichertes Sortieren in Excel
veränderte die Website, und übernommene Vorschläge landeten am Ende ihrer
Kategorie.

Details für Nicht-Techniker: `ANLEITUNG.md`.

**Die Stufen-Namen `Hoch`, `Mittel`, `Tief` sind hart verdrahtet** und stehen an
vier Stellen im Code, die alle gleich lauten müssen (dazu im Feld `stufe` der
Daten selbst):

- `build.py` → `STUFE_KEY` (Anzeigename → interner Schlüssel `hoch`/`mittel`/`tief`)
- `worker/validate.js` → `STUFEN`
- `tools/vorschlaege_holen.py` → `STUFEN`
- `template-vorschlag.html` → `var STUFEN = [["hoch","Hoch"], …]`

Nur `build.py` prüft die Namen (in `daten/stufen.yaml` und in jedem Skill) und
bricht mit einer Meldung ab („erlaubt sind nur Hoch, Mittel oder Tief"). Die
anderen drei Stellen haben **keine** solche Sperre:
Wird eine davon vergessen, laufen Formular, Worker und Übernahme-Skript
auseinander, ohne dass irgendetwas fehlschlägt.

## Skill-Vorschläge von aussen

Besucher können über `docs/skill-vorschlagen.html` anonym neue Skills einreichen.
Der Weg: Formular → Cloudflare Worker (`worker/`) → Issue in
`stayingclean/skills-suggestions`.

Das Formular hat **zwei Reiter**: „Neuer Skill" und „Bestehenden ergänzen". Eine
Ergänzung ändert Emoji, Titel, Beschreibung und Tipp eines vorhandenen Skills;
**Stufe und Kategorie bleiben**, weil sie zusammen mit dem ursprünglichen Titel
den Schlüssel bilden, über den `vorschlaege.bat` den Skill in `daten/skills/`
wiederfindet (Phase 2 der Spec stellt das auf die ID um). Der Issue-Titel beginnt dann mit
`[Änderung]`, der Rumpf zeigt „Bisher" und „Neu" nebeneinander
(`worker/index.js`, `issueRumpfAenderung`).

Beide Beitragenden werden genannt: das Feld `von` bleibt beim ursprünglichen
Vorschlag stehen, das Feld `ergaenzt` nennt die ergänzende Person. Der
Detail-Dialog der Skillsliste setzt daraus „Vorgeschlagen von A · Ergänzt von B"
zusammen (`template.html`, `openModal`). Im JSON-Block des Issues heisst das
Namensfeld bei einer Änderung `erg` statt `von`; im Formular ist es dasselbe
Eingabefeld.

**Freigeben und übernehmen:**

1. Im Vorschlags-Repo das Issue anschauen und Label `freigegeben` setzen
   (oder `abgelehnt` mit einer kurzen Begründung als Kommentar).
2. **`vorschlaege.bat`** doppelklicken → übernimmt alle freigegebenen Vorschläge
   nach `daten/skills/`, schliesst die Issues und baut die Skillsliste neu.
   Änderungen ersetzen den Inhalt der bestehenden Datei (der Dateiname bleibt),
   neue Skills bekommen eine neue Datei.
3. Ergebnis anschauen, dann committen und pushen. **Nichts geht ohne Push online.**

**Die Reihenfolge im Übernahme-Skript ist Absicht — nicht „aufräumen":**
`in_daten_uebernehmen` berechnet **alle** neuen Dateiinhalte im Speicher
(erst die Änderungen, dann die neuen Skills) und schreibt sie danach in
**einem** Aufruf von `daten.dateien_schreiben`. Eine Änderung, die sich nicht
zuordnen lässt, bricht ab, **bevor** irgendetwas geschrieben ist. Mehrere
Schreibvorgänge hätten den Fehlerfall, dass einer scheitert, nachdem andere
geschrieben haben: halb übernommene Daten bei noch offenen Issues — beim
nächsten Lauf kämen die neuen Skills ein zweites Mal
(`test_uebernahme_schreibt_alles_in_einem_zug`). Zwei Abbruchgründe gibt es:
Der zu ändernde Skill steht nicht mehr unter diesem Titel in den Daten, oder
derselbe Titel kommt in derselben Stufe und Kategorie mehrfach vor (es wird
bewusst nicht geraten).

`dateien_schreiben` legt zuerst **alle** Dateien als `<name>.neu` daneben an
(jede mit `fsync`); scheitert eine, werden die `.neu` entfernt und nichts ist
verändert. Erst danach werden alle umgelegt (`os.replace`). **Nicht mehr ganz
atomar** ist dieses Umlegen mehrerer Dateien — anders als früher das eine
Speichern der Mappe. Ein Abbruch genau dazwischen ist sehr unwahrscheinlich;
`ANLEITUNG.md` sagt, was dann zu tun ist. `*.neu` steht in `.gitignore`.

Zugesicherte Eigenschaft, die jeder Umbau erhalten muss: **Bricht der Lauf ab,
ist nichts in die Daten geschrieben und kein Issue geschlossen** — der Lauf
lässt sich gefahrlos wiederholen. Genau darauf verweist `ANLEITUNG.md`.

**Ihr Gegenstück gilt für alles NACH dem Schreiben:** Sobald
`in_daten_uebernehmen` durch ist, liegt jeder weitere Schritt (Schliessen,
Ablehnen, die Rückfrage zu den aussortierten Vorschlägen) in **einem**
gemeinsamen `try … except BaseException` in `main()`. Bricht dort etwas ab —
auch ein Strg+C an einer der Rückfragen —, erscheinen erst die Erfolgszeile und
`warne_offene_issues`, dann erst fliegt der Fehler weiter. Ohne diesen
Wachposten endete der Lauf im rohen Traceback: die Daten geschrieben, Issues
offen, und der nächste Lauf trüge dieselben Skills ein zweites Mal ein. Neue
Schritte gehören deshalb **in** diesen Block, nicht dahinter.

**Eine Änderung an einem Skill, der im selben Lauf erst neu dazukommt, geht
nicht.** Der ursprüngliche Titel wird gegen `docs/skills-daten.json` geprüft, und
diese Datei schreibt erst `build.py` am Ende des Laufs neu. Solche Änderungen
werden abgelehnt, das Issue bleibt offen, nach dem nächsten Lauf klappt es. Kein
Fehler, aber überraschend — und die Meldung („steht nicht mehr in der Stufe …")
führt in diesem Fall in die Irre.

**Beobachtung für die Zukunft:** `worker/index.js` entscheidet allein an
`eingabe.art === "aenderung"`, welche Prüfung läuft. Ginge das Feld verloren,
liefe eine Änderung durch `pruefeVorschlag` und würde klaglos als **neuer** Skill
angelegt — die übrigen Felder passen auf beide Formen. Heute unerreichbar: das
Formular sendet `art` immer mit, und jedes Issue geht durch ein menschliches
Auge. Relevant, sobald je ein zweiter Client dazukommt.

**Duplikatprüfung (optional, `tools/duplikat.py`):** Läuft nur, wenn ein
Schlüssel gefunden wird — erst `ANTHROPIC_API_KEY`, sonst eine `.env` im
Projektordner. Geprüft werden **nur neue** Skills, nicht Änderungen (eine
Änderung zeigt bereits auf einen bestimmten Skill). Der Anweisungstext steht in
`tools/duplikat_prompt.md` und enthält **nur Anweisungen, keine Daten** — die
setzt der Code zusammen, damit kein Platzhalter kaputtgehen kann.

Zwei Eigenschaften, die jeder Umbau erhalten muss:

1. **Die Prüfung ist eine Zutat, keine Voraussetzung.** Ohne Schlüssel, ohne
   Netz oder bei einer unerwarteten Antwort läuft die Übernahme unverändert
   weiter — auch die Rückfrage an den Menschen und alles, was danach mit den
   Treffern geschieht, liegt innerhalb dieser Absicherung. Sie darf den
   Hauptweg nie blockieren.

   **Eine gewollte Ausnahme:** Fehlt `tools/duplikat_prompt.md` oder ist sie
   leer, hält der Lauf an (`lade_prompt` wirft `SystemExit`, das erbt nicht
   von `Exception` und durchschlägt die Absicherung darum absichtlich). Das
   ist kein Ausfall der Schnittstelle, sondern ein Aufbaufehler, den jemand
   beheben muss — ohne Anweisungstext läge nur Raten nahe. Auch dann ist
   nichts in die Daten geschrieben und kein Issue geschlossen.
2. **Liegt eine `.env` im Ordner, die `.gitignore` nicht abdeckt, hält das
   Programm an.** Das Skript schlägt am Ende `git add -A` vor; ohne diese
   Sperre wäre der Schlüssel mit einem Befehl öffentlich.

**Gemeldet werden auch Verdachtsfälle, nicht nur sichere Treffer.** Jeder
Treffer trägt eine von zwei Sicherheitsstufen, `sicher` oder `unsicher`
(`duplikat.SICHERHEITSSTUFEN`). Die KI ist darauf bereits über das Antwortschema
gebunden (`enum` in `duplikat.SCHEMA`), der Filter in `pruefe_duplikate` prüft
den Wert danach ein zweites Mal — das Schema bindet die KI, nicht zwingend die
Antwort, die tatsächlich ankommt.

**Die Anzeige (`vorschlaege_holen.gegenueberstellung`) sucht den vorhandenen
Skill über ALLE Stufen und Kategorien** (`skill_im_bestand`), nicht über Stufe
und Kategorie aus dem Treffer: Diese beiden Felder im Treffer-Objekt gehören
zum **eingereichten** Vorschlag, nicht zum gefundenen Bestandsskill. Wer dort
danach suchte, fände ihn oft nicht.

**Die Reihenfolge ist die Zusicherung.** `nachfragen()` schreibt nichts auf
GitHub — sie sammelt nur Entscheidungen (übernehmen/überspringen/ablehnen samt
Begründung). Kommentieren, Labeln und Schliessen (`issue_ablehnen`,
`issue_kommentieren`) passieren in `main()` erst **nach** dem erfolgreichen
`in_daten_uebernehmen`. Wer das umstellt, bricht „bei Abbruch ist nichts
geschrieben und kein Issue verändert" — diese Zusicherung wurde in diesem
Projekt bereits mehrfach gebrochen und wieder repariert, zuletzt mit einem Test,
der genau diese Reihenfolge festnagelt.

**Kein Vorschlag wird allein aufgrund einer Codeprüfung abgelehnt.** Der Code
sortiert aus und schlägt eine Begründung vor — entschieden wird in
`automatische_faelle_klaeren`, und zwar über das **Ob** und den **Wortlaut**:

- **a** — ablehnen: Kommentar, Label `abgelehnt`, Issue geschlossen.
- **k** — nur kommentieren, Issue bleibt offen.
- **w** (und jede unklare Eingabe) — nichts. Der nächste Lauf legt den Fall
  wieder vor.

Dass eine unklare Eingabe wie `w` wirkt und nicht wie `a`, ist Absicht: Ein
Vertipper darf niemals das Issue einer fremden Person schliessen.

Die Funktion **schreibt nichts** — sie sammelt `(Nummer, Aktion, Text)`.
Ausgeführt wird erst nach dem erfolgreichen `in_daten_uebernehmen`, wie bei
`nachfragen()`. Sie lässt dabei genau die Issue-Nummern aus, die schon bei der
Duplikat-Rückfrage übersprungen wurden (`raus`), sonst würde derselbe Fall
zweimal gefragt. Wer per `a` geschlossen wurde, landet in
`erledigt_durch_ablehnen` und darf in der Schlussübersicht nicht mehr als
„bleibt offen" erscheinen.

`ablehnung_ausfuehren` ist bewusst eine eigene Funktion: Zwei Wege führen zum
Ablehnen (Duplikat-Rückfrage und diese hier), und der Hinweistext im
Fehlerfall hängt daran, dass `issue_ablehnen` **zuerst** kommentiert — zwei
Kopien liefen mit der Zeit auseinander.

**Diese Rückfrage hängt an keinem Schlüssel.** Sie läuft auch dann, wenn keine
Duplikatprüfung eingerichtet ist — und ist damit für die meisten Benutzer der
einzige sichtbare Unterschied zur Fassung davor: War mindestens ein Vorschlag
aussortiert, hält `vorschlaege.bat` an und wartet auf eine Eingabe, wo es
vorher durchlief. `ANLEITUNG.md` sagt das unter einer eigenen Überschrift; wer
hier etwas umbaut, muss es dort nachziehen.

Die Formularseite ist generiert (`template-vorschlag.html` + `build.py`) — nicht
direkt bearbeiten. Sie ist die einzige Seite in `docs/`, die Internet braucht
(Spam-Schutz und Absenden). Die Farben und Schriften bezieht sie aus
`docs/tokens.css` (`<link>` in `template-vorschlag.html`, vom Build
übernommen); das übrige CSS bleibt eingebettet. Die Token-Datei liegt auf
demselben Server wie die Seite, es kommt also nichts von einem Dritten dazu.
Wer `template-vorschlag.html` ändert, muss neu bauen — `tests/test_tokens.py`
meldet eine veraltete `docs/skill-vorschlagen.html`.

Der Worker liegt in `worker/`, wird aber **nicht** veröffentlicht. Details und
Notbremse: `worker/README.md`.

## Konvention: Fusszeile mit Urheber-Credit und Kaffee-Link

**Jede HTML-Seite in `docs/` MUSS in der `<footer>` den Urheber-Credit und den
Kaffee-Link enthalten** (Avatar der GitHub-Organisation + „Erstellt von
stayingclean", verlinkt auf die Org; daneben der Hinweis auf Buy me a coffee):

```html
<div class="footer-links">
  <a class="footer-credit" href="https://github.com/stayingclean" target="_blank" rel="noopener">
    <img class="footer-avatar" src="https://github.com/stayingclean.png?size=80"
         alt="stayingclean" loading="lazy" width="28" height="28">
    <span>Erstellt von stayingclean</span>
  </a>
  <span class="footer-sep" aria-hidden="true">·</span>
  <a class="footer-coffee" href="https://buymeacoffee.com/stayingclean" target="_blank" rel="noopener">
    <span aria-hidden="true">☕</span><span>Kaffee spendieren</span>
  </a>
</div>
```

Dazu dieses CSS (Farben/Abstände an das jeweilige Theme der Seite anpassen):

```css
.footer-links{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;margin-top:12px}
.footer-credit{display:inline-flex;align-items:center;gap:8px;
  color:var(--muted);text-decoration:none;transition:color .15s ease}
.footer-credit:hover{color:var(--accent)}            /* bzw. Akzentfarbe der Seite */
.footer-avatar{width:28px;height:28px;border-radius:50%;
  border:1px solid var(--border);object-fit:cover;display:block}
.footer-coffee{display:inline-flex;align-items:center;gap:6px;
  color:var(--muted);text-decoration:none;transition:color .15s ease}
.footer-coffee:hover{color:var(--accent)}
@media (max-width:480px){.footer-sep{display:none}}  /* sonst baumelt das „·" nach dem Umbruch */
```

- Avatar kommt direkt von `https://github.com/stayingclean.png` (aktualisiert sich
  automatisch, wenn das Organisations-Logo geändert wird).
- **Kein Bild für den Kaffee-Link** — nur das Zeichen ☕. Der offizielle gelbe
  Button würde zu keinem Theme passen, und die Skillsliste bleibt so auch ohne
  Netz vollständig (siehe Punkt 3 oben).
- Bei zentrierten Fusszeilen zusätzlich `justify-content:center` auf `.footer-links`.
- Bei der Skillsliste steht die Fusszeile in **`template.html`**, beim
  Vorschlagsformular in **`template-vorschlag.html`** (nicht in den generierten
  Seiten in `docs/`), sonst direkt in der jeweiligen HTML-Datei.
- **Ausnahme:** `docs/neutral_flyer.html` ist nur eine Weiterleitung auf
  `flyer-editor.html` (alter Link) und braucht keine Fusszeile.
- Beim Flyer-Editor steht die Fusszeile als `<footer class="site-credit">` am Ende
  von `<body>`, ausserhalb von `#sheets`. Dadurch erscheint sie im Editor und in der
  exportierten Ansicht-HTML, aber **nicht** im Bild-Export und **nicht** im Druck.
