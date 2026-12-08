// Visualisierung der Kantinen-Regale: zwei Ansichten (Regal 1 + 2, Regal 3),
// Materialien nach den Fotos, Blende von Regal 2 mit verstellbarer Strichbreite.
//
// Die Masse kommen aus szene.json, die kantine-src/modell.py in Blender
// schreibt – hier steht keine zweite Kopie davon. Ausnahme: die Blende, die
// aus der Strichbreite neu gerechnet wird (blendeProfile unten, Masse aus
// dem Ausführungsplan S. 5).
//
// Koordinaten: three.js (x, y, z) = (x, Höhe, Tiefe ab Wand). Die Wand liegt
// bei z = 0, der Raum bei z > 0.
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import szene from './szene.json';

const $ = s => document.querySelector(s);
const ansicht = $('#ansicht');

// --- Zufall mit festem Startwert: gleiche Waren bei jedem Laden ----------
function zufall(seed) {
  return () => {
    seed = (seed + 0x6D2B79F5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// --- Texturen, auf Canvas gezeichnet (keine Bilddateien) ------------------
// Jede Textur bekommt ihre Grösse in Metern; die UVs der Quader sind in
// Metern angelegt, darum stimmt der Massstab auf jeder Fläche.
function textur(px, meter, zeichnen, farbig = true) {
  const c = document.createElement('canvas');
  c.width = c.height = px;
  zeichnen(c.getContext('2d'), px);
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(1 / meter, 1 / meter);
  t.anisotropy = 8;
  if (farbig) t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function rauschen(ctx, px, staerke, rnd, groesse = 1) {
  const bild = ctx.getImageData(0, 0, px, px), d = bild.data;
  for (let i = 0; i < d.length; i += 4) {
    const n = (rnd() - 0.5) * staerke;
    d[i] += n; d[i + 1] += n; d[i + 2] += n;
  }
  ctx.putImageData(bild, 0, 0);
  if (groesse > 1) { ctx.globalAlpha = 0.5; ctx.drawImage(ctx.canvas, 0, 0, px / groesse, px / groesse, 0, 0, px, px); ctx.globalAlpha = 1; }
}

// Eiche lackiert: Maserung läuft entlang u (Längsrichtung des Bretts).
function holzTextur(basis, hell, dunkel, seed, meter = 1.2) {
  return textur(512, meter, (ctx, px) => {
    const rnd = zufall(seed);
    ctx.fillStyle = basis; ctx.fillRect(0, 0, px, px);
    for (let i = 0; i < 230; i++) {
      const y = rnd() * px, h = 0.4 + rnd() * 2.2;
      ctx.strokeStyle = rnd() < 0.55 ? dunkel : hell;
      ctx.globalAlpha = 0.08 + rnd() * 0.22;
      ctx.lineWidth = h;
      ctx.beginPath();
      const welle = 2 + rnd() * 6, phase = rnd() * 6;
      for (let x = 0; x <= px; x += 16) {
        const yy = y + Math.sin(x / px * Math.PI * 2 * (1 + rnd() * 0.02) + phase) * welle;
        x ? ctx.lineTo(x, yy) : ctx.moveTo(x, yy);
      }
      ctx.stroke();
    }
    // Markstrahlen der Eiche: kurze helle Flecken
    for (let i = 0; i < 90; i++) {
      ctx.globalAlpha = 0.10 + rnd() * 0.12; ctx.fillStyle = hell;
      ctx.fillRect(rnd() * px, rnd() * px, 4 + rnd() * 18, 1 + rnd() * 1.5);
    }
    ctx.globalAlpha = 1;
    rauschen(ctx, px, 10, rnd);
  });
}

function fliesenTextur({fliese, fuge, basis, varianz, seed, meter, fugeBreite, rauschStaerke = 6}) {
  // `meter`: Kantenlänge einer Fliese. Die Textur trägt 4 × 4 Fliesen.
  return textur(512, meter * 4, (ctx, px) => {
    const rnd = zufall(seed), n = 4, f = px / n;
    ctx.fillStyle = fuge; ctx.fillRect(0, 0, px, px);
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
      const v = (rnd() - 0.5) * varianz;
      const c = new THREE.Color(fliese); c.offsetHSL(0, 0, v);
      if (basis) c.lerp(new THREE.Color(basis[Math.floor(rnd() * basis.length)]), 0.5);
      ctx.fillStyle = '#' + c.getHexString();
      const g = fugeBreite / 2;
      ctx.fillRect(i * f + g, j * f + g, f - 2 * g, f - 2 * g);
    }
    rauschen(ctx, px, rauschStaerke, rnd);
  });
}

function putzTextur(farbe, seed) {
  return textur(256, 0.8, (ctx, px) => {
    ctx.fillStyle = farbe; ctx.fillRect(0, 0, px, px);
    rauschen(ctx, px, 14, zufall(seed), 2);
  });
}

// Sichtbeton mit senkrechter Bretterschalung und Ankerlöchern (Foto Regal 3).
function betonTextur() {
  return textur(1024, 2.0, (ctx, px) => {
    const rnd = zufall(7), m = px / 2.0;
    ctx.fillStyle = '#d6cfc2'; ctx.fillRect(0, 0, px, px);
    let x = 0;
    while (x < px) {
      const b = (0.09 + rnd() * 0.06) * m;
      ctx.fillStyle = `rgba(${120 + rnd() * 40},${110 + rnd() * 40},${95 + rnd() * 30},${0.05 + rnd() * 0.07})`;
      ctx.fillRect(x, 0, b, px);
      ctx.fillStyle = 'rgba(90,80,70,0.18)'; ctx.fillRect(x, 0, 1.5, px);
      x += b;
    }
    for (let i = 0; i < 260; i++) {           // Lunker
      ctx.fillStyle = `rgba(70,62,55,${0.25 + rnd() * 0.4})`;
      ctx.beginPath(); ctx.arc(rnd() * px, rnd() * px, 0.6 + rnd() * 2.2, 0, Math.PI * 2); ctx.fill();
    }
    for (const ax of [0.25, 1.25]) for (const ay of [0.5, 1.5]) {   // Ankerlöcher
      ctx.fillStyle = 'rgba(150,145,138,0.9)'; ctx.beginPath(); ctx.arc(ax * m, ay * m, 0.012 * m, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = 'rgba(80,75,70,0.5)'; ctx.lineWidth = 2; ctx.stroke();
    }
    rauschen(ctx, px, 16, rnd, 2);
  });
}

function gebuerstetTextur() {
  return textur(256, 0.5, (ctx, px) => {
    const rnd = zufall(11);
    ctx.fillStyle = '#808080'; ctx.fillRect(0, 0, px, px);
    for (let i = 0; i < 400; i++) {
      ctx.fillStyle = `rgba(${rnd() < .5 ? 255 : 0},${rnd() < .5 ? 255 : 0},${rnd() < .5 ? 255 : 0},0.06)`;
      ctx.fillRect(0, rnd() * px, px, 1);
    }
  }, false);
}

// --- Materialien: Schlüssel wie `farbe` in modell.py ----------------------
const eicheMap = holzTextur('#c9a373', '#e2c595', '#8f6a3f', 3);
const birkeMap = holzTextur('#e6d2ad', '#f3e4c6', '#bfa47a', 5, 0.9);
const larcheMap = holzTextur('#a0662f', '#c08447', '#6b3e17', 9, 1.6);
const brushed = gebuerstetTextur();
const std = (o) => new THREE.MeshStandardMaterial(o);
const MATERIAL = {
  eiche: std({map: eicheMap, roughness: 0.55}),
  eiche_hell: std({map: eicheMap, color: '#fff6ea', roughness: 0.55}),
  auszug: std({map: birkeMap, roughness: 0.6}),
  chrom: std({color: '#d4d7da', metalness: 0.9, roughness: 0.32, roughnessMap: brushed}),
  chrom_dunkel: std({color: '#8b8f94', metalness: 0.8, roughness: 0.4}),
  fliese: std({map: fliesenTextur({fliese: '#cdcecb', fuge: '#f0f0ec', varianz: 0.03, seed: 2, meter: 0.15, fugeBreite: 6}), roughness: 0.25}),
  putz: std({map: putzTextur('#ece7de', 4), roughness: 0.95}),
  boden_theke: std({map: fliesenTextur({fliese: '#8a5a43', fuge: '#4c3a30', basis: ['#7b4a35', '#93624a', '#86543c', '#9b6b50'], varianz: 0.05, seed: 6, meter: 0.30, fugeBreite: 5, rauschStaerke: 14}), roughness: 0.7}),
  boden_mikro: std({map: putzTextur('#5a3c2b', 8), roughness: 0.32}),
  beton: std({map: betonTextur(), roughness: 0.9}),
  decke: std({color: '#f3f3f1', roughness: 0.95}),
  holz: std({map: larcheMap, roughness: 0.6}),
  glas: new THREE.MeshPhysicalMaterial({color: '#cfe2e8', roughness: 0.05, transparent: true, opacity: 0.22, depthWrite: false}),
  glas_dunkel: std({color: '#151618', roughness: 0.08, metalness: 0.3}),
  schwarz: std({color: '#1d1e20', roughness: 0.4}),
  silber: std({color: '#c3c6ca', metalness: 0.6, roughness: 0.35}),
  weiss: std({color: '#eeede9', roughness: 0.45}),
  gruen: std({color: '#3f6a54', roughness: 0.85}),
  blende: std({color: '#4d80c3', roughness: 0.45}),
};
const HOLZ = new Set(['eiche', 'eiche_hell', 'auszug', 'holz']);

// Quader mit UVs in Metern; bei Holz läuft die Maserung entlang der längsten Kante.
function quaderGeometrie(w, h, d, holz, rnd) {
  const g = new THREE.BoxGeometry(w, h, d), uv = g.attributes.uv;
  const masse = {x: w, y: h, z: d}, laengste = ['x', 'y', 'z'].sort((a, b) => masse[b] - masse[a])[0];
  // BoxGeometry: Flächen ±x (u=z, v=y), ±y (u=x, v=z), ±z (u=x, v=y), je 4 Ecken.
  const achsen = [['z', 'y'], ['z', 'y'], ['x', 'z'], ['x', 'z'], ['x', 'y'], ['x', 'y']];
  for (let f = 0; f < 6; f++) {
    const [ua, va] = achsen[f], tausch = holz && va === laengste;
    const ox = rnd ? rnd() * 3 : 0, oy = rnd ? rnd() * 3 : 0;
    for (let i = f * 4; i < f * 4 + 4; i++) {
      const u = uv.getX(i) * masse[ua], v = uv.getY(i) * masse[va];
      tausch ? uv.setXY(i, v + ox, u + oy) : uv.setXY(i, u + ox, v + oy);
    }
  }
  return g;
}

// --- Szene ----------------------------------------------------------------
const renderer = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true});
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
ansicht.append(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color('#e9e6e1');
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.35;
scene.add(new THREE.HemisphereLight('#fff8ee', '#8a7a6a', 0.35));
const sonne = new THREE.DirectionalLight('#fff4e6', 2.6);
sonne.castShadow = true;
sonne.shadow.mapSize.set(2048, 2048);
sonne.shadow.bias = -0.0004;
sonne.shadow.normalBias = 0.02;
Object.assign(sonne.shadow.camera, {left: -3.5, right: 3.5, top: 3.5, bottom: -3.5, near: 0.5, far: 14});
scene.add(sonne, sonne.target);

const camera = new THREE.PerspectiveCamera(45, 1, 0.05, 60);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.minDistance = 0.6;
controls.maxDistance = 7.5;
controls.maxPolarAngle = Math.PI * 0.53;
controls.minAzimuthAngle = -1.4;
controls.maxAzimuthAngle = 1.4;

const BEREICHE = {theke: 'Thekenbereich', mikro: 'Mikrowellenplatz'};
const gruppen = {theke: new THREE.Group(), mikro: new THREE.Group()};
const bestand = [], waren = [], decken = [];
scene.add(gruppen.theke, gruppen.mikro);
const bereichVon = name => name === BEREICHE.theke ? 'theke' : 'mikro';

for (const teil of szene.teile) {
  const mat = MATERIAL[teil.farbe] ?? MATERIAL.weiss;
  let mesh;
  if (teil.form === 'quader') {
    const [x0, x1] = teil.x, [t0, t1] = teil.t, [z0, z1] = teil.z;
    const holz = HOLZ.has(teil.farbe);
    mesh = new THREE.Mesh(quaderGeometrie(x1 - x0, z1 - z0, t1 - t0, holz, holz ? zufall(Math.round(x0 * 1e4 + z0 * 1e3)) : null), mat);
    mesh.position.set((x0 + x1) / 2, (z0 + z1) / 2, (t0 + t1) / 2);
  } else {
    const [a, b] = teil.z;
    mesh = new THREE.Mesh(new THREE.CylinderGeometry(teil.radius, teil.radius, b - a, 32), mat);
    if (teil.achse === 'z') mesh.position.set(teil.mitte[0], (a + b) / 2, teil.mitte[1]);
    else { mesh.rotation.x = Math.PI / 2; mesh.position.set(teil.mitte[0], teil.mitte[1], (a + b) / 2); }
  }
  mesh.name = teil.name;
  // Decken verschwinden, sobald die Kamera höher steht (sonst versperren sie
  // beim Blick von oben die Regale).
  if (teil.gruppe === 'DECKE') decken.push([mesh, teil.z[0]]);
  mesh.castShadow = !['RAUM', 'DECKE'].includes(teil.gruppe) || /Pfosten|Pfeiler|Wandscheibe/.test(teil.name);
  mesh.receiveShadow = true;
  if (teil.gruppe === 'BESTAND') bestand.push(mesh);
  gruppen[bereichVon(teil.bereich)].add(mesh);
}

// Deckenleuchten als helle Scheiben (Fotos): Stimmung, keine Lichtplanung.
for (const [bereich, y, punkte] of [['theke', 2.995, [[0.6, 1.4], [2.2, 1.4], [0.6, 2.8], [2.2, 2.8]]], ['mikro', 3.295, [[6.4, 1.0], [7.3, 1.0], [8.2, 1.0], [6.9, 2.1], [7.9, 2.1]]]]) {
  for (const [x, z] of punkte) {
    const l = new THREE.Mesh(new THREE.CircleGeometry(0.09, 32), new THREE.MeshBasicMaterial({color: '#fffdf4'}));
    l.rotation.x = Math.PI / 2; l.position.set(x, y, z);
    gruppen[bereich].add(l);
  }
}

// --- Waren in den Fächern -------------------------------------------------
const FARBEN = {
  suess: ['#5d3a7a', '#a8323a', '#d9b44a', '#35609a', '#c8743a', '#5a3a2a', '#4a7a52', '#efe8da', '#7a2a35', '#3d8aa8', '#e2d3b5'],
  hygiene: ['#f4f4f2', '#28507f', '#e2e4e6', '#3a7fb0', '#d6e3ec', '#b9bec3', '#223d62'],
  zigaretten: ['#b3262e', '#f2f0ea', '#262626', '#c49a3a', '#24578f', '#7a7a7a', '#e0dccf'],
};
const warenMat = {};
const warenMaterial = c => (warenMat[c] ??= std({color: c, roughness: 0.5}));
function ware(gruppe, geo, farbe, x, y, z) {
  const m = new THREE.Mesh(geo, warenMaterial(farbe));
  m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true;
  gruppe.add(m); waren.push(m);
}
let warenSeed = 1;
for (const f of szene.faecher) {
  const rnd = zufall(warenSeed++ * 977), g = gruppen[bereichVon(f.bereich)], farben = FARBEN[f.art];
  const [x0, x1] = f.x, [t0, t1] = f.t;
  if (f.art === 'zigaretten') {          // Päckchen stehend in Reihen im Auszug
    for (let x = x0 + 0.005; x + 0.056 < x1; x += 0.059)
      for (let t = t0 + 0.005; t + 0.024 < t1; t += 0.027) {
        const farbe = farben[Math.floor(rnd() * farben.length)];
        ware(g, new THREE.BoxGeometry(0.055, 0.086, 0.023), farbe, x + 0.0275, f.z + 0.043, t + 0.012);
      }
    continue;
  }
  // Längs der langen Fachkante aufreihen, quer dazu Tiefe nach Fach.
  const laengsX = (x1 - x0) >= (t1 - t0), lang = laengsX ? x1 - x0 : t1 - t0, quer = laengsX ? t1 - t0 : x1 - x0;
  let s = 0.012 + rnd() * 0.02;
  while (s < lang - 0.05) {
    const flasche = f.art === 'hygiene' && rnd() < 0.55;
    const breite = flasche ? 0.05 + rnd() * 0.025 : 0.05 + rnd() * 0.08;
    if (s + breite > lang - 0.01) break;
    const hoehe = Math.min(f.hoehe - 0.02, (flasche ? 0.11 + rnd() * 0.08 : 0.07 + rnd() * 0.1));
    const tiefe = flasche ? breite : quer * (0.45 + rnd() * 0.4);
    const mitteL = s + breite / 2, mitteQ = (laengsX ? quer - 0.01 - tiefe / 2 : quer / 2);
    const px = laengsX ? x0 + mitteL : x0 + mitteQ, pz = laengsX ? t0 + mitteQ : t0 + mitteL;
    const farbe = farben[Math.floor(rnd() * farben.length)];
    const geo = flasche ? new THREE.CylinderGeometry(breite / 2 * 0.85, breite / 2, hoehe, 20)
      : new THREE.BoxGeometry(laengsX ? breite : tiefe, hoehe, laengsX ? tiefe : breite);
    ware(g, geo, farbe, px, f.z + hoehe / 2, pz);
    s += breite + 0.006 + rnd() * 0.025;
  }
}

// --- Blende Regal 2 -------------------------------------------------------
// Ausführungsplan S. 5: Strichbreite 100, Aussenecken R = Strichbreite,
// Unterbruch 480–720 über der Theke, Mittelstiel mittig auf 850 ab Wand.
// Die Aussenmasse 1700 × 1180 folgen dem Regal und bleiben fest.
const THEKE = 0.910, OBEN = THEKE + 1.180, LAENGE = 1.700, MITTE = 0.850;
const BLENDE_X = 1.770 + 0.005 + 0.265, DICKE = 0.015;

export function blendeProfile(w) {
  const oben = new THREE.Shape();
  oben.moveTo(0, OBEN - 0.845);
  oben.lineTo(w, OBEN - 0.845);
  oben.lineTo(w, OBEN - w);
  oben.lineTo(MITTE - w / 2, OBEN - w);
  oben.lineTo(MITTE - w / 2, THEKE + 0.720);
  oben.lineTo(MITTE + w / 2, THEKE + 0.720);
  oben.lineTo(MITTE + w / 2, OBEN);
  oben.lineTo(w, OBEN);
  oben.absarc(w, OBEN - w, w, Math.PI / 2, Math.PI, false);
  oben.closePath();
  const unten = new THREE.Shape();
  unten.moveTo(MITTE - w / 2, THEKE);
  unten.lineTo(LAENGE - w, THEKE);
  unten.absarc(LAENGE - w, THEKE + w, w, -Math.PI / 2, 0, false);
  unten.lineTo(LAENGE, THEKE + 0.800);
  unten.lineTo(LAENGE - w, THEKE + 0.800);
  unten.lineTo(LAENGE - w, THEKE + w);
  unten.lineTo(MITTE + w / 2, THEKE + w);
  unten.lineTo(MITTE + w / 2, THEKE + 0.480);
  unten.lineTo(MITTE - w / 2, THEKE + 0.480);
  unten.closePath();
  return {oben, unten, teilOben: [MITTE + w / 2, 0.845], teilUnten: [LAENGE - (MITTE - w / 2), 0.800]};
}

// Profil liegt in (Tiefe ab Wand, Höhe); extrudiert wird in x, 2 mm gefast.
const UMLEGEN = new THREE.Matrix4().makeBasis(new THREE.Vector3(0, 0, 1), new THREE.Vector3(0, 1, 0), new THREE.Vector3(1, 0, 0));
const blende = new THREE.Group();
gruppen.theke.add(blende);
function blendeBauen(w) {
  for (const m of blende.children) m.geometry.dispose();
  blende.clear();
  const p = blendeProfile(w);
  for (const form of [p.oben, p.unten]) {
    const geo = new THREE.ExtrudeGeometry(form, {depth: DICKE - 0.004, bevelEnabled: true, bevelThickness: 0.002, bevelSize: 0.002, bevelSegments: 1, curveSegments: 24});
    geo.applyMatrix4(UMLEGEN);
    geo.translate(BLENDE_X + 0.002, 0, 0);
    const m = new THREE.Mesh(geo, MATERIAL.blende);
    m.castShadow = m.receiveShadow = true;
    blende.add(m);
  }
  MATERIAL.blende.side = THREE.DoubleSide;   // makeBasis spiegelt, darum beidseitig
  return p;
}

// --- Ansichten ------------------------------------------------------------
const ANSICHTEN = {
  theke: {
    licht: [[-1.0, 4.2, 4.5], [1.2, 1.0, 0.6]],
    voreinstellungen: {
      'Von vorne': [[1.15, 1.75, 4.1], [1.15, 1.45, 0.4]],
      'Vom Eingang (Blende)': [[3.55, 1.6, 2.7], [1.85, 1.45, 0.8]],
      'Thekenseite': [[-0.4, 1.65, 2.6], [1.6, 1.5, 0.6]],
      'Von oben': [[1.2, 4.6, 3.4], [1.2, 1.0, 0.9]],
    },
  },
  mikro: {
    licht: [[5.2, 4.4, 4.2], [6.8, 1.0, 0.4]],
    voreinstellungen: {
      'Von vorne': [[6.8, 1.35, 3.3], [6.8, 1.05, 0.25]],
      'Schräg': [[5.4, 1.7, 2.6], [6.8, 1.0, 0.25]],
      'Nah: Mikrowellen': [[6.95, 1.25, 1.55], [6.8, 1.15, 0.25]],
    },
  },
};
let aktiv = null;
const zuletzt = {};

function blickSetzen([pos, ziel]) {
  camera.position.set(...pos);
  controls.target.set(...ziel);
  controls.update();
  rendern();
}

function tabWechseln(name) {
  if (aktiv) zuletzt[aktiv] = [camera.position.toArray(), controls.target.toArray()];
  aktiv = name;
  for (const [k, g] of Object.entries(gruppen)) g.visible = k === name;
  for (const b of document.querySelectorAll('[role=tab]')) {
    const an = b.dataset.tab === name;
    b.setAttribute('aria-selected', String(an)); b.tabIndex = an ? 0 : -1;
  }
  for (const p of document.querySelectorAll('[data-nur]')) p.hidden = p.dataset.nur !== name;
  const a = ANSICHTEN[name];
  sonne.position.set(...a.licht[0]); sonne.target.position.set(...a.licht[1]);
  const leiste = $('#voreinstellungen');
  leiste.replaceChildren(...Object.entries(a.voreinstellungen).map(([titel, blick]) => {
    const b = document.createElement('button'); b.type = 'button'; b.textContent = titel;
    b.onclick = () => blickSetzen(blick);
    return b;
  }));
  blickSetzen(zuletzt[name] ?? Object.values(a.voreinstellungen)[0]);
  history.replaceState(null, '', '#' + (name === 'theke' ? 'regal-1-2' : 'regal-3'));
}

// --- Bedienung ------------------------------------------------------------
const strich = $('#strichbreite');
function blendeAnzeigen() {
  const w = Number(strich.value) / 1000;
  const p = blendeBauen(w);
  const mm = v => Math.round(v * 1000).toLocaleString('de-CH');
  $('#strichbreite-wert').textContent = `${mm(w)} mm`;
  $('#teil-oben').textContent = `${mm(p.teilOben[0])} × ${mm(p.teilOben[1])} mm`;
  $('#teil-unten').textContent = `${mm(p.teilUnten[0])} × ${mm(p.teilUnten[1])} mm`;
  $('#plan-hinweis').hidden = Number(strich.value) === 100;
  rendern();
}
strich.addEventListener('input', blendeAnzeigen);
$('#strich-plan').onclick = () => { strich.value = 100; blendeAnzeigen(); };
$('#blendenfarbe').addEventListener('input', e => { MATERIAL.blende.color.set(e.target.value); rendern(); });
$('#blende-zeigen').addEventListener('change', e => { blende.visible = e.target.checked; rendern(); });
$('#waren').addEventListener('change', e => { for (const m of waren) m.visible = e.target.checked; rendern(); });
$('#bestand').addEventListener('change', e => { for (const m of bestand) m.visible = e.target.checked; rendern(); });

const tabs = [...document.querySelectorAll('[role=tab]')];
for (const b of tabs) {
  b.onclick = () => tabWechseln(b.dataset.tab);
  b.onkeydown = e => {
    const i = tabs.indexOf(b), n = {ArrowRight: 1, ArrowLeft: -1}[e.key];
    if (!n) return;
    const z = tabs[(i + n + tabs.length) % tabs.length]; z.focus(); tabWechseln(z.dataset.tab);
  };
}

$('#bild').onclick = () => {
  renderer.render(scene, camera);
  renderer.domElement.toBlob(blob => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `Regale-Kantine-${aktiv === 'theke' ? 'Regal-1-2' : 'Regal-3'}.png`;
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  });
};

// Gerendert wird nur, wenn sich etwas ändert (Akku auf Mobilgeräten).
let bedarf = true;
function rendern() { bedarf = true; }
function groesse() {
  const w = ansicht.clientWidth, h = ansicht.clientHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h; camera.updateProjectionMatrix(); rendern();
}
new ResizeObserver(groesse).observe(ansicht);
controls.addEventListener('change', rendern);
renderer.setAnimationLoop(() => {
  controls.update();
  if (!bedarf) return;
  bedarf = false;
  for (const [m, unterkante] of decken) m.visible = camera.position.y < unterkante;
  renderer.render(scene, camera);
});

blendeAnzeigen();
tabWechseln(location.hash === '#regal-3' ? 'mikro' : 'theke');
groesse();
$('#laden').hidden = true;
window.visualisierung = {scene, camera, controls, renderer, blendeProfile, tabWechseln, get aktiv() { return aktiv; }};
