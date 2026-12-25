// What the skills leave behind, drawn from what the simulator measured: ink, a spill, notes. And the sounds.
import * as THREE from 'three';
import {picture} from './assets.js';
import {store} from './page.js';
import {INK} from './stuff.js';

export class Paper {
  constructor([x0, x1, y0, y1]) {
    Object.assign(this, {x0, x1, y0, y1, k: 5200, at: 0});
    const w = (x1 - x0) * this.k,
      h = (y1 - y0) * this.k; // 5.2 dots per millimetre. The picture's top is the far side of the sheet.
    const c = (this.c = document.createElement('canvas'));
    c.width = Math.round(h);
    c.height = Math.round(w);
    this.g = c.getContext('2d');
    this.t = new THREE.CanvasTexture(c);
    this.t.colorSpace = THREE.SRGBColorSpace;
    this.t.anisotropy = 16;
    const m = new THREE.MeshPhysicalMaterial({
        map: this.t,
        roughness: 0.92,
        normalMap: picture('rough_linen_n.jpg', false, 3),
        normalScale: new THREE.Vector2(0.1, 0.1),
      }),
      s = new THREE.Group(),
      sheet = new THREE.Mesh(new THREE.PlaneGeometry(y1 - y0, x1 - x0).rotateZ(Math.PI / 2), m);
    sheet.position.set((x0 + x1) / 2, (y0 + y1) / 2, 0.0008);
    sheet.receiveShadow = true;
    s.add(sheet);
    const tape = new THREE.MeshStandardMaterial({
      color: '#d9c48a',
      roughness: 0.8,
      transparent: true,
      opacity: 0.82,
    });
    for (const x of [x0, x1])
      for (const y of [y0, y1]) {
        const b = new THREE.Mesh(new THREE.PlaneGeometry(0.03, 0.012), tape);
        b.position.set(x, y, 0.0011);
        b.rotation.z = (x === x0) === (y === y0) ? -Math.PI / 4 : Math.PI / 4;
        b.receiveShadow = true;
        s.add(b);
      }
    this.group = s;
    this.preview = new THREE.Line(
      new THREE.BufferGeometry().setAttribute(
        'position',
        new THREE.BufferAttribute(new Float32Array(900 * 3), 3),
      ),
      new THREE.LineDashedMaterial({color: '#7a868c', transparent: true, opacity: 0.8}),
    );
    this.preview.frustumCulled = false;
    this.preview.visible = false;
    s.add(this.preview);
    this.own = [];
    this.clear();
  }
  clear() {
    this.id = 0;
    this.n = 0;
    this.last = {};
    this.g.fillStyle = '#fbf9f3';
    this.g.fillRect(0, 0, this.c.width, this.c.height);
    this.t.needsUpdate = true;
    this.own = [];
  }
  dot([x, y]) {
    return [(y - this.y0) * this.k, (x - this.x0) * this.k];
  } // y runs to the right, x towards you
  // p.ink: new points [x, y, pen, 1 where a line starts]
  update(p) {
    if (p.paper === undefined) return;
    if (p.paper !== this.id || p.ink_from !== this.n) {
      if (p.paper !== this.id || p.ink_from === 0) this.clear();
      this.id = p.paper;
      if (p.ink_from) return;
    }
    if (!p.ink.length) return;
    const g = this.g;
    g.lineCap = g.lineJoin = 'round';
    g.lineWidth = 2.3e-3 * this.k;
    for (const q of p.ink) {
      const [u, v] = this.dot(q),
        a = q[3] ? null : this.last.p;
      g.strokeStyle = INK[q[2]] || INK[3];
      g.beginPath();
      g.moveTo(...(a || [u, v]));
      g.lineTo(u + 0.01, v);
      g.stroke();
      this.last.p = [u, v];
    }
    this.n += p.ink.length;
    this.t.needsUpdate = true;
  }
  // Your own line is shown thin until the robot has drawn it.
  trace(p, down) {
    const on = p.live !== 'off' && down && p.aim && p.hint === 'draw',
      q = this.own;
    if (on) {
      const l = q.at(-1);
      if (!l || l.up || Math.hypot(l.x - p.aim[0], l.y - p.aim[1]) > 0.0015)
        q.push({x: p.aim[0], y: p.aim[1]});
    } else if (q.length && !p.queue) q.length = 0;
    const n = Math.min(900, q.length),
      a = this.preview.geometry.attributes.position;
    for (let i = 0; i < n; i++) a.setXYZ(i, q[i].x, q[i].y, 0.0016);
    a.needsUpdate = true;
    this.preview.geometry.setDrawRange(0, n);
    this.preview.visible = n > 1;
  }
}

