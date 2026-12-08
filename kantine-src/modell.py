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

Alle Masse der neuen Regale stammen aus dem Ausführungsplan (Stand
08.12.2026). Raum und Bestand sind aus Fotos geschätzt und als solche
gekennzeichnet (`geschaetzt`).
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

# Für die Visualisierung: jeder Quader und Zylinder, dazu die Fächer, in die
# sie Waren stellt. Die Blende fehlt hier absichtlich: die Visualisierung
# rechnet sie aus der Strichbreite selbst (siehe visualisierung.mjs).
SZENE = {"teile": [], "faecher": []}

# --- Raumannahmen (aus Fotos geschätzt) ------------------------------------
# Deckenhöhe Thekenbereich: auf dem Foto «Regal 1 + 2 Übersicht» liefern die
# Planhöhen Theke 910, Unterkante Regal 1 1390 und Oberkante 2095 den
# Massstab an der Wand. Die Wand läuft über den oberen Bildrand hinaus
# (≥ 2,95 m), die Kante der abgehängten Decke links liegt bei ~2,80 m.
DECKE_THEKE = 3.00
ABHAENGUNG = 2.80
FLIESEN_BIS = 2.10      # Fliesenspiegel endet etwa auf Höhe Oberkante Regal 1
DECKE_MIKRO = 3.30      # Mikrowellenplatz: Betonscheiben ~2,90, Decke darüber
WAND_MIKRO = 2.90
OX_MIKRO = 6.0          # Mikrowellenplatz liegt in einem anderen Raumteil;
                        # seine Lage zur Theke ist unbekannt, darum versetzt.

GRUPPEN = {
    "NEU": "Neue Regale",
    "BESTAND": "Bestehendes Mobiliar",
    "RAUM": "Raum: Boden und Wände",
    "DECKE": "Decke",
}

FARBEN = {
    "eiche": (0.80, 0.64, 0.43, 1),
    "eiche_hell": (0.86, 0.72, 0.52, 1),
    "blende": (0.30, 0.50, 0.80, 1),
    "auszug": (0.90, 0.82, 0.66, 1),
    "chrom": (0.74, 0.76, 0.78, 1),
    "chrom_dunkel": (0.55, 0.57, 0.60, 1),
    "fliese": (0.85, 0.85, 0.83, 1),
    "putz": (0.95, 0.95, 0.93, 1),
    "boden_theke": (0.52, 0.36, 0.28, 1),
    "boden_mikro": (0.34, 0.25, 0.21, 1),
    "beton": (0.87, 0.85, 0.81, 1),
    "decke": (0.97, 0.97, 0.96, 1),
    "holz": (0.62, 0.40, 0.21, 1),
    "glas": (0.72, 0.86, 0.92, 0.35),
    "schwarz": (0.12, 0.12, 0.13, 1),
    "silber": (0.68, 0.70, 0.72, 1),
    "weiss": (0.93, 0.93, 0.93, 1),
    "gruen": (0.25, 0.48, 0.36, 1),
    "glas_dunkel": (0.05, 0.05, 0.06, 1),
}

PLAN = "Ausführungsplan 08.12.2026"
FOTO = "aus Foto geschätzt"


def material(key):
    m = bpy.data.materials.get(key)
    if m is None:
        m = bpy.data.materials.new(key)
        m.diffuse_color = FARBEN[key]
    return m


def _attribute(ob, name, bereich, gruppe, klasse, farbe, material_text, herkunft, geschaetzt, masse):
    ob.name = name
    ob.data.materials.append(material(farbe))
    ob["bereich"] = bereich
    ob["gruppe"] = gruppe
    ob["klasse"] = klasse
    ob["material"] = material_text
    ob["herkunft"] = herkunft
    ob["geschaetzt"] = geschaetzt
    ob["masse"] = masse
    return ob


def mm(v):
    return f"{v * 1000:.1f}".rstrip("0").rstrip(".")


