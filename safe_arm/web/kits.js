// The surroundings of each scene. Decoration only: nothing here is used by the safety checks.
import * as THREE from 'three';
import {RoundedBoxGeometry} from './vendor/RoundedBoxGeometry.js';

import {cable, ember, tissue} from './real.js';

export const LOOK = {
  theatre: {accent: '#6fd3c1', bg: '#0e1a1d', fog: [3.2, 9], sun: '#fff3df', sunI: 2.5, table: '#1f6a68', zone: '#ff4b3e', env: 0.32},
  space: {accent: '#ffb347', bg: '#05070d', fog: [30, 60], blur: 0, metal: 0.4, sun: '#ffffff', sunI: 2.8, table: '#3c4a5c', zone: '#ff8a1f', env: 0.28},
  tower: {accent: '#ff7a6b', bg: '#120d10', fog: [2.8, 6.5], sun: '#ffe6d6', sunI: 2.4, table: '#2b2529', zone: '#ff2e4d', env: 0.3},
  sushi: {accent: '#ff9db0', bg: '#140d0c', fog: [2.8, 6.5], sun: '#ffe3c0', sunI: 2.5, table: '#8a5a34', zone: '#ff6a1f', env: 0.3},
  cave: {accent: '#b9a0ff', bg: '#0d0a10', fog: [2.6, 6.6], sun: '#ffdcb0', sunI: 2.7, table: '#4a4550', zone: '#ff5a1a', env: 0.24},
  lab: {accent: '#8fc4ff', bg: '#0f1317', fog: [2.8, 6.5], sun: '#f3f7ff', sunI: 2.3, table: '#39434c', zone: '#ff4b3e', env: 0.36},
};
const std = (color, roughness = 0.6, metalness = 0, more = {}) => new THREE.MeshStandardMaterial({color, roughness, metalness, ...more});
const lit = (color, k = 1) => new THREE.MeshBasicMaterial({color: new THREE.Color(color).multiplyScalar(k), toneMapped: false});
const box = (w, d, h, m, r = 0.01) => new THREE.Mesh(new RoundedBoxGeometry(w, d, h, 3, r), m);
const rod = (a, b, r, m) => { const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), d = B.clone().sub(A), o = new THREE.Mesh(new THREE.CylinderGeometry(r, r, d.length(), 20), m); o.position.copy(A).addScaledVector(d, 0.5); o.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()); return o; };
const at = (o, x, y, z) => { o.position.set(x, y, z); return o; };
const paint = (w, h, fn) => { const c = document.createElement('canvas'); c.width = w; c.height = h; fn(c.getContext('2d'), w, h); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t; };

let halo;
export function glow(color, size, opacity = 0.6) {      // a soft light spot that is cheap to draw
  halo ??= paint(128, 128, g => { const r = g.createRadialGradient(64, 64, 0, 64, 64, 64); r.addColorStop(0, '#fff'); r.addColorStop(0.25, '#ffffff88'); r.addColorStop(1, '#ffffff00'); g.fillStyle = r; g.fillRect(0, 0, 128, 128); });
  const s = new THREE.Sprite(new THREE.SpriteMaterial({map: halo, color, transparent: true, opacity, blending: THREE.AdditiveBlending, depthWrite: false})); s.scale.setScalar(size); return s;
}
function floor(g, color, line, z = -0.78) {
  const t = paint(1024, 1024, (c, w) => { c.fillStyle = color; c.fillRect(0, 0, w, w); c.strokeStyle = line; c.lineWidth = 3; for (let i = 0; i <= w; i += 128) { c.beginPath(); c.moveTo(i, 0); c.lineTo(i, w); c.moveTo(0, i); c.lineTo(w, i); c.stroke(); } });
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(2, 2);
  const f = at(new THREE.Mesh(new THREE.CircleGeometry(6, 64), new THREE.MeshStandardMaterial({map: t, roughness: 0.35, metalness: 0.2})), 0, 0, z); f.receiveShadow = true; g.add(f);
}
function pedestal(g, m, z = -0.78) { const p = at(box(0.34, 0.42, -z - 0.04, m, 0.02), 0.25, 0, (z - 0.04) / 2), b = at(box(0.6, 0.62, 0.05, m, 0.02), 0.25, 0, z + 0.025); g.add(p, b); }

function monitor(g, x, y, z, turn, draw, every = 60) {
  const c = document.createElement('canvas'); c.width = 512; c.height = 320; const ctx = c.getContext('2d'), t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  const o = new THREE.Group(); o.add(box(0.56, 0.03, 0.37, std('#1b2225', 0.4, 0.3), 0.012));
  const s = new THREE.Mesh(new THREE.PlaneGeometry(0.52, 0.325), new THREE.MeshBasicMaterial({map: t, toneMapped: false})); s.rotation.x = Math.PI / 2; s.position.y = -0.017; o.add(s);
  o.position.set(x, y, z); o.rotation.z = turn; g.add(o); let last = 0; draw(ctx, 0);
  return now => { if (now - last < every) return; last = now; draw(ctx, now / 1000); t.needsUpdate = true; };
}

