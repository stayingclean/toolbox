import {IfcImporter} from '@thatopen/fragments';
import fs from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
// Aufruf: node convert.mjs [altbau|kantine/ifc]  (Standard: altbau)
const ziel=process.argv[2]||'altbau';
if(!['altbau','kantine/ifc'].includes(ziel))throw Error('Unbekanntes Modell: '+ziel);
const importer=new IfcImporter();
importer.wasm={path:fileURLToPath(new URL('./node_modules/web-ifc/',import.meta.url)),absolute:true};
importer.replaceStoreyElevation=false;importer.replaceSiteElevation=false;
const path=new URL(`../docs/${ziel}/`,import.meta.url);
const data=await importer.process({bytes:new Uint8Array(await fs.readFile(new URL('model.ifc',path)))});
await fs.writeFile(new URL('model.frag',path),data);
console.log('Fragments exported',data.length);