def box(name, x, t, z, *, bereich, gruppe, klasse="IfcFurniture", farbe="eiche",
        material_text="", herkunft=PLAN, geschaetzt=False):
    """Quader. x=(links, rechts), t=(Tiefe ab Wand von, bis), z=(unten, oben)."""
    (x0, x1), (t0, t1), (z0, z1) = x, t, z
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = x0 if v.co.x < 0 else x1
        v.co.y = -t0 if v.co.y < 0 else -t1
        v.co.z = z0 if v.co.z < 0 else z1
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    SZENE["teile"].append({"name": name, "bereich": bereich, "gruppe": gruppe, "farbe": farbe,
                           "form": "quader", "x": [x0, x1], "t": [t0, t1], "z": [z0, z1]})
    seiten = sorted([x1 - x0, t1 - t0, z1 - z0], reverse=True)
    masse = " × ".join(mm(s) for s in seiten) + " mm"
    return _attribute(ob, name, bereich, gruppe, klasse, farbe, material_text, herkunft, geschaetzt, masse)


def zylinder(name, mitte, radius, z, *, achse="z", bereich, gruppe, klasse="IfcFurniture",
             farbe="weiss", material_text="", herkunft=FOTO, geschaetzt=True, segmente=32):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segmente, radius1=radius, radius2=radius,
                          depth=z[1] - z[0])
    for v in bm.verts:
        a, b, c = v.co.x, v.co.y, v.co.z + (z[0] + z[1]) / 2
        if achse == "z":
            v.co.x, v.co.y, v.co.z = mitte[0] + a, -mitte[1] + b, c
        else:  # Achse senkrecht zur Wand (Uhr)
            v.co.x, v.co.y, v.co.z = mitte[0] + a, -c, mitte[1] + b
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    SZENE["teile"].append({"name": name, "bereich": bereich, "gruppe": gruppe, "farbe": farbe,
                           "form": "zylinder", "mitte": list(mitte), "radius": radius, "z": list(z),
                           "achse": achse})
    masse = f"Ø {mm(2 * radius)} × {mm(z[1] - z[0])} mm"
    return _attribute(ob, name, bereich, gruppe, klasse, farbe, material_text, herkunft, geschaetzt, masse)


def rundung(ecke, mitte, radius, schritte=8):
    """Punkte eines Viertelkreises um `mitte`, der in `ecke` die Ecke ersetzt."""
    a0 = math.atan2(ecke[1] - mitte[1], ecke[0] - mitte[0])
    # Die beiden Tangentenpunkte liegen 45° links und rechts der Ecke.
    start, ende = a0 - math.pi / 4, a0 + math.pi / 4
    return [(mitte[0] + radius * math.cos(start + (ende - start) * i / schritte),
             mitte[1] + radius * math.sin(start + (ende - start) * i / schritte))
            for i in range(schritte + 1)]


def platte_profil(name, profil, x, *, bereich, gruppe, farbe, material_text, masse,
                  herkunft=PLAN, geschaetzt=False):
    """Platte mit beliebigem Umriss in der Ebene (Tiefe ab Wand, z), Dicke in x."""
    me = bpy.data.meshes.new(name)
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
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return _attribute(ob, name, bereich, gruppe, "IfcFurniture", farbe, material_text, herkunft,
                      geschaetzt, masse)


EICHE = "3-Schichtplatte Eiche 19 mm, 2K-PUR-Lack matt"


def fach(art, bereich, x, t, z0, hoehe):
    """Ein Fach, in das die Visualisierung Waren stellt (Lichtmasse)."""
    SZENE["faecher"].append({"art": art, "bereich": bereich, "x": list(x), "t": list(t), "z": z0,
                             "hoehe": hoehe})


