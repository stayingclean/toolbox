# Regale Kantine – Visualisierung und 3D-Modell

Veröffentlicht unter `docs/kantine/` (`/toolbox/kantine/`), wie `docs/altbau/`
ohne Karte in der Übersicht. Zwei Seiten:

| Seite | Zweck | Technik |
|---|---|---|
| `docs/kantine/index.html` | **Visualisierung** zum Vorstellen: Tabs «Regal 1 + 2» und «Regal 3», Materialien nach den Fotos, Waren als Platzhalter, Blende mit verstellbarer Strichbreite | three.js, eigenes Bündel `visualisierung.js` |
| `docs/kantine/ifc/` | **Massgenaues Modell** mit Messen, Schnitt, Bauteil-Eigenschaften | IFC → That-Open-Viewer aus `docs/altbau/` |

Die Masse stehen an **einer** Stelle: `modell.py`. Beide Seiten bauen daraus.
Ausnahme ist die Blende in der Visualisierung, die aus der Strichbreite neu
gerechnet wird (`blendeProfile` in `visualisierung.mjs`, Masse aus dem
Ausführungsplan S. 5). Ändert sich dort die Form, beide Stellen nachziehen.

## Bauen

1. **Blender** baut die Szene und schreibt `docs/kantine/ifc/model.ifc`,
   `docs/kantine/ifc/elements.json` und `kantine-src/szene.json`:

   ```
   "C:\Program Files\Blender Foundation\Blender 5.1\blender.exe" -b --python kantine-src/modell.py
   ```

   Optional `-- --render <ordner>` für Vorschaubilder (Workbench) und
   `-- --blend <datei.blend>` für eine Arbeitsdatei. Beides wird nicht
   veröffentlicht.

   IfcOpenShell kommt von der Blender-Erweiterung **Bonsai**.
   **Nie mit `--factory-startup` starten:** dort ist Bonsai aus, und Blender
   räumt dann ihre Python-Pakete aus `extensions/.local` weg (am 2026-12-08
   passiert; ein normaler Start hat sie wieder installiert).

2. **Visualisierung** (`kantine-src/`, einmalig `npm ci`): `npm run build`
   schreibt `docs/kantine/visualisierung.js` (three.js mitgebündelt, nie vom
   CDN) und legt `LICENSE-three.txt` daneben. `docs/kantine/index.html` ist
   von Hand geschrieben und bezieht Farben und Schriften aus `tokens.css`.

3. **IFC-Viewer** (`altbau-src/`, einmalig `npm ci`):

   ```
   node convert.mjs kantine/ifc
   npm run build
   ```

   `npm run build` schreibt `docs/kantine/ifc/index.html` aus `viewer.html`
   und `kantine.json` (Texte, Bauteilzahl, Konfiguration). Jede Ersetzung in
   `kantine.json` muss genau einmal greifen, sonst bricht der Build ab.

## Gemeinsamer Viewer

`docs/kantine/ifc/` lädt `../../altbau/viewer.js` – denselben Code wie der
Altbau. Was sich unterscheidet, steht im JSON-Block `#viewer-config`
(Gruppen statt Geschosse, «Decke» anfangs aus, Begehung auf dem Boden).
Ohne den Block gelten die Altbau-Werte. **Wer `altbau-src/` ändert, prüft
beide Seiten.**

## Materialien der Visualisierung

Texturen werden im Browser auf Canvas gezeichnet (keine Bilddateien), mit
Farben, die von den Fotos abgenommen sind: Wandfliesen 15 × 15 hellgrau,
Tonplatten 30 × 30, Holzportal Lärche, Sichtbeton mit Bretterschalung und
Ankerlöchern, dunkler Boden beim Mikrowellenplatz. Die Regale in Eiche
lackiert, Auszug in Birke. Das Blau der Blende ist vom Logo-Foto genommen
und lässt sich auf der Seite ändern – der Farbcode ist laut Plan noch offen.

## Was gemessen und was geschätzt ist

- **Aus dem Ausführungsplan (Stand 08.12.2026):** alle Teile von Regal 1, 2
  und 3, Zigaretten-Auszug, Logo-Blende, Theke 1705 × 510 × 910.
- **Aus Fotos geschätzt** (Eigenschaft `Geschaetzt = true` im IFC): Raum,
  Wände, Eingang, Wandablage, Küchenkorpus, Truhe, Stuhl, Uhr, Mikrowellen,
  Wasserspender.
- **Deckenhöhe Thekenbereich ca. 3,00 m:** Die Planhöhen Theke 910,
  Unterkante Regal 1 1390 und Oberkante 2095 geben auf dem Übersichtsfoto
  den Massstab an der Wand. Die Wand reicht über den oberen Bildrand
  hinaus (mindestens ~2,95 m), die abgehängte Decke links endet bei
  ~2,80 m. Beim Mikrowellenplatz: Betonscheiben ~2,90 m, Decke ~3,30 m.
- **Lage des Mikrowellenplatzes zur Theke ist unbekannt** – er steht im
  Modell 6 m daneben. Mit einem Grundriss lässt er sich über `OX_MIKRO`
  (und eine Drehung) richtig setzen. Die Visualisierung zeigt die beiden
  Bereiche getrennt in Tabs, dort fällt das nicht auf.

Annahmen stehen oben in `modell.py` als Konstanten (`DECKE_THEKE`,
`ABHAENGUNG`, `FLIESEN_BIS`, …). Neue Masse dort eintragen, dann Schritte
1–3 wiederholen.
