# Regale Kantine – Visualisierung und 3D-Modell

Veröffentlicht unter `docs/kantine/` (`/toolbox/kantine/`), wie `docs/altbau/`
ohne Karte in der Übersicht. Zwei Seiten:

| Seite | Zweck | Technik |
|---|---|---|
| `docs/kantine/index.html` | **Visualisierung** zum Vorstellen: Tabs «Regal 1 + 2» und «Regal 3», Materialien nach den Fotos, Waren als Platzhalter, Blende mit verstellbarer Strichbreite | three.js, eigenes Bündel `visualisierung.js` |
| `docs/kantine/ifc/` | **Massgenaues Modell** mit Messen, Schnitt, Bauteil-Eigenschaften | IFC → That-Open-Viewer aus `docs/altbau/` |

Die Masse stehen an **einer** Stelle: `modell.py`. Beide Seiten bauen daraus.
Ausnahme ist die Blende in der Visualisierung, die aus der Strichbreite neu
gerechnet wird (`blendeProfile` in `visualisierung.mjs`, Strichbreite 150,
R 150, Mittelstiel 775–925 nach den Änderungen vom 15.12.2026). Ändert sich
dort die Form, beide Stellen nachziehen.

Teilnummern, Zuschnittmasse, Platten und Plattenpositionen stehen in
`zuschnitt.json` (abgeschrieben aus den Änderungen vom 15.12.2026,
Abschnitt 6). `modell.py` hängt sie jedem Regalteil als
`Pset_RegaleKantine` an, zusammen mit Faserrichtung und Verbindung; das
Material ist als `IfcMaterial` «Buche massiv 19» bzw. «MDF 15» zugewiesen.

## Bauen

1. **Blender** baut die Szene und schreibt `docs/kantine/ifc/model.ifc`,
   `docs/kantine/ifc/elements.json` und `kantine-src/szene.json`:

   ```
   "C:\Program Files\Blender Foundation\Blender 5.1\blender.exe" -b --python kantine-src/modell.py
   ```

   Optional `-- --render kantine-src/bilder` für die drei Bilder (EEVEE:
   Regal 1 + 2 von der Thekenseite, Regal 2 vom Eingang, Regal 3) und
   `-- --blend <datei.blend>` für eine Arbeitsdatei. Beides wird nicht
   veröffentlicht.

   IfcOpenShell kommt von der Blender-Erweiterung **Bonsai**.
   **Nie mit `--factory-startup` starten:** dort ist Bonsai aus, und Blender
   räumt dann ihre Python-Pakete aus `extensions/.local` weg (am 2026-12-08
   passiert; ein normaler Start hat sie wieder installiert).

2. **Prüfen:** `blender -b --python kantine-src/pruefen.py` liest das IFC
   und vergleicht jedes Regalteil mit `zuschnitt.json` (Anzahl, Masse,
   Material, Pset) und sucht Durchdringungen über 0,5 mm zwischen allen
   Bauteilen. Abweichungen meldet es mit Exit-Code 1. Die drei Rückwände
   sind nur in der lichten Öffnung modelliert (Feder und Nut stehen im
   Pset); das Skript kennt diese Ausnahme.

3. **Visualisierung** (`kantine-src/`, einmalig `npm ci`): `npm run build`
   schreibt `docs/kantine/visualisierung.js` (three.js mitgebündelt, nie vom
   CDN) und legt `LICENSE-three.txt` daneben. `docs/kantine/index.html` ist
   von Hand geschrieben und bezieht Farben und Schriften aus `tokens.css`.

4. **IFC-Viewer** (`altbau-src/`, einmalig `npm ci`):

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
Farben, die von den Fotos abgenommen sind: Wandfliesen ~175 × 175 hellgrau,
Porphyrplatten in Reihen, Holzportal Lärche, weiss gestrichener Sichtbeton
mit senkrechter Bretterschalung und Ankerlöchern (im Gang roh), dunkler
Boden und Holzkassettendecke beim Mikrowellenplatz. Alle Regalteile in
Buche massiv mit Lamellen (#d9b98a), die Blende in Platzhalter-Blau
#5f8fd0, auf der Seite änderbar – der Farbcode ist noch offen.

## Was gemessen und was geschätzt ist

- **Aus dem Ausführungsplan (Stand 08.12.2026) mit den Änderungen vom
  15.12.2026:** alle Teile von Regal 1, 2 und 3, Aufhängeleiste,
  Zigaretten-Auszug, Logo-Blende, Theke 1705 × 510 × 910.
- **Aus Fotos geschätzt** (Eigenschaft `Geschaetzt = true` im IFC): Raum,
  Wände, Eingangsportal mit Windfang, Säule, Decken mit Oberlichtern und
  Leuchten, Wandablage, Ausgabetheke mit Tablettrutsche, Küchenzeile,
  Glace-Truhe, Tritthocker, Uhr, Mikrowellen, Wasserspender, Nischen am
  Mikrowellenplatz, Brüstung mit Vitrine, Tisch und Stuhl. Nicht
  modelliert: die fahrbaren Blechgestelle rechts vom Eingang.
- **Deckenhöhe Thekenbereich ca. 3,30 m** (Fotos vom 15.12.2026): Das alte
  Chromstahlregal sitzt genau zwischen 1390 und 2095 (Planhöhen Regal 1),
  zusammen mit der Theke 910 gibt es den Massstab an der Wand. Damit liegen
  die Fliesenkante bei ~2,05, die Unterkante der Abhängung über der Küche
  bei ~2,83 und die Decke bei ~3,30; die Wanduhr (Ø ~300) bestätigt den
  Massstab. Die frühere Schätzung von 3,00 m stammte aus einem Foto, auf
  dem die Decke nicht zu sehen war. Beim Mikrowellenplatz: Betonscheiben
  ~2,90 m, weisse Decke ~3,30 m, Holzdecke ~3,65 m.
- **Lage des Mikrowellenplatzes zur Theke ist unbekannt** – er steht im
  Modell 10,5 m daneben (`OX_MIKRO`), damit sich die beiden Bereiche nicht
  überschneiden. Regal 3 steht mittig in der Nische, in der heute der
  Chromstahltisch steht. Mit einem Grundriss lässt er sich über `OX_MIKRO`
  (und eine Drehung) richtig setzen. Die Visualisierung zeigt die beiden
  Bereiche getrennt in Tabs, dort fällt das nicht auf.

Annahmen stehen oben in `modell.py` als Konstanten (`DECKE_THEKE`,
`ABHAENGUNG`, `FLIESEN_BIS`, …). Neue Masse dort eintragen, dann Schritte
1–4 wiederholen.
