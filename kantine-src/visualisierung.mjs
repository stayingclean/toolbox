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

// Holz: Maserung läuft entlang u (Längsrichtung des Bretts). `lamellen`:
// Breite der verleimten Lamellen in Metern (Massivholzplatte), sonst 0.
function holzTextur(basis, hell, dunkel, seed, meter = 1.2, lamellen = 0) {
  return textur(512, meter, (ctx, px) => {
    const rnd = zufall(seed);
    ctx.fillStyle = basis; ctx.fillRect(0, 0, px, px);
    if (lamellen) {               // Lamellen quer zur Faser leicht verschieden im Ton
      const b = lamellen / meter * px;
      for (let y = 0; y < px; y += b) {
        const c = new THREE.Color(basis); c.offsetHSL((rnd() - 0.5) * 0.012, (rnd() - 0.5) * 0.06, (rnd() - 0.5) * 0.07);
        ctx.fillStyle = '#' + c.getHexString(); ctx.fillRect(0, y, px, b);
        ctx.fillStyle = 'rgba(120,90,55,0.10)'; ctx.fillRect(0, y, px, 1);
      }
    }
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
    // Markstrahlen (bei Buche fein und dunkler): kurze Flecken
    for (let i = 0; i < 160; i++) {
      ctx.globalAlpha = 0.08 + rnd() * 0.10; ctx.fillStyle = rnd() < 0.6 ? dunkel : hell;
      ctx.fillRect(rnd() * px, rnd() * px, 2 + rnd() * 6, 1 + rnd() * 1.2);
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

// Porphyrplatten: Reihen verschiedener Höhe, Platten verschiedener Länge,
// rotbraun bis grau, helle Fugen (Fotos Thekenbereich).
function porphyrTextur() {
  return textur(1024, 2.4, (ctx, px) => {
    const rnd = zufall(21), m = px / 2.4, fuge = 0.012 * m;
    const toene = ['#8b5a49', '#7c4c3e', '#946452', '#6f4a40', '#a06c58', '#85605a', '#7a5a52', '#996049'];
    ctx.fillStyle = '#a8998c'; ctx.fillRect(0, 0, px, px);
    const reihen = [0.40, 0.30, 0.35, 0.40, 0.30, 0.35, 0.30];   // Summe 2,4 m
    let y = 0;
    for (const h of reihen) {
      let x = -rnd() * 0.3 * m;
      while (x < px) {
        const l = (0.30 + rnd() * 0.35) * m;
        const c = new THREE.Color(toene[Math.floor(rnd() * toene.length)]); c.offsetHSL(0, 0, (rnd() - 0.5) * 0.06);
        ctx.fillStyle = '#' + c.getHexString();
        ctx.fillRect(x + fuge / 2, y + fuge / 2, l - fuge, h * m - fuge);
        if (x + l > px) {          // nahtlos: Überhang links wiederholen
          ctx.fillRect(x + fuge / 2 - px, y + fuge / 2, l - fuge, h * m - fuge);
        }
        x += l;
      }
      y += h * m;
    }
    for (let i = 0; i < 2500; i++) {   // Körnung des Steins
      ctx.fillStyle = `rgba(${rnd() < 0.5 ? '40,25,20' : '200,180,170'},${0.08 + rnd() * 0.12})`;
      ctx.fillRect(rnd() * px, rnd() * px, 1 + rnd() * 3, 1 + rnd() * 3);
    }
    rauschen(ctx, px, 12, rnd);
  });
}

function rasterTextur() {
  return textur(256, 0.6, (ctx, px) => {
    ctx.fillStyle = '#efefed'; ctx.fillRect(0, 0, px, px);
    ctx.fillStyle = '#c9c9c5'; ctx.fillRect(0, 0, px, 2); ctx.fillRect(0, 0, 2, px);
    rauschen(ctx, px, 6, zufall(13));
  });
}

// Holzkassettendecke: dunkle Felder zwischen helleren Rippen.
function kassettenTextur() {
  return textur(512, 1.2, (ctx, px) => {
    const rnd = zufall(17);
    ctx.fillStyle = '#3e2a1d'; ctx.fillRect(0, 0, px, px);
    for (const [x, y] of [[0, 0], [px / 2, 0], [0, px / 2], [px / 2, px / 2]]) {
      ctx.fillStyle = '#5c3d28'; ctx.fillRect(x + 10, y + 10, px / 2 - 20, px / 2 - 20);
      for (let i = 0; i < 40; i++) {
        ctx.fillStyle = `rgba(30,18,10,${0.1 + rnd() * 0.15})`;
        ctx.fillRect(x + 10, y + 10 + rnd() * (px / 2 - 20), px / 2 - 20, 1 + rnd() * 2);
      }
    }
    rauschen(ctx, px, 8, rnd);
  });
}

function putzTextur(farbe, seed) {
  return textur(256, 0.8, (ctx, px) => {
    ctx.fillStyle = farbe; ctx.fillRect(0, 0, px, px);
    rauschen(ctx, px, 14, zufall(seed), 2);
  });
}

// Sichtbeton mit senkrechter Bretterschalung und Ankerlöchern (Fotos
// Mikrowellenplatz): weiss gestrichen in den Nischen, roh im Gang.
function betonTextur(basis, brett, lunker, seed) {
  return textur(1024, 2.0, (ctx, px) => {
    const rnd = zufall(seed), m = px / 2.0;
    ctx.fillStyle = basis; ctx.fillRect(0, 0, px, px);
    let x = 0;
    while (x < px) {
      const b = (0.09 + rnd() * 0.05) * m;
      ctx.fillStyle = `rgba(${brett},${0.03 + rnd() * 0.06})`;
      ctx.fillRect(x, 0, b, px);
      ctx.fillStyle = `rgba(${brett},0.22)`; ctx.fillRect(x, 0, 1.5, px);
      x += b;
    }
    for (let i = 0; i < 220; i++) {           // Lunker
      ctx.fillStyle = `rgba(${lunker},${0.25 + rnd() * 0.45})`;
      ctx.beginPath(); ctx.arc(rnd() * px, rnd() * px, 0.6 + rnd() * 2.0, 0, Math.PI * 2); ctx.fill();
    }
    for (const ax of [0.3, 1.3]) for (const ay of [0.45, 1.45]) {   // Ankerlöcher
      ctx.fillStyle = 'rgba(175,172,165,0.95)'; ctx.beginPath(); ctx.arc(ax * m, ay * m, 0.012 * m, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = 'rgba(90,85,80,0.45)'; ctx.lineWidth = 2; ctx.stroke();
    }
    rauschen(ctx, px, 10, rnd, 2);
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
// Buche massiv, natur, durchgehende Lamellen, matt lackiert (#d9b98a).
const bucheMap = holzTextur('#d9b98a', '#e8cfa5', '#b38e60', 3, 1.2, 0.045);
const larcheMap = holzTextur('#b3743a', '#cc8d4f', '#7a4519', 9, 1.6);
const brushed = gebuerstetTextur();
const std = (o) => new THREE.MeshStandardMaterial(o);
const MATERIAL = {
  buche: std({map: bucheMap, roughness: 0.62}),
  // Chromstahl spiegelt vor allem die Umgebung: ohne höhere Intensität wirkt er grau.
  chrom: std({color: '#dfe2e5', metalness: 0.85, roughness: 0.3, roughnessMap: brushed, envMapIntensity: 3.2}),
  chrom_dunkel: std({color: '#a2a6ab', metalness: 0.8, roughness: 0.4, envMapIntensity: 2.6}),
  fliese: std({map: fliesenTextur({fliese: '#c9cbc8', fuge: '#f2f2ee', varianz: 0.025, seed: 2, meter: 0.175, fugeBreite: 5}), roughness: 0.22}),
  putz: std({map: putzTextur('#efede8', 4), roughness: 0.95}),
  boden_theke: std({map: porphyrTextur(), roughness: 0.6}),
  boden_kueche: std({map: fliesenTextur({fliese: '#9d9d99', fuge: '#7f7f7b', varianz: 0.04, seed: 19, meter: 0.30, fugeBreite: 4}), roughness: 0.5}),
  boden_mikro: std({map: putzTextur('#4a3027', 8), roughness: 0.28}),
  beton: std({map: betonTextur('#ebe9e3', '150,145,135', '80,75,70', 7), roughness: 0.9}),
  beton_roh: std({map: betonTextur('#8e8a83', '60,55,50', '40,38,35', 23), roughness: 0.95}),
  decke: std({color: '#f3f3f1', roughness: 0.95}),
  decke_raster: std({map: rasterTextur(), roughness: 0.95}),
  holz_decke: std({map: kassettenTextur(), roughness: 0.8}),
  holz: std({map: larcheMap, roughness: 0.6}),
  glas: new THREE.MeshPhysicalMaterial({color: '#cfe2e8', roughness: 0.05, transparent: true, opacity: 0.22, depthWrite: false}),
  glas_dunkel: std({color: '#151618', roughness: 0.08, metalness: 0.3}),
  schwarz: std({color: '#1d1e20', roughness: 0.4}),
  silber: std({color: '#c8cbcf', metalness: 0.6, roughness: 0.35, envMapIntensity: 2.2}),
  weiss: std({color: '#eeede9', roughness: 0.45}),
  grau: std({color: '#c9c9c6', roughness: 0.5}),
  gruen: std({color: '#3f6a54', roughness: 0.85}),
  signal: std({color: '#1d8c4c', emissive: '#0d4a26', roughness: 0.4}),
  lila: std({color: '#8e3a9c', roughness: 0.4}),
  limette: std({color: '#a9cc45', roughness: 0.4}),
  matte: std({color: '#323436', roughness: 1}),
  rohr: std({color: '#d24c1c', roughness: 0.45}),
  oberlicht: new THREE.MeshBasicMaterial({color: '#ffffff'}),
  leuchte: new THREE.MeshBasicMaterial({color: '#fffbea'}),
  blende: std({color: '#5f8fd0', roughness: 0.45}),
};
const HOLZ = new Set(['buche', 'holz']);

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
  } else if (teil.form === 'prisma') {
    // Grundriss (x, t) → Shape (x, -t), extrudiert nach oben; die Drehung
    // legt Shape-y auf -t und die Extrusion auf die Höhe (keine Spiegelung).
    const form = new THREE.Shape(teil.punkte.map(([x, t]) => new THREE.Vector2(x, -t)));
    const [z0, z1] = teil.z;
    const geo = new THREE.ExtrudeGeometry(form, {depth: z1 - z0, bevelEnabled: false, curveSegments: 1});
    geo.applyMatrix4(new THREE.Matrix4().makeBasis(new THREE.Vector3(1, 0, 0), new THREE.Vector3(0, 0, -1), new THREE.Vector3(0, 1, 0)));
    geo.translate(0, z0, 0);
    mesh = new THREE.Mesh(geo, mat);
  } else {
    const [a, b] = teil.z;
    mesh = new THREE.Mesh(new THREE.CylinderGeometry(teil.radius, teil.radius, b - a, 32), mat);
    if (teil.achse === 'z') mesh.position.set(teil.mitte[0], (a + b) / 2, teil.mitte[1]);
    else if (teil.achse === 'wand') { mesh.rotation.x = Math.PI / 2; mesh.position.set(teil.mitte[0], teil.mitte[1], (a + b) / 2); }
    else { mesh.rotation.z = Math.PI / 2; mesh.position.set((a + b) / 2, teil.mitte[1], teil.mitte[0]); }
  }
  mesh.name = teil.name;
  // Decken verschwinden, sobald die Kamera höher steht (sonst versperren sie
  // beim Blick von oben die Regale).
  if (teil.gruppe === 'DECKE') decken.push([mesh, teil.achse === 'x' ? teil.mitte[1] - teil.radius : teil.z[0]]);
  mesh.castShadow = teil.gruppe !== 'DECKE' && !['oberlicht', 'leuchte', 'glas'].includes(teil.farbe);
  mesh.receiveShadow = true;
  if (teil.gruppe === 'BESTAND') bestand.push(mesh);
  gruppen[bereichVon(teil.bereich)].add(mesh);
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
// Änderungen 15.12.2026: Strichbreite 150, Aussenecken R = Strichbreite,
// Unterbruch 480–720 über der Theke, Mittelstiel mittig auf 850 ab Wand
// (bei 150 also 775–925), Innenecken scharf.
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
const MX = szene.mikro_x;   // Mitte der Mikrowellennische (modell.py)
const ANSICHTEN = {
  theke: {
    licht: [[-1.0, 4.2, 4.5], [1.2, 1.0, 0.6]],
    voreinstellungen: {
      'Von vorne': [[1.2, 1.75, 4.5], [1.2, 1.5, 0.4]],
      'Thekenseite': [[-1.7, 1.75, 1.45], [1.2, 1.5, 0.4]],
      'Vom Eingang (Blende)': [[3.6, 1.7, 3.5], [1.95, 1.45, 0.85]],
      'Von oben': [[1.2, 4.6, 3.4], [1.2, 1.0, 0.9]],
    },
  },
  mikro: {
    licht: [[MX - 1.6, 4.4, 4.2], [MX, 1.0, 0.4]],
    voreinstellungen: {
      'Von vorne': [[MX, 1.35, 3.1], [MX, 1.05, 0.25]],
      'Schräg': [[MX - 1.4, 1.7, 2.6], [MX, 1.0, 0.25]],
      'Mit Wasserspender': [[MX + 1.3, 1.6, 3.0], [MX + 0.7, 1.0, 0.3]],
      'Nah: Mikrowellen': [[MX + 0.15, 1.25, 1.55], [MX, 1.15, 0.25]],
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
const PLAN_STRICH = 150;
const strich = $('#strichbreite');
function blendeAnzeigen() {
  const w = Number(strich.value) / 1000;
  const p = blendeBauen(w);
  const mm = v => Math.round(v * 1000).toLocaleString('de-CH');
  $('#strichbreite-wert').textContent = `${mm(w)} mm`;
  $('#teil-oben').textContent = `${mm(p.teilOben[0])} × ${mm(p.teilOben[1])} mm`;
  $('#teil-unten').textContent = `${mm(p.teilUnten[0])} × ${mm(p.teilUnten[1])} mm`;
  $('#plan-hinweis').hidden = Number(strich.value) === PLAN_STRICH;
  rendern();
}
strich.addEventListener('input', blendeAnzeigen);
$('#strich-plan').onclick = () => { strich.value = PLAN_STRICH; blendeAnzeigen(); };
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
