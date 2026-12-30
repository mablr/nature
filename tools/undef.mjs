import fs from 'fs'; import * as THREE from 'three'; import * as TSL from 'three/tsl';
const names = new Set(Object.keys(TSL));
for (const f of fs.readdirSync('src')) { const s = fs.readFileSync('src/' + f, 'utf8').replace(/\/\/.*$/gm, '').replace(/\/\*[\s\S]*?\*\//g, '');
  const local = new Set(); for (const m of s.matchAll(/import\s*\{([^}]*)\}/g)) m[1].split(',').forEach(x => local.add(x.trim().split(' as ').pop()));
  for (const m of s.matchAll(/\b(?:const|let|function|class)\s+([^=;(]*)/g)) (m[1].match(/[A-Za-z_$][\w$]*/g) || []).forEach(x => local.add(x));
  for (const m of s.matchAll(/,\s*([A-Za-z_$][\w$]*)\s*=[^=>]/g)) local.add(m[1]);
  const used = new Set(); for (const m of s.matchAll(/(?<![.\w$'"`#-])([A-Za-z_$][\w$]*)\s*\(/g)) used.add(m[1]);
  const ex = new Set(['if','for','while','switch','return','function','catch','super','await','typeof','mk']);
  const bad = [...used].filter(x => !local.has(x) && !ex.has(x) && (names.has(x) || !(x in globalThis))); if (bad.length) console.log(f, bad.join(' ')); }
