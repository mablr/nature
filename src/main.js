import * as THREE from 'three/webgpu';
import { U, T, L, World, loadWorld, setDevice, SUN_DIR, heightAt, waterAt } from './core.js';
import { shadowRT, SHADOW_N } from './shade.js';
import { Canopy } from './canopy.js';
import { Instancer } from './instances.js';
import { buildTerrain } from './terrain.js';
import { Riviere, loadRiviere, niveauEau, tumulte } from './riviere.js';
import { loadSkies, loadTextures, buildKinds } from './assets.js';
import { Frame } from './frame.js';
import { Weather, STATES } from './weather.js';
import { Walker } from './walker.js';
import { buildParticles } from './particles.js';

const P = new URLSearchParams(location.search), $ = id => document.getElementById(id), BASE = 'assets/';
const QUAL = { basse: { refl: .5, scale: .5, maxPx: 1.6e6, density: .6, lod: .72, texHi: 1024, texLo: 512 }, haute: { refl: .8, scale: .62, maxPx: 2.2e6, density: 1, lod: 1, texHi: 2048, texLo: 1024 }, ultra: { scale: .77, maxPx: 3.7e6, density: 1, lod: 1.35, texHi: 2048, texLo: 1024 } };
export const App = window.App = { ready: false };
const prog = (k, t) => { const e = $('bar'); if (e) { e.style.transform = `scaleX(${k})`; $('etape').textContent = t; } };