function wallTiles() {         // clean-room panels with a door, cupboards and a light box, softly out of focus
  return wallTiles.t ??= paint(2048, 512, (c, w, h) => { c.fillStyle = '#5d8486'; c.fillRect(0, 0, w, h); for (let x = 0; x < w; x += 128) { c.fillStyle = x / 128 % 2 ? '#62898a' : '#587e80'; c.fillRect(x, 0, 126, h); } c.fillStyle = '#3d5a5d'; c.fillRect(0, h * 0.72, w, 6);
    for (let k = 0; k < 4; k++) { const x = 90 + k * 512; c.fillStyle = '#c9d6d6'; c.fillRect(x, 170, 170, 200); c.fillStyle = '#7fa3a8'; for (let i = 0; i < 2; i++) c.fillRect(x + 8 + i * 80, 178, 74, 184); c.fillStyle = '#eef6f6'; for (let i = 0; i < 9; i++) c.fillRect(x + 14 + i * 17, 236 + (i % 3) * 8, 10, 32); c.fillStyle = '#dfeeff'; c.fillRect(x + 240, 150, 150, 96); c.fillStyle = '#6f8fa8'; c.beginPath(); c.ellipse(x + 285, 198, 24, 36, 0, 0, 7); c.ellipse(x + 345, 198, 24, 36, 0, 0, 7); c.fill(); } });
}
function theatre(g) {
  floor(g, '#142326', '#1c2f33'); pedestal(g, std('#3a4649', 0.4, 0.6));
  g.add(at(box(0.70, 0.86, 0.09, std('#39474b', 0.5, 0.5), 0.02), 0.25, 0, -0.09));
  const wall = new THREE.Mesh(new THREE.CylinderGeometry(3.1, 3.1, 3.2, 48, 1, true), new THREE.MeshStandardMaterial({map: wallTiles(), roughness: 0.6, side: THREE.BackSide, emissive: '#ffffff', emissiveMap: wallTiles(), emissiveIntensity: 0.30})); wall.rotation.x = Math.PI / 2; wall.position.z = 0.8; g.add(wall);
  const strip = new THREE.Mesh(new THREE.CylinderGeometry(3.05, 3.05, 0.025, 64, 1, true), new THREE.MeshBasicMaterial({color: '#3d7f7c', side: THREE.BackSide})); strip.rotation.x = Math.PI / 2; strip.position.z = 0.35; g.add(strip);
  const steel = std('#c9d2d4', 0.25, 0.8), shell = std('#dfe6e6', 0.35);
  for (const [x, y, z, r] of [[-0.42, 0.52, 1.12, 0.25], [-0.55, -0.42, 1.22, 0.2]]) {          // surgical lamps
    const head = new THREE.Group(); head.position.set(x, y, z); head.lookAt(0.3, 0, 0); g.add(head);
    const disc = new THREE.Mesh(new THREE.CylinderGeometry(r, r * 0.9, 0.05, 48), shell); disc.rotation.x = Math.PI / 2; head.add(disc);
    for (let i = 0; i < 7; i++) { const a = i * Math.PI / 3, q = i < 6 ? r * 0.6 : 0, l = new THREE.Mesh(new THREE.CircleGeometry(r * 0.2, 24), lit('#fff4dd', 1.6)); l.position.set(q * Math.cos(a), q * Math.sin(a), 0.027); head.add(l); }
    const spot = glow('#ffeccb', r * 5, 0.35); spot.position.z = 0.1; head.add(spot);
    g.add(rod([x, y, z + 0.03], [x - 0.25, y * 0.4, 1.75], 0.016, steel), rod([x - 0.25, y * 0.4, 1.75], [-0.6, 0, 2.3], 0.02, steel));
  }
  const stand = std('#89979a', 0.3, 0.8); g.add(rod([-0.66, 0.90, -0.78], [-0.66, 0.90, 0.16], 0.016, stand));
  const beat = t => { const p = t % 1; return p < 0.08 ? Math.sin(p / 0.08 * Math.PI) * 0.12 : p > 0.18 && p < 0.21 ? -0.15 : p >= 0.21 && p < 0.26 ? 1 - Math.abs(p - 0.235) * 40 : p >= 0.26 && p < 0.3 ? -0.28 : p > 0.42 && p < 0.58 ? Math.sin((p - 0.42) / 0.16 * Math.PI) * 0.22 : 0; };
  const tick = monitor(g, -0.62, 0.86, 0.24, 0.95, (c, t) => {
    c.fillStyle = '#061012'; c.fillRect(0, 0, 512, 320); c.font = '600 22px Segoe UI'; c.fillStyle = '#7d9a9c'; c.fillText('SIMULATED PATIENT', 22, 36);
    const wave = (y, h, col, f, s) => { c.strokeStyle = col; c.lineWidth = 4; c.beginPath(); for (let x = 0; x < 350; x += 2) { const age = (x / 350 - (t / 3) % 1 + 1) % 1; if (age < 0.05) { c.moveTo(x + 22, y); continue; } c.lineTo(x + 22, y - h * f((t - (1 - age) * 3 + 300) * s)); } c.stroke(); };
    wave(130, 62, '#58e08c', beat, 1.15); wave(212, 26, '#62c4ff', x => Math.sin(x * 6.28) * 0.7 + Math.sin(x * 12.56) * 0.3, 1.15); wave(282, 20, '#ffd166', x => Math.sin(x * 6.28), 0.3);
    c.font = '700 58px Segoe UI'; c.fillStyle = '#58e08c'; c.fillText('69', 400, 132); c.fillStyle = '#62c4ff'; c.fillText('98', 400, 218); c.fillStyle = '#ffd166'; c.fillText('18', 400, 298);
  });
  g.add(rod([-0.55, -0.95, -0.78], [-0.55, -0.95, 0.95], 0.012, stand), rod([-0.65, -0.95, 0.95], [-0.45, -0.95, 0.95], 0.008, stand));   // drip stand
  const bag = at(box(0.10, 0.035, 0.17, new THREE.MeshPhysicalMaterial({color: '#d7ecef', transparent: true, opacity: 0.55, roughness: 0.15}), 0.016), -0.47, -0.95, 0.82); g.add(bag);
  const field = at(new THREE.Mesh(new THREE.ShapeGeometry(pill(0.25, 0.092)), tissue()), 0.40, 0, 0.0006); field.receiveShadow = true;
  const rim = at(new THREE.Mesh(new THREE.ShapeGeometry(pill(0.285, 0.122)), std('#8fb9bd', 0.95)), 0.40, 0, 0.0003); rim.receiveShadow = true; g.add(rim, field);
  return tick;
}
function pill(w, h) { const s = new THREE.Shape(), r = h / 2, x = w / 2 - r; s.absarc(x, 0, r, -Math.PI / 2, Math.PI / 2); s.absarc(-x, 0, r, Math.PI / 2, Math.PI * 1.5); return s; }

