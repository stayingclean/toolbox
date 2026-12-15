"""Regale Kantine – 3D-Modell aus dem Ausführungsplan und Fotos.

Baut in Blender den Thekenbereich (Regal 1 + 2) und den Mikrowellenplatz
(Regal 3) samt Raum und bestehendem Mobiliar und schreibt daraus
`docs/kantine/ifc/model.ifc` und `docs/kantine/ifc/elements.json` (für den
IFC-Viewer) sowie `kantine-src/szene.json` (für die Visualisierung in
`docs/kantine/index.html`, die `visualisierung.mjs` beim Bauen einbindet).

Aufruf (aus dem Repo-Wurzelverzeichnis):

    blender -b --python kantine-src/modell.py -- [--render ORDNER] [--blend DATEI]

**Nie mit `--factory-startup` starten** (und im Skript nie
`read_factory_settings` aufrufen): In den Werkseinstellungen ist die
Erweiterung Bonsai aus, und Blender räumt dann deren Python-Pakete aus
`extensions/.local` weg – darunter IfcOpenShell, das hier gebraucht wird.
Ein normaler Start installiert sie zwar wieder, aber verlassen sollte man
sich darauf nicht.

Koordinaten in Metern. Die Wand hinter den Regalen liegt auf y = 0, der
Raum liegt bei y < 0 («Tiefe ab Wand» = -y), x wächst nach rechts, wenn man
vor der Wand steht. z = 0 ist der fertige Boden.

Die Masse der neuen Regale stammen aus dem Ausführungsplan (Stand
08.12.2026) mit den Änderungen vom 15.12.2026; Teilnummern, Zuschnitt und
Plattenpositionen aus `zuschnitt.json`. Raum und Bestand sind aus Fotos
geschätzt und als solche gekennzeichnet (`geschaetzt`).
"""

import json
import math
import sys
import uuid
from pathlib import Path

import bmesh
import bpy

# IfcOpenShell kommt mit der Blender-Erweiterung Bonsai (muss aktiv sein).
import ifcopenshell
import ifcopenshell.api
import ifcopenshell.guid

ROOT = Path(__file__).resolve().parent.parent
ZIEL = ROOT / "docs" / "kantine" / "ifc"
SZENE_JSON = ROOT / "kantine-src" / "szene.json"
ZUSCHNITT = json.loads((ROOT / "kantine-src" / "zuschnitt.json").read_text(encoding="utf-8"))["teile"]

# Für die Visualisierung: jeder Quader, Zylinder und jedes Prisma, dazu die
# Fächer, in die sie Waren stellt. Die Blende fehlt hier absichtlich: die
# Visualisierung rechnet sie aus der Strichbreite selbst (visualisierung.mjs).
SZENE = {"teile": [], "faecher": []}

# --- Raumannahmen (aus Fotos geschätzt) ------------------------------------
# Thekenbereich, Fotos vom 15.12.2026: Massstab an der Wand sind die Theke
# (910, Plan) und das alte Chromstahlregal, das genau zwischen 1390 und 2095
# sitzt (Plan Regal 1). Damit liegt die Fliesenkante bei ~2,05, die
# Unterkante der Abhängung über der Küche bei ~2,83, die Decke bei ~3,30
# (Wanduhr Ø ~300 bestätigt den Massstab). Fliesen ~175 im Quadrat.
DECKE_THEKE = 3.30
ABHAENGUNG = 2.80
FLIESEN_BIS = 2.05
# Mikrowellenplatz: weiss gestrichene, gekrümmte Sichtbetonscheiben (~2,90),
# darüber eine weisse Decke mit Einbauleuchten, davor die dunkle Holzdecke
# mit Kassetten und dem orangen Sprinklerrohr.
WAND_MIKRO = 2.90
DECKE_MIKRO = 3.30
DECKE_HOLZ = 3.65
OX_MIKRO = 10.5         # Mikrowellenplatz liegt in einem anderen Raumteil;
                        # seine Lage zur Theke ist unbekannt, darum versetzt.
WAND_DICKE = 0.18       # Betonscheiben am Mikrowellenplatz

GRUPPEN = {
    "NEU": "Neue Regale",
    "BESTAND": "Bestehendes Mobiliar",
    "RAUM": "Raum: Boden und Wände",
    "DECKE": "Decke",
}

# Farben fürs IFC und die Vorschaubilder; die Visualisierung hat eigene
# Materialien mit Texturen unter demselben Schlüssel.
FARBEN = {
    "buche": (0.851, 0.725, 0.541, 1),        # #d9b98a
    "blende": (0.373, 0.561, 0.816, 1),       # #5f8fd0, Platzhalter
    "chrom": (0.74, 0.76, 0.78, 1),
    "chrom_dunkel": (0.55, 0.57, 0.60, 1),
    "fliese": (0.81, 0.82, 0.80, 1),
    "putz": (0.95, 0.95, 0.93, 1),
    "boden_theke": (0.55, 0.36, 0.29, 1),     # Porphyr, rotbraun
    "boden_kueche": (0.60, 0.60, 0.58, 1),
    "boden_mikro": (0.29, 0.19, 0.15, 1),
    "beton": (0.92, 0.91, 0.89, 1),           # Sichtbeton, weiss gestrichen
    "beton_roh": (0.56, 0.54, 0.51, 1),
    "decke": (0.97, 0.97, 0.96, 1),
    "decke_raster": (0.93, 0.93, 0.92, 1),
    "holz": (0.72, 0.47, 0.23, 1),            # Lärche, Eingangsportal
    "holz_decke": (0.36, 0.23, 0.15, 1),
    "glas": (0.72, 0.86, 0.92, 0.35),
    "glas_dunkel": (0.05, 0.05, 0.06, 1),
    "schwarz": (0.12, 0.12, 0.13, 1),
    "silber": (0.68, 0.70, 0.72, 1),
    "weiss": (0.93, 0.93, 0.93, 1),
    "grau": (0.80, 0.80, 0.79, 1),
    "gruen": (0.25, 0.48, 0.36, 1),
    "signal": (0.10, 0.55, 0.30, 1),
    "lila": (0.55, 0.20, 0.60, 1),
    "limette": (0.62, 0.78, 0.25, 1),
    "matte": (0.20, 0.21, 0.22, 1),
    "rohr": (0.85, 0.30, 0.12, 1),
    "oberlicht": (1.0, 1.0, 1.0, 1),
    "leuchte": (1.0, 0.98, 0.92, 1),
}

PLAN = "Ausführungsplan 08.12.2026, Änderungen 15.12.2026"
FOTO = "aus Foto geschätzt"

# Material der neuen Regale (Änderungen 15.12.2026, Abschnitt 1).
BUCHE = "Buche massiv 19"
MDF = "MDF 15"
MATERIALIEN = {
    BUCHE: ("Buche massiv, natur, 1-Schicht, durchgehende Lamellen, A/B, 2K-PUR-Lack matt; "
            "Ducerf Massivholzplatte, Art. 25DF-019.00512, Normplatte 2400 × 950 × 19"),
    MDF: ("MDF feuchtebeständig, deckend lackiert in Logo-Blau (Farbcode offen, Platzhalter #5f8fd0); "
          "Medite MDF Exterior, Art. 10FSC015.00383, 2440 × 1220 × 15"),
}
FASER = {"R1-05": "liegend", "R3-10": "stehend", "R3-11": "stehend"}
VERBINDUNG = {"R1-05": "schwimmend in Nut", "R3-10": "schwimmend in Nut", "R3-11": "schwimmend in Nut",
              "R2-13": "verschraubt abnehmbar", "R2-14": "verschraubt abnehmbar"}