# --- Regal 1: Wandregal (Plan S. 2) -----------------------------------------
def regal_1():
    B = "Thekenbereich"
    x0, uk, d = 0.0, 1.390, 0.019
    breite, hoehe, tiefe = 1.770, 0.705, 0.400
    ok = uk + hoehe
    kw = dict(bereich=B, gruppe="NEU", material_text=EICHE, herkunft=PLAN + ", S. 2")
    box("Regal 1 · Seite links", (x0, x0 + d), (0, tiefe), (uk, ok), **kw)
    box("Regal 1 · Seite rechts", (x0 + breite - d, x0 + breite), (0, tiefe), (uk, ok), **kw)
    box("Regal 1 · Boden", (x0 + d, x0 + breite - d), (0, tiefe), (uk, uk + d), **kw)
    box("Regal 1 · Deckel", (x0 + d, x0 + breite - d), (0, tiefe), (ok - d, ok), **kw)
    box("Regal 1 · Rückwand", (x0 + d, x0 + breite - d), (0, d), (uk + d, ok - d), farbe="eiche_hell", **kw)
    mitte = x0 + d + 0.857
    box("Regal 1 · Mittelwand", (mitte, mitte + d), (d, tiefe), (uk + d, ok - d), **kw)
    licht = 0.2097
    for i in (1, 2):
        z = uk + d + i * licht + (i - 1) * d
        box(f"Regal 1 · Fachboden links {i}", (x0 + d, mitte), (d, tiefe), (z, z + d), farbe="eiche_hell", **kw)
        box(f"Regal 1 · Fachboden rechts {i}", (mitte + d, x0 + breite - d), (d, tiefe), (z, z + d),
            farbe="eiche_hell", **kw)
    for i in range(3):
        z = uk + d + i * (licht + d)
        if i:
            fach("suess", B, (x0 + d, mitte), (d, tiefe), z, licht)
        fach("hygiene", B, (mitte + d, x0 + breite - d), (d, tiefe), z, licht)
    # Zigaretten-Auszug im untersten Fach links (Bestellliste S. 7), eingeschoben.
    kw_a = dict(bereich=B, gruppe="NEU", farbe="auszug", material_text="Birke-Multiplex",
                herkunft=PLAN + ", S. 2 und 7")
    a0, a1 = x0 + d + 0.013, x0 + d + 0.013 + 0.831
    t0, t1 = tiefe - 0.005 - 0.350, tiefe - 0.005
    zb = uk + d + 0.006
    box("Regal 1 · Auszug Boden", (a0, a1), (t0, t1), (zb, zb + 0.012), **kw_a)
    box("Regal 1 · Auszug Seite links", (a0, a0 + 0.015), (t0, t1), (zb + 0.012, zb + 0.072), **kw_a)
    box("Regal 1 · Auszug Seite rechts", (a1 - 0.015, a1), (t0, t1), (zb + 0.012, zb + 0.072), **kw_a)
    box("Regal 1 · Auszug Vorderstück", (a0 + 0.015, a1 - 0.015), (t1 - 0.015, t1), (zb + 0.012, zb + 0.072), **kw_a)
    box("Regal 1 · Auszug Rückstück", (a0 + 0.015, a1 - 0.015), (t0, t0 + 0.015), (zb + 0.012, zb + 0.072), **kw_a)
    fach("zigaretten", B, (a0 + 0.015, a1 - 0.015), (t0 + 0.015, t1 - 0.015), zb + 0.012, 0.150)