export class Spill {
  // a grid of small wet cells, shown as one puddle
  constructor([x0, x1, y0, y1]) {
    const c = (this.c = document.createElement('canvas'));
    c.width = 208;
    c.height = 256;
    this.g = c.getContext('2d');
    this.small = document.createElement('canvas');
    this.t = new THREE.CanvasTexture(c);
    this.old = '';
    const m = (this.m = new THREE.MeshPhysicalMaterial({
        color: '#7b4a22',
        roughness: 0.03,
        clearcoat: 1,
        transparent: true,
        opacity: 0.9,
        alphaMap: this.t,
        alphaTest: 0.42,
        bumpMap: this.t,
        bumpScale: 3,
        envMapIntensity: 1.6,
      })),
      o = (this.group = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0, y1 - y0), m));
    o.position.set((x0 + x1) / 2, (y0 + y1) / 2, 0.0009);
    o.receiveShadow = true;
    o.visible = false;
  }
  update(p) {
    if (!p.wet || p.wet === this.old) return;
    this.old = p.wet;
    const [nx, ny] = p.wet_size,
      s = this.small;
    s.width = nx + 2;
    s.height = ny + 2;
    const g = s.getContext('2d'),
      d = g.createImageData(nx + 2, ny + 2);
    let any = false;
    for (let i = 0; i < d.data.length; i += 4) d.data[i + 3] = 255;
    for (let x = 0; x < nx; x++)
      for (let y = 0; y < ny; y++) {
        const b = x * ny + y,
          on = (parseInt(p.wet[b >> 2], 16) >> (3 - (b & 3))) & 1;
        if (!on) continue;
        any = true;
        const i = ((ny - y) * (nx + 2) + x + 1) * 4;
        d.data[i] = d.data[i + 1] = d.data[i + 2] = 255;
      }
    g.putImageData(d, 0, 0);
    this.g.filter = 'blur(5px)';
    this.g.imageSmoothingEnabled = true;
    this.g.drawImage(s, 1, 1, nx, ny, 0, 0, this.c.width, this.c.height);
    this.g.filter = 'none';
    this.t.needsUpdate = true;
    this.group.visible = any;
  }
}

// ---- sound: everything is made in the browser ----
const HZ = {
  'low G': 196.0,
  'low A': 220.0,
  'low B': 246.94,
  C: 261.63,
  D: 293.66,
  E: 329.63,
  F: 349.23,
  G: 392.0,
  A: 440.0,
  B: 493.88,
  'high C': 523.25,
};
export class Sound {
  constructor(muted) {
    this.muted = muted;
    this.ctx = null;
  }
  wake() {
    this.ctx ??= new AudioContext();
    this.ctx.resume();
  }
  get on() {
    return !this.muted && this.ctx?.state === 'running';
  }
  part(f, t, len, vol, type = 'sine', attack = 0.004, bend = 1) {
    const c = this.ctx,
      o = c.createOscillator(),
      g = c.createGain();
    o.type = type;
    o.frequency.setValueAtTime(f, t);
    if (bend !== 1) o.frequency.exponentialRampToValueAtTime(f * bend, t + len * 0.5);
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(vol, t + attack);
    g.gain.exponentialRampToValueAtTime(0.0001, t + len);
    o.connect(g).connect(c.destination);
    o.start(t);
    o.stop(t + len + 0.02);
  }
  tone(...notes) {
    if (this.on)
      for (const [f, at, len = 0.12, type = 'sine', vol = 0.07] of notes)
        this.part(f, this.ctx.currentTime + at, len, vol, type, 0.01);
  }
  noise(t, len, vol, freq) {
    const c = this.ctx,
      b = c.createBuffer(1, c.sampleRate * len, c.sampleRate),
      d = b.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / d.length) ** 3;
    const s = c.createBufferSource(),
      f = c.createBiquadFilter(),
      g = c.createGain();
    s.buffer = b;
    f.type = 'bandpass';
    f.frequency.value = freq;
    g.gain.value = vol;
    s.connect(f).connect(g).connect(c.destination);
    s.start(t);
  }
  key(name, wait = 0) {
    // a key that really went down in the simulation
    if (!this.on) return;
    const t = this.ctx.currentTime + Math.max(0, wait),
      f = HZ[name];
    if (f) {
      [
        [1, 0.16, 1.5],
        [2, 0.075, 1.0],
        [3, 0.035, 0.7],
        [4, 0.022, 0.5],
        [6, 0.008, 0.3],
      ].forEach(([k, v, l]) => this.part(f * k * (1 + 0.0004 * k * k), t, l, v, 'sine', 0.003));
      this.noise(t, 0.03, 0.05, 2400);
    } else if (name === 'drum') {
      this.part(150, t, 0.42, 0.42, 'sine', 0.002, 0.42);
      this.part(290, t, 0.12, 0.1, 'triangle', 0.002, 0.6);
      this.noise(t, 0.1, 0.2, 900);
    } else {
      [
        [2093, 0.1, 1.9],
        [3140, 0.05, 1.2],
        [5274, 0.035, 0.8],
        [6660, 0.018, 0.5],
      ].forEach(([k, v, l]) => this.part(k, t, l, v, 'sine', 0.001));
      this.noise(t, 0.02, 0.05, 5000);
    }
  }
}

// ---- the sounds of the page ----
export const sound = new Sound(store.get('muted') === '1');
const tone = (...n) => sound.tone(...n);
export const SOUND = {
  execute: () => tone([660, 0], [880, 0.08]),
  answer: () => tone([700, 0, 0.09]),
  ask: () => tone([520, 0, 0.16]),
  refuse: () => tone([220, 0, 0.16, 'square', 0.03], [165, 0.13, 0.22, 'square', 0.03]),
  grab: () => tone([430, 0, 0.07, 'triangle']),
  drop: () => tone([300, 0, 0.09, 'triangle']),
  goal: () => tone([784, 0], [1047, 0.09, 0.2]),
  win: () => tone([523, 0], [659, 0.11], [784, 0.22], [1047, 0.33, 0.45]),
  stop: () => tone([180, 0, 0.3, 'sawtooth', 0.04]),
};