# Zusätzliche Angaben je Teil, die nicht in die Geometrie gehören.
HINWEISE = {
    "R1-05": "Teil inkl. Feder 1746 × 595 × 19, Feder 8 ringsum, Nut 8 × 8 in Seiten, Boden und "
             "Aufhängeleiste. Modelliert ist der sichtbare Teil in der lichten Öffnung 1732 × 587.",
    "R1-06": "Einzige Wandbefestigung von Regal 1: 8 Schrauben durch die Aufhängeleiste.",
    "R1-07": "Kugel-Vollauszug 350 mm, Aussenbreite Auszug 831.",
    "R3-10": "Teil 670 × 745 × 19, Feder 8 ringsum, Spiel 4 quer zur Faser, 8 in den Nuten versenkt. "
             "Modelliert ist der sichtbare Teil in der lichten Öffnung 662 × 731.",
    "R3-11": "Teil 670 × 307 × 19, Feder 8 ringsum, Spiel 4 quer zur Faser, 8 in den Nuten versenkt. "
             "Modelliert ist der sichtbare Teil in der lichten Öffnung 662 × 293.",
}
# 12 verdeckte Befestigungswinkel der Blende, nur als Attribut (Abschnitt 3).
# Die Positionen sind im Plan nicht vermasst: Vorschlag, je an einem
# Korpusteil hinter der Blende. (y ab Wand, z ab Thekenoberkante) in mm.
WINKEL = {
    "R2-13": "Wandstiel (19, 500), Wandstiel (19, 950), Deckel links (400, 1161), Deckel links (700, 1161), "
             "Mittelstiel (840, 850), Mittelstiel (859, 1050)",
    "R2-14": "Boden (1000, 19), Boden (1400, 19), Mittelstiel (840, 200), Mittelstiel (859, 400), "
             "Raumstiel (1681, 300), Raumstiel (1681, 600)",
}


def material(key):
    m = bpy.data.materials.get(key)
    if m is None:
        m = bpy.data.materials.new(key)
        m.diffuse_color = FARBEN[key]
    return m


def _attribute(ob, name, bereich, gruppe, klasse, farbe, material_text, herkunft, geschaetzt, masse, teil):
    ob.name = name
    ob.data.materials.append(material(farbe))
    ob["bereich"] = bereich
    ob["gruppe"] = gruppe
    ob["klasse"] = klasse
    ob["material"] = material_text
    ob["herkunft"] = herkunft
    ob["geschaetzt"] = geschaetzt
    ob["masse"] = masse
    if teil:
        assert teil in ZUSCHNITT, teil
        ob["teil"] = teil
    return ob


def mm(v):
    return f"{v * 1000:.1f}".rstrip("0").rstrip(".")


def _objekt(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def box(name, x, t, z, *, bereich, gruppe, klasse="IfcFurniture", farbe="buche",
        material_text="", herkunft=PLAN, geschaetzt=False, teil=None):
    """Quader. x=(links, rechts), t=(Tiefe ab Wand von, bis), z=(unten, oben)."""
    (x0, x1), (t0, t1), (z0, z1) = x, t, z
    assert x0 < x1 and t0 < t1 and z0 < z1, name
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = x0 if v.co.x < 0 else x1
        v.co.y = -t0 if v.co.y < 0 else -t1
        v.co.z = z0 if v.co.z < 0 else z1
    ob = _objekt(name, bm)
    SZENE["teile"].append({"name": name, "bereich": bereich, "gruppe": gruppe, "farbe": farbe,
                           "form": "quader", "x": [x0, x1], "t": [t0, t1], "z": [z0, z1]})
    seiten = sorted([x1 - x0, t1 - t0, z1 - z0], reverse=True)
    masse = " × ".join(mm(s) for s in seiten) + " mm"
    return _attribute(ob, name, bereich, gruppe, klasse, farbe, material_text, herkunft, geschaetzt, masse, teil)


def zylinder(name, mitte, radius, bereich_achse, *, achse="z", bereich, gruppe, klasse="IfcFurniture",
             farbe="weiss", material_text="", herkunft=FOTO, geschaetzt=True, segmente=32):
    """Zylinder entlang `achse`; `mitte` liegt in der Ebene quer dazu:
    achse "z": (x, t) · achse "wand" (senkrecht zur Wand): (x, z) · achse "x": (t, z)."""
    a0, a1 = bereich_achse
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segmente, radius1=radius, radius2=radius, depth=a1 - a0)
    for v in bm.verts:
        a, b, c = v.co.x, v.co.y, v.co.z + (a0 + a1) / 2
        if achse == "z":
            v.co.x, v.co.y, v.co.z = mitte[0] + a, -mitte[1] + b, c
        elif achse == "wand":
            v.co.x, v.co.y, v.co.z = mitte[0] + a, -c, mitte[1] + b
        else:  # achse "x"
            v.co.x, v.co.y, v.co.z = c, -mitte[0] + a, mitte[1] + b
    ob = _objekt(name, bm)
    SZENE["teile"].append({"name": name, "bereich": bereich, "gruppe": gruppe, "farbe": farbe,
                           "form": "zylinder", "mitte": list(mitte), "radius": radius, "z": [a0, a1],
                           "achse": achse})
    masse = f"Ø {mm(2 * radius)} × {mm(a1 - a0)} mm"
    return _attribute(ob, name, bereich, gruppe, klasse, farbe, material_text, herkunft, geschaetzt, masse, None)


