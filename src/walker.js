// Marche à la première personne filmée caméra au poing : inertie, foulée, tremblement 1/f, collisions, mode promenade.
import * as THREE from 'three/webgpu';
import { L, World, heightAt, maskAt, waterAt, U } from './core.js';
const lerp = (a, b, k) => a + (b - a) * k, damp = (a, b, l, dt) => lerp(a, b, 1 - Math.exp(-l * dt)), wrapA = a => Math.atan2(Math.sin(a), Math.cos(a));
const vn = (t, s) => { const h = i => { const x = Math.sin((i + s * 57.31) * 127.1) * 43758.5453; return (x - Math.floor(x)) * 2 - 1; }; const i = Math.floor(t), f = t - i, u = f * f * f * (f * (f * 6 - 15) + 10); return h(i) * (1 - u) + h(i + 1) * u; };
const pink = (t, s) => vn(t * .35, s) * .55 + vn(t * .9, s + 1) * .28 + vn(t * 2.3, s + 2) * .13 + vn(t * 5.7, s + 3) * .045 + vn(t * 9.1, s + 4) * .022;
const CALM = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
export class Walker {
  constructor(cam, dom) {
    this.cam = cam; this.pos = new THREE.Vector3(...[World.layout.start[0], 0, World.layout.start[1]]); this.yaw = 0; this.pitch = -.03; this.sy = 0; this.sp = -.03; this.vel = new THREE.Vector2(); this.yawV = 0; this.phase = 0; this.keys = new Set(); this.eye = 1.62; this.auto = false; this.onStep = null; this.y = heightAt(this.pos.x, this.pos.z); this.bobA = 0; this.roll = 0; this.colliders = []; this.idle = 0; this.wrapped = [0, 0]; this.land = 0; this.crouch = 0;
    const P = World.layout.path; this.path = P; this.pathAt = x => { const f = ((x / L * P.length) % P.length + P.length) % P.length, i = Math.floor(f), a = P[i], b = P[(i + 1) % P.length]; return lerp(a[1], b[1], f - i); };
    this.yaw = this.sy = this.heading(this.pos.x);
    const map = { ArrowUp: 'f', ArrowDown: 'b', ArrowLeft: 'l', ArrowRight: 'r', KeyW: 'f', KeyZ: 'f', KeyS: 'b', KeyA: 'sl', KeyQ: 'sl', KeyD: 'sr', ShiftLeft: 'run', ShiftRight: 'run', KeyX: 'cr' };
    addEventListener('keydown', e => { if (e.metaKey || e.ctrlKey || e.altKey) { this.keys.clear(); return; } if (document.querySelector('dialog[open]')) return; const k = map[e.code]; if (k) { this.keys.add(k); this.auto = false; this.intro = undefined; this.idle = 0; if (e.code.startsWith('Arrow')) e.preventDefault(); } });
    addEventListener('keyup', e => { if (e.code.startsWith('Meta')) this.keys.clear(); const k = map[e.code]; if (k) this.keys.delete(k); }); addEventListener('blur', () => this.keys.clear());
    let drag = null; const look = (dx, dy) => { const s = .0021; this.yaw += dx * s; this.pitch = Math.max(-1.35, Math.min(1.35, this.pitch - dy * s)); this.idle = 0; };
    dom.addEventListener('pointerdown', e => { if (e.pointerType === 'mouse') { drag = [e.clientX, e.clientY, e.pointerId]; try { dom.requestPointerLock?.()?.catch?.(() => { }); } catch (_) { } } else if (!this.touch && e.clientX < innerWidth * .4) { this.touch = { id: e.pointerId, x: e.clientX, y: e.clientY }; this.auto = false; this.intro = undefined; } else if (!drag) drag = [e.clientX, e.clientY, e.pointerId]; });
    addEventListener('pointermove', e => { if (document.pointerLockElement === dom) look(e.movementX, e.movementY); else if (this.touch && e.pointerId === this.touch.id) this.tm = [Math.max(-1, Math.min(1, (e.clientX - this.touch.x) / 60)), Math.max(-1, Math.min(1, (this.touch.y - e.clientY) / 60))]; else if (drag && e.pointerId === drag[2]) { look((e.clientX - drag[0]) * 1.6, (e.clientY - drag[1]) * 1.6); drag[0] = e.clientX; drag[1] = e.clientY; } });
    for (const ev of ['pointerup', 'pointercancel']) addEventListener(ev, e => { if (this.touch && e.pointerId === this.touch.id) { this.touch = null; this.tm = null; } if (drag && e.pointerId === drag[2]) drag = null; });
  }
  heading(x) { return Math.atan2(this.pathAt(x + 3) - this.pathAt(x - 1), 4); } // yaw : 0 = +X, sens vers +Z
  place(x, z, yaw, pitch = 0) { this.pos.x = x; this.pos.z = z; this.yaw = this.sy = yaw; this.pitch = this.sp = pitch; this.y = heightAt(x, z); }
  setColliders(list) { this.grid = new Map(); for (const c of list) { const i = Math.floor(c.x / 4), j = Math.floor(c.z / 4); for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) { const k = ((i + a + 40) % 40) * 40 + (j + b + 40) % 40; (this.grid.get(k) || this.grid.set(k, []).get(k)).push(c); } } }
  update(dt, t) {
    const K = this.keys; let f = (K.has('f') ? 1 : 0) - (K.has('b') ? .75 : 0), s = (K.has('sr') ? 1 : 0) - (K.has('sl') ? 1 : 0), turn = (K.has('r') ? 1 : 0) - (K.has('l') ? 1 : 0);
    if (this.tm) { s += this.tm[0]; f += this.tm[1]; }
    let sp = K.has('run') ? 2.9 : 1.42; this.idle += dt;
    this.yawV = damp(this.yawV, turn * 1.05, 5, dt); this.yaw += this.yawV * dt;
    if (this.auto) { // promenade cinématique le long du chemin
      sp = .95 + .18 * Math.sin(t * .13); f = 1; const tx = this.pos.x + 4.2, tz = this.pathAt(tx) + .35 * Math.sin(t * .21); const want = Math.atan2(tz - this.pos.z, 4.2) + .24 * pink(t * .22, 31) + (this.dev = (this.dev || 0) * Math.exp(-.22 * dt)); this.yaw += wrapA(want - this.yaw) * (1 - Math.exp(-.75 * dt)); this.pitch = damp(this.pitch, .03 + .13 * pink(t * .16, 41), .5, dt);
      if (this.intro !== undefined) { // ouverture : la caméra quitte la canopée, trouve le chemin, puis se met en marche
        this.intro += dt; const q = Math.min(1, Math.max(0, (this.intro - 4.5) / 6.5)), j = q * q * q * (q * (q * 6 - 15) + 10); this.pitch = .82 * (1 - j) + .02 * j + .02 * pink(t * .3, 41); sp *= Math.min(1, Math.max(0, (this.intro - 9) / 4)); f = sp > .02 ? 1 : 0; if (this.intro > 14) this.intro = undefined;
      }
    }
    const m = Math.hypot(f, s) || 1, c = Math.cos(this.yaw), n = Math.sin(this.yaw), kk = Math.max(1, m);
    const wade = heightAt(this.pos.x, this.pos.z) < -.04 ? .62 : 1; const slope = heightAt(this.pos.x + c * .4, this.pos.z + n * .4) - heightAt(this.pos.x, this.pos.z); sp *= wade * Math.max(.55, 1 - Math.max(0, slope * f) * .9);
    const tx = (c * f - n * s) / kk * sp, tz = (n * f + c * s) / kk * sp; const a = (f || s) ? 4.2 : 5.5; this.vel.x = damp(this.vel.x, tx, a, dt); this.vel.y = damp(this.vel.y, tz, a, dt);
    this.pos.x += this.vel.x * dt; this.pos.z += this.vel.y * dt;
    if (this.grid) for (let it = 0; it < 2; it++) { const g = this.grid.get(Math.floor(((this.pos.x % L) + L) % L / 4) * 40 + Math.floor(((this.pos.z % L) + L) % L / 4)); if (g) for (const o of g) { let dx = this.pos.x - o.x, dz = this.pos.z - o.z; dx -= Math.round(dx / L) * L; dz -= Math.round(dz / L) * L; const d = Math.hypot(dx, dz), r = o.r + .28; if (d < r && d > 1e-4) { const nx = dx / d, nz = dz / d, vn = this.vel.x * nx + this.vel.y * nz; this.pos.x += nx * (r - d); this.pos.z += nz * (r - d); if (vn < 0) { this.vel.x -= vn * nx; this.vel.y -= vn * nz; } } } }
    this.wrapped[0] = this.wrapped[1] = 0; for (const [ax, i] of [['x', 0], ['z', 1]]) { if (this.pos[ax] < 0) { this.pos[ax] += L; this.wrapped[i] = L; } else if (this.pos[ax] >= L) { this.pos[ax] -= L; this.wrapped[i] = -L; } }
    if (this.auto && this.intro === undefined && this.vel.length() < .4 * sp) { this.bloc = (this.bloc || 0) + dt; if (this.bloc > .9) { this.bloc = -5; this.cote = -(this.cote || 1); this.dev = 1.9 * this.cote; } } else if (this.bloc) this.bloc += this.bloc < 0 ? dt : -Math.min(dt, this.bloc);
    const v = this.vel.length(), gait = .92 + .62 * v, amp = Math.min(1, v / 1.3); this.bobA = damp(this.bobA, v > .12 ? amp : 0, 4, dt); const p0 = this.phase; if (v > .1) this.phase += gait * dt * 1.0; // cycles de pas
    if (Math.floor(this.phase) !== Math.floor(p0) && v > .15) { this.side = -(this.side || 1); const x = this.pos.x, z = this.pos.z; const surf = heightAt(x, z) < -.02 || waterAt(x, z) * U.puddle.value > .025 ? 'eau' : maskAt(x, z, 0) > .5 ? 'boue' : maskAt(x, z, 1) > .72 ? 'mousse' : Math.random() < .06 ? 'bois' : 'litiere'; this.onStep && this.onStep(surf, Math.min(1, .45 + v * .25), this.side); this.land = 1; }
    this.land *= Math.exp(-9 * dt);
    this.y = damp(this.y, Math.max(heightAt(this.pos.x, this.pos.z), -.32), 7, dt); this.crouch = damp(this.crouch, K.has('cr') ? 1 : 0, 4, dt);
    // l'opérateur suit la direction avec un léger retard
    this.sy += wrapA(this.yaw - this.sy) * (1 - Math.exp(-11 * dt)); this.sp = damp(this.sp, this.pitch, 11, dt);
    const ph = this.phase * Math.PI * 2, b = this.bobA * (CALM ? .15 : 1), hy = pink(t * .8, 1) * .011 * (1 + b * .8), hp = pink(t * .8, 11) * .010 * (1 + b * .8), hr = pink(t * .6, 21) * .009;
    const bobY = (-Math.cos(ph) * .021 + Math.cos(ph * 2 + .6) * .005) * b - this.land * .006 * b, bobX = Math.sin(ph / 2) * .020 * b; const breathe = Math.sin(t * 1.55) * .0032;
    this.roll = damp(this.roll, this.yawV * .012 + Math.sin(ph / 2 + .4) * .0050 * b, 6, dt);
    const Y = this.sy + hy + Math.sin(ph / 2) * .0032 * b, Pp = this.sp + hp + Math.sin(ph + .9) * .0036 * b;
    const cy = Math.cos(Y), sy = Math.sin(Y), cp = Math.cos(Pp), sN = Math.sin(this.sy), cN = Math.cos(this.sy);
    this.cam.position.set(this.pos.x - sN * bobX + pink(t * .7, 61) * .008, this.y + lerp(this.eye, .55, this.crouch) + bobY + breathe + pink(t * .7, 71) * .008, this.pos.z + cN * bobX);
    this.cam.up.set(0, 1, 0); this.cam.lookAt(this.cam.position.x + cy * cp, this.cam.position.y + Math.sin(Pp), this.cam.position.z + sy * cp); this.cam.rotateZ(-this.roll + hr); this.cam.updateMatrixWorld(true); this.speed = v;
  }
}
