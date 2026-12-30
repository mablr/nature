// Forêt — moteur sonore. Web Audio pur, sans dépendance. Prises de son réelles : voir assets/CREDITS_son.md
// Lits stéréo croisés + monde ponctuel spatialisé (HRTF) + réverbération de forêt et de vallée synthétisées.
const LITS = ['calme', 'vent_feuillus', 'vent_coniferes', 'pluie_legere', 'pluie_forte', 'gouttes', 'ruisseau'];
const PLANCHES = ['pas', 'bois', 'oiseaux', 'faune', 'tonnerre'];
const rnd = (a = 1, b) => b === undefined ? Math.random() * a : a + Math.random() * (b - a);
const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x;
const pas = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x); };
const db = d => Math.pow(10, d / 20);
const N = 48, MONTE = new Float32Array(N), DESC = new Float32Array(N);
for (let i = 0; i < N; i++) { const a = i / (N - 1) * Math.PI / 2; MONTE[i] = Math.sin(a); DESC[i] = Math.cos(a); }

// Espèces : f(weather, activité) = passages par minute ; d = distance (m) ; h = hauteur dans l'arbre ; n = phrases par séquence ; p = pause entre phrases
const ESPECES = [
  { n: 'rougegorge', c: /^rougegorge_\d/, f: (m, a) => 2.3 * a + .25 * m.fog * (1 - m.storm), d: [12, 55], h: [2, 7], k: [2, 6], p: [2.5, 7], g: .75, rep: .5 },
  { n: 'rougegorge_tic', c: /^rougegorge_tic/, f: (m, a) => .5 * a, d: [8, 25], h: [1, 3], k: [1, 2], p: [3, 6], g: .4, rep: 0 },
  { n: 'troglodyte', c: /^troglodyte_\d/, f: (m, a) => .9 * a, d: [10, 40], h: [.5, 2.5], k: [1, 3], p: [5, 11], g: .85, rep: .35 },
  { n: 'troglodyte_tic', c: /^troglodyte_tic/, f: (m, a) => .45 * a, d: [7, 20], h: [.4, 1.5], k: [1, 1], p: [3, 6], g: .4, rep: 0 },
  { n: 'mesange', c: /^mesange/, f: (m, a) => 1.7 * a, d: [12, 50], h: [6, 18], k: [2, 5], p: [2, 6], g: .6, rep: .45 },
  { n: 'sittelle', c: /^sittelle/, f: (m, a) => .7 * a, d: [18, 65], h: [8, 20], k: [1, 3], p: [3, 8], g: .7, rep: .25 },
  { n: 'pinson', c: /^pinson_\d/, f: (m, a) => .35 * a * m.sun, d: [18, 60], h: [8, 18], k: [1, 4], p: [6, 11], g: .7, rep: .4 },
  { n: 'pinson_cri', c: /^pinson_cri/, f: (m, a) => .9 * a, d: [12, 45], h: [6, 20], k: [2, 6], p: [1.2, 4], g: .5, rep: .2 },
  { n: 'merle', c: /^merle_\d/, f: (m, a) => .3 * a * (.4 + m.drip), d: [22, 70], h: [6, 16], k: [2, 5], p: [3, 7], g: .75, rep: .3 },
  { n: 'merle_alarme', c: /^merle_alarme/, f: (m, a) => .35 * a, d: [10, 30], h: [.5, 3], k: [1, 2], p: [2, 5], g: .75, rep: 0, vol: 5 },
  { n: 'geai', c: /^geai/, f: (m, a) => .5 * a + .05, d: [25, 80], h: [8, 18], k: [1, 3], p: [1.5, 6], g: 1, rep: .35, vol: 4 },
  { n: 'pic_cri', c: /^pic_cri/, f: (m, a) => .45 * a, d: [20, 70], h: [8, 20], k: [1, 2], p: [4, 9], g: .7, rep: .2 },
  { n: 'pic_tambour', c: /^pic_tambour/, f: (m, a) => .22 * a, d: [35, 90], h: [10, 20], k: [1, 4], p: [7, 15], g: .9, rep: .4 },
  { n: 'picnoir', c: /^picnoir/, f: (m, a) => .22 * a + .04 * m.fog, d: [45, 90], h: [10, 22], k: [1, 2], p: [6, 14], g: 1.1, rep: .2, val: .5 },
  { n: 'ramier', c: /^ramier/, f: (m, a) => .3 * a, d: [30, 85], h: [12, 22], k: [1, 2], p: [5, 12], g: .75, rep: .3 },
  { n: 'corneille', c: /^corneille/, f: (m, a) => .3 * a + .06, d: [60, 90], h: [25, 40], k: [1, 3], p: [2, 6], g: 1, rep: .2, vol: 9, val: .4 },
  { n: 'corbeau', c: /^corbeau/, f: (m, a) => .25 * a + .16 * m.fog * (1 - m.storm), d: [55, 90], h: [30, 60], k: [1, 3], p: [3, 8], g: 1.15, rep: .2, vol: 11, val: .8 },
  { n: 'buse', c: /^buse/, f: (m, a) => .26 * a * m.sun, d: [60, 90], h: [45, 80], k: [1, 3], p: [5, 10], g: 1.2, rep: .15, vol: 8, val: .6 },
  { n: 'hulotte', c: /^hulotte_\d/, f: m => 1.1 * pas(.35, .85, m.fog) * (1 - m.sun) * (1 - .8 * m.rain) + .12 * m.storm, d: [55, 90], h: [8, 16], k: [1, 3], p: [9, 18], g: 1.15, rep: .55, val: .9, sombre: 1 },
  { n: 'hulotte_cri', c: /^hulotte_cri/, f: m => .3 * pas(.35, .85, m.fog) * (1 - m.sun) * (1 - .8 * m.rain), d: [45, 85], h: [8, 16], k: [1, 3], p: [3, 8], g: .9, rep: .3, val: .7, sombre: 1 },
  { n: 'cerf', c: /^cerf/, f: m => (.1 + .75 * m.fog) * (1 - .85 * m.storm) * (1 - .6 * m.rain) * (1 - .5 * m.sun), d: [130, 380], h: [1.2, 1.6], k: [1, 3], p: [7, 16], g: 1.8, rep: .5, val: 1, sombre: 1 },
];
const PAS = { // couches : [famille, gain, passe-bas]
  litiere: [['pas_feuilles', .85, 11000], ['pas_impact', .5, 700]], boue: [['pas_boue', .8, 7500], ['pas_impact', .55, 500]], eau: [['pas_eau', .85, 13000], ['pas_boue', .22, 3500], ['pas_impact', .22, 400]],
  bois: [['pas_bois', .6, 12000], ['pas_impact', .6, 900], ['pas_feuilles', .4, 8000]], mousse: [['pas_mousse', .6, 3800], ['pas_impact', .55, 420], ['pas_feuilles', .13, 4200]],
};