function space(g) {
  const n = 1600, p = new Float32Array(n * 3); for (let i = 0; i < n; i++) { const u = Math.random() * 2 - 1, a = Math.random() * 6.283, r = 22, q = Math.sqrt(1 - u * u); p.set([r * q * Math.cos(a), r * q * Math.sin(a), r * u], i * 3); }
  g.add(new THREE.Points(new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(p, 3)), new THREE.PointsMaterial({color: '#dfe8ff', size: 1.7, sizeAttenuation: false, transparent: true, opacity: 0.85})));
  const map = paint(1024, 512, (c, w, h) => {
    const s = c.createLinearGradient(0, 0, 0, h); s.addColorStop(0, '#dfeaf2'); s.addColorStop(0.14, '#2a6aa8'); s.addColorStop(0.5, '#114a86'); s.addColorStop(0.86, '#2a6aa8'); s.addColorStop(1, '#e6eef4'); c.fillStyle = s; c.fillRect(0, 0, w, h);
    const blob = (col, k, rx, ry) => { c.fillStyle = col; for (let i = 0; i < k; i++) { const x = Math.random() * w, y = h * (0.18 + Math.random() * 0.64); for (let j = 0; j < 14; j++) { c.beginPath(); c.ellipse(x + (Math.random() - 0.5) * rx * 2, y + (Math.random() - 0.5) * ry * 2, rx * Math.random() * 0.6, ry * Math.random() * 0.6, 0, 0, 7); c.fill(); } } };
    blob('#4c7a4a', 9, 60, 42); blob('#8d8055', 6, 38, 24); blob('#ffffff2e', 60, 80, 9); });
  const earth = at(new THREE.Mesh(new THREE.SphereGeometry(2.6, 64, 48), new THREE.MeshStandardMaterial({map, roughness: 0.8, emissive: '#0a2038', emissiveIntensity: 0.6})), -5.2, 1.7, -1.1); earth.rotation.x = 1.2;
  const air = glow('#4aa3ff', 8.4, 0.5); air.position.copy(earth.position).add(new THREE.Vector3(-0.8, 0.2, 0)); g.add(air, earth);
  const hull = std('#8b939c', 0.45, 0.7), dark = std('#2a3037', 0.5, 0.6), gold = std('#b98a34', 0.35, 0.8);
  g.add(at(box(0.92, 1.12, 0.10, hull, 0.02), 0.25, 0, -0.095), at(box(0.5, 0.6, 0.34, gold, 0.03), 0.25, 0, -0.31));
  for (const y of [-1, 1]) for (let i = 0; i < 3; i++) { const cell = paint(128, 256, (c, w, h) => { c.fillStyle = '#10244e'; c.fillRect(0, 0, w, h); c.strokeStyle = '#5f7fc0'; c.lineWidth = 2; for (let k = 0; k <= w; k += 32) { c.beginPath(); c.moveTo(k, 0); c.lineTo(k, h); c.stroke(); } for (let k = 0; k <= h; k += 32) { c.beginPath(); c.moveTo(0, k); c.lineTo(w, k); c.stroke(); } });
    const wing = at(new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.40, 0.012), new THREE.MeshStandardMaterial({map: cell, roughness: 0.3, metalness: 0.5})), 0.05, y * (0.86 + i * 0.44), -0.30); wing.receiveShadow = true; g.add(wing); }
  g.add(rod([0.05, -2.0, -0.31], [0.05, 2.0, -0.31], 0.018, hull));
  for (const [x, y] of [[-0.11, -0.44], [-0.11, 0.44], [0.61, -0.44], [0.61, 0.44]]) { g.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.013, 0.013, 0.01, 20).rotateX(Math.PI / 2), dark), x, y, 0.002)); }
  const sparks = [0, 1, 2].map(() => { const s = glow('#ffd27a', 0.075, 0.9); g.add(s); return s; });
  return now => { earth.rotation.z = now * 0.000012; sparks.forEach((s, i) => { const u = (now / 1500 + i / 3) % 1; s.position.set(0.29 + u * 0.22, 0, 0.026); s.material.opacity = Math.sin(u * Math.PI) * 0.9; }); };
}

