// Baut docs/kantine/visualisierung.js aus visualisierung.mjs und szene.json.
// Aufruf: npm ci && npm run build (in kantine-src/). szene.json schreibt modell.py.
import {build} from 'esbuild';
import fs from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
const ziel = new URL('../docs/kantine/', import.meta.url);
await build({
  entryPoints: [fileURLToPath(new URL('./visualisierung.mjs', import.meta.url))],
  bundle: true, format: 'esm', minify: true, target: 'es2022',
  outfile: fileURLToPath(new URL('visualisierung.js', ziel)),
  legalComments: 'linked',
});
// three.js ist mitgeliefert (CLAUDE.md: nie vom CDN), die Lizenz liegt daneben.
await fs.copyFile(new URL('./node_modules/three/LICENSE', import.meta.url), new URL('LICENSE-three.txt', ziel));
console.log('docs/kantine/visualisierung.js gebaut');