export class ForestAudio {
  constructor({ baseUrl = 'assets/audio/' } = {}) {
    this.base = baseUrl; this.brut = {}; this.buf = {}; this.idx = {}; this.ctx = null; this.vol = 1; this.pret = false; this.sacs = new Map(); this.voix = 0;
    this.pos = [0, 1.7, 0]; this.fwd = [0, 0, -1]; this.vit = 0; this.ruisseauPos = null; this.chanteurs = []; this.taches = []; this.effroi = 0; this.humeur = 1; this.humeurT = 25; this.avant = 0; this.apresPluie = 0; this.pluieLente = 0;
    this.m = { rain: 0, wind: .2, gust: .2, storm: 0, fog: .5, sun: .3, wet: .6, drip: .2 }; this.gRapide = .2; this.gLent = .2; this.gouttes = 0; this.arbres = []; this.familles();
  }

  async load(onProgress) {
    const f = [...LITS.map(l => 'lit_' + l), ...PLANCHES.map(p => 'sprite_' + p)]; let n = 0; const fin = () => onProgress?.(++n / (f.length + 1));
    const prend = async (u, t) => { for (let e = 0; e < 2; e++) try { const r = await fetch(this.base + u); if (r.ok) return await r[t](); if (r.status < 500) break; } catch { } console.warn('son absent :', u); return null; };
    await Promise.all([prend('sons.json', 'json').then(j => { this.idx = j || {}; fin(); }), ...f.map(k => prend(k + '.mp3', 'arrayBuffer').then(b => { if (b) this.brut[k] = b; fin(); }))]);
    this.familles();
    return this;
  }
  familles() { this.noms = Object.keys(this.idx); for (const e of ESPECES) e.l = this.noms.filter(x => e.c.test(x)); }

  // tirage sans remise : une prise ne revient jamais deux fois de suite
  tire(cle, liste) {
    if (typeof cle === 'string' && !liste) liste = this.noms.filter(x => x.startsWith(cle + '_')); if (!liste?.length) return null;
    let s = this.sacs.get(cle); if (!s) this.sacs.set(cle, s = { r: [], d: null });
    if (!s.r.length) { s.r = [...liste].sort(() => Math.random() - .5); if (s.r.length > 1 && s.r[s.r.length - 1] === s.d) s.r.unshift(s.r.pop()); }
    return s.d = s.r.pop();
  }

  async start(ctx0) {
    if (this.ctx) return this.resume();
    const C = globalThis.AudioContext || globalThis.webkitAudioContext; if (!C) return;
    const ctx = this.ctx = ctx0 || new C({ latencyHint: 'balanced' }); const rep = ctx.resume?.()?.catch?.(() => { });
    this.graphe(ctx);
    const dec = k => { const b = this.brut[k]; if (!b) return; delete this.brut[k]; return new Promise((ok, ko) => { const p = ctx.decodeAudioData(b, ok, ko); p?.catch?.(() => { }); }).then(a => { this.buf[k] = a; }, () => console.warn('son illisible :', k)); };
    const lits = Promise.all(LITS.map(l => dec('lit_' + l))), pl = Promise.all(PLANCHES.map(p => dec('sprite_' + p)));
    await Promise.race([rep, new Promise(r => setTimeout(r, 800))]);
    await lits;
    const t = ctx.currentTime + .05; this.maitre.gain.setValueCurveAtTime(MONTE.map(v => Math.max(1e-4, v * v * this.vol)), t, 4);
    this.fondu = t + 4; for (const l of Object.values(this.lits)) l.suite = t; this.pret = true; this.t0 = ctx.currentTime;
    this.horloge = setInterval(() => this.tic(), 200); this.tic();
    await pl; this.ouverture();
  }

