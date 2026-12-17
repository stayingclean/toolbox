# Toolbox

Eine Sammlung eigenständiger, **im Browser laufender HTML-Werkzeuge** – ohne
Installation, ohne Server, ohne Konto. Die Seiten sind für den Gebrauch online
gedacht: Eine Korrektur erreicht so alle beim nächsten Laden, und es laufen
keine veralteten Kopien herum. Farben und Schriften teilen sie sich über
[`docs/tokens.css`](docs/tokens.css).

Zwei Seiten funktionieren auch ohne Netz: die **Skillsliste** (sie soll gerade
in einem schwierigen Moment nicht an der Verbindung scheitern) und der
**Flyer-Editor** (er speichert den Flyer als HTML-Datei, die überall gleich
aussehen muss).

**Live:** https://stayingclean.github.io/toolbox/
(Veröffentlicht via GitHub Pages aus dem Ordner [`docs/`](docs/).)

## Enthaltene Werkzeuge

| Werkzeug | Beschreibung | Link |
|---|---|---|
| **Skillsliste** | Interaktive Skills zur Krisenbewältigung (nach Anspannungsgrad). | [öffnen](https://stayingclean.github.io/toolbox/skillsliste.html) |
| **Skill vorschlagen** | Eigenen Skill für die Liste einreichen oder einen bestehenden ergänzen – ohne Konto. | [öffnen](https://stayingclean.github.io/toolbox/skill-vorschlagen.html) |
| **Plakat** | Plakat zur Skillsliste zum Aufhängen, als Bild oder PDF in A5, A4, A3. | [öffnen](https://stayingclean.github.io/toolbox/plakat.html) |
| **Budgetvorlage** | Einnahmen & Ausgaben erfassen, mehrere Varianten vergleichen, drucken. | [öffnen](https://stayingclean.github.io/toolbox/budgetvorlage.html) |
| **Flyer-Editor** | Flyer direkt im Browser gestalten und als HTML, Bild (PNG/JPG) oder PDF speichern. | [öffnen](https://stayingclean.github.io/toolbox/flyer-editor.html) |
| **Mit Claude arbeiten** | Anleitung für Papierkram mit KI-Unterstützung, mit fertigen Aufgaben-Ordnern (siehe unten). | [öffnen](https://stayingclean.github.io/toolbox/claude-anleitung/) |

## Mit Claude arbeiten und ki-tasks

Die Anleitung liegt hier in [`docs/claude-anleitung/`](docs/claude-anleitung/).
Die Seiten, die den Aufgaben-Ordner und die einzelnen Aufgaben beschreiben
(Wohnung, Stelle, Gesuche …), kommen aus dem Repo
[**ki-tasks**](https://github.com/stayingclean/ki-tasks): Dort entstehen auch
die Startordner zum Herunterladen. Wie es aufgebaut ist, steht im
[README von ki-tasks](https://github.com/stayingclean/ki-tasks#readme).

---

## Flyer-Editor

Ein **vollständiger Flyer-Baukasten in einer einzigen HTML-Datei**. Öffnen,
gestalten, als neue HTML-Datei speichern – fertig. Der Editor und alle Bilder
sind in der Datei eingebettet; es wird nichts nachgeladen.

| Vorderseite | Rückseite |
|:---:|:---:|
| <img src="assets/flyer_vorderseite.png" alt="Flyer Vorderseite" width="360"> | <img src="assets/flyer_rueckseite.png" alt="Flyer Rückseite" width="360"> |

### Funktionen im Detail

- **Texte bearbeiten & formatieren**
  Frei editierbare Textfelder mit voller Formatierung: **Schriftart** (Arial,
  Georgia, Times, Verdana, Tahoma, Courier, Segoe UI …), **Schriftgrösse**,
  **Fett / Kursiv / Unterstrichen / Durchgestrichen**, **Textfarbe**, Ausrichtung
  (links / zentriert / rechts), **Buchstabenabstand** und **Zeilenhöhe**.
  Formatierung mit einem Klick wieder entfernen.

- **Text auf Fotos lesbar machen**
  Je Feld optional **Kontur (Outline)** und **Textschatten** – mit eigener
  Konturfarbe –, damit Text auch auf Bildern gut lesbar bleibt.

- **Felder frei anordnen**
  Textfelder per Ziehen **verschieben** und in der **Grösse ändern**, neue Felder
  **hinzufügen** (Alt+N), aktives Feld **löschen** (Alt+Entf) oder **sperren**
  (Alt+L).

- **Ausrichten & verteilen**
  Mehrere Felder an Kanten ausrichten (links / rechts / oben / unten),
  horizontal/vertikal zentrieren und (ab 3 Feldern) gleichmässig verteilen.

- **Ebenen (Stapelreihenfolge)**
  Felder **nach vorne / hinten** legen (Alt+Bild↑ / Alt+Bild↓).

- **Bilder & Foto-Einpassung**
  Vorder- und Rückseiten-Bild ersetzen; Darstellung wählbar: **Füllen (Cover)**,
  **Ganz zeigen (Contain)** oder **Strecken** – plus Hintergrund der Seite.

- **QR-Code einfügen**
  QR-Code mit **frei wählbarem Inhalt** (z. B. Link) direkt auf den Flyer setzen.

- **Vorder- & Rückseite**
  Beide Seiten gestalten und mit **einem Klick tauschen**.

- **Format wählen**
  Seitengrösse **A3 / A4 / A5 / A6**, **Letter** oder **benutzerdefiniert**
  (Breite/Höhe in mm) – jeweils **Hoch-** oder **Querformat**.

- **Rückgängig / Wiederholen**
  Volle **Undo/Redo**-Unterstützung (Strg+Z / Strg+Y).

- **Tastenkürzel**
  Viele Aktionen per Shortcut; komplette Übersicht mit **F1**.

- **Speichern, Exportieren & Drucken**
  Vier Wege aus dem Editor heraus:
  - **💾 Speichern** (Strg+S) – Arbeitskopie als HTML, jederzeit weiterbearbeitbar.
  - **📄 Ansicht-HTML** – der fertige Flyer ohne Editor: nichts kann mehr
    verrutschen, ideal zum Weitergeben und Veröffentlichen.
  - **📷 Bild speichern** – Vorder- und Rückseite als **PNG oder JPG** in 1×, 2×
    oder 3× Auflösung, zum Posten und Verschicken.
  - **🖨 Drucken** (Strg+P) – im Druckdialog liefert „Als PDF speichern" ein
    PDF mit scharfem Vektortext.

- **Kein Download. Keine Installation.**
  Öffne die HTML-Datei einfach im Browser und leg los. Editor und Bilder sind
  eingebettet – es wird keine Software, kein Konto und keine Internetverbindung
  benötigt.

### So nutzt du ihn

1. [Flyer-Editor öffnen](https://stayingclean.github.io/toolbox/flyer-editor.html)
   (oder die HTML-Datei lokal im Browser öffnen).
2. Texte, Bilder, Format und Layout nach Wunsch anpassen.
3. Über **💾 Speichern** (Strg+S) die Arbeitskopie als neue HTML-Datei sichern.
4. Zum Weiterbearbeiten die gespeicherte Datei erneut im Browser öffnen.
5. Zum Weitergeben **📄 Ansicht-HTML** oder **📷 Bild speichern** verwenden.

> Tipp: **F1** zeigt alle Tastenkürzel, **Strg+P** druckt den Flyer direkt.
> Für ein PDF im Druckdialog als Ziel „Als PDF speichern" wählen.

---

## Für Entwickler / Pflege

- Quelle liegt im Wurzelverzeichnis, das veröffentlichte Ergebnis in [`docs/`](docs/).
- Die **Skillsliste** wird generiert (`skills_daten.xlsx` → `build.bat` /
  `uv run build.py` → `docs/skillsliste.html`); Details in
  [`ANLEITUNG.md`](ANLEITUNG.md).
- Die Anleitung `docs/claude-anleitung/` wird beim Deployment mit Seiten aus
  `stayingclean/ki-tasks` zusammengesetzt (`.github/workflows/deploy.yml`);
  wer sie nur im Repo öffnet, findet diese Seiten nicht.
- Konventionen für neue Seiten (Neutralisierung, gemeinsame Farben und Schriften
  aus `docs/tokens.css`, keine fremden Bibliotheken, Urheber-Credit in der
  Fusszeile) sind in [`CLAUDE.md`](CLAUDE.md) dokumentiert.
- Tests: `test.bat` (der genaue Befehl steht darin).