# --- Regal 2: Theken-Aufsatz (Plan S. 3–5) ----------------------------------
def regal_2():
    B = "Thekenbereich"
    d = 0.019
    x0, x1 = 1.770 + 0.005, 1.770 + 0.005 + 0.265   # 5 mm Fuge neben Regal 1
    zt = 0.910                                       # Oberkante Theke
    kw = dict(bereich=B, gruppe="NEU", material_text=EICHE, herkunft=PLAN + ", S. 4")
    box("Regal 2 · Boden (durchgehend)", (x0, x1), (0, 1.700), (zt, zt + d), **kw)
    zi = zt + d
    box("Regal 2 · Wandstiel", (x0, x1), (0, d), (zi, zi + 1.142), **kw)
    box("Regal 2 · Mittelstiel", (x0, x1), (0.8405, 0.8595), (zi, zi + 1.142), **kw)
    box("Regal 2 · Raumstiel", (x0, x1), (1.681, 1.700), (zi, zi + 0.682), **kw)
    box("Regal 2 · Deckel links", (x0, x1), (0, 0.8595), (zi + 1.142, zi + 1.142 + d), **kw)
    box("Regal 2 · Deckel rechts", (x0, x1), (0.8595, 1.700), (zi + 0.682, zi + 0.682 + d), **kw)
    z = zi
    for i, licht in enumerate((0.202, 0.221, 0.221, 0.221, 0.201), start=1):
        fach("suess", B, (x0, x1), (d, 0.8405), z, licht)
        if i <= 3:
            fach("suess", B, (x0, x1), (0.8595, 1.681), z, licht)
        if i == 5:
            break
        z += licht
        box(f"Regal 2 · Fachboden links {i}", (x0, x1), (d, 0.8405), (z, z + d), farbe="eiche_hell", **kw)
        if i <= 2:
            box(f"Regal 2 · Fachboden rechts {i}", (x0, x1), (0.8595, 1.681), (z, z + d),
                farbe="eiche_hell", **kw)
        z += d
    # Logo-Blende auf der Eingangsseite (S. 5): zwei Teile, Strichbreite 100,
    # Unterbruch 240 im Mittelstiel, Aussenecken R 100.
    xb = (x1, x1 + 0.015)
    oben = zt + 1.180
    r = 0.100
    profil_oben = [(0, oben - 0.845), (0.100, oben - 0.845), (0.100, oben - 0.100), (0.800, oben - 0.100),
                   (0.800, zt + 0.720), (0.900, zt + 0.720), (0.900, oben)]
    profil_oben += rundung((0, oben), (0.100, oben - 0.100), r)
    profil_unten = [(0.800, zt)]
    profil_unten += rundung((1.700, zt), (1.600, zt + 0.100), r)
    profil_unten += [(1.700, zt + 0.800), (1.600, zt + 0.800), (1.600, zt + 0.100), (0.900, zt + 0.100),
                     (0.900, zt + 0.480), (0.800, zt + 0.480)]
    kw_b = dict(bereich=B, gruppe="NEU", farbe="blende",
                material_text="Birke-Multiplex 15 mm, deckend lackiert (Farbe offen)",
                herkunft=PLAN + ", S. 5")
    platte_profil("Regal 2 · Blende oben (Wandseite)", profil_oben, xb, masse="900 × 845 × 15 mm", **kw_b)
    platte_profil("Regal 2 · Blende unten (Raumseite)", profil_unten, xb, masse="900 × 800 × 15 mm", **kw_b)


# --- Regal 3: Mikrowellenregal (Plan S. 6) ----------------------------------
def regal_3():
    B = "Mikrowellenplatz"
    d = 0.019
    x0 = OX_MIKRO + 0.45
    x1 = x0 + 0.700
    t0, t1 = 0.010, 0.010 + 0.450
    kw = dict(bereich=B, gruppe="NEU", material_text=EICHE, herkunft=PLAN + ", S. 6")
    box("Regal 3 · Seite links", (x0, x0 + d), (t0, t1), (0, 2.000), **kw)
    box("Regal 3 · Seite rechts", (x1 - d, x1), (t0, t1), (0, 2.000), **kw)
    xi = (x0 + d, x1 - d)
    box("Regal 3 · Sockelblende", xi, (t1 - d, t1), (0, 0.081), **kw)
    for name, z in (("Boden", 0.081), ("Fachboden unter Mikrowelle 1", 0.831),
                    ("Fachboden unter Mikrowelle 2", 1.250), ("Fachboden über Mikrowelle 2", 1.669),
                    ("Deckel", 1.981)):
        box(f"Regal 3 · {name}", xi, (t0, t1), (z, z + d), farbe="eiche_hell", **kw)
    box("Regal 3 · Fachboden Stauraum", xi, (t0 + d, t1), (0.456, 0.475), farbe="eiche_hell", **kw)
    box("Regal 3 · Rückwand unten", xi, (t0, t0 + d), (0.100, 0.831), **kw)
    box("Regal 3 · Rückwand oben", xi, (t0, t0 + d), (1.688, 1.981), **kw)
    # Mikrowellen (Bestand, Masse aus Foto geschätzt)
    kw_m = dict(bereich=B, gruppe="BESTAND", herkunft=FOTO, geschaetzt=True, material_text="Gerät")
    xm = (x0 + 0.110, x0 + 0.590)
    box("Mikrowelle 1 (silber)", xm, (t1 - 0.400, t1 - 0.030), (0.850, 1.140), farbe="silber", **kw_m)
    box("Mikrowelle 2 (schwarz)", xm, (t1 - 0.400, t1 - 0.030), (1.269, 1.549), farbe="schwarz", **kw_m)
    for nr, (zu, zo) in ((1, (0.850, 1.140)), (2, (1.269, 1.549))):
        box(f"Mikrowelle {nr} · Sichtfenster", (xm[0] + 0.03, xm[1] - 0.15), (t1 - 0.030, t1 - 0.026),
            (zu + 0.05, zo - 0.05), farbe="glas_dunkel", **kw_m)
        for k, zk in enumerate((zo - 0.08, zo - 0.17)):
            zylinder(f"Mikrowelle {nr} · Drehknopf {k + 1}", (xm[1] - 0.07, zk), 0.022,
                     (t1 - 0.030, t1 - 0.012), achse="wand", farbe="chrom_dunkel", bereich=B,
                     gruppe="BESTAND", material_text="Kunststoff")
    for i in range(3):
        cx = x0 + 0.17 + i * 0.09
        zylinder(f"Becherstapel {i + 1}", (cx, t1 - 0.12), 0.042, (1.688, 1.858), farbe="gruen",
                 bereich=B, gruppe="BESTAND", material_text="Pappbecher")