  // ───────── graphe ─────────
  gain(v, vers) { const g = this.ctx.createGain(); g.gain.value = v; if (vers) g.connect(vers); return g; }
  filtre(type, f, q, vers, g) { const b = this.ctx.createBiquadFilter(); b.type = type; b.frequency.value = Math.min(f, this.ctx.sampleRate * .48); if (q !== undefined) b.Q.value = q; if (g !== undefined) b.gain.value = g; if (vers) b.connect(vers); return b; }
  hrtf(ref = 6, roll = 1, vers, modele = 'HRTF') { const p = this.ctx.createPanner(); p.panningModel = modele; p.distanceModel = 'inverse'; p.refDistance = ref; p.rolloffFactor = roll; p.maxDistance = 10000; if (vers) p.connect(vers); return p; }
  place(p, x, y, z, t = 0, tau = 0) { if (p.positionX) { const T = t || this.ctx.currentTime; if (tau) { p.positionX.setTargetAtTime(x, T, tau); p.positionY.setTargetAtTime(y, T, tau); p.positionZ.setTargetAtTime(z, T, tau); } else { p.positionX.setValueAtTime(x, T); p.positionY.setValueAtTime(y, T); p.positionZ.setValueAtTime(z, T); } } else p.setPosition(x, y, z); }

  graphe(ctx) {
    const comp = (s, k, r, a, rel) => { const c = ctx.createDynamicsCompressor(); c.threshold.value = s; c.knee.value = k; c.ratio.value = r; c.attack.value = a; c.release.value = rel; return c; };
    // master : somme → limiteur → coupure muette → sortie. Le compresseur doux ne touche pas au tonnerre, dont les graves restent intacts.
    this.maitre = this.gain(0, ctx.destination); this.sortie = this.maitre;
    const lim = comp(-4, 3, 20, .002, .16); lim.connect(this.gain(.8, this.maitre)); // .8 compense le gain automatique du limiteur
    this.somme = this.gain(1, lim); const doux = comp(-22, 20, 2, .03, .4), sub = this.filtre('highpass', 28, .6, doux); doux.connect(this.gain(.3, this.somme)); this.mix = sub;
    this.bAmb = this.gain(1, this.mix); this.bVie = this.gain(1, this.mix); this.bPas = this.gain(1, this.mix); this.bTon = this.gain(1, this.filtre('highpass', 20, .5, this.somme));
    // réverbérations
    const cv = (ri, g, vers) => { const c = ctx.createConvolver(); c.normalize = false; for (let k = 0; k < 2; k++) { const x = ri.getChannelData(k); let e = 0; for (const v of x) e += v * v; e = 1 / Math.sqrt(e); for (let i = 0; i < x.length; i++) x[i] *= e; } c.buffer = ri; /* énergie unité */ c.connect(this.gain(g, vers)); return c; };
    this.rvBois = this.gain(1, cv(this.riForet(), .7, this.mix)); this.rvVal = this.gain(1, cv(this.riVallee(), 1, this.somme));
    // enveloppe « monde » : une partie des lits est fixée au paysage, elle tourne quand on tourne la tête
    const sp = ctx.createChannelSplitter(2), hp = this.gain(1, sp); this.monde = hp; this.cardinaux = [[0, 0, 1], [1, .037, 0], [0, .053, 3], [1, .071, 2]].map(([c, d, a]) => { const p = this.hrtf(10, 0, this.bAmb), r = ctx.createDelay(.1); r.delayTime.value = d; sp.connect(r, c); r.connect(p); return { p, a: a * Math.PI / 2 + .5 }; });
    // lits
    this.lits = {}; const lit = (nom, chaine) => { const g = this.gain(0), e = chaine ? chaine(g) : g; this.lits[nom] = { nom, g, e, suite: 0, n: 0 }; return g; };
    const deux = (n, direct, monde) => { n.connect(this.gain(direct, this.bAmb)); if (monde) n.connect(this.gain(monde, this.monde)); };
    deux(lit('calme'), .75, .7);
    this.fFeu = this.filtre('lowpass', 6000, .3); this.eFeu = this.filtre('highshelf', 3500, 0, this.fFeu, 0); this.pFeu = ctx.createStereoPanner ? ctx.createStereoPanner() : this.gain(1); this.fFeu.connect(this.pFeu); const gf = this.gain(1); this.pFeu.connect(gf); deux(gf, .7, .75); lit('vent_feuillus').connect(this.eFeu);
    this.fCon = this.filtre('lowpass', 3000, .3); this.sif = this.filtre('peaking', 620, 1.6, this.fCon, 0); deux(this.fCon, .6, .85); lit('vent_coniferes').connect(this.sif);
    deux(lit('pluie_legere'), .75, .7); this.fPl = this.filtre('highshelf', 5000, 0, undefined, 0); deux(this.fPl, .75, .75); lit('pluie_forte').connect(this.fPl); deux(lit('gouttes'), .8, .6);
    // ruisseau : deux sources ponctuelles réparties le long de l'eau
    const gr = lit('ruisseau'), sr = ctx.createChannelSplitter(2); this.fRu = this.filtre('lowpass', 9000, .4, sr); gr.connect(this.fRu); this.gRu = gr; this.pRu = [this.hrtf(2.2, 1.15, this.bAmb), this.hrtf(2.2, 1.15, this.bAmb)]; sr.connect(this.pRu[0], 0); sr.connect(this.pRu[1], 1); this.rRu = this.gain(0, this.rvBois); this.fRu.connect(this.rRu);
    // bassin de panoramiques pour les gouttes proches
    this.bassin = Array.from({ length: 10 }, () => this.hrtf(1.2, 1, this.bVie)); this.iB = 0;
  }