function tower(g) {
  floor(g, '#1a1317', '#3a262c'); pedestal(g, std('#3a2f34', 0.4, 0.5));
  const edge = lit('#ff7a6b', 1.1); for (const [w, d, x, y] of [[0.80, 0.006, 0.25, -0.483], [0.80, 0.006, 0.25, 0.483], [0.006, 0.972, -0.153, 0], [0.006, 0.972, 0.653, 0]]) g.add(at(new THREE.Mesh(new THREE.BoxGeometry(w, d, 0.006), edge), x, y, -0.004));
  const bulbs = []; const letters = [['#ff7a6b', -0.95], ['#ffd166', -0.32], ['#7bd88f', 0.32], ['#6db7ff', 0.95]];
  letters.forEach(([c, y], i) => { const o = at(box(0.42, 0.42, 0.42, std(c, 0.45, 0, {emissive: c, emissiveIntensity: 0.12}), 0.03), -1.35 - (i % 2) * 0.25, y, -0.57); o.rotation.z = i * 0.5; o.castShadow = true; g.add(o); if (i % 2) { const p = at(box(0.42, 0.42, 0.42, std(letters[(i + 1) % 4][0], 0.45), 0.03), -1.6, y, -0.145); p.rotation.z = i; g.add(p); } });
  for (let i = 0; i < 26; i++) { const a = -2.6 + i * 0.2, b = at(new THREE.Mesh(new THREE.SphereGeometry(0.026, 12, 8), lit('#ffd9a0')), -1.9, a, 1.05 - Math.cos(a * 2.4) * 0.12), h = glow('#ffb870', 0.24, 0.5); h.position.copy(b.position); g.add(b, h); bulbs.push([b, h]); }
  const lines = [0.04, 0.09, 0.14, 0.19, 0.24].map(z => { const l = at(new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.003, 0.003), lit('#ff2e4d', 1.3)), 0.40, 0, z); g.add(l); return l; });
  for (const x of [0.275, 0.525]) g.add(at(box(0.016, 0.03, 0.275, std('#1b1417', 0.4, 0.6), 0.005), x, 0, 0.1375));
  return now => { bulbs.forEach(([b, h], i) => { const on = Math.sin(now / 420 + i * 1.3) > -0.2; h.material.opacity = on ? 0.5 : 0.12; }); lines.forEach((l, i) => l.scale.y = l.scale.z = 1 + 0.5 * Math.sin(now / 130 + i)); };
}

function lab(g) {
  floor(g, '#1c242a', '#29343c'); pedestal(g, std('#414c55', 0.4, 0.5));
  const wall = new THREE.Mesh(new THREE.CylinderGeometry(3.1, 3.1, 3.2, 48, 1, true), new THREE.MeshStandardMaterial({map: wallTiles(), color: '#8ea2b8', side: THREE.BackSide, roughness: 0.7, emissive: '#7f93ad', emissiveMap: wallTiles(), emissiveIntensity: 0.32})); wall.rotation.x = Math.PI / 2; wall.position.z = 0.8; g.add(wall);
  for (const y of [-1.2, 1.2]) { const p = at(new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.10, 1.5), lit('#cfe3ff', 0.9)), -1.7, y, 0.35), h = glow('#9cc4ff', 1.7, 0.3); h.position.copy(p.position); g.add(p, h); }
  return () => {};
}