def prisma(name, punkte, z, *, bereich, gruppe, klasse="IfcWall", farbe="beton", material_text="",
           herkunft=FOTO, geschaetzt=True):
    """Senkrecht extrudierter Grundriss `punkte` = [(x, t), …] von z[0] bis z[1]."""
    bm = bmesh.new()
    unten = [bm.verts.new((x, -t, z[0])) for x, t in punkte]
    oben = [bm.verts.new((x, -t, z[1])) for x, t in punkte]
    bm.faces.new(unten)
    bm.faces.new(list(reversed(oben)))
    n = len(punkte)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((unten[i], unten[j], oben[j], oben[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _objekt(name, bm)
    SZENE["teile"].append({"name": name, "bereich": bereich, "gruppe": gruppe, "farbe": farbe,
                           "form": "prisma", "punkte": [list(p) for p in punkte], "z": list(z)})
    xs, ts = [p[0] for p in punkte], [p[1] for p in punkte]
    masse = f"Grundriss {mm(max(xs) - min(xs))} × {mm(max(ts) - min(ts))}, Höhe {mm(z[1] - z[0])} mm"
    return _attribute(ob, name, bereich, gruppe, klasse, farbe, material_text, herkunft, geschaetzt, masse, None)


def bogen(mitte, radius, grad0, grad1, schritte=12):
    """Punkte eines Kreisbogens in der Ebene (x, t), Winkel in Grad."""
    return [(mitte[0] + radius * math.cos(math.radians(grad0 + (grad1 - grad0) * i / schritte)),
             mitte[1] + radius * math.sin(math.radians(grad0 + (grad1 - grad0) * i / schritte)))
            for i in range(schritte + 1)]


def wand_linie(achse, dicke):
    """Grundriss einer Wand mit der Mittellinie `achse` (Gehrung an den Knicken)."""
    def normale(a, b):
        dx, dt = b[0] - a[0], b[1] - a[1]
        l = math.hypot(dx, dt)
        return -dt / l, dx / l
    links, rechts = [], []
    n = len(achse)
    for i, p in enumerate(achse):
        if i == 0:
            nx, nt = normale(achse[0], achse[1])
        elif i == n - 1:
            nx, nt = normale(achse[-2], achse[-1])
        else:
            a, b = normale(achse[i - 1], p), normale(p, achse[i + 1])
            nx, nt = a[0] + b[0], a[1] + b[1]
            l = math.hypot(nx, nt)
            nx, nt = nx / l, nt / l
            k = nx * a[0] + nt * a[1]
            nx, nt = nx / k, nt / k
        links.append((p[0] + nx * dicke / 2, p[1] + nt * dicke / 2))
        rechts.append((p[0] - nx * dicke / 2, p[1] - nt * dicke / 2))
    return links + list(reversed(rechts))


def rundung(ecke, mitte, radius, schritte=12):
    """Punkte eines Viertelkreises um `mitte`, der in `ecke` die Ecke ersetzt."""
    a0 = math.atan2(ecke[1] - mitte[1], ecke[0] - mitte[0])
    # Die beiden Tangentenpunkte liegen 45° links und rechts der Ecke.
    start, ende = a0 - math.pi / 4, a0 + math.pi / 4
    return [(mitte[0] + radius * math.cos(start + (ende - start) * i / schritte),
             mitte[1] + radius * math.sin(start + (ende - start) * i / schritte))
            for i in range(schritte + 1)]


def platte_profil(name, profil, x, *, bereich, gruppe, farbe, material_text, masse,
                  herkunft=PLAN, geschaetzt=False, teil=None):
    """Platte mit beliebigem Umriss in der Ebene (Tiefe ab Wand, z), Dicke in x."""
    bm = bmesh.new()
    vorn = [bm.verts.new((x[1], -t, z)) for t, z in profil]
    hinten = [bm.verts.new((x[0], -t, z)) for t, z in profil]
    bm.faces.new(vorn)
    bm.faces.new(list(reversed(hinten)))
    n = len(profil)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((vorn[i], hinten[i], hinten[j], vorn[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _objekt(name, bm)
    return _attribute(ob, name, bereich, gruppe, "IfcFurniture", farbe, material_text, herkunft,
                      geschaetzt, masse, teil)


def fach(art, bereich, x, t, z0, hoehe):
    """Ein Fach, in das die Visualisierung Waren stellt (Lichtmasse)."""
    SZENE["faecher"].append({"art": art, "bereich": bereich, "x": list(x), "t": list(t), "z": z0,
                             "hoehe": hoehe})


# --- Regal 1: Wandregal (Plan S. 2, Änderungen Abschnitt 2) ------------------
def regal_1():
    B = "Thekenbereich"
    x0, uk, d = 0.0, 1.390, 0.019
    breite, hoehe, tiefe = 1.770, 0.705, 0.400
    ok = uk + hoehe
    xl, xr = x0 + d, x0 + breite - d                 # lichte Breite 1732
    kw = dict(bereich=B, gruppe="NEU", material_text=BUCHE, herkunft=PLAN)
    box("Regal 1 · Seite links", (x0, xl), (0, tiefe), (uk, ok), teil="R1-01", **kw)
    box("Regal 1 · Seite rechts", (xr, x0 + breite), (0, tiefe), (uk, ok), teil="R1-02", **kw)
    box("Regal 1 · Boden", (xl, xr), (0, tiefe), (uk, uk + d), teil="R1-03", **kw)
    box("Regal 1 · Deckel", (xl, xr), (0, tiefe), (ok - d, ok), teil="R1-04", **kw)
    # Aufhängeleiste direkt unter dem Deckel, in der Ebene der Rückwand; die
    # Rückwand darunter schwimmt in der Nut (sichtbarer Teil: lichte 1732 × 587).
    leiste_uk = ok - d - 0.080
    box("Regal 1 · Aufhängeleiste", (xl, xr), (0, d), (leiste_uk, ok - d), teil="R1-06", **kw)
    box("Regal 1 · Rückwand", (xl, xr), (0, d), (uk + d, leiste_uk), teil="R1-05", **kw)
    mitte = xl + 0.857
    box("Regal 1 · Mittelwand", (mitte, mitte + d), (d, tiefe), (uk + d, ok - d), teil="R1-08", **kw)
    # Fachböden fix, links und rechts gleich hoch: UK 228,7 und 457,3 ab UK Regal.
    boeden = (0.2287, 0.4573)
    for i, (uk_fb, nl, nr) in enumerate(zip(boeden, ("R1-09", "R1-10"), ("R1-11", "R1-12")), start=1):
        z = uk + uk_fb
        box(f"Regal 1 · Fachboden links {i}", (xl, mitte), (d, tiefe), (z, z + d), teil=nl, **kw)
        box(f"Regal 1 · Fachboden rechts {i}", (mitte + d, xr), (d, tiefe), (z, z + d), teil=nr, **kw)
    unterkanten = [uk + d] + [uk + b + d for b in boeden]
    oberkanten = [uk + b for b in boeden] + [ok - d]
    for i, (zu, zo) in enumerate(zip(unterkanten, oberkanten)):
        if i:
            fach("suess", B, (xl, mitte), (d, tiefe), zu, zo - zu)
        fach("hygiene", B, (mitte + d, xr), (d, tiefe), zu, zo - zu)
    # Zigaretten-Auszug im untersten Fach links (Kugel-Vollauszug 350), eingeschoben:
    # Boden 831 × 350 × 19, darauf die Zargen (seitlich 350, vorne/hinten 793) × 60 × 19.
    a0, a1 = xl + 0.013, xl + 0.013 + 0.831
    t0, t1 = tiefe - 0.005 - 0.350, tiefe - 0.005
    zb = uk + d + 0.006
    zz = (zb + d, zb + d + 0.060)
    box("Regal 1 · Auszug Boden", (a0, a1), (t0, t1), (zb, zb + d), teil="R1-07", **kw)
    box("Regal 1 · Auszug Zarge links", (a0, a0 + d), (t0, t1), zz, teil="R1-13", **kw)
    box("Regal 1 · Auszug Zarge rechts", (a1 - d, a1), (t0, t1), zz, teil="R1-14", **kw)
    box("Regal 1 · Auszug Zarge vorne", (a0 + d, a1 - d), (t1 - d, t1), zz, teil="R1-15", **kw)
    box("Regal 1 · Auszug Zarge hinten", (a0 + d, a1 - d), (t0, t0 + d), zz, teil="R1-16", **kw)
    fach("zigaretten", B, (a0 + d, a1 - d), (t0 + d, t1 - d), zz[0], 0.150)


# --- Regal 2: Theken-Aufsatz (Plan S. 3–5, Änderungen Abschnitt 3) -----------
def regal_2():
    B = "Thekenbereich"
    d = 0.019
    x0, x1 = 1.770 + 0.005, 1.770 + 0.005 + 0.265   # 5 mm Fuge neben Regal 1
    zt = 0.910                                       # Oberkante Theke
    ms0, ms1 = 0.840, 0.859                          # Mittelstiel ab Wand
    kw = dict(bereich=B, gruppe="NEU", material_text=BUCHE, herkunft=PLAN)
    box("Regal 2 · Boden (durchgehend)", (x0, x1), (0, 1.700), (zt, zt + d), teil="R2-01", **kw)
    zi = zt + d
    box("Regal 2 · Wandstiel", (x0, x1), (0, d), (zi, zi + 1.142), teil="R2-02", **kw)
    box("Regal 2 · Mittelstiel", (x0, x1), (ms0, ms1), (zi, zi + 1.142), teil="R2-03", **kw)
    box("Regal 2 · Raumstiel", (x0, x1), (1.681, 1.700), (zi, zi + 0.682), teil="R2-04", **kw)
    box("Regal 2 · Deckel links", (x0, x1), (0, ms1), (zi + 1.142, zi + 1.142 + d), teil="R2-05", **kw)
    box("Regal 2 · Deckel rechts", (x0, x1), (ms1, 1.700), (zi + 0.682, zi + 0.682 + d), teil="R2-06", **kw)
    links = iter(("R2-07", "R2-08", "R2-09", "R2-10"))
    rechts = iter(("R2-11", "R2-12"))
    z = zi
    for i, licht in enumerate((0.202, 0.221, 0.221, 0.221, 0.201), start=1):
        fach("suess", B, (x0, x1), (d, ms0), z, licht)
        if i <= 3:
            fach("suess", B, (x0, x1), (ms1, 1.681), z, licht)
        if i == 5:
            break
        z += licht
        box(f"Regal 2 · Fachboden links {i}", (x0, x1), (d, ms0), (z, z + d), teil=next(links), **kw)
        if i <= 2:
            box(f"Regal 2 · Fachboden rechts {i}", (x0, x1), (ms1, 1.681), (z, z + d), teil=next(rechts), **kw)
        z += d
    # Logo-Blende auf der Eingangsseite: MDF 15, Abstand 0 zur Korpuskante,
    # Strichbreite 150, Aussenecken R 150, Innenecken scharf, Mittelstiel
    # 775–925 ab Wand, Unterbruch 480–720 über der Theke. Umriss nach
    # Abschnitt 3 (y ab Wand, z ab Thekenoberkante), hier in Metern.
    xb = (x1, x1 + 0.015)

    def p(y, z_):
        return (y / 1000, zt + z_ / 1000)
    profil_oben = [p(0, 335), p(0, 1030)]
    profil_oben += list(reversed(rundung(p(0, 1180), p(150, 1030), 0.150)))[1:-1]
    profil_oben += [p(150, 1180), p(925, 1180), p(925, 720), p(775, 720), p(775, 1030), p(150, 1030),
                    p(150, 335)]
    profil_unten = [p(925, 480), p(925, 150), p(1550, 150), p(1550, 800), p(1700, 800), p(1700, 150)]
    profil_unten += list(reversed(rundung(p(1700, 0), p(1550, 150), 0.150)))[1:-1]
    profil_unten += [p(1550, 0), p(775, 0), p(775, 480)]
    kw_b = dict(bereich=B, gruppe="NEU", farbe="blende", material_text=MDF, herkunft=PLAN)
    platte_profil("Regal 2 · Blende oben (Wandseite)", profil_oben, xb, masse="925 × 845 × 15 mm",
                  teil="R2-13", **kw_b)
    platte_profil("Regal 2 · Blende unten (Raumseite)", profil_unten, xb, masse="925 × 800 × 15 mm",
                  teil="R2-14", **kw_b)


# --- Regal 3: Mikrowellenregal (Plan S. 6, Änderungen Abschnitt 4) -----------
def regal_3():
    B = "Mikrowellenplatz"
    d = 0.019
    x0 = OX_MIKRO + (NISCHE - 0.700) / 2           # mittig in der Nische
    x1 = x0 + 0.700
    t0, t1 = 0.010, 0.010 + 0.450
    kw = dict(bereich=B, gruppe="NEU", material_text=BUCHE, herkunft=PLAN)
    box("Regal 3 · Seite links", (x0, x0 + d), (t0, t1), (0, 2.000), teil="R3-01", **kw)
    box("Regal 3 · Seite rechts", (x1 - d, x1), (t0, t1), (0, 2.000), teil="R3-02", **kw)
    xi = (x0 + d, x1 - d)
    box("Regal 3 · Sockelblende", xi, (t1 - d, t1), (0, 0.081), teil="R3-08", **kw)
    for name, z, nr in (("Boden", 0.081, "R3-03"), ("Fachboden unter Mikrowelle 1", 0.831, "R3-04"),
                        ("Fachboden unter Mikrowelle 2", 1.250, "R3-05"),
                        ("Fachboden über Mikrowelle 2", 1.669, "R3-06"), ("Deckel", 1.981, "R3-07")):
        box(f"Regal 3 · {name}", xi, (t0, t1), (z, z + d), teil=nr, **kw)
    box("Regal 3 · Fachboden Stauraum", xi, (t0 + d, t1), (0.456, 0.475), teil="R3-09", **kw)
    # Rückwände schwimmend in Nut, Faser stehend; modelliert ist der sichtbare
    # Teil in der lichten Öffnung (Feder und Nut nur im Pset).
    box("Regal 3 · Rückwand unten", xi, (t0, t0 + d), (0.100, 0.831), teil="R3-10", **kw)
    box("Regal 3 · Rückwand oben", xi, (t0, t0 + d), (1.688, 1.981), teil="R3-11", **kw)
    # Mikrowellen (Bestand, Fotos: silber links, schwarz rechts, je ~480 × 280 × 370)
    kw_m = dict(bereich=B, gruppe="BESTAND", herkunft=FOTO, geschaetzt=True, material_text="Gerät")
    xm = (x0 + 0.110, x0 + 0.590)
    tm = (t1 - 0.400, t1 - 0.030)
    for nr, (zu, zo), farbe in ((1, (0.850, 1.130), "silber"), (2, (1.269, 1.549), "schwarz")):
        box(f"Mikrowelle {nr} ({farbe})", xm, tm, (zu, zo), farbe=farbe, **kw_m)
        box(f"Mikrowelle {nr} · Sichtfenster", (xm[0] + 0.03, xm[1] - 0.15), (tm[1], tm[1] + 0.004),
            (zu + 0.05, zo - 0.05), farbe="glas_dunkel", **kw_m)
        box(f"Mikrowelle {nr} · Bedienfeld", (xm[1] - 0.12, xm[1] - 0.02), (tm[1], tm[1] + 0.004),
            (zu + 0.03, zo - 0.03), farbe="chrom_dunkel" if nr == 1 else "schwarz", **kw_m)
        for k, zk in enumerate((zo - 0.08, zo - 0.17)):
            zylinder(f"Mikrowelle {nr} · Drehknopf {k + 1}", (xm[1] - 0.07, zk), 0.020,
                     (tm[1] + 0.004, tm[1] + 0.020), achse="wand", farbe="silber" if nr == 1 else "schwarz",
                     bereich=B, gruppe="BESTAND", material_text="Kunststoff")
    zylinder("Schüssel auf Mikrowelle 1", (x0 + 0.33, 0.25), 0.11, (1.130, 1.185), farbe="weiss",
             bereich=B, gruppe="BESTAND", material_text="Kunststoff")
    for i in range(3):
        cx = x0 + 0.17 + i * 0.12
        zylinder(f"Becherstapel {i + 1}", (cx, t1 - 0.12), 0.042, (1.688, 1.858), farbe="glas",
                 bereich=B, gruppe="BESTAND", material_text="Kunststoffbecher")


# --- Thekenbereich: Raum und Bestand (Fotos 15.12.2026) -----------------------
def thekenbereich():
    B = "Thekenbereich"
    D = DECKE_THEKE
    kw_r = dict(bereich=B, gruppe="RAUM", herkunft=FOTO, geschaetzt=True)
    # Böden: Porphyrplatten im Raum, graue Platten in der Küche.
    box("Theke · Boden Porphyr", (-0.9, 7.6), (-0.55, 5.0), (-0.02, 0), klasse="IfcSlab",
        farbe="boden_theke", material_text="Porphyrplatten", **kw_r)
    box("Theke · Boden Porphyr vor der Küche", (-3.0, -0.9), (1.75, 5.0), (-0.02, 0), klasse="IfcSlab",
        farbe="boden_theke", material_text="Porphyrplatten", **kw_r)
    box("Küche · Boden", (-3.0, -0.9), (0, 1.75), (-0.02, 0), klasse="IfcSlab", farbe="boden_kueche",
        material_text="Bodenplatten grau", **kw_r)
    # Wand hinter den Regalen: Fliesen bis ~2,05, darüber Putz.
    box("Theke · Wand hinter den Regalen", (-3.0, 2.06), (-0.20, -0.008), (0, D), klasse="IfcWall",
        farbe="putz", material_text="Mauerwerk", **kw_r)
    box("Theke · Fliesenspiegel", (-3.0, 2.06), (-0.008, 0), (0, FLIESEN_BIS), klasse="IfcCovering",
        farbe="fliese", material_text="Wandfliesen ~175 × 175, hellgrau", **kw_r)
    box("Theke · Wandputz über den Fliesen", (-3.0, 2.06), (-0.008, 0), (FLIESEN_BIS, D), klasse="IfcCovering",
        farbe="putz", material_text="Putz weiss", **kw_r)
    # Eingangsportal: Lärchenpfeiler, Glasflächen, Schiebetür im Windfang.
    kw_h = dict(kw_r, farbe="holz", material_text="Holzverkleidung Lärche")
    for i, (a, b) in enumerate(((2.20, 2.55), (2.70, 3.05), (3.20, 4.40), (4.55, 4.75)), start=1):
        box(f"Eingang · Holzverkleidung über Öffnung {i}", (a, b), (-0.20, 0), (2.30, D),
            klasse="IfcCovering", **kw_h)
    for i, (a, b) in enumerate(((2.06, 2.20), (2.55, 2.70), (3.05, 3.20), (4.40, 4.55), (4.75, 4.90)), start=1):
        box(f"Eingang · Holzpfeiler {i}", (a, b), (-0.20, 0.12), (0, D), klasse="IfcColumn", **kw_h)
    kw_g = dict(kw_r, farbe="glas", material_text="Glas")
    for i, (a, b) in enumerate(((2.20, 2.55), (2.70, 3.05), (4.55, 4.75)), start=1):
        box(f"Eingang · Seitenlicht {i}", (a, b), (-0.07, -0.05), (0, 2.30), klasse="IfcWindow", **kw_g)
    box("Eingang · Schiebetür links", (3.20, 3.81), (-0.12, -0.10), (0, 2.30), klasse="IfcDoor", **kw_g)
    box("Eingang · Schiebetür rechts", (3.79, 4.40), (-0.10, -0.08), (0, 2.30), klasse="IfcDoor", **kw_g)
    box("Eingang · Windfang Aussentür", (3.20, 4.40), (-1.27, -1.25), (0, 2.30), klasse="IfcDoor", **kw_g)
    box("Eingang · Windfang Wand links", (3.05, 3.20), (-1.30, -0.20), (0, 2.30), klasse="IfcWall",
        farbe="putz", material_text="Putz weiss", **kw_r)
    box("Eingang · Windfang Wand rechts", (4.40, 4.55), (-1.30, -0.20), (0, 2.30), klasse="IfcWall",
        farbe="putz", material_text="Putz weiss", **kw_r)
    box("Eingang · Windfang Decke", (3.20, 4.40), (-1.30, -0.20), (2.30, 2.40), klasse="IfcCovering",
        farbe="decke", material_text="Putz weiss", **kw_r)
    box("Eingang · Windfang Boden", (3.20, 4.40), (-1.30, -0.55), (-0.02, 0), klasse="IfcSlab",
        farbe="boden_theke", material_text="Porphyrplatten", **kw_r)
    box("Eingang · Windfang Matte", (3.20, 4.40), (-1.25, -0.12), (0, 0.012), klasse="IfcCovering",
        farbe="matte", material_text="Sauberlaufmatte", **kw_r)
    box("Eingang · Schild Ausgang", (3.62, 3.98), (0, 0.02), (2.42, 2.56), klasse="IfcFurnishingElement",
        farbe="signal", material_text="Notausgangsschild", **kw_r)
    box("Eingang · Sauberlaufmatte", (3.05, 4.75), (0.15, 1.55), (0, 0.012), klasse="IfcCovering",
        farbe="matte", material_text="Sauberlaufmatte", **kw_r)
    # Rechts vom Portal: weisse Säule, zurückversetzte Wand mit Holzablage.
    box("Eingang · Säule rechts", (4.90, 5.30), (-0.55, 0.15), (0, D), klasse="IfcColumn", farbe="putz",
        material_text="Putz weiss", **kw_r)
    box("Theke · Wand rechts vom Eingang", (5.30, 7.6), (-0.55, -0.35), (0, D), klasse="IfcWall",
        farbe="putz", material_text="Putz weiss", **kw_r)
    box("Holzablage an der Wand", (5.55, 7.30), (-0.35, -0.08), (1.68, 1.72), farbe="holz", bereich=B,
        gruppe="BESTAND", material_text="Holz", herkunft=FOTO, geschaetzt=True)
    # Decke: glatt, weiss, mit runden Oberlichtern; über der Küche abgehängt.
    kw_d = dict(bereich=B, gruppe="DECKE", herkunft=FOTO, geschaetzt=True)
    box("Theke · Decke", (-0.35, 7.6), (-0.55, 5.0), (D, D + 0.05), klasse="IfcSlab", farbe="decke",
        material_text="Putz weiss", **kw_d)
    box("Küche · Abhängung", (-3.0, -0.35), (0, 5.0), (ABHAENGUNG, D + 0.05), klasse="IfcCovering",
        farbe="decke_raster", material_text="Rasterdecke", **kw_d)
    for i, (x, t) in enumerate(((1.0, 2.7), (3.7, 2.5), (6.3, 2.0), (2.4, 4.4), (5.1, 4.2)), start=1):
        zylinder(f"Theke · Oberlicht {i}", (x, t), 0.58, (D - 0.004, D), farbe="oberlicht",
                 klasse="IfcWindow", material_text="Lichtkuppel", **kw_d)
    for i, (x, t) in enumerate(((0.30, 0.85), (1.45, 0.85), (0.55, 1.75), (2.60, 1.05), (5.85, 0.90),
                                (6.90, 3.30)), start=1):
        zylinder(f"Theke · Einbauleuchte {i}", (x, t), 0.085, (D - 0.006, D), farbe="leuchte",
                 klasse="IfcLightFixture", material_text="Leuchte", **kw_d)
    for i, (x, t) in enumerate(((-1.0, 0.9), (-2.2, 0.9), (-1.6, 2.4), (-0.8, 3.6)), start=1):
        zylinder(f"Küche · Deckenleuchte {i}", (x, t), 0.14, (ABHAENGUNG - 0.012, ABHAENGUNG),
                 farbe="leuchte", klasse="IfcLightFixture", material_text="Leuchte", **kw_d)

    # Bestand
    kw = dict(bereich=B, gruppe="BESTAND", farbe="chrom", material_text="Chromstahl")
    box("Theke (Chromstahl) · Korpus", (1.555, 2.045), (0, 1.695), (0, 0.880),
        herkunft="Ausführungsplan 08.12.2026, S. 3 (1705 × 510 × 910, nur angedeutet)", **kw)
    box("Theke (Chromstahl) · Abdeckung", (1.545, 2.055), (0, 1.705), (0.880, 0.910),
        herkunft="Ausführungsplan 08.12.2026, S. 3", **kw)
    kw_f = dict(kw, herkunft=FOTO, geschaetzt=True)
    box("Wandablage (Chromstahl)", (0.10, 1.545), (0, 0.300), (0.860, 0.890), **kw_f)
    for i, x in enumerate((0.45, 1.15), start=1):
        box(f"Wandablage · Konsole {i}", (x, x + 0.03), (0, 0.25), (0.68, 0.860), farbe="chrom_dunkel",
            bereich=B, gruppe="BESTAND", material_text="Chromstahl", herkunft=FOTO, geschaetzt=True)
    zylinder("Tritthocker", (1.10, 0.48), 0.19, (0, 0.40), farbe="weiss", bereich=B, gruppe="BESTAND",
             material_text="Kunststoff")
    zylinder("Tritthocker · Deckel", (1.10, 0.48), 0.15, (0.40, 0.43), farbe="weiss", bereich=B,
             gruppe="BESTAND", material_text="Kunststoff")
    # Ausgabetheke mit Kasse und Tablettrutsche, parallel zur Wand.
    box("Ausgabetheke · Korpus", (-3.0, 0.95), (1.75, 2.40), (0, 0.870), **kw_f)
    box("Ausgabetheke · Abdeckung", (-3.0, 0.97), (1.73, 2.45), (0.870, 0.900), **kw_f)
    for i, (t, z) in enumerate(((2.55, 0.875), (2.63, 0.825), (2.71, 0.775)), start=1):
        zylinder(f"Ausgabetheke · Tablettrutsche Rohr {i}", (t, z), 0.016, (-3.0, 0.95), achse="x",
                 farbe="chrom", bereich=B, gruppe="BESTAND", material_text="Chromstahl")
    box("Kasse", (0.20, 0.55), (1.85, 2.20), (0.900, 1.200), farbe="schwarz", bereich=B, gruppe="BESTAND",
        material_text="Gerät", herkunft=FOTO, geschaetzt=True)
    # Küche hinter der Ausgabe
    box("Küchenzeile", (-3.0, -0.9), (0, 0.65), (0, 0.870), **kw_f)
    box("Küchenzeile · Abdeckung", (-3.0, -0.9), (0, 0.67), (0.870, 0.900), **kw_f)
    box("Hängeschrank (Chromstahl)", (-2.6, -1.25), (0, 0.35), (1.45, 2.05), **kw_f)
    box("Lautsprecher", (-0.83, -0.62), (0, 0.15), (2.49, 2.78), farbe="grau", bereich=B, gruppe="BESTAND",
        material_text="Gerät", herkunft=FOTO, geschaetzt=True)
    zylinder("Wanduhr", (1.585, 2.75), 0.145, (0, 0.05), achse="wand", bereich=B, gruppe="BESTAND",
             farbe="weiss", material_text="Uhr")
    # Glace-Truhe vor dem Seitenlicht: unten lila, oben limettengrün, Glasdeckel.
    kw_t = dict(bereich=B, gruppe="BESTAND", herkunft=FOTO, geschaetzt=True, material_text="Gerät")
    box("Glace-Truhe · Sockel", (2.08, 3.00), (1.00, 1.68), (0, 0.32), farbe="lila", **kw_t)
    box("Glace-Truhe · Korpus", (2.08, 3.00), (1.00, 1.68), (0.32, 0.78), farbe="limette", **kw_t)
    box("Glace-Truhe · Rand", (2.08, 3.00), (1.00, 1.68), (0.78, 0.82), farbe="schwarz", **kw_t)
    box("Glace-Truhe · Glasdeckel", (2.10, 2.98), (1.02, 1.66), (0.82, 0.90), farbe="glas", **kw_t)


# --- Mikrowellenplatz: Raum und Bestand (Fotos 15.12.2026) -------------------
NISCHE = 1.45   # lichte Breite der Mikrowellennische bis zum Pfeiler


def mikrowellenplatz():
    B = "Mikrowellenplatz"
    ox = OX_MIKRO
    h = WAND_DICKE / 2
    kw_r = dict(bereich=B, gruppe="RAUM", herkunft=FOTO, geschaetzt=True)
    box("Mikrowellenplatz · Boden", (ox - 2.2, ox + 2.78), (-0.2, 3.2), (-0.02, 0), klasse="IfcSlab",
        farbe="boden_mikro", material_text="Bodenbelag dunkelbraun", **kw_r)
    box("Mikrowellenplatz · Boden rechts", (ox + 2.78, ox + 3.7), (1.15, 3.2), (-0.02, 0), klasse="IfcSlab",
        farbe="boden_mikro", material_text="Bodenbelag dunkelbraun", **kw_r)
    box("Gang · Boden Porphyr", (ox + 2.78, ox + 3.7), (-1.5, 1.15), (-0.02, 0), klasse="IfcSlab",
        farbe="boden_theke", material_text="Porphyrplatten", **kw_r)
    # Gekrümmte Betonscheiben, weiss gestrichen (Bretterschalung senkrecht).
    # Innenflächen: Rückwand auf t = 0, Nische links ab x = ox, Rundung R 400.
    r = 0.40
    nische_links = [(ox - h, 1.05)] + bogen((ox + r, r), r + h, 180, 270) + [(ox + NISCHE, -h)]
    prisma("Mikrowellenplatz · Betonscheibe Nische", wand_linie(nische_links, WAND_DICKE), (0, WAND_MIKRO),
           material_text="Sichtbeton, weiss gestrichen", **kw_r)
    p0, p1 = ox + NISCHE, ox + NISCHE + 0.40
    box("Mikrowellenplatz · Pfeiler", (p0, p1), (-0.20, 0.40), (0, DECKE_MIKRO), klasse="IfcColumn",
        farbe="beton", material_text="Sichtbeton, weiss gestrichen", **kw_r)
    rechts = p1 + 0.35
    nische_rechts = [(p1, -h), (rechts, -h)] + bogen((rechts, r), r + h, 270, 360) + [(rechts + r + h, 1.15)]
    prisma("Mikrowellenplatz · Betonscheibe Wasserspender", wand_linie(nische_rechts, WAND_DICKE),
           (0, WAND_MIKRO), material_text="Sichtbeton, weiss gestrichen", **kw_r)
    box("Gang · Betonwand roh", (ox + 3.7, ox + 3.9), (-1.5, 1.6), (0, DECKE_HOLZ), klasse="IfcWall",
        farbe="beton_roh", material_text="Sichtbeton roh", **kw_r)
    # Links: Brüstung mit Kuchenvitrine, davor ein Tisch des Essbereichs.
    box("Essbereich · Brüstung", (ox - 1.9, ox - h - h), (0.35, 1.05), (0, 1.10), klasse="IfcWall",
        farbe="putz", material_text="Putz weiss", **kw_r)
    kw = dict(bereich=B, gruppe="BESTAND", herkunft=FOTO, geschaetzt=True)
    box("Kuchenvitrine · Boden", (ox - 1.8, ox - 0.30), (0.45, 1.05), (1.10, 1.14), farbe="chrom",
        material_text="Chromstahl", **kw)
    box("Kuchenvitrine · Glas", (ox - 1.8, ox - 0.30), (0.45, 1.05), (1.14, 1.70), farbe="glas",
        material_text="Glas", **kw)
    box("Kuchenvitrine · Deckel", (ox - 1.8, ox - 0.30), (0.45, 1.05), (1.70, 1.76), farbe="schwarz",
        material_text="Gerät", **kw)
    box("Essbereich · Tischplatte", (ox - 1.55, ox - 0.75), (1.35, 2.05), (0.72, 0.75), farbe="weiss",
        material_text="Kunstharz", **kw)
    zylinder("Essbereich · Tischfuss", (ox - 1.15, 1.70), 0.03, (0.02, 0.72), farbe="chrom",
             bereich=B, gruppe="BESTAND", material_text="Chromstahl")
    zylinder("Essbereich · Tischfuss Platte", (ox - 1.15, 1.70), 0.24, (0, 0.02), farbe="chrom",
             bereich=B, gruppe="BESTAND", material_text="Chromstahl")
    box("Essbereich · Stuhl Sitz", (ox - 0.95, ox - 0.50), (2.10, 2.55), (0.44, 0.47), farbe="schwarz",
        material_text="Kunststoff", **kw)
    box("Essbereich · Stuhl Lehne", (ox - 0.95, ox - 0.50), (2.51, 2.55), (0.47, 0.88), farbe="schwarz",
        material_text="Kunststoff", **kw)
    # Decken: weiss abgehängt über den Nischen, davor die Holzkassetten.
    kw_d = dict(bereich=B, gruppe="DECKE", herkunft=FOTO, geschaetzt=True)
    box("Mikrowellenplatz · Decke weiss", (ox - 0.3, ox + 3.7), (-0.2, 1.6), (DECKE_MIKRO, DECKE_MIKRO + 0.05),
        klasse="IfcCovering", farbe="decke", material_text="Akustikdecke", **kw_d)
    box("Mikrowellenplatz · Deckenstirn", (ox - 0.3, ox + 3.7), (1.58, 1.6), (DECKE_MIKRO + 0.05, DECKE_HOLZ),
        klasse="IfcCovering", farbe="decke", material_text="Akustikdecke", **kw_d)
    box("Essbereich · Holzdecke", (ox - 2.2, ox + 3.9), (-1.5, 3.2), (DECKE_HOLZ, DECKE_HOLZ + 0.05),
        klasse="IfcCovering", farbe="holz_decke", material_text="Holzkassetten", **kw_d)
    zylinder("Essbereich · Sprinklerrohr", (1.95, DECKE_HOLZ - 0.12), 0.032, (ox - 2.2, ox + 3.7), achse="x",
             farbe="rohr", klasse="IfcPipeSegment", material_text="Stahlrohr rot lackiert", **kw_d)
    for i, (x, t) in enumerate(((0.35, 0.45), (1.10, 0.45), (0.70, 1.20), (2.95, 1.25), (-0.0, 1.35)), start=1):
        zylinder(f"Mikrowellenplatz · Einbauleuchte {i}", (ox + x, t), 0.07, (DECKE_MIKRO - 0.006, DECKE_MIKRO),
                 farbe="leuchte", klasse="IfcLightFixture", material_text="Leuchte", **kw_d)
    zylinder("Mikrowellenplatz · Oberlicht", (ox + 2.30, 0.75), 0.42, (DECKE_MIKRO - 0.004, DECKE_MIKRO),
             farbe="oberlicht", klasse="IfcWindow", material_text="Lichtkuppel", **kw_d)
    # Wasserspender in der rechten Nische, Abfalleimer neben dem Regal.
    w0 = p1 + 0.07
    box("Wasserspender", (w0, w0 + 0.33), (0.03, 0.43), (0.04, 1.38), farbe="silber", material_text="Gerät", **kw)
    box("Wasserspender · Sockel", (w0 + 0.01, w0 + 0.32), (0.04, 0.42), (0, 0.04), farbe="schwarz",
        material_text="Gerät", **kw)
    box("Wasserspender · Kopf", (w0, w0 + 0.33), (0.03, 0.43), (1.38, 1.42), farbe="schwarz",
        material_text="Gerät", **kw)
    box("Wasserspender · Zapfnische", (w0 + 0.08, w0 + 0.25), (0.43, 0.435), (1.02, 1.28), farbe="chrom",
        material_text="Gerät", **kw)
    box("Wasserspender · Front unten", (w0 + 0.08, w0 + 0.25), (0.43, 0.435), (0.08, 0.92), farbe="schwarz",
        material_text="Gerät", **kw)
    for i in range(3):
        zylinder(f"Wasserspender · Becher {i + 1}", (w0 + 0.08 + i * 0.09, 0.25), 0.04, (1.42, 1.60),
                 farbe="glas", bereich=B, gruppe="BESTAND", material_text="Kunststoffbecher")
    zylinder("Abfalleimer", (ox + 1.25, 0.32), 0.15, (0, 0.46), farbe="grau", material_text="Metall",
             bereich=B, gruppe="BESTAND")


def szene_bauen():
    # Szene leeren, ohne Einstellungen neu zu laden (siehe Kopf der Datei).
    for sammlung in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for eintrag in list(sammlung):
            sammlung.remove(eintrag)
    regal_1()
    regal_2()
    regal_3()
    thekenbereich()
    mikrowellenplatz()


# --- IFC-Export --------------------------------------------------------------
def guid(name):
    return ifcopenshell.guid.compress(uuid.uuid5(uuid.NAMESPACE_URL, "kantine/" + name).hex)


def ifc_schreiben(pfad_ifc, pfad_json):
    f = ifcopenshell.file(schema="IFC4")
    ursprung = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0)), None, None)
    platz = f.createIfcLocalPlacement(None, ursprung)
    kontext = f.createIfcGeometricRepresentationContext("Model", "Model", 3, 1e-6, ursprung, None)
    einheiten = f.createIfcUnitAssignment([
        f.createIfcSIUnit(None, "LENGTHUNIT", None, "METRE"),
        f.createIfcSIUnit(None, "AREAUNIT", None, "SQUARE_METRE"),
        f.createIfcSIUnit(None, "VOLUMEUNIT", None, "CUBIC_METRE"),
    ])
    projekt = f.createIfcProject(guid("projekt"), None, "Regale Kantine – Modell aus Plan und Fotos",
                                 None, None, None, None, [kontext], einheiten)
    site = f.createIfcSite(guid("site"), None, "Grundstück", None, None, platz, None, None, "ELEMENT",
                           None, None, None, None, None)
    bau = f.createIfcBuilding(guid("building"), None, "Kantine", None, None, platz, None, None, "ELEMENT",
                              None, None, None)
    geschoss = f.createIfcBuildingStorey(guid("storey"), None, "Erdgeschoss", None, None, platz, None, None,
                                         "ELEMENT", 0.0)
    f.createIfcRelAggregates(guid("agg1"), None, None, None, projekt, [site])
    f.createIfcRelAggregates(guid("agg2"), None, None, None, site, [bau])
    f.createIfcRelAggregates(guid("agg3"), None, None, None, bau, [geschoss])
    ifc_material = {name: f.createIfcMaterial(name, beschreibung, "Holzwerkstoff")
                    for name, beschreibung in MATERIALIEN.items()}
    mit_material = {name: [] for name in MATERIALIEN}

    stile = {}

    def stil(ob):
        key = ob.data.materials[0].name
        if key not in stile:
            r, g, b, a = FARBEN[key]
            rendering = f.createIfcSurfaceStyleRendering(f.createIfcColourRgb(None, r, g, b), 1.0 - a,
                                                         None, None, None, None, None, None, "NOTDEFINED")
            stile[key] = f.createIfcSurfaceStyle(key, "BOTH", [rendering])
        return stile[key]

    elemente, eintraege = [], []
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for ob in sorted(bpy.data.objects, key=lambda o: o.name):
        if ob.type != "MESH":
            continue
        bm = bmesh.new()
        bm.from_object(ob, depsgraph)
        bm.transform(ob.matrix_world)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        punkte = [tuple(round(c, 6) for c in v.co) for v in bm.verts]
        bm.verts.index_update()
        dreiecke = [tuple(v.index + 1 for v in face.verts) for face in bm.faces]
        bm.free()
        flaeche = f.createIfcTriangulatedFaceSet(f.createIfcCartesianPointList3D(punkte), None, None, dreiecke, None)
        f.createIfcStyledItem(flaeche, [stil(ob)], None)
        darstellung = f.createIfcProductDefinitionShape(None, None, [
            f.createIfcShapeRepresentation(kontext, "Body", "Tessellation", [flaeche])])
        teil = ob.get("teil")
        el = f.create_entity(ob["klasse"], GlobalId=guid(ob.name), Name=ob.name,
                             ObjectPlacement=platz, Representation=darstellung)
        if teil:
            el.Tag = teil
        if ob["klasse"] == "IfcCovering":
            el.PredefinedType = "CLADDING"
        pset = ifcopenshell.api.run("pset.add_pset", f, product=el, name="Kantine_Bauteil")
        ifcopenshell.api.run("pset.edit_pset", f, pset=pset, properties={
            "Bereich": ob["bereich"],
            "Gruppe": GRUPPEN[ob["gruppe"]],
            "Masse": ob["masse"],
            "Material": ob["material"] or "—",
            "Herkunft": ob["herkunft"],
            "Geschaetzt": bool(ob["geschaetzt"]),
        })
        if teil:
            z = ZUSCHNITT[teil]
            ist_mdf = z["platte"].startswith("MDF")
            werte = {
                "Material": ob["material"],
                "Teilnummer": teil,
                "Bezeichnung": z["bezeichnung"],
                "Zuschnittmass": f"{z['l']} × {z['b']}",
                "Dicke": 15 if ist_mdf else 19,
                "Faserrichtung": "" if ist_mdf else FASER.get(teil, "längs"),
                "Platte": z["platte"],
                "Plattenposition_X": z["x"],
                "Plattenposition_Y": z["y"],
                "Verbindung": VERBINDUNG.get(teil, "verleimt"),
            }
            if teil in HINWEISE:
                werte["Hinweis"] = HINWEISE[teil]
            if teil in WINKEL:
                werte["Befestigungswinkel"] = (f"6 verdeckte Winkel innen am Korpus (Vorschlag, im Plan nicht "
                                               f"vermasst; y ab Wand, z ab Thekenoberkante): {WINKEL[teil]}")
            pset = ifcopenshell.api.run("pset.add_pset", f, product=el, name="Pset_RegaleKantine")
            ifcopenshell.api.run("pset.edit_pset", f, pset=pset, properties=werte)
            mit_material[ob["material"]].append(el)
        elemente.append(el)
        eintraege.append({"guid": el.GlobalId, "name": ob.name, "floor": ob["gruppe"],
                          "type": ob["klasse"], "estimated": bool(ob["geschaetzt"])})
    for name, liste in mit_material.items():
        f.createIfcRelAssociatesMaterial(guid("material/" + name), None, None, None, liste, ifc_material[name])
    f.createIfcRelContainedInSpatialStructure(guid("contained"), None, None, None, elemente, geschoss)
    pfad_ifc.parent.mkdir(parents=True, exist_ok=True)
    f.header.file_name.name = "Regale-Kantine.ifc"
    f.header.file_name.organization = ("stayingclean",)
    f.header.file_name.author = ("stayingclean",)
    f.header.file_name.preprocessor_version = "IfcOpenShell " + ifcopenshell.version
    f.header.file_name.originating_system = "Blender, kantine-src/modell.py"
    f.header.file_name.authorization = "Modell aus Ausführungsplan und Fotos, Raum geschätzt"
    f.header.file_name.time_stamp = "2026-12-15T12:00:00"
    f.write(str(pfad_ifc))
    pfad_json.write_text(json.dumps(eintraege, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"IFC geschrieben: {len(eintraege)} Bauteile -> {pfad_ifc}")


# --- Bilder (EEVEE, zum Prüfen und Weitergeben) -------------------------------
def rendern(ordner):
    import mathutils
    ordner = Path(ordner).resolve()
    ordner.mkdir(parents=True, exist_ok=True)
    szene = bpy.context.scene
    szene.render.engine = "BLENDER_EEVEE"
    szene.render.resolution_x, szene.render.resolution_y = 1600, 1100
    szene.view_settings.view_transform = "Standard"
    for key, farbe in FARBEN.items():
        m = bpy.data.materials.get(key)
        if m is None:
            continue
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (*[c ** 2.2 for c in farbe[:3]], 1)
        bsdf.inputs["Roughness"].default_value = 0.6
        if key in ("chrom", "chrom_dunkel", "silber"):
            bsdf.inputs["Metallic"].default_value = 0.8
            bsdf.inputs["Roughness"].default_value = 0.3
        if key == "glas":
            bsdf.inputs["Alpha"].default_value = 0.25
            m.surface_render_method = "BLENDED"
        if key in ("oberlicht", "leuchte"):
            bsdf.inputs["Emission Color"].default_value = (1, 1, 1, 1)
            bsdf.inputs["Emission Strength"].default_value = 4.0
    welt = bpy.data.worlds.get("Welt") or bpy.data.worlds.new("Welt")
    welt.use_nodes = True
    welt.node_tree.nodes["Background"].inputs["Color"].default_value = (0.75, 0.75, 0.75, 1)
    welt.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35
    szene.world = welt
    sonne = bpy.data.objects.new("Sonne", bpy.data.lights.new("Sonne", "SUN"))
    sonne.data.energy = 2.2
    sonne.data.angle = math.radians(8)
    sonne.rotation_euler = (math.radians(50), math.radians(10), math.radians(-25))
    bpy.context.collection.objects.link(sonne)
    for ob in bpy.data.objects:
        if ob.get("gruppe") == "DECKE":
            ob.hide_render = True
    cam = bpy.data.objects.new("Kamera", bpy.data.cameras.new("Kamera"))
    bpy.context.collection.objects.link(cam)
    szene.camera = cam
    cam.data.lens = 26
    mx = OX_MIKRO + NISCHE / 2
    ansichten = {
        "regal-1-2-thekenseite": ((-1.7, -1.45, 1.75), (1.2, -0.4, 1.5), "Thekenbereich"),
        "regal-2-eingang": ((3.6, -3.5, 1.7), (1.95, -0.85, 1.45), "Thekenbereich"),
        "regal-3": ((mx + 0.25, -2.9, 1.45), (mx, -0.2, 1.05), "Mikrowellenplatz"),
    }
    for name, (pos, ziel, bereich) in ansichten.items():
        for ob in bpy.data.objects:
            if "bereich" in ob:
                ob.hide_render = ob["gruppe"] == "DECKE" or ob["bereich"] != bereich
        cam.location = pos
        richtung = mathutils.Vector(ziel) - mathutils.Vector(pos)
        cam.rotation_euler = richtung.to_track_quat("-Z", "Y").to_euler()
        szene.render.filepath = str(ordner / f"{name}.png")
        bpy.ops.render.render(write_still=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    szene_bauen()
    ifc_schreiben(ZIEL / "model.ifc", ZIEL / "elements.json")
    SZENE["mikro_x"] = OX_MIKRO + NISCHE / 2
    SZENE_JSON.write_text(json.dumps(SZENE, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Szene geschrieben: {len(SZENE['teile'])} Teile, {len(SZENE['faecher'])} Fächer -> {SZENE_JSON}")
    if "--blend" in argv:
        bpy.ops.wm.save_as_mainfile(filepath=argv[argv.index("--blend") + 1])
    if "--render" in argv:
        rendern(argv[argv.index("--render") + 1])


main()