  // réponse impulsionnelle : réflexions éparses sur les troncs + queue diffuse ~1,4 s, aigus amortis
  riForet() {
    const sr = this.ctx.sampleRate, L = Math.floor(sr * 1.7), b = this.ctx.createBuffer(2, L, sr), D = [b.getChannelData(0), b.getChannelData(1)];
    for (let k = 0; k < 150; k++) {
      const d = 3 + 62 * Math.pow(Math.random(), .72), az = rnd(6.2832), s = Math.sin(az), amp = .55 / Math.pow(d, .95) * rnd(.35, 1), lar = Math.max(1, Math.round(sr * (.00006 + d * 6e-6)));
      for (let c = 0; c < 2; c++) { const cote = c ? s : -s, t = 2 * d / 343 + (1 - cote) * .00033, g = amp * (.62 + .38 * cote) * (Math.random() < .5 ? -1 : 1), i0 = Math.floor(t * sr); for (let j = 0; j < lar * 5; j++) if (i0 + j < L) D[c][i0 + j] += g * Math.exp(-j / lar) / Math.sqrt(lar); }
    }
    for (const d of D) { let a = 0, g = 0; for (let i = 0; i < L; i++) { const t = i / sr, x = rnd(-1, 1), k = .5 * Math.exp(-t * 2.2) + .09; a += (x - a) * k; g += (x - g) * .03; const ent = pas(.012, .11, t) * pas(1.7, 1.45, t); d[i] += ent * (.030 * a * Math.exp(-6.9 * t / 1.15) + .05 * (a - g) * .35 * Math.exp(-6.9 * t / 1.4)); } }
    return b;
  }
  // vallée : échos lointains des versants, sombre et longue (cerf, corbeau, hulotte, tonnerre)
  riVallee() {
    const sr = this.ctx.sampleRate, L = Math.floor(sr * 4.2), b = this.ctx.createBuffer(2, L, sr), ec = Array.from({ length: 9 }, () => ({ t: rnd(.28, 1.9), l: rnd(.03, .12), g: rnd(.3, 1), p: rnd(-.8, .8) }));
    for (let c = 0; c < 2; c++) { const d = b.getChannelData(c); let a = 0, a2 = 0; for (let i = 0; i < L; i++) { const t = i / sr, k = .16 * Math.exp(-t * .9) + .02; a += (rnd(-1, 1) - a) * k; a2 += (a - a2) * k * 1.6; let e = .5 * Math.exp(-6.9 * t / 3.1) * pas(.05, .3, t); for (const o of ec) { const u = (t - o.t) / o.l; if (u > -1 && u < 6) e += o.g * .55 * Math.exp(-o.t * .9) * (1 + (c ? o.p : -o.p) * .7) * (u < 0 ? 1 + u : Math.exp(-u)); } d[i] = a2 * e * .36 * pas(4.2, 3.5, t); } }
    return b;
  }

  // ───────── lits : segments aléatoires en fondu enchaîné à puissance constante ─────────
  coud(l, t) {
    const b = this.buf['lit_' + l.nom]; if (!b) return; const x = 5.5;
    while (l.suite < t + 1.5) {
      const deb = Math.max(l.suite, t + .02), v = rnd(.965, 1.035), dur = Math.min(b.duration * rnd(.5, .85), b.duration - .4), off = rnd(0, b.duration - dur - .1), s = this.ctx.createBufferSource(), g = this.ctx.createGain(), reel = dur / v;
      s.buffer = b; s.playbackRate.value = v; s.connect(g); g.connect(l.e);
      g.gain.value = 0; g.gain.setValueCurveAtTime(MONTE, deb, x); g.gain.setValueCurveAtTime(DESC, deb + reel - x - .02, x);
      s.start(deb, off, dur); s.onended = () => { s.disconnect(); g.disconnect(); }; l.suite = deb + reel - x - .02; l.n++;
    }
  }

