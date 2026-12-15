"""Prüft das erzeugte IFC gegen den Zuschnitt und auf Durchdringungen.

Liest `docs/kantine/ifc/model.ifc` (nicht die Blender-Szene) und meldet:

1. Teile: Anzahl je Teilnummer, Masse der Geometrie gegen `zuschnitt.json`
   (L × B × Dicke), Material (IfcRelAssociatesMaterial) und Pset.
2. Durchdringungen: jedes Paar von Bauteilen, das sich um mehr als 0,5 mm
   durchdringt. Berührung zählt nicht.

Abweichungen werden gemeldet, nicht korrigiert. Aufruf (Blender wegen
IfcOpenShell aus der Erweiterung Bonsai, nie mit --factory-startup):

    blender -b --python kantine-src/pruefen.py
"""

import json
import sys
from itertools import combinations
from pathlib import Path

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as util

ROOT = Path(__file__).resolve().parent.parent
IFC = ROOT / "docs" / "kantine" / "ifc" / "model.ifc"
ZUSCHNITT = json.loads((ROOT / "kantine-src" / "zuschnitt.json").read_text(encoding="utf-8"))["teile"]
TOLERANZ = 0.0005

# Teile, deren Geometrie bewusst vom Zuschnitt abweicht: modelliert ist der
# sichtbare Teil in der lichten Öffnung, die Feder steckt in der Nut.
LICHT = {"R1-05": (1732, 587), "R3-10": (731, 662), "R3-11": (293, 662)}

f = ifcopenshell.open(str(IFC))
einst = ifcopenshell.geom.settings()
einst.set("use-world-coords", True)
fehler = []


def masse(el):
    form = ifcopenshell.geom.create_shape(einst, el)
    v = form.geometry.verts
    ach = [v[i::3] for i in range(3)]
    return sorted((round((max(a) - min(a)) * 1000, 1) for a in ach), reverse=True)


print(f"IFC: {IFC.name}, {len(f.by_type('IfcProduct'))} Produkte")
print("\n1. Teile gegen Zuschnitt (Abschnitt 6)")
gefunden = {}
for el in f.by_type("IfcFurniture"):
    ps = util.get_psets(el).get("Pset_RegaleKantine")
    if ps:
        gefunden.setdefault(ps["Teilnummer"], []).append((el, ps))
for nr in sorted(set(ZUSCHNITT) | set(gefunden)):
    z = ZUSCHNITT.get(nr)
    liste = gefunden.get(nr, [])
    if z is None or len(liste) != 1:
        fehler.append(f"{nr}: {len(liste)} Bauteile im IFC, {'nicht ' if z is None else ''}in der Tabelle")
        continue
    el, ps = liste[0]
    mdf = z["platte"].startswith("MDF")
    dicke = 15 if mdf else 19
    soll = sorted((*LICHT.get(nr, (z["l"], z["b"])), dicke), reverse=True)
    ist = masse(el)
    mat = util.get_material(el)
    mat_name = mat.Name if mat else "—"
    soll_mat = "MDF 15" if mdf else "Buche massiv 19"
    pruef = [
        (all(abs(a - b) <= 0.15 for a, b in zip(ist, soll)), f"Geometrie {ist} statt {soll}"),
        (mat_name == soll_mat, f"Material {mat_name} statt {soll_mat}"),
        (ps["Zuschnittmass"] == f"{z['l']} × {z['b']}", f"Zuschnittmass {ps['Zuschnittmass']}"),
        (ps["Platte"] == z["platte"], f"Platte {ps['Platte']}"),
        ((ps["Plattenposition_X"], ps["Plattenposition_Y"]) == (z["x"], z["y"]), "Plattenposition"),
        (ps.get("Faserrichtung", "") == ("" if mdf else ps.get("Faserrichtung")), "Faserrichtung bei MDF"),
    ]
    probleme = [text for ok, text in pruef if not ok]
    zusatz = f" (sichtbar in der lichten Öffnung, Zuschnitt {z['l']} × {z['b']})" if nr in LICHT else ""
    status = "OK " if not probleme else "ABW"
    print(f"  {status} {nr} {el.Name}: {' × '.join(f'{m:g}' for m in ist)}, {mat_name}, "
          f"{ps['Faserrichtung'] or '–'}, {ps['Verbindung']}{zusatz}")
    fehler += [f"{nr}: {p}" for p in probleme]
print(f"  {sum(len(v) for v in gefunden.values())} Teile im IFC, {len(ZUSCHNITT)} in der Tabelle")

alte = [m.Name for m in f.by_type("IfcMaterial") if any(w in m.Name.lower() for w in ("eiche", "birke", "3-schicht"))]
alte += [el.Name for el in f.by_type("IfcProduct")
         if any(w in str(util.get_psets(el)).lower() for w in ("eiche", "birke", "3-schicht", "mdf 19"))]
if alte:
    fehler.append(f"Alte Materialangaben: {alte}")

print("\n2. Durchdringungen (mehr als 0,5 mm)")
baum = ifcopenshell.geom.tree()
it = ifcopenshell.geom.iterator(einst, f, include=f.by_type("IfcProduct"))
if it.initialize():
    while True:
        baum.add_element(it.get())
        if not it.next():
            break
elemente = [e for e in f.by_type("IfcProduct") if e.Representation]
treffer = baum.clash_intersection_many(elemente, elemente, tolerance=TOLERANZ, check_all=True)
paare = set()
for c in treffer:
    a, b = c.a.get_argument(0), c.b.get_argument(0)
    if a == b:
        continue
    ea, eb = f.by_guid(a), f.by_guid(b)
    paar = tuple(sorted((ea.Name, eb.Name)))
    if paar not in paare:
        paare.add(paar)
        print(f"  {paar[0]}  ↔  {paar[1]}  (Tiefe {abs(c.distance) * 1000:.1f} mm)")
if not paare:
    print("  keine")
fehler += [f"Durchdringung: {a} ↔ {b}" for a, b in sorted(paare)]

print("\nErgebnis:", "keine Abweichungen" if not fehler else f"{len(fehler)} Abweichungen")
for x in fehler:
    print("  -", x)
sys.exit(1 if fehler else 0)