# --- Thekenbereich: Raum und Bestand ---------------------------------------
def thekenbereich():
    B = "Thekenbereich"
    kw_r = dict(bereich=B, gruppe="RAUM", herkunft=FOTO, geschaetzt=True)
    box("Theke · Boden", (-2.0, 4.2), (0, 3.6), (-0.02, 0), klasse="IfcSlab", farbe="boden_theke",
        material_text="Tonplatten", **kw_r)
    box("Theke · Wand hinter den Regalen", (-2.0, 2.10), (-0.20, 0), (0, DECKE_THEKE), klasse="IfcWall",
        farbe="putz", material_text="verputzt", **kw_r)
    box("Theke · Fliesenspiegel", (-2.0, 2.10), (0, 0.008), (0, FLIESEN_BIS), klasse="IfcCovering",
        farbe="fliese", material_text="Wandfliesen", **kw_r)
    box("Eingang · Holzpfosten links", (2.10, 2.24), (-0.20, 0.05), (0, DECKE_THEKE), klasse="IfcColumn",
        farbe="holz", material_text="Holzverkleidung", **kw_r)
    box("Eingang · Glastür", (2.24, 3.36), (-0.12, -0.08), (0, 2.30), klasse="IfcDoor", farbe="glas",
        material_text="Glas", **kw_r)
    box("Eingang · Holzverkleidung über der Tür", (2.24, 3.36), (-0.20, 0.05), (2.30, DECKE_THEKE),
        klasse="IfcCovering", farbe="holz", material_text="Holzverkleidung", **kw_r)
    box("Eingang · Holzpfosten rechts", (3.36, 3.50), (-0.20, 0.05), (0, DECKE_THEKE), klasse="IfcColumn",
        farbe="holz", material_text="Holzverkleidung", **kw_r)
    box("Theke · Wand rechts vom Eingang", (3.50, 4.2), (-0.20, 0), (0, DECKE_THEKE), klasse="IfcWall",
        farbe="putz", material_text="verputzt", **kw_r)
    kw_d = dict(bereich=B, gruppe="DECKE", herkunft=FOTO, geschaetzt=True, material_text="Decke")
    box("Theke · Decke", (-2.0, 4.2), (-0.20, 3.6), (DECKE_THEKE, DECKE_THEKE + 0.05), klasse="IfcSlab",
        farbe="decke", **kw_d)
    box("Theke · Abhängung links", (-2.0, -0.10), (0, 2.2), (ABHAENGUNG, DECKE_THEKE), klasse="IfcCovering",
        farbe="decke", **kw_d)

    kw = dict(bereich=B, gruppe="BESTAND", farbe="chrom", material_text="Chromstahl")
    box("Theke (Chromstahl) · Korpus", (1.555, 2.045), (0, 1.695), (0, 0.880),
        herkunft=PLAN + ", S. 3 (1705 × 510 × 910, nur angedeutet)", **kw)
    box("Theke (Chromstahl) · Abdeckung", (1.545, 2.055), (0, 1.705), (0.880, 0.910),
        herkunft=PLAN + ", S. 3", **kw)
    kw_f = dict(kw, herkunft=FOTO, geschaetzt=True)
    box("Wandablage (Chromstahl)", (0.10, 1.545), (0, 0.300), (0.880, 0.910), **kw_f)
    for i, x in enumerate((0.45, 1.15), start=1):
        box(f"Wandablage · Konsole {i}", (x, x + 0.03), (0, 0.25), (0.70, 0.880), farbe="chrom_dunkel",
            bereich=B, gruppe="BESTAND", material_text="Chromstahl", herkunft=FOTO, geschaetzt=True)
    box("Küchenkorpus mit Schubladen", (-0.80, -0.15), (0, 1.40), (0, 0.880), **kw_f)
    box("Küchenkorpus · Abdeckung", (-0.82, -0.13), (0, 1.42), (0.880, 0.910), **kw_f)
    box("Hängeschrank (Chromstahl)", (-1.40, -0.15), (0, 0.35), (1.40, 2.10), **kw_f)
    box("Tiefkühltruhe", (1.45, 2.55), (1.85, 2.50), (0, 0.85), farbe="weiss", bereich=B, gruppe="BESTAND",
        material_text="Gerät", herkunft=FOTO, geschaetzt=True)
    box("Stuhl · Sitz", (0.35, 0.80), (0.45, 0.90), (0.44, 0.48), farbe="schwarz", bereich=B,
        gruppe="BESTAND", material_text="Kunststoff", herkunft=FOTO, geschaetzt=True)
    box("Stuhl · Lehne", (0.35, 0.80), (0.86, 0.90), (0.48, 0.90), farbe="schwarz", bereich=B,
        gruppe="BESTAND", material_text="Kunststoff", herkunft=FOTO, geschaetzt=True)
    zylinder("Wanduhr", (1.60, 2.72), 0.17, (0.008, 0.06), achse="wand", bereich=B, gruppe="BESTAND",
             farbe="weiss", material_text="Uhr")