  // ───────── une prise ponctuelle ─────────
  joue(nom, o = {}) {
    const i = this.idx[nom]; if (!i || !this.pret) return 0; const b = this.buf['sprite_' + i[0]]; if (!b) return 0; if (this.voix > 60 && !o.sur) return 0;
    const ctx = this.ctx, t = Math.max(ctx.currentTime, o.t || 0) + .003, v = o.v || 1, dur = Math.min(i[2], o.dur || 99), T = dur / v, s = ctx.createBufferSource(), nd = [s];
    s.buffer = b; s.playbackRate.value = v; let g = db(-20 - i[3]) * (o.g ?? 1), n = s; const met = x => { n.connect(x); n = x; nd.push(x); };
    const d = o.p ? Math.hypot(o.p[0] - this.pos[0], o.p[1] - this.pos[1], o.p[2] - this.pos[2]) : 0;
    const env = this.gain(0); env.gain.setValueAtTime(0, t); env.gain.linearRampToValueAtTime(g, t + (o.att || .004)); if (o.dur && o.dur < i[2]) { env.gain.setValueAtTime(g, t + T - .08); } env.gain.setValueAtTime(g, t + Math.max(.006, T - .03)); env.gain.linearRampToValueAtTime(0, t + T); met(env);
    if (o.eq) met(this.filtre('peaking', o.eq[0], .8, undefined, o.eq[1]));
    const air = o.p && d > 4 ? 17000 / (1 + d / 62) : 20000, lp = Math.min(air, o.lp || 20000); if (lp < 17500) met(this.filtre('lowpass', lp, .45));
    const ref = o.ref || 6;
    if (o.rv) n.connect(nd[nd.push(this.gain(o.rv * (o.p ? Math.pow(ref / Math.max(ref, d), .62) : 1), this.rvBois)) - 1]);
    if (o.val) n.connect(nd[nd.push(this.gain(o.val * (o.p ? Math.pow(ref / Math.max(ref, d), .62) : 1), this.rvVal)) - 1]);
    const bus = o.bus || this.bVie;
    if (o.pan0) { n.connect(o.pan0); } else if (o.p) { const p = this.hrtf(ref, o.roll || 1, bus); this.place(p, ...o.p, t); if (o.vers) { if (p.positionX) { p.positionX.linearRampToValueAtTime(o.vers[0], t + T); p.positionY.linearRampToValueAtTime(o.vers[1], t + T); p.positionZ.linearRampToValueAtTime(o.vers[2], t + T); } } met(p); }
    else if (o.pan !== undefined && ctx.createStereoPanner) { const p = ctx.createStereoPanner(); p.pan.value = clamp(o.pan, -1, 1); p.connect(bus); met(p); } else n.connect(bus);
    this.voix++; s.start(t, i[1], dur + .02); s.stop(t + T + .05); s.onended = () => { this.voix--; for (const x of nd) x.disconnect(); }; return T;
  }
  apres(sec, f) { this.taches.push({ t: this.ctx.currentTime + sec, f }); }
  autour(d, h, az = rnd(6.2832)) { return [this.pos[0] + Math.cos(az) * d, this.pos[1] - 1.7 + h, this.pos[2] + Math.sin(az) * d]; }

  // ───────── faune ─────────
  activite() { const m = this.m; return clamp(Math.pow(1 - m.storm, 2) * (1 - .88 * pas(.05, .6, m.rain)) * (.42 + .75 * m.sun) * (1 - .35 * m.fog) * (1 - .5 * pas(.4, 1, m.wind)) + .3 * this.apresPluie * (1 - m.storm) * (1 - m.rain), 0, 1.25) * this.humeur * (this.effroi > 0 ? .02 : 1); }
  // un individu garde son arbre ; s'il est trop loin de nous, il est remplacé par un autre
  individu(e, loinDe) {
    const l = this.chanteurs.filter(c => c.e === e && Math.hypot(c.p[0] - this.pos[0], c.p[2] - this.pos[2]) < e.d[1] * 1.25 && (!loinDe || Math.hypot(c.p[0] - loinDe[0], c.p[2] - loinDe[2]) > 18));
    if (l.length && Math.random() < .65) return l[Math.floor(rnd(l.length))];
    let az = rnd(6.2832); if (loinDe) az = Math.atan2(loinDe[2] - this.pos[2], loinDe[0] - this.pos[0]) + rnd(1.4, 4.9);
    const c = { e, p: this.autour(rnd(...e.d), rnd(...e.h), az), v: rnd(.965, 1.035) }; this.chanteurs.push(c); if (this.chanteurs.length > 26) this.chanteurs.shift(); return c;
  }
  sequence(e, c = this.individu(e), n = Math.round(rnd(...e.k)), rep = true) {
    if (!e.l?.length || c.occupe > this.ctx.currentTime) return; let t = 0; const seul = e.l.length > 2 ? null : this.tire(e.n, e.l); let p = c.p, dir = rnd(6.2832);
    const chante = k => {
      if (this.effroi > 0 && !e.sombre) return; const d = Math.hypot(p[0] - this.pos[0], p[2] - this.pos[2]); if (d < 6 && !e.vol) { c.occupe = 0; this.chanteurs = this.chanteurs.filter(x => x !== c); return; } // trop près : l'oiseau s'est tu et envolé
      let vers = null; if (e.vol) { const q = e.vol * 2.4; vers = [p[0] + Math.cos(dir) * q, p[1] + rnd(-1, 2), p[2] + Math.sin(dir) * q]; }
      const T = this.joue(seul || this.tire(e.n, e.l), { p, vers, v: c.v * rnd(.985, 1.015), g: e.g * db(rnd(-3, 1.5)), rv: .5 + .5 * clamp(d / 80), val: (e.val || 0) * .55, ref: 7, roll: d > 100 ? .8 : 1 }); if (vers) p = c.p = vers;
      const pause = T + rnd(...e.p); c.occupe = this.ctx.currentTime + pause;
      if (k + 1 < n) this.apres(pause, () => chante(k + 1));
      if (rep && Math.random() < e.rep * (k + 1 < n ? .45 : 1)) this.apres(T + rnd(.5, 3.2), () => { const a = this.individu(e, c.p); if (a !== c) this.sequence(e, a, 1 + Math.floor(rnd(2)), Math.random() < .35); });
    }; chante(0);
  }
  ouverture() { // premières secondes : la forêt se révèle
    const E = n => ESPECES.find(e => e.n === n), az = Math.atan2(this.fwd[2], this.fwd[0]);
    this.apres(3.2, () => { if (this.m.storm < .4 && this.m.rain < .5) this.sequence(E('rougegorge'), { e: E('rougegorge'), p: this.autour(19, 5, az + .7), v: 1 }, 3); });
    this.apres(10.5, () => { if (this.m.storm < .5) this.m.fog > .3 ? this.sequence(E('cerf'), { e: E('cerf'), p: this.autour(190, 1.5, az - 1.1), v: .98 }, 2) : this.sequence(E('corbeau'), { e: E('corbeau'), p: this.autour(60, 38, az - 1), v: 1 }, 2); });
  }