async function boot() {
  const canvas = $('vue');
  if (!navigator.gpu) throw new Error('nogpu');
  const ad = await navigator.gpu.requestAdapter({ powerPreference: 'high-performance' }); if (!ad) throw new Error('nogpu');
  const lim = ad.limits, req = {}; for (const k of ['maxSampledTexturesPerShaderStage', 'maxSamplersPerShaderStage', 'maxStorageBuffersPerShaderStage', 'maxStorageBuffersInVertexStage', 'maxStorageBufferBindingSize', 'maxBufferSize', 'maxColorAttachmentBytesPerSample', 'maxInterStageShaderVariables']) if (lim[k]) req[k] = lim[k];
  const q = { ...QUAL[P.get('q')] || QUAL[matchMedia('(pointer: coarse)').matches ? 'basse' : 'haute'] }; for (const k of ['scale', 'density', 'lod', 'texHi', 'texLo', 'canopy', 'canLod']) if (P.get(k)) q[k] = +P.get(k);
  const renderer = new THREE.WebGPURenderer({ canvas, antialias: false, alpha: false, depth: false, stencil: false, powerPreference: 'high-performance', requiredLimits: req });
  renderer.toneMapping = THREE.NoToneMapping; renderer.outputColorSpace = THREE.LinearSRGBColorSpace; renderer.info.autoReset = false; await renderer.init(); setDevice(renderer.backend.device);
  renderer.backend.device.addEventListener?.('uncapturederror', e => { (App.errors ||= []).push(e.error.message.slice(0, 1500)); });
  renderer.backend.device.lost.then(i => { App.perdu = true; App.fail = 'GPU perdu : ' + i.message; App.audio?.()?.suspend?.(); document.exitPointerLock?.(); document.body.classList.add('erreur'); $('erreurTxt').textContent = 'La carte graphique a interrompu l’affichage. Rechargez la page pour revenir en forêt.'; });
  App.renderer = renderer; prog(.05, 'Le relief');
  await loadWorld(BASE); await loadRiviere(BASE); prog(.12, 'Le ciel'); const skies = await loadSkies(BASE);
  let n = 0; await loadTextures(BASE, q, () => { n++; prog(.15 + .55 * n / 58, 'Écorces, mousses, feuilles mortes'); });
  const cam = new THREE.PerspectiveCamera(43, 16 / 9, U.near.value, U.far.value); cam.matrixAutoUpdate = true;
  const frame = App.frame = new Frame(renderer, cam); frame.scale = q.scale; frame.reflK = q.refl;
  const inst = App.inst = new Instancer(); prog(.72, 'Les arbres'); const A = App.assets = await buildKinds(BASE, inst, q);
  const S = inst.scenes, terrain = buildTerrain(S.main); const riviere = App.riviere = new Riviere(renderer, S.main); riviere.init(); const parts = App.parts = buildParticles(frame);
  const lm = A.M.feuille_hetre_a_L0; if (lm) parts.setLeaf(T.plantC, 0, [[lm.uvMin[0], lm.uvMin[1], lm.uvExt[0], lm.uvExt[1]]]);
  const fl = ['feuille_hetre_a', 'feuille_hetre_b', 'feuille_hetre_c', 'feuille_chene_a', 'feuille_chene_b'].map(n => A.M[n + '_L0']).filter(Boolean).map(m => [...m.uvMin, ...m.uvExt]); if (fl.length) riviere._dessineFeuilles(S.main, fl, 0);
  const walker = App.walker = new Walker(cam, canvas); walker.setColliders(A.colliders);
  const weather = App.weather = new Weather(skies, P.get('meteo') || 'brume'); if (P.get('meteo')) weather.auto = false;
  let audio = null; App.audio = () => audio; const audioP = P.has('muet') ? null : import('./audio.js').then(async m => { const a = new m.ForestAudio({ baseUrl: BASE + 'audio/' }); await a.load(() => { }); return a; }).catch(e => { console.warn('son', e.message); return null; });

  // --- taille
  const fit = () => { const W = +P.get('w') || innerWidth, H = +P.get('h') || innerHeight; let dpr = P.get('w') ? 1 : Math.min(devicePixelRatio || 1, 2); dpr = Math.min(dpr, Math.sqrt(q.maxPx / (W * H))); renderer.setPixelRatio(1); renderer.setSize(Math.round(W * dpr), Math.round(H * dpr), false); cam.aspect = W / H; cam.fov = cam.aspect < 1 ? 58 : 43; cam.updateProjectionMatrix(); frame.setSize(Math.round(W * dpr), Math.round(H * dpr)); }; App.fit = fit; fit(); addEventListener('resize', fit);

  // --- caméras d'ombre
  const mkSC = () => { const c = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1); c.matrixAutoUpdate = false; return c; }, sc = [mkSC()], R = [15], clearC = new THREE.Color(1, 1, 1);
  const rt = new THREE.Vector3(), up = new THREE.Vector3(), tmp = new THREE.Vector3(), cen = new THREE.Vector3(), fw = new THREE.Vector3();
  const placeShadow = i => {
    const s = SUN_DIR; rt.set(-s.z, 0, s.x).normalize(); up.crossVectors(s, rt).normalize(); cen.copy(cam.position).addScaledVector(fw, R[i] * .62); cen.y = 2;
    const tx = 2 * R[i] / SHADOW_N, a = Math.round(cen.dot(rt) / tx) * tx, b = Math.round(cen.dot(up) / tx) * tx, c = cen.dot(s); cen.copy(rt).multiplyScalar(a).addScaledVector(up, b).addScaledVector(s, c);
    const k = sc[i]; k.left = k.bottom = -R[i]; k.right = k.top = R[i]; k.near = 0; k.far = 190; k.position.copy(cen).addScaledVector(s, 105); k.matrix.makeBasis(rt, up, s).setPosition(k.position); k.matrixWorld.copy(k.matrix); k.matrixWorldInverse.copy(k.matrix).invert(); k.updateProjectionMatrix();
    U.shadowNear.value.multiplyMatrices(k.projectionMatrix, k.matrixWorldInverse); U.shadowTexel.value.setComponent(i, tx);
  };
  const fr = new THREE.Frustum(), M4 = new THREE.Matrix4(), setPl = (arr, m) => { fr.setFromProjectionMatrix(m, THREE.WebGPUCoordinateSystem); fr.planes.forEach((p, i) => arr.array[i].set(p.normal.x, p.normal.y, p.normal.z, p.constant)); };
  const rc = new THREE.PerspectiveCamera(); rc.matrixAutoUpdate = false; let reflOn = false, reflY = 0;
  const placeRefl = () => { // plan d'eau dominant devant la caméra
    let best = 1e9, y = null; for (let i = 0; i < 26; i++) for (let a = -4; a <= 4; a++) { const d = .8 + i * .75, an = walker.sy + a * .11, x = cam.position.x + Math.cos(an) * d, z = cam.position.z + Math.sin(an) * d, w = waterAt(x, z), h = heightAt(x, z); if (h < -.05) { const s = d + 1.5; if (s < best) { best = s; y = niveauEau(z); } } else if (w > .02) { const s = d * 1.1 + Math.abs(a) * .4; if (s < best) { best = s; y = h + w; } } }
    reflOn = y !== null; if (!reflOn) return; reflY += Math.sign(y - reflY) * Math.min(Math.abs(y - reflY), Math.abs(y - reflY) > .6 ? 9 : .02); U.reflY.value = reflY;
    M4.set(1, 0, 0, 0, 0, -1, 0, 2 * reflY, 0, 0, 1, 0, 0, 0, 0, 1); rc.projectionMatrix.copy(cam.projectionMatrix); rc.projectionMatrixInverse.copy(cam.projectionMatrixInverse); rc.matrixWorldInverse.copy(cam.matrixWorldInverse).multiply(M4); rc.matrixWorld.copy(rc.matrixWorldInverse).invert(); U.reflVP.value.multiplyMatrices(rc.projectionMatrix, rc.matrixWorldInverse);
  };
  // la caméra miroir inverse l'orientation : les matériaux de reflet sont double face
  rc.updateMatrixWorld = () => { };
  sc.forEach(c => { c.updateMatrixWorld = () => { }; });

  let time = +P.get('t0') || 0, fIdx = 0, focus = 6; const uf = frame.u;
  const au = [0, 0];   // position continue pour le son : pas de saut au bouclage
  const step = App.step = (dt) => {
    time += dt; fIdx++; U.timePrev.value = U.time.value; U.time.value = time; U.dt.value = dt; U.frame.value = fIdx; U.dscale.value = frame.rw / frame.ow; U.pxK.value = Math.min(2.5, Math.max(.6, 720 / frame.rh * Math.tan(cam.fov * Math.PI / 360) / .394 * .62));
    weather.update(dt, time); if (!App.frozen) walker.update(dt, time); if (walker.wrapped[0] || walker.wrapped[1]) { frame.shiftWorld(-walker.wrapped[0], -walker.wrapped[1]); if (!App.frozen) { au[0] -= walker.wrapped[0]; au[1] -= walker.wrapped[1]; } }
    cam.updateMatrixWorld(); U.prevCamPos.value.copy(U.camPos.value); U.camPos.value.copy(cam.position); cam.getWorldDirection(fw); U.camFwd.value.set(fw.x, 0, fw.z).normalize(); U.player.value.set(cam.position.x, 0, cam.position.z, walker.speed || 0);
    frame.beginCamera(); setPl(inst.planes, U.viewProj.value); placeShadow(0); placeRefl(); if (reflOn) setPl(inst.planesR, U.reflVP.value); else inst.planesR.array[0].set(0, 0, 0, -1e9);
    U.reflOn.value = reflOn ? 1 : 0; terrain.update(cam.position); parts.update();
    // optique
    const c = weather.cur; let hit = 9; for (let d = .6; d < 14; d += .3) { if (heightAt(cam.position.x + fw.x * d, cam.position.z + fw.z * d) > cam.position.y + fw.y * d) { hit = d; break; } } focus += (1 / (1 / focus + (1 / Math.min(hit, 7.5) - 1 / focus) * (1 - Math.exp(-2.6 * dt))) - focus); uf.focus.value = focus; uf.aperture.value = c.ap; uf.keyC.value = c.key; uf.warm.value = c.warm; uf.sat.value = c.sat; uf.noir.value = c.noir; uf.adapt.value = 1 - Math.exp(-1.25 * dt); uf.shutter.value = Math.min(.8, (1 / 105) / Math.max(dt, 1 / 120)); uf.lensWet.value += ((c.rain > .3 ? c.rain : 0) - uf.lensWet.value) * (1 - Math.exp(-dt * (c.rain > .3 ? .08 : .05))); 
    riviere.dansLeau = heightAt(cam.position.x, cam.position.z) < niveauEau(cam.position.z) - .02; riviere.update(cam, dt, c.rain);
    renderer.info.reset(); inst.update(renderer);
    if (U.shadowOn.value > .5) { renderer.setClearColor(clearC, 1); renderer.setRenderTarget(shadowRT[0]); renderer.render(S.sn, sc[0]); }
    if (reflOn) { const f = U.fogTint.value, s = U.sh.array[0], s1 = U.sh.array[1]; renderer.setClearColor(new THREE.Color((s.x * .28 + s1.x * .2) * .8, (s.y * .28 + s1.y * .2) * .8, (s.z * .28 + s1.z * .2) * .8), 1); renderer.setRenderTarget(frame.refl); renderer.render(S.rf, rc); }
    frame.renderMain(S.main); frame.post(parts.scene);
    if (audio?.update) { const p = cam.position, s = nearestStream(p); audio.update(dt, { pos: [p.x + au[0], p.y, p.z + au[1]], forward: fw.toArray(), up: [0, 1, 0], speed: walker.speed || 0, weather: { rain: c.rain, wind: Math.min(1, c.wind), gust: gustCPU(p.x + au[0], p.z + au[1]), storm: c.storm, fog: Math.min(1, c.fog / .016), sun: Math.min(1, c.sun / 18), wet: Math.min(1, c.wet), drip: c.drip }, stream: { pos: [s[0] + au[0], 0, s[2] + au[1]], force: .55 + .75 * tumulte(s[2]) + .35 * c.rain }, time }); }
  };
  const gustCPU = (x, z) => { const g = U.gustT.value, w = U.windDir.value, a = Math.sin((x - w.x * g) * .105 + (z - w.y * g) * .061) * .5 + .5, b = Math.sin((x - w.x * g * 1.35) * .27 - (z - w.y * g * 1.35) * .19) * .5 + .5; return Math.min(1, U.wind.value * (a * .8 + b * .4)); };
  const nearestStream = p => { let bd = 1e9, r = [0, 0, 0]; for (const [x, z] of World.layout.stream) { let dx = x - p.x, dz = z - p.z; dx -= Math.round(dx / L) * L; dz -= Math.round(dz / L) * L; const d = dx * dx + dz * dz; if (d < bd) { bd = d; r = [p.x + dx, 0, p.z + dz]; } } return r; };
  weather.onThunder = (d, p) => audio?.thunder(d); walker.onStep = (s, i, side) => audio?.footstep(s, i, side);
  App.look = (x, z, yaw, pitch = 0, y) => { App.frozen = true; cam.position.set(x, y === undefined ? heightAt(x, z) + 1.62 : y, z); cam.up.set(0, 1, 0); cam.lookAt(x + Math.cos(yaw) * Math.cos(pitch), cam.position.y + Math.sin(pitch), z + Math.sin(yaw) * Math.cos(pitch)); walker.sy = yaw; frame.prevVP = null; frame.reset = 2; };
  App.canopyRT = Canopy.rt; App.stats = () => inst.stats(renderer); App.U = U; App.World = World; App.heightAt = heightAt; App.STATES = STATES; App.walker = walker;

  // --- préchauffage derrière le noir
  prog(.88, 'La lumière'); if (!P.has('test')) { const keep = weather.name; for (const s of ['eclaircie', 'orage', keep]) { weather.snap(s); step(1 / 30); await new Promise(r => setTimeout(r)); } weather.hold = 0; frame.reset = 3; }
  prog(1, 'Prête'); App.ready = true; document.body.classList.add('prete'); if (P.has('test')) { frame.out = new THREE.RenderTarget(frame.ow, frame.oh, { depthBuffer: false }); return; }

  // --- boucle à 30 i/s maximum, cadence vidéo, résolution adaptative
  let last = 0, run = false, slow = 0, fast = 0, wait = 900; const fps = +P.get('fps') || 30;
  const loop = t => { if (App.perdu) return; requestAnimationFrame(loop); if (!run || document.hidden) return; const e = t - last; if (e < 1000 / fps - 4) return; last = t; const dt = Math.min(e / 1000, .1); step(dt); if (e > 400) return;
    if (e > 1236 / fps) { slow++; fast = Math.max(0, fast - 150); } else { fast++; slow = Math.max(0, slow - .3); }   // 41,2 ms : au-dessus de 40,0 (écrans 50 et 75 Hz), sous 41,67 (120 Hz)
    if (slow > 24 && frame.scale > .42) { frame.scale = Math.max(.42, frame.scale * .9); frame.setSize(frame.ow, frame.oh); slow = fast = 0; wait = Math.min(14400, wait * 2); }
    else if (slow > 40 && U.lodScale.value > .55) { U.lodScale.value *= .88; slow = fast = 0; wait = Math.min(14400, wait * 2); }
    else if (fast > wait && U.lodScale.value < 1) { U.lodScale.value = Math.min(1, U.lodScale.value / .88); fast = 0; }
    else if (fast > wait && frame.scale < q.scale) { frame.scale = Math.min(q.scale, frame.scale / .9); frame.setSize(frame.ow, frame.oh); fast = 0; }
  };
  requestAnimationFrame(loop);
  const start = async () => { if (run || App.perdu) return; run = true; if (matchMedia('(pointer: fine)').matches) try { canvas.requestPointerLock?.()?.catch?.(() => { }); } catch (_) { }
    const AC = window.AudioContext || window.webkitAudioContext, ctx0 = P.has('muet') || !AC ? null : new AC({ latencyHint: 'balanced' }); ctx0?.resume?.()?.catch?.(() => { });   // créé dans le geste : Safari le laisserait muet sinon
    document.body.classList.add('dedans'); $('seuil').inert = true; canvas.focus(); uf.fade.value = 0; const t0 = performance.now(), f = () => { const k = Math.min(1, Math.max(0, performance.now() - t0 - 1600) / 5200); uf.fade.value = k * k * (3 - 2 * k); if (k < 1) requestAnimationFrame(f); }; f(); walker.auto = true; walker.intro = 0; audio = await audioP; if (!audio) ctx0?.close(); else { audio.setVolume(App.muted ? 0 : 1); try { await audio.start(ctx0); } catch (e) { console.warn('son', e.message); } } };
  $('entrer').addEventListener('click', start); $('entrer').disabled = false; $('entrer').focus();
  const names = ['brume', 'eclaircie', 'couvert', 'pluie', 'orage', 'rayons'];
  addEventListener('keydown', e => { if (!run) { if ((e.code === 'Enter' || e.code === 'Space') && !e.target.closest?.('button,a,dialog')) { e.preventDefault(); start(); } return; } if (e.repeat || e.metaKey || e.ctrlKey || e.altKey || App.perdu) return; const l = e.key?.length === 1 && e.key < '\x80' ? e.key.toLowerCase() : e.code.replace('Key', '').toLowerCase(), d = /^(Digit|Numpad)([1-6])$/.exec(e.code); if (d) { weather.auto = false; weather.go(names[+d[2] - 1], 14); } if (/^(Digit|Numpad)0$/.test(e.code)) weather.auto = true; if (l === 'c') walker.auto = !walker.auto; if (l === 'f') { document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen?.().catch(() => { }); } if (l === 'm') { App.muted = !App.muted; audio?.setVolume(App.muted ? 0 : 1); } if (l === 'h') document.body.classList.toggle('aide'); });
  for (const ev of ['pointerdown', 'keydown']) addEventListener(ev, () => { if (!document.hidden && !App.perdu) audio?.resume?.(); });
  document.addEventListener('pointerlockchange', () => document.body.classList.toggle('prise', document.pointerLockElement === canvas));
  document.addEventListener('visibilitychange', () => { if (document.hidden) audio?.suspend?.(); else if (!App.perdu) audio?.resume?.(); });
}
boot().catch(e => { console.error(e); App.fail = String(e.stack || e); document.body.classList.add('erreur'); $('erreurTxt').textContent = e.message === 'nogpu' ? 'Cette forêt a besoin de WebGPU. Ouvrez-la dans Chrome, Edge ou Safari 26 sur un ordinateur récent (Mac Apple Silicon idéalement).' : 'La forêt n’a pas pu se charger : ' + e.message; });