# --- Mikrowellenplatz: Raum und Bestand -------------------------------------
def mikrowellenplatz():
    B = "Mikrowellenplatz"
    ox = OX_MIKRO
    kw_r = dict(bereich=B, gruppe="RAUM", herkunft=FOTO, geschaetzt=True)
    box("Mikrowellenplatz · Boden", (ox - 0.2, ox + 2.9), (0, 2.6), (-0.02, 0), klasse="IfcSlab",
        farbe="boden_mikro", material_text="Bodenbelag", **kw_r)
    box("Mikrowellenplatz · Betonwand", (ox - 0.2, ox + 2.9), (-0.20, 0), (0, WAND_MIKRO), klasse="IfcWall",
        farbe="beton", material_text="Sichtbeton", **kw_r)
    box("Mikrowellenplatz · Wandscheibe links", (ox - 0.2, ox), (0, 1.10), (0, WAND_MIKRO), klasse="IfcWall",
        farbe="beton", material_text="Sichtbeton", **kw_r)
    box("Mikrowellenplatz · Pfeiler", (ox + 1.55, ox + 1.95), (0, 0.40), (0, WAND_MIKRO), klasse="IfcColumn",
        farbe="beton", material_text="Sichtbeton", **kw_r)
    box("Mikrowellenplatz · Decke", (ox - 0.2, ox + 2.9), (-0.20, 2.6), (DECKE_MIKRO, DECKE_MIKRO + 0.05),
        klasse="IfcSlab", farbe="decke", bereich=B, gruppe="DECKE", herkunft=FOTO, geschaetzt=True,
        material_text="Akustikdecke")
    kw = dict(bereich=B, gruppe="BESTAND", herkunft=FOTO, geschaetzt=True)
    box("Wasserspender", (ox + 2.05, ox + 2.38), (0.02, 0.42), (0, 1.42), farbe="weiss", material_text="Gerät", **kw)
    box("Wasserspender · Kopf", (ox + 2.04, ox + 2.39), (0.01, 0.43), (1.42, 1.48), farbe="schwarz",
        material_text="Gerät", **kw)
    box("Wasserspender · Zapfnische", (ox + 2.12, ox + 2.31), (0.40, 0.425), (1.05, 1.32), farbe="silber",
        material_text="Gerät", **kw)
    box("Wasserspender · Front unten", (ox + 2.12, ox + 2.31), (0.40, 0.425), (0.08, 0.95), farbe="schwarz",
        material_text="Gerät", **kw)
    zylinder("Abfalleimer", (ox + 1.32, 0.35), 0.15, (0, 0.46), farbe="weiss", material_text="Metall",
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
        el = f.create_entity(ob["klasse"], GlobalId=guid(ob.name), Name=ob.name,
                             ObjectPlacement=platz, Representation=darstellung)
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
        elemente.append(el)
        eintraege.append({"guid": el.GlobalId, "name": ob.name, "floor": ob["gruppe"],
                          "type": ob["klasse"], "estimated": bool(ob["geschaetzt"])})
    f.createIfcRelContainedInSpatialStructure(guid("contained"), None, None, None, elemente, geschoss)
    pfad_ifc.parent.mkdir(parents=True, exist_ok=True)
    f.header.file_name.name = "Regale-Kantine.ifc"
    f.header.file_name.organization = ("stayingclean",)
    f.header.file_name.author = ("stayingclean",)
    f.header.file_name.preprocessor_version = "IfcOpenShell " + ifcopenshell.version
    f.header.file_name.originating_system = "Blender, kantine-src/modell.py"
    f.header.file_name.authorization = "Modell aus Ausführungsplan und Fotos, Raum geschätzt"
    f.header.file_name.time_stamp = "2026-12-08T12:00:00"
    f.write(str(pfad_ifc))
    pfad_json.write_text(json.dumps(eintraege, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"IFC geschrieben: {len(eintraege)} Bauteile -> {pfad_ifc}")


# --- Vorschaubilder (nur zum Prüfen, werden nicht veröffentlicht) -----------
def rendern(ordner):
    import mathutils
    ordner = Path(ordner)
    ordner.mkdir(parents=True, exist_ok=True)
    szene = bpy.context.scene
    szene.render.engine = "BLENDER_WORKBENCH"
    szene.display.shading.color_type = "MATERIAL"
    szene.display.shading.show_shadows = True
    szene.display.shading.show_cavity = True
    szene.display.shading.show_object_outline = True
    szene.render.resolution_x, szene.render.resolution_y = 1400, 1000
    for ob in bpy.data.objects:
        if ob.get("gruppe") == "DECKE":
            ob.hide_render = True
    cam = bpy.data.objects.new("Kamera", bpy.data.cameras.new("Kamera"))
    bpy.context.collection.objects.link(cam)
    szene.camera = cam
    cam.data.lens = 28
    ansichten = {
        "theke": ((-0.6, -4.6, 2.3), (1.4, -0.6, 1.4)),
        "eingang": ((4.0, -3.6, 2.2), (1.9, -0.8, 1.5)),
        "mikro": ((OX_MIKRO + 0.2, -3.2, 1.6), (OX_MIKRO + 0.8, -0.2, 1.0)),
        "uebersicht": ((-1.5, -7.5, 5.5), (3.5, -0.8, 1.0)),
    }
    for name, (pos, ziel) in ansichten.items():
        cam.location = pos
        richtung = mathutils.Vector(ziel) - mathutils.Vector(pos)
        cam.rotation_euler = richtung.to_track_quat("-Z", "Y").to_euler()
        szene.render.filepath = str(ordner / f"{name}.png")
        bpy.ops.render.render(write_still=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    szene_bauen()
    ifc_schreiben(ZIEL / "model.ifc", ZIEL / "elements.json")
    SZENE_JSON.write_text(json.dumps(SZENE, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Szene geschrieben: {len(SZENE['teile'])} Teile, {len(SZENE['faecher'])} Fächer -> {SZENE_JSON}")
    if "--blend" in argv:
        bpy.ops.wm.save_as_mainfile(filepath=argv[argv.index("--blend") + 1])
    if "--render" in argv:
        rendern(argv[argv.index("--render") + 1])


main()