  // ───────── ordonnanceur (200 ms) ─────────
  tic() {
    const ctx = this.ctx; if (!ctx || ctx.state !== 'running') { this.der = 0; return; } const t = ctx.currentTime, dt = this.der ? Math.min(1, t - this.der) : 0; this.der = t;
    for (const l of Object.values(this.lits)) this.coud(l, t);
    const q = this.taches; this.taches = []; for (const x of q) if (x.t <= t + .02) x.f(); else this.taches.push(x);
    if (!dt || !this.buf.sprite_oiseaux && !this.buf.sprite_bois) return;
    const m = this.m, hasard = parMin => Math.random() < parMin * dt / 60; this.effroi = Math.max(0, this.effroi - dt);
    this.humeurT -= dt; if (this.humeurT < 0) { this.humeurT = rnd(22, 75); this.humeur = [.12, .5, .9, 1.2, 1.7][Math.floor(rnd(5))]; } // vrais silences, puis reprises
    this.pluieLente += (m.rain - this.pluieLente) * dt / 25; this.apresPluie += ((m.rain < .15 && (this.pluieLente > .18 || m.drip > .35) ? 1 : 0) - this.apresPluie) * dt / 18;
    const a = this.activite(); for (const e of ESPECES) if (e.l?.length && this.voix < 40 && hasard(e.f(m, a) * (e.sombre ? .5 + .5 * this.humeur : 1) / Math.sqrt(e.k[1]))) this.sequence(e);
    if (this.vit > 1.2 && hasard(.35 * a)) { const qui = Math.random() < .5 ? 'geai' : 'merle_alarme'; this.sequence(ESPECES.find(e => e.n === qui)); }; // on nous a vus
    // insecte qui frôle l'oreille, par temps doux
    if (hasard(1.3 * m.sun * (1 - pas(.05, .3, m.rain)) * (1 - pas(.3, .7, m.wind)))) { const az = rnd(6.28), p = this.autour(rnd(3, 6), rnd(1.2, 2.4), az), r = this.autour(rnd(.6, 6), rnd(1.1, 2.6), az + rnd(1.6, 4.4)); this.joue(this.tire('insecte'), { p, vers: r, g: .22, v: rnd(.88, 1.15), ref: 1.6, rv: .08, att: .2 }); }
    // bois : troncs qui grincent sous la rafale, glands, branches
    const g = this.gRapide; if (hasard(5.5 * m.wind * pas(.35, .95, g) + .12)) this.grince();
    if (hasard(1.1 + 7 * m.wind * g)) this.joue(this.tire('gland'), { p: this.autour(rnd(3, 26), .1), g: rnd(.12, .4), v: rnd(.6, .95), ref: 4, rv: .5 });
    if (hasard(.13 + 1.6 * m.wind * pas(.5, 1, g) + 1.1 * m.storm * g)) this.joue(this.tire('chute'), { p: this.autour(rnd(14, 60), .2), g: rnd(.6, 1.3), v: rnd(.78, 1.08), ref: 6, rv: .9, val: .2 });
    if (hasard(.3 + .8 * m.wind * g)) this.joue(this.tire('craque'), { p: this.autour(rnd(10, 55), rnd(.1, 12)), g: rnd(.25, .8), v: rnd(.7, 1.1), ref: 5, rv: 1, val: .15 });
    // gouttes proches, une à une
    const lam = 15 * Math.pow(m.rain, .8) + 6 * m.drip * (1 - .5 * m.rain) * (.5 + .9 * g) + .35 * m.wet; this.gouttes += lam * dt; while (this.gouttes > 1) { this.gouttes -= Math.min(rnd(.5, 1.5), this.gouttes); this.goutte(t + rnd(.21)); }
  }
  grince() { let a = this.arbres.find(x => Math.hypot(x[0] - this.pos[0], x[2] - this.pos[2]) < 34 && Math.random() < .6); if (!a) { a = this.autour(rnd(9, 28), rnd(2, 9)); this.arbres.push(a); if (this.arbres.length > 5) this.arbres.shift(); } this.joue(this.tire('grincement'), { p: a, g: rnd(.3, .75), v: rnd(.62, .95), dur: rnd(3, 8), att: .3, ref: 5, rv: .9 }); }
  goutte(t) { const p = this.bassin[this.iB = (this.iB + 1) % this.bassin.length], r = .7 + 4.5 * Math.pow(Math.random(), .8), q = this.autour(r, Math.random() < .75 ? .05 : rnd(.5, 3)); this.place(p, ...q); this.joue(this.tire('goutte'), { t, pan0: p, g: .2 * rnd(.25, 1) * (1 + .5 * this.m.rain), v: Math.pow(2, rnd(-.9, .55)), lp: rnd(4500, 15000), rv: .05 }); }