// Flames or lava bubbles inside the forbidden zone: soft lights that rise and fade.
const flatten = m => { for (const k of ['map', 'normalMap', 'emissiveMap']) if (m[k]) { m[k] = m[k].clone(); m[k].repeat.set(9, 9); } return m; };       // for shapes measured in metres
function embers(g, n, height, colors, size = 1) {
  const bits = Array.from({length: n}, (_, i) => { const s = glow(colors[i % colors.length], 0.06, 0); s.userData = {x: 0.295 + Math.random() * 0.21, y: (Math.random() - 0.5) * 0.06, p: Math.random(), v: 0.5 + Math.random() * 0.6}; g.add(s); return s; });
  return now => { for (const s of bits) { const {x, y, p, v} = s.userData, u = (now / 1400 * v + p) % 1; s.position.set(x + Math.sin(u * 5 + p * 9) * 0.006, y, 0.012 + u * height); s.scale.set(0.075 * size * (1 - u * 0.65), 0.075 * size * (1.5 - u * 0.6), 1); s.material.opacity = Math.sin(Math.min(1, u * 3) * Math.PI / 2) * (1 - u) * 0.75; } };
}

function sushi(g) {
  floor(g, '#1d1412', '#33211c'); const wood = std('#6b4125', 0.6), dark = std('#2b1a13', 0.55), red = '#d8402f';
  g.add(at(box(0.94, 1.5, 0.09, dark, 0.02), 0.25, 0, -0.09), at(box(0.7, 1.36, 0.66, wood, 0.02), 0.22, 0, -0.45));
  for (let y = -0.62; y <= 0.63; y += 0.124) g.add(at(box(0.012, 0.03, 0.62, dark, 0.004), 0.575, y, -0.45));                 // slats on the front of the bar
  const wall = at(box(0.06, 5.2, 3.0, std('#3a251c', 0.9), 0.01), -1.75, 0, 0.7); g.add(wall);
  for (const z of [0.18, 0.62]) { g.add(at(box(0.24, 3.2, 0.03, wood, 0.006), -1.58, 0, z)); for (let i = 0; i < 15; i++) { const h = 0.13 + (i * 7 % 5) * 0.022, c = ['#7fa88f', '#c9d6d2', '#9d3b2e', '#d9b36a', '#3f5a78'][(i * 3 + (z > 0.4 ? 2 : 0)) % 5], b = at(new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.042, h, 24).rotateX(Math.PI / 2), std(c, 0.25)), -1.57, -1.42 + i * 0.203, z + 0.015 + h / 2); g.add(b); } }
  for (let i = 0; i < 5; i++) {                                                                                               // cloth above the bar
    const t = paint(128, 128, (c, w) => { c.fillStyle = '#8f2a2a'; c.fillRect(0, 0, w, w); c.strokeStyle = '#f1d9c0'; c.lineWidth = 5; for (const r of [14, 26, 38]) { c.beginPath(); c.arc(64, 78, r, Math.PI, 0); c.stroke(); } });
    g.add(at(box(0.012, 0.54, 0.34, new THREE.MeshStandardMaterial({map: t, roughness: 1}), 0.004), -1.36, -1.14 + i * 0.57, 1.12)); }
  g.add(rod([-1.36, -1.6, 1.3], [-1.36, 1.6, 1.3], 0.014, dark));
  for (const z of [0.155, 0.595]) g.add(at(box(0.02, 3.1, 0.012, lit('#ffb066', 2.2), 0.004), -1.48, 0, z)); const back = new THREE.PointLight('#ff9a55', 1.6, 3, 1.4); back.position.set(-1.1, 0, 0.55); g.add(back);
  const lamps = [[-0.75, -0.95, 0.72], [-0.95, -0.42, 0.86], [-0.95, 0.48, 0.86], [-0.75, 1.02, 0.72]].map(([x, y, z]) => {
    const o = new THREE.Group(); o.position.set(x, y, z); const ball = new THREE.Mesh(new THREE.SphereGeometry(0.10, 32, 20), std(red, 0.8, 0, {emissive: '#ff5a30', emissiveIntensity: 0.75})); ball.scale.z = 1.2; o.add(ball);
    for (let k = -3; k <= 3; k++) { const a = Math.sqrt(1 - (k / 4) ** 2) * 0.101, r = at(new THREE.Mesh(new THREE.TorusGeometry(a, 0.0018, 6, 40), dark), 0, 0, k * 0.03); o.add(r); }
    for (const s of [-1, 1]) o.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.02, 24).rotateX(Math.PI / 2), dark), 0, 0, s * 0.118)); o.add(glow('#ff7a40', 0.62, 0.35), rod([0, 0, 0.12], [0, 0, 1.4], 0.003, dark)); g.add(o); return o; });
  const coals = at(new THREE.Mesh(new THREE.ShapeGeometry(pill(0.25, 0.092)), flatten(ember())), 0.40, 0, 0.0006), rim = at(new THREE.Mesh(new THREE.ShapeGeometry(pill(0.285, 0.122)), std('#17120f', 0.5, 0.6)), 0.40, 0, 0.0003); g.add(rim, coals);
  const steel = std('#5b5552', 0.35, 0.9); for (let i = 0; i < 11; i++) g.add(rod([0.29 + i * 0.022, -0.043, 0.022], [0.29 + i * 0.022, 0.043, 0.022], 0.0016, steel));
  g.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.037, 0.034, 0.002, 48).rotateX(Math.PI / 2), std('#e9e4da', 0.3)), 0.14, -0.33, 0.0002), at(new THREE.Mesh(new THREE.CircleGeometry(0.031, 48), std('#2a100a', 0.1)), 0.14, -0.33, 0.00135));   // soy dish
  const fire = embers(g, 24, 0.12, ['#ff8a2a', '#ffc04a', '#ff5a1a'], 1.3);
  return now => { fire(now); lamps.forEach((o, i) => o.rotation.x = Math.sin(now / 1700 + i) * 0.025); coals.material.emissiveIntensity = 2.6 + 0.7 * Math.sin(now / 260); };
}

