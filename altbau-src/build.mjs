import {build} from 'esbuild';
import fs from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
const dest=new URL('../docs/altbau/',import.meta.url);
await build({entryPoints:[fileURLToPath(new URL('./main.mjs',import.meta.url))],bundle:true,format:'esm',minify:true,outfile:fileURLToPath(new URL('viewer.js',dest)),legalComments:'linked'});
await fs.copyFile(new URL('./node_modules/@thatopen/fragments/dist/Worker/worker.mjs',import.meta.url),new URL('vendor/worker.mjs',dest));
const html=(await fs.readFile(new URL('./viewer.html',import.meta.url),'utf8')).trimEnd()+'\n';
await fs.writeFile(new URL('index.html',dest),html);
await fs.writeFile(new URL('../altbau-viewer.html',import.meta.url),html);

// docs/kantine/ifc/ benutzt denselben Viewer (../../altbau/viewer.js) mit eigenem Modell.
// Die Seite entsteht aus viewer.html; jede Ersetzung muss genau einmal greifen,
// sonst bricht der Build ab, statt still eine Altbau-Zeile stehen zu lassen.
const kantine=JSON.parse(await fs.readFile(new URL('./kantine.json',import.meta.url),'utf8'));
let page=html;
for(const[alt,neu]of kantine.ersetzen){const n=page.split(alt).length-1;if(n!==1)throw Error(`kantine.json: «${alt}» kommt ${n}-mal vor, erwartet genau einmal`);page=page.replace(alt,()=>neu);}
page=page.replace('</body>',()=>`<script type="application/json" id="viewer-config">${JSON.stringify(kantine.config)}</script></body>`);
await fs.writeFile(new URL('../docs/kantine/ifc/index.html',import.meta.url),page);