  // ───────── image par image ─────────
  update(dt, s) {
    if (s?.pos) this.pos = s.pos; if (s?.forward) this.fwd = s.forward; this.vit = s?.speed || 0; if (s?.weather) for (const k in this.m) { const v = s.weather[k]; if (Number.isFinite(v)) this.m[k] = clamp(v); }
    if (!this.pret || this.ctx.state !== 'running') return; const ctx = this.ctx, t = ctx.currentTime, m = this.m, L = ctx.listener, [x, y, z] = this.pos, f = this.fwd, u = s?.up || [0, 1, 0]; dt = Math.min(dt || .016, .1);
    if (![x, y, z, ...f].every(Number.isFinite)) return;
    if (L.positionX) { const k = .025; L.positionX.setTargetAtTime(x, t, k); L.positionY.setTargetAtTime(y, t, k); L.positionZ.setTargetAtTime(z, t, k); L.forwardX.setTargetAtTime(f[0], t, k); L.forwardY.setTargetAtTime(f[1], t, k); L.forwardZ.setTargetAtTime(f[2], t, k); L.upX.setTargetAtTime(u[0], t, k); L.upY.setTargetAtTime(u[1], t, k); L.upZ.setTargetAtTime(u[2], t, k); } else { L.setPosition(x, y, z); L.setOrientation(...f, ...u); }
    for (const c of this.cardinaux) this.place(c.p, x + 10 * Math.cos(c.a), y + 1.5, z + 10 * Math.sin(c.a), t, .025);
    // rafales : montée rapide, retombée lente (les feuilles continuent de bruire)
    const g = m.gust; this.gRapide += (g - this.gRapide) * (1 - Math.exp(-dt / (g > this.gRapide ? .16 : .75))); this.gLent += (g - this.gLent) * (1 - Math.exp(-dt / (g > this.gLent ? .7 : 2.4)));
    const r = this.gRapide, l = this.gLent, w = m.wind, ap = (p, v, k = .12) => p.setTargetAtTime(v, t, k), G = (n, v, k) => ap(this.lits[n].g.gain, v, k);
    G('calme', .85 * (1 - .45 * m.rain) * (1 - .4 * m.storm), 1);
    G('vent_feuillus', (.05 + 1.15 * Math.pow(w, 1.25)) * (.16 + .95 * Math.pow(r, 1.35)), .1); ap(this.fFeu.frequency, 1300 + 13500 * Math.pow(r, 1.15) * (.45 + .55 * w)); ap(this.eFeu.gain, -5 + 8 * r); if (this.pFeu.pan) ap(this.pFeu.pan, .32 * Math.sin(t * .13) * (1 - r * .5), .5);
    G('vent_coniferes', (.09 + .95 * Math.pow(w, 1.1)) * (.35 + .75 * l), .3); ap(this.fCon.frequency, 900 + 5200 * l * (.5 + .5 * w), .3); ap(this.sif.frequency, 430 + 430 * l + 60 * Math.sin(t * .31), .4); ap(this.sif.gain, 2 + 8 * l * w, .4);
    const R = m.rain; G('pluie_legere', .72 * pas(0, .32, R) * (1 - .72 * pas(.45, .95, R)) * (1 + .15 * r), .5); G('pluie_forte', .95 * pas(.3, 1, R) * (.85 + .25 * r), .4); ap(this.fPl.gain, -3 + 4 * R, .5);
    G('gouttes', clamp(.75 * m.drip * (1 - .65 * R) + .05 * m.wet * (1 - R)) * (.75 + .5 * r), .6);
    const q = s?.stream?.pos; if (q && q.every(Number.isFinite)) { const dx = q[0] - x, dy = q[1] - y, dz = q[2] - z, h = Math.hypot(dx, dz) || 1e-3, d = Math.hypot(h, dy), e = Math.min(4.5, 1.4 + .16 * d), tx = -dz / h * e, tz = dx / h * e; for (let i = 0; i < 2; i++) { const o = i ? 1 : -1; this.place(this.pRu[i], q[0] + tx * o, q[1], q[2] + tz * o, t, .12); } const fo = clamp((s.stream.force ?? 1) / 1.65) * 1.65; G('ruisseau', (.85 + .3 * m.wet) * (.35 + .65 * fo) * pas(120, 45, d), .6); ap(this.fRu.frequency, (6500 + 7000 * fo) / (1 + d / 24), .4); ap(this.rRu.gain, .3 * Math.pow(2.2 / Math.max(2.2, d), .75), .3); } else G('ruisseau', 0, .5);
  }