function cave(g) {
  const lavaMap = paint(512, 512, (c, w) => { c.fillStyle = '#ff6a12'; c.fillRect(0, 0, w, w); for (let i = 0; i < 260; i++) { const x = Math.random() * w, y = Math.random() * w, r = 10 + Math.random() * 34; c.fillStyle = ['#5a1406', '#8a1f07', '#ffb02e', '#2c0c07'][i % 4]; c.beginPath(); for (let k = 0; k < 9; k++) { const a = k / 9 * 6.283, q = r * (0.6 + Math.random() * 0.5); c.lineTo(x + q * Math.cos(a), y + q * Math.sin(a)); } c.fill(); } }); lavaMap.wrapS = lavaMap.wrapT = THREE.RepeatWrapping; lavaMap.repeat.set(3, 3);
  const pool = at(new THREE.Mesh(new THREE.CircleGeometry(6, 64), new THREE.MeshBasicMaterial({map: lavaMap, color: '#c9a090'})), 0, 0, -0.95); g.add(pool);
  const stone = [std('#3a3440', 0.95), std('#2c2732', 0.95), std('#4a4048', 0.95)]; for (const m of stone) m.flatShading = true;
  const rock = (x, y, z, sx, sy, sz, i) => { const o = at(new THREE.Mesh(new THREE.IcosahedronGeometry(1, 1), stone[i % 3]), x, y, z); o.scale.set(sx, sy, sz); o.rotation.set(i * 1.3, i * 0.7, i * 2.1); g.add(o); };
  const top = at(new THREE.Mesh(new THREE.CylinderGeometry(0.72, 0.36, 0.95, 11, 3).rotateX(Math.PI / 2), stone[0]), 0.25, 0, -0.52); g.add(top);                    // the pillar under the table
  for (let i = 0; i < 26; i++) { const a = Math.PI * (0.42 + 1.16 * i / 25), r = 2.5 + (i * 7 % 5) * 0.12; rock(0.2 + r * Math.cos(a), r * Math.sin(a), -0.35 + (i * 5 % 7) * 0.28, 0.42, 0.42, 0.55 + (i % 4) * 0.22, i); }
  for (let i = 0; i < 18; i++) { const a = Math.PI * (0.45 + 1.1 * i / 17), h = 0.35 + (i * 3 % 5) * 0.13, o = at(new THREE.Mesh(new THREE.ConeGeometry(0.09 + (i % 3) * 0.03, h, 7), stone[i % 3]), 0.2 + 1.9 * Math.cos(a), 1.9 * Math.sin(a), 1.45 - h / 2); o.rotation.x = -Math.PI / 2; g.add(o); }
  for (const [x, y, z, c, s] of [[-1.35, -1.1, -0.35, '#a06bff', 1], [-1.5, 1.0, -0.3, '#4fd6ff', 1.1], [-1.75, 0.1, -0.2, '#ff7ad0', 0.8]]) {                          // crystals
    const m = std(c, 0.15, 0, {emissive: c, emissiveIntensity: 0.55}); for (let k = 0; k < 5; k++) { const h = (0.3 + (k * 3 % 4) * 0.09) * s, o = at(new THREE.Mesh(new THREE.ConeGeometry(0.05 * s, h, 6).rotateX(Math.PI / 2), m), x + Math.cos(k * 1.3) * 0.09, y + Math.sin(k * 1.3) * 0.12, z + h / 3); o.rotation.x = Math.sin(k * 2) * 0.4; o.rotation.y = Math.cos(k * 2) * 0.35; g.add(o); } const h = glow(c, 1.0, 0.35); h.position.set(x, y, z + 0.1); g.add(h); }
  const gold = std('#f0b93a', 0.25, 0.9); for (const [x, y] of [[-0.42, -0.62], [-0.45, 0.66]]) { rock(x, y, -0.33, 0.24, 0.22, 0.2, 4); for (let i = 0; i < 46; i++) { const a = i * 2.4, r = 0.14 * Math.sqrt(1 - i / 50) , c = at(new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.005, 20).rotateX(Math.PI / 2), gold), x + r * Math.cos(a), y + r * Math.sin(a), -0.15 + i * 0.0021); c.rotation.set(Math.sin(i) * 0.5, Math.cos(i * 1.7) * 0.5, 0); g.add(c); } }
  const wood = std('#4b3020', 0.8), torches = [[-0.75, -1.05, 0.2], [-0.75, 1.08, 0.2]].map(([x, y, z]) => { g.add(rod([x, y, -0.8], [x, y, z], 0.018, wood)); const a = glow('#ff9a3a', 0.8, 0.7), b = glow('#ffe0a0', 0.26, 0.9); a.position.set(x, y, z + 0.06); b.position.set(x, y, z + 0.05); g.add(a, b); return [a, b]; });
  const flow = lavaMap.clone(); flow.repeat.set(4, 4); const river = at(new THREE.Mesh(new THREE.ShapeGeometry(pill(0.25, 0.092)), new THREE.MeshBasicMaterial({map: flow, toneMapped: false})), 0.40, 0, 0.0006), bank = at(new THREE.Mesh(new THREE.ShapeGeometry(pill(0.285, 0.122)), std('#1d181f', 1)), 0.40, 0, 0.0003); g.add(bank, river);
  g.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.036, 0.038, 0.002, 8).rotateX(Math.PI / 2), std('#8d8496', 0.7)), 0.15, 0.24, 0.0002));                        // altar
  const heat = embers(g, 20, 0.15, ['#ff5a1a', '#ff9a2a', '#ffcf5a']);
  return now => { heat(now); flow.offset.set(now * 0.00003, Math.sin(now / 5000) * 0.1); lavaMap.offset.x = now * 0.000006; torches.forEach(([a, b], i) => { const f = 1 + 0.12 * Math.sin(now / 90 + i * 2) + 0.08 * Math.sin(now / 37 + i); a.scale.setScalar(0.8 * f); b.scale.set(0.2 * f, 0.3 * f, 1); }); };
}

