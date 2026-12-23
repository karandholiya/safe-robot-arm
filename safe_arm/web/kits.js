// The surroundings of each scene. Decoration only: nothing here is used by the safety checks.
import * as THREE from 'three';
import {RoundedBoxGeometry} from './vendor/RoundedBoxGeometry.js';

export const LOOK = {
  theatre: {accent: '#6fd3c1', bg: '#0b1416', fog: [2.6, 6.2], sun: '#fff3df', sunI: 3.1, table: '#1f6a68', zone: '#ff4b3e', env: 0.32},
  space: {accent: '#ffb347', bg: '#05070d', fog: [30, 60], sun: '#ffffff', sunI: 3.4, table: '#3c4a5c', zone: '#ff8a1f', env: 0.28},
  tower: {accent: '#ff7a6b', bg: '#120d10', fog: [2.8, 6.5], sun: '#ffe6d6', sunI: 2.7, table: '#2b2529', zone: '#ff2e4d', env: 0.3},
  lab: {accent: '#8fc4ff', bg: '#0f1317', fog: [2.8, 6.5], sun: '#f3f7ff', sunI: 2.8, table: '#39434c', zone: '#ff4b3e', env: 0.36},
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

function theatre(g) {
  floor(g, '#142326', '#1c2f33'); pedestal(g, std('#3a4649', 0.4, 0.6));
  const sheet = std('#17595a', 0.95); g.add(at(box(0.86, 1.02, 0.20, sheet, 0.03), 0.25, 0, -0.145));
  const wall = new THREE.Mesh(new THREE.CylinderGeometry(3.1, 3.1, 3.2, 48, 1, true), std('#1a2c30', 0.85, 0, {side: THREE.BackSide})); wall.rotation.x = Math.PI / 2; wall.position.z = 0.8; g.add(wall);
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
  const field = at(new THREE.Mesh(new THREE.ShapeGeometry(pill(0.25, 0.092)), std('#b9786a', 0.6)), 0.40, 0, 0.0006); field.receiveShadow = true;
  const rim = at(new THREE.Mesh(new THREE.ShapeGeometry(pill(0.285, 0.122)), std('#e9efed', 0.95)), 0.40, 0, 0.0003); rim.receiveShadow = true; g.add(rim, field);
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
  floor(g, '#171d22', '#212a31'); pedestal(g, std('#414c55', 0.4, 0.5));
  for (const y of [-1.2, 1.2]) { const p = at(new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.10, 1.5), lit('#cfe3ff', 0.9)), -1.7, y, 0.35), h = glow('#9cc4ff', 1.7, 0.3); h.position.copy(p.position); g.add(p, h); }
  return () => {};
}

export function surroundings(key) { const g = new THREE.Group(); g.userData.tick = ({theatre, space, tower, lab}[key] || lab)(g); return g; }

// Extra detail on simulated objects. The simulated shape stays visible and unchanged.
export function detail(name, mesh, size) {
  if (name === 'vial_glass') { mesh.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.0075, 0.0085, 0.006, 24).rotateX(Math.PI / 2), std('#c7d0d6', 0.3, 0.8)), 0, 0, size[2] + 0.003), at(box(0.0246, 0.0246, 0.016, std('#f4f6f6', 0.8), 0.003), 0, 0, -0.004)); }
  if (name === 'clamp_grip') for (const s of [-1, 1]) { const r = new THREE.Mesh(new THREE.TorusGeometry(0.0055, 0.0016, 10, 28), std('#d5dce0', 0.2, 1)); r.position.set(-0.0145, s * 0.0055, 0); r.castShadow = true; mesh.add(r); }
  if (name === 'fuse_body') for (const s of [-1, 1]) mesh.add(at(box(0.0208, 0.0208, 0.008, std('#d9b45a', 0.25, 1), 0.002), 0, 0, s * 0.0141));
  if (name === 'battery_body') { mesh.add(at(box(0.0405, 0.0265, 0.007, std('#ffb347', 0.5, 0, {emissive: '#ff9d1f', emissiveIntensity: 0.35}), 0.002), 0, 0, 0.004)); for (const s of [-1, 1]) mesh.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.004, 0.004, 0.004, 20).rotateX(Math.PI / 2), std('#d8dee2', 0.2, 1)), s * 0.011, 0, 0.0155)); }
  if (name === 'crystal_body') { const h = glow('#7fe3ff', 0.075, 0.5); h.position.z = 0.02; mesh.add(h); }
}
export function skin(n, look) {
  const P = o => new THREE.MeshPhysicalMaterial(o), cube = {red_cube: '#f0503f', blue_cube: '#3f8cf0', green_cube: '#3fbf72', yellow_cube: '#ffc83d'}[n];
  if (cube) return P({color: cube, roughness: 0.38, clearcoat: 0.6});
  if (n === 'table') return P({color: look.table, roughness: 0.72, metalness: look === LOOK.space ? 0.5 : 0.05});
  if (n.startsWith('tray')) return look === LOOK.space ? P({color: '#d59b3a', metalness: 0.5, roughness: 0.4}) : P({color: '#cfd8dc', metalness: 0.95, roughness: 0.24});
  if (n === 'needle_hub') return P({color: '#ffb300', roughness: 0.35, clearcoat: 0.6});
  if (n === 'needle_shaft' || n.startsWith('clamp')) return P({color: '#dbe2e6', metalness: 1, roughness: 0.17});
  if (n === 'gauze_pad') return P({color: '#fbfbf5', roughness: 1});
  if (n === 'vial_glass') return P({color: '#9fd8e8', roughness: 0.08, transparent: true, opacity: 0.72, clearcoat: 1});
  if (n === 'fuse_body') return P({color: '#e8f4f7', roughness: 0.12, clearcoat: 1});
  if (n === 'battery_body') return P({color: '#23282d', roughness: 0.45, clearcoat: 0.4});
  if (n === 'crystal_body') return P({color: '#8feaff', roughness: 0.05, emissive: '#29b6e8', emissiveIntensity: 0.7, clearcoat: 1});
  if (n === 'vessel_tube') return look === LOOK.space ? P({color: '#33210c', roughness: 0.5, emissive: '#ff8a1f', emissiveIntensity: 0.5}) : look === LOOK.tower ? P({color: '#331018', emissive: '#ff2e4d', emissiveIntensity: 0.9}) : P({color: '#c4141e', roughness: 0.2, clearcoat: 1});
  if (n.startsWith('pad_')) return P({color: '#14191c', roughness: 0.7});
  if (['shoulder', 'elbow', 'wrist_hub', 'palm', 'base_column'].includes(n)) return P({color: '#20272c', roughness: 0.32, metalness: 0.55, clearcoat: 0.6});
  return P({color: '#f1f3f4', roughness: 0.28, clearcoat: 0.9, clearcoatRoughness: 0.15});
}
