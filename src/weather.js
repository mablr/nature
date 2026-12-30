import * as THREE from 'three/webgpu';
import { U, T } from './core.js';
// sun = éclairement solaire (relatif à un ciel moyen de radiance 1) ; gain = luminosité du ciel
export const STATES = {
  brume:     { sky: 'mist',     gain: 1.00, sun: 0.0,  fog: .0070, low: .0092, rain: 0,   wet: .72, wind: .16, storm: 0, drip: .35, puddle: .75, key: 1.02, warm: -.22, sat: 1.0, ap: .9, noir: .16, dur: 75 },
  eclaircie: { sky: 'sunny',    gain: .95,  sun: 17,   fog: .0028, low: .0038, rain: 0,  wet: .80, wind: .22, storm: 0, drip: .7,  puddle: .85, key: 1.0,  warm: .10,  sat: 1.08, ap: 1.0, noir: .065, dur: 100 },
  couvert:   { sky: 'overcast', gain: 1.0,  sun: 0,    fog: .0023, low: .0022, rain: 0,  wet: .55, wind: .48, storm: 0, drip: .1,  puddle: .7,  key: 1.05, warm: -.1,  sat: 1.02, ap: 1.0, noir: .085, dur: 50 },
  pluie:     { sky: 'mist',     gain: .62,  sun: 0,    fog: .0054, low: .0043, rain: .6, wet: 1,   wind: .38, storm: 0, drip: 1,   puddle: 1,   key: .82,  warm: -.35, sat: .98, ap: .9, noir: .12, dur: 80 },
  orage:     { sky: 'storm',    gain: .34,  sun: 0,    fog: .0065, low: .0043, rain: 1,  wet: 1,   wind: 1.05, storm: 1, drip: 1,  puddle: 1.1, key: .62,  warm: -.45, sat: .90, ap: .9, noir: .075, dur: 75 },
  rayons:    { sky: 'sunny',    gain: .80,  sun: 21,   fog: .0073, low: .0106, rain: 0,  wet: 1,   wind: .14, storm: 0, drip: 1,   puddle: 1.1, key: .98,  warm: .15,  sat: 1.10, ap: 1.1, noir: .035, dur: 110 },
};
export const CYCLE = ['brume', 'eclaircie', 'couvert', 'pluie', 'orage', 'pluie', 'rayons'];
const CALM = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
const NUM = ['gain', 'sun', 'fog', 'low', 'rain', 'wet', 'wind', 'storm', 'drip', 'puddle', 'key', 'warm', 'sat', 'ap', 'noir'];
export class Weather {
  constructor(skies, start = 'brume') { this.skies = skies; this.cur = { ...STATES[start] }; this.from = { ...this.cur }; this.name = start; this.t = 1; this.dur = 1; this.hold = 0; this.auto = true; this.i = Math.max(0, CYCLE.indexOf(start)); this.m0 = this.k0 = 0; this.skyC = null; this.skyA = this.skyB = STATES[start].sky; this.mix = 0; this.gA = this.gB = STATES[start].gain; this.flash = 0; this.nextFlash = 4; this.onThunder = null; this.gust = 0; this.apply(0, 0); }
  go(name, dur = 22) { // le mélange de ciels repart toujours de l'état visible : aucun saut, même en pleine transition
    const s = STATES[name].sky; this.from = { ...this.cur }; this.name = name; this.t = 0; this.dur = dur; this.hold = 0; this.skyC = null; this.k0 = 0;
    if (this.skyA === this.skyB) { this.mix = 0; this.skyB = s; }
    else if (s === this.skyA) { this.skyA = this.skyB; this.skyB = s; this.mix = 1 - this.mix; }
    else if (s !== this.skyB) this.skyC = s;
    this.m0 = this.mix;
  }
  next() { this.i = (this.i + 1) % CYCLE.length; this.go(CYCLE[this.i], 26); }
  snap(name) { this.go(name, .001); this.skyA = this.skyB = STATES[name].sky; this.skyC = null; this.mix = this.m0 = 0; this.update(.01, 0); this.update(.01, 0); }
  update(dt, time) {
    this.t = Math.min(1, this.t + dt / this.dur); const k = this.t * this.t * (3 - 2 * this.t), to = STATES[this.name];
    const wetter = to.rain > this.from.rain + .05, drier = to.rain < this.from.rain - .05, win = wetter ? { wind: [0, .5], rain: [.35, .85], wet: [.5, 1], puddle: [.6, 1], drip: [.6, 1], fog: [.4, 1] } : drier ? { rain: [0, .35], wind: [.1, .6], sun: [.55, 1], fog: [.2, .8], drip: [.3, 1], puddle: [.6, 1], wet: [.7, 1] } : {};
    for (const n of NUM) { const [a, b] = win[n] || [0, 1], q = Math.min(1, Math.max(0, (this.t - a) / (b - a))), s = this.t >= 1 ? 1 : q * q * (3 - 2 * q); this.cur[n] = this.from[n] + (to[n] - this.from[n]) * s; }
    // le sol sèche lentement mais se mouille vite ; la pluie arrive après le vent
    if (this.skyC) { const e = this.m0 > .5 ? 1 : 0, q = Math.min(1, k / .3); this.mix = this.m0 + (e - this.m0) * q; if (q >= 1) { if (e) this.skyA = this.skyB; this.skyB = this.skyC; this.skyC = null; this.m0 = this.mix = 0; this.k0 = k; } }
    else if (this.skyA !== this.skyB) { this.mix = this.m0 + (1 - this.m0) * (k - this.k0) / Math.max(1e-4, 1 - this.k0); if (this.t >= 1) { this.skyA = this.skyB; this.mix = this.m0 = 0; } }
    if (this.t >= 1 && this.auto) { this.hold += dt; if (this.hold > to.dur) this.next(); }
    if (this.cur.storm > .4) { this.nextFlash -= dt; if (this.nextFlash < 0) { this.nextFlash = 7 + Math.random() * 16; this.seq = [[0, 1], [.05, .25], [.11, .9], [.19, .15], [.27, .55], [.5, 0]]; this.seqT = 0; this.power = (.35 + Math.random() * .65) * this.cur.storm; const a = Math.random() * 6.28; U.flashDir.value.set(Math.cos(a) * .5, .8, Math.sin(a) * .5).normalize(); this.onThunder && this.onThunder(350 + (1 - this.power) * 3200, this.power); } }
    this.flash = 0; if (this.seq) { this.seqT += dt; for (let i = 0; i < this.seq.length - 1; i++) { const [a, x] = this.seq[i], [b, y] = this.seq[i + 1]; if (this.seqT >= a && this.seqT < b) this.flash = x + (y - x) * (this.seqT - a) / (b - a); } if (this.seqT > .5) this.seq = null; this.flash *= this.power * (CALM ? 1.2 : 7); }
    this.apply(dt, time);
  }
  apply(dt, time) {
    const c = this.cur, sA = this.skies[this.skyA], sB = this.skies[this.skyB], m = this.mix;
    U.fog.value = c.fog; U.fogLow.value = c.low; U.rain.value = Math.max(0, c.rain); U.wet.value = c.wet; U.drip.value = c.drip; U.puddle.value = c.puddle; U.flash.value = this.flash;
    U.windPrev.value = U.wind.value; U.wind.value = c.wind; U.gustP.value = U.gustT.value; U.gustT.value += dt * (1.6 + 5.2 * c.wind); U.hitP.value = U.hitT.value; U.hitT.value += dt * (U.rain.value * .32 + U.drip.value * .05 + .004);
    const cl = 1; U.cloud.value = c.sun < .1 ? 1.4 : .62 - .95 * Math.min(1, c.sun / 17);            // front d'ombre de nuage qui balaie le sous-bois
    U.sunColor.value.set(1.0, .86, .67).multiplyScalar(c.sun * cl); U.shadowOn.value = c.sun > .12 ? 1 : 0;
    if (sA && sB) { T.skyA.value = sA.tex; T.skyB.value = sB.tex; U.envMix.value = m; U.envGain.value.set(c.gain, c.gain); for (let i = 0; i < 9; i++) { const v = U.sh.array[i], a = sA.sh[i], b = sB.sh[i]; v.set((a[0] * (1 - m) + b[0] * m) * c.gain, (a[1] * (1 - m) + b[1] * m) * c.gain, (a[2] * (1 - m) + b[2] * m) * c.gain, 0); } }
    U.fogTint.value.set(1, 1, 1);
  }
}