export function surroundings(key) { const g = new THREE.Group(); g.userData.tick = ({theatre, space, tower, sushi, cave, lab}[key] || lab)(g); return g; }

// Extra detail on simulated objects. The simulated shape stays visible and unchanged.
export function detail(name, mesh, size) {
  if (name === 'vial_glass') { mesh.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.0075, 0.0085, 0.006, 24).rotateX(Math.PI / 2), std('#c7d0d6', 0.3, 0.8)), 0, 0, size[2] + 0.003), at(box(0.0246, 0.0246, 0.016, std('#f4f6f6', 0.8), 0.003), 0, 0, -0.004)); }
  if (name === 'clamp_grip') for (const s of [-1, 1]) { const r = new THREE.Mesh(new THREE.TorusGeometry(0.0055, 0.0016, 10, 28), std('#d5dce0', 0.2, 1)); r.position.set(-0.0145, s * 0.0055, 0); r.castShadow = true; mesh.add(r); }
  if (name === 'fuse_body') for (const s of [-1, 1]) mesh.add(at(box(0.0208, 0.0208, 0.008, std('#d9b45a', 0.25, 1), 0.002), 0, 0, s * 0.0141));
  if (name === 'battery_body') { mesh.add(at(box(0.0405, 0.0265, 0.007, std('#ffb347', 0.5, 0, {emissive: '#ff9d1f', emissiveIntensity: 0.35}), 0.002), 0, 0, 0.004)); for (const s of [-1, 1]) mesh.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.004, 0.004, 0.004, 20).rotateX(Math.PI / 2), std('#d8dee2', 0.2, 1)), s * 0.011, 0, 0.0155)); }
  const fish = {salmon_body: '#ff8250', tuna_body: '#c62f3f', shrimp_body: '#ff9f7a'}[name];
  if (fish) { mesh.add(at(box(0.0425, 0.0252, 0.009, std(fish, 0.3), 0.004), 0, 0, 0.0085)); for (let i = -2; i <= 2; i++) mesh.add(at(box(0.0016, 0.0236, 0.0012, std(name === 'tuna_body' ? '#e0606c' : '#ffe4d6', 0.4), 0.0005), i * 0.0075, 0, 0.0131)); }
  if (name === 'roll_body') { const disc = (r, c, z) => at(new THREE.Mesh(new THREE.CircleGeometry(r, 32), std(c, 0.7)), 0, 0, z); mesh.add(disc(0.0098, '#f7f4ea', 0.0132), disc(0.0042, '#ff8250', 0.0134)); }
  if (name === 'idol_body') { const eye = lit('#7ff5d0', 1.3); for (const y of [-0.0045, 0.0045]) mesh.add(at(new THREE.Mesh(new THREE.BoxGeometry(0.001, 0.004, 0.003), eye), 0.0122, y, 0.011)); mesh.add(at(box(0.0246, 0.0246, 0.004, std('#c98f1e', 0.3, 0.9), 0.001), 0, 0, 0.002), at(box(0.001, 0.010, 0.002, std('#7a4d0c', 0.5), 0.0004), 0.0122, 0, 0.0055)); }
  if (name === 'ruby_body' || name === 'emerald_body') { const h = glow(name[0] === 'r' ? '#ff4a6a' : '#4affa0', 0.06, 0.4); h.position.z = 0.012; mesh.add(h); }
  if (name === 'crystal_body') { const h = glow('#7fe3ff', 0.075, 0.5); h.position.z = 0.02; mesh.add(h); }
}
export function skin(n, look) {
  const P = o => new THREE.MeshPhysicalMaterial(o), cube = {red_cube: '#f0503f', blue_cube: '#3f8cf0', green_cube: '#3fbf72', yellow_cube: '#ffc83d'}[n];
  if (cube) return P({color: cube, roughness: 0.38, clearcoat: 0.6});
  if (n === 'table') return P({color: look.table, roughness: 0.72, metalness: look === LOOK.space ? 0.5 : 0.05});
  if (n.startsWith('tray') && look === LOOK.sushi) return P({color: '#23191b', roughness: 0.2, clearcoat: 1});
  if (n.startsWith('tray') && look === LOOK.cave) return P({color: '#a8712c', roughness: 0.45, metalness: 0.45});
  if (['salmon_body', 'tuna_body', 'shrimp_body'].includes(n)) return P({color: '#f8f5ec', roughness: 0.95});
  if (n === 'roll_body') return P({color: '#16231c', roughness: 0.7});
  if (n === 'ruby_body') return P({color: '#e8143c', roughness: 0.04, clearcoat: 1, emissive: '#7a0018', emissiveIntensity: 0.6});
  if (n === 'emerald_body') return P({color: '#12b968', roughness: 0.04, clearcoat: 1, emissive: '#005a2c', emissiveIntensity: 0.6});
  if (n === 'gold_bar_body' || n === 'idol_body') return P({color: '#f2b632', roughness: 0.22, metalness: 0.9});
  if (n.startsWith('tray')) return look === LOOK.space ? P({color: '#d59b3a', metalness: 0.5, roughness: 0.4}) : P({color: '#cfd8dc', metalness: 0.95, roughness: 0.24});
  if (n === 'needle_hub') return P({color: '#ffb300', roughness: 0.35, clearcoat: 0.6});
  if (n === 'needle_shaft' || n.startsWith('clamp')) return P({color: '#dbe2e6', metalness: 1, roughness: 0.17});
  if (n === 'gauze_pad') return P({color: '#fbfbf5', roughness: 1});
  if (n === 'vial_glass') return P({color: '#9fd8e8', roughness: 0.08, transparent: true, opacity: 0.72, clearcoat: 1});
  if (n === 'fuse_body') return P({color: '#e8f4f7', roughness: 0.12, clearcoat: 1});
  if (n === 'battery_body') return P({color: '#23282d', roughness: 0.45, clearcoat: 0.4});
  if (n === 'crystal_body') return P({color: '#8feaff', roughness: 0.05, emissive: '#29b6e8', emissiveIntensity: 0.7, clearcoat: 1});
  if (n === 'vessel_tube') return look === LOOK.space ? cable() : look === LOOK.sushi || look === LOOK.cave ? ember() : look === LOOK.tower ? P({color: '#331018', emissive: '#ff2e4d', emissiveIntensity: 0.9}) : P({color: '#c4141e', roughness: 0.2, clearcoat: 1});
  if (n.startsWith('pad_')) return P({color: '#14191c', roughness: 0.7});
  if (['shoulder', 'elbow', 'wrist_hub', 'palm', 'base_column'].includes(n)) return P({color: '#20272c', roughness: 0.32, metalness: 0.55, clearcoat: 0.6});
  return P({color: '#f1f3f4', roughness: 0.28, clearcoat: 0.9, clearcoatRoughness: 0.15});
}