  // ───────── gestes ─────────
  footstep(surface = 'litiere', intensity = .6, side = 1) {
    if (!this.pret) return; const k = clamp(intensity), w = this.m.wet, C = PAS[surface] || PAS.litiere, G = .5 * (.35 + .75 * k), t = this.ctx.currentTime, pan = side * rnd(.1, .24); let i = 0;
    for (const [fam, g, lp] of C) this.joue(this.tire(fam), { sur: 1, bus: this.bPas, t: t + (i++ ? rnd(0, .016) : 0), g: G * g * db(rnd(-3, 2)), v: rnd(.86, 1.12) * (fam === 'pas_impact' ? rnd(.85, 1.05) : 1.02 - .08 * k), lp: lp * (fam === 'pas_feuilles' ? 1 - .45 * w : 1) * rnd(.8, 1.15), pan: pan + rnd(-.05, .05), eq: [rnd(500, 4200), rnd(-4.5, 4.5)], rv: .07 });
    if (surface === 'litiere' || surface === 'mousse') { // déroulé du pied, humidité, brindille occasionnelle
      this.joue(this.tire('pas_feuilles'), { bus: this.bPas, t: t + rnd(.09, .2) / (.7 + .6 * k), g: G * rnd(.12, .34) * (surface === 'mousse' ? .4 : 1), v: rnd(.95, 1.25), lp: rnd(3500, 8000), pan: pan * .6, dur: rnd(.22, .5), rv: .05 });
      if (w > .4) this.joue(this.tire('pas_boue'), { bus: this.bPas, t: t + rnd(.01, .05), g: G * .24 * w * rnd(.4, 1), v: rnd(.85, 1.1), lp: 3200, pan });
      if (Math.random() < .06) this.joue(this.tire('pas_bois'), { bus: this.bPas, t: t + rnd(.02, .1), g: G * rnd(.1, .35), v: rnd(.85, 1.25), lp: 9000, pan: pan + rnd(-.1, .1), rv: .25 });
    }
  }
  thunder(distanceMeters = 1500) {
    if (!this.pret) return; const d = clamp(+distanceMeters || 1500, 60, 12000), t = this.ctx.currentTime + d / 343, pr = d < 1100 + rnd(-250, 250), fc = 150 + 17000 * Math.exp(-d / 820), g = 1.75 * clamp(Math.pow(480 / d, .72), .13, 1.45), pan = rnd(-.55, .55), nom = this.tire(pr ? 'tonnerre_proche' : 'tonnerre_loin'); if (!nom) return;
    const v = rnd(.86, 1.05), o = { sur: 1, bus: this.bTon, t, v, g, lp: fc, pan, val: .5 + .5 * pas(300, 2500, d), rv: pr ? .25 : .05 }; this.joue(nom, o);
    this.joue(nom, { ...o, t: t + rnd(.02, .05), v: v * .72, lp: 105, g: g * .75, pan: 0, val: 0, rv: 0 }); // grondement de poitrine
    if (Math.random() < .65) this.joue(this.tire('tonnerre_loin'), { ...o, t: t + rnd(1.6, 5), g: g * rnd(.3, .6), v: rnd(.75, .95), lp: Math.min(900, fc), pan: -pan });
    this.apres(d / 343, () => { this.effroi = Math.max(this.effroi, d < 1500 ? rnd(12, 26) : rnd(3, 9)); if (d < 900) { const b = this.bAmb.gain, T = this.ctx.currentTime; b.setTargetAtTime(.86, T, .08); b.setTargetAtTime(1, T + 1.8, 1.6); } });
  }
  crack(x, y, z) { const p = [x, y, z].every(Number.isFinite) ? [x, y, z] : this.autour(12, .3); this.joue(this.tire('craque'), { sur: 1, p, g: rnd(.8, 1.2), v: rnd(.78, 1.12), ref: 5, rv: .9, val: .15 }); if (Math.random() < .5) this.joue(this.tire('pas_feuilles'), { p, t: this.ctx?.currentTime + rnd(.05, .2), g: .4, v: rnd(.7, 1), ref: 5, rv: .5 }); this.effroi = Math.max(this.effroi, rnd(1.5, 5)); }

  setVolume(v) { this.vol = clamp(+v || 0, 0, 1.5); if (!this.ctx || !this.pret) return; const g = this.maitre.gain, t = this.ctx.currentTime; try { if (g.cancelAndHoldAtTime) g.cancelAndHoldAtTime(t); else { g.cancelScheduledValues(t); g.setValueAtTime(g.value, t); } } catch { g.cancelScheduledValues(t); } g.setTargetAtTime(this.vol, t, .12); }
  suspend() { return this.ctx?.state === 'running' ? this.ctx.suspend().catch(() => { }) : undefined; }
  resume() { return this.ctx && this.ctx.state !== 'running' && this.ctx.state !== 'closed' ? this.ctx.resume().catch(() => { }) : undefined; }
}
export default ForestAudio;
