// The colours and light of each scene, and the plain skin of every simulated shape.
import * as THREE from 'three';
import {RoundedBoxGeometry} from './vendor/RoundedBoxGeometry.js';
import {cable, ember} from './real.js';
import {glow} from './rooms.js';

// env: strength of the room's own light. metal: the same for metal. sunI: the lamp above the table.
export const LOOK = {
  theatre: {
    accent: '#6fd3c1',
    bg: '#39403f',
    sun: '#fff6e8',
    sunI: 2.0,
    zone: '#ff4b3e',
    env: 0.55,
    metal: 0.95,
  },
  studio: {
    accent: '#ffb36b',
    bg: '#3a3f3d',
    sun: '#fff1da',
    sunI: 2.2,
    zone: '#ff4b3e',
    env: 0.55,
    metal: 1.0,
  },
  music: {
    accent: '#f3c969',
    bg: '#3a221a',
    sun: '#ffe9c9',
    sunI: 2.1,
    zone: '#ff5a4a',
    env: 0.6,
    metal: 1.0,
  },
  cafe: {
    accent: '#8fd6a8',
    bg: '#2e2b2c',
    sun: '#ffeeda',
    sunI: 2.1,
    zone: '#ff6a3a',
    env: 0.6,
    metal: 1.0,
  },
  space: {
    accent: '#ffb347',
    bg: '#010206',
    blur: 0,
    metal: 0.55,
    sun: '#ffffff',
    sunI: 3.2,
    zone: '#ff8a1f',
    env: 0.2,
  },
  tower: {
    accent: '#ff8f7a',
    bg: '#33291b',
    sun: '#fff0da',
    sunI: 2.0,
    zone: '#ff2e4d',
    env: 0.55,
    metal: 0.95,
  },
  sushi: {
    accent: '#ff9db0',
    bg: '#1d130b',
    sun: '#ffe3c0',
    sunI: 2.2,
    zone: '#ff6a1f',
    env: 0.42,
    metal: 0.8,
  },
  cave: {
    accent: '#b9a0ff',
    bg: '#0b070b',
    sun: '#ffdcb0',
    sunI: 2.5,
    zone: '#ff5a1a',
    env: 0.22,
    metal: 0.8,
  },
  lab: {
    accent: '#8fc4ff',
    bg: '#2b3630',
    sun: '#f7f9ff',
    sunI: 2.0,
    zone: '#ff4b3e',
    env: 0.5,
    metal: 0.9,
  },
};
for (const k in LOOK) Object.assign(LOOK[k], {key: k, fog: [40, 80]});
const std = (color, roughness = 0.6, metalness = 0, more = {}) =>
  new THREE.MeshStandardMaterial({color, roughness, metalness, ...more});
const lit = (color, k = 1) =>
  new THREE.MeshBasicMaterial({color: new THREE.Color(color).multiplyScalar(k), toneMapped: false});
const box = (w, d, h, m, r = 0.01) => new THREE.Mesh(new RoundedBoxGeometry(w, d, h, 3, r), m);
const at = (o, x, y, z) => {
  o.position.set(x, y, z);
  return o;
};

// Extra detail on simulated objects. The simulated shape stays visible and unchanged.
export function detail(name, mesh, size) {
  if (name === 'vial_glass') {
    mesh.add(
      at(
        new THREE.Mesh(
          new THREE.CylinderGeometry(0.0075, 0.0085, 0.006, 24).rotateX(Math.PI / 2),
          std('#c7d0d6', 0.3, 0.8),
        ),
        0,
        0,
        size[2] + 0.003,
      ),
      at(box(0.0246, 0.0246, 0.016, std('#f4f6f6', 0.8), 0.003), 0, 0, -0.004),
    );
  }
  if (name === 'clamp_grip')
    for (const s of [-1, 1]) {
      const r = new THREE.Mesh(
        new THREE.TorusGeometry(0.0055, 0.0016, 10, 28),
        std('#d5dce0', 0.2, 1),
      );
      r.position.set(-0.0145, s * 0.0055, 0);
      r.castShadow = true;
      mesh.add(r);
    }
  if (name === 'fuse_body')
    for (const s of [-1, 1])
      mesh.add(at(box(0.0208, 0.0208, 0.008, std('#d9b45a', 0.25, 1), 0.002), 0, 0, s * 0.0141));
  if (name === 'battery_body') {
    mesh.add(
      at(
        box(
          0.0405,
          0.0265,
          0.007,
          std('#ffb347', 0.5, 0, {emissive: '#ff9d1f', emissiveIntensity: 0.35}),
          0.002,
        ),
        0,
        0,
        0.004,
      ),
    );
    for (const s of [-1, 1])
      mesh.add(
        at(
          new THREE.Mesh(
            new THREE.CylinderGeometry(0.004, 0.004, 0.004, 20).rotateX(Math.PI / 2),
            std('#d8dee2', 0.2, 1),
          ),
          s * 0.011,
          0,
          0.0155,
        ),
      );
  }
  const fish = {salmon_body: '#ff8250', tuna_body: '#c62f3f', shrimp_body: '#ff9f7a'}[name];
  if (fish) {
    mesh.add(at(box(0.0425, 0.0252, 0.009, std(fish, 0.3), 0.004), 0, 0, 0.0085));
    for (let i = -2; i <= 2; i++)
      mesh.add(
        at(
          box(
            0.0016,
            0.0236,
            0.0012,
            std(name === 'tuna_body' ? '#e0606c' : '#ffe4d6', 0.4),
            0.0005,
          ),
          i * 0.0075,
          0,
          0.0131,
        ),
      );
  }
  if (name === 'roll_body') {
    const disc = (r, c, z) =>
      at(new THREE.Mesh(new THREE.CircleGeometry(r, 32), std(c, 0.7)), 0, 0, z);
    mesh.add(disc(0.0098, '#f7f4ea', 0.0132), disc(0.0042, '#ff8250', 0.0134));
  }
  if (name === 'idol_body') {
    const eye = lit('#7ff5d0', 1.3);
    for (const y of [-0.0045, 0.0045])
      mesh.add(
        at(new THREE.Mesh(new THREE.BoxGeometry(0.001, 0.004, 0.003), eye), 0.0122, y, 0.011),
      );
    mesh.add(
      at(box(0.0246, 0.0246, 0.004, std('#c98f1e', 0.3, 0.9), 0.001), 0, 0, 0.002),
      at(box(0.001, 0.01, 0.002, std('#7a4d0c', 0.5), 0.0004), 0.0122, 0, 0.0055),
    );
  }
  if (name === 'ruby_body' || name === 'emerald_body') {
    const h = glow(name[0] === 'r' ? '#ff4a6a' : '#4affa0', 0.06, 0.4);
    h.position.z = 0.012;
    mesh.add(h);
  }
  if (name === 'crystal_body') {
    const h = glow('#7fe3ff', 0.075, 0.5);
    h.position.z = 0.02;
    mesh.add(h);
  }
}
export function skin(n, look) {
  const P = o => new THREE.MeshPhysicalMaterial(o),
    cube = {
      red_cube: '#f0503f',
      blue_cube: '#3f8cf0',
      green_cube: '#3fbf72',
      yellow_cube: '#ffc83d',
    }[n];
  if (cube) return P({color: cube, roughness: 0.38, clearcoat: 0.6});
  if (n === 'table') return P({color: '#4a4f52', roughness: 0.72});
  if (n.startsWith('tray') && look === LOOK.sushi)
    return P({color: '#23191b', roughness: 0.2, clearcoat: 1});
  if (n.startsWith('tray') && look === LOOK.cave)
    return P({color: '#a8712c', roughness: 0.45, metalness: 0.45});
  if (['salmon_body', 'tuna_body', 'shrimp_body'].includes(n))
    return P({color: '#f8f5ec', roughness: 0.95});
  if (n === 'roll_body') return P({color: '#16231c', roughness: 0.7});
  if (n === 'ruby_body')
    return P({
      color: '#e8143c',
      roughness: 0.04,
      clearcoat: 1,
      emissive: '#7a0018',
      emissiveIntensity: 0.6,
    });
  if (n === 'emerald_body')
    return P({
      color: '#12b968',
      roughness: 0.04,
      clearcoat: 1,
      emissive: '#005a2c',
      emissiveIntensity: 0.6,
    });
  if (n === 'gold_bar_body' || n === 'idol_body')
    return P({color: '#f2b632', roughness: 0.22, metalness: 0.9});
  if (n.startsWith('tray'))
    return look === LOOK.space
      ? P({color: '#d59b3a', metalness: 0.5, roughness: 0.4})
      : P({color: '#cfd8dc', metalness: 0.95, roughness: 0.24});
  if (n === 'needle_hub') return P({color: '#ffb300', roughness: 0.35, clearcoat: 0.6});
  if (n === 'needle_shaft' || n.startsWith('clamp'))
    return P({color: '#dbe2e6', metalness: 1, roughness: 0.17});
  if (n === 'gauze_pad') return P({color: '#fbfbf5', roughness: 1});
  if (n === 'vial_glass')
    return P({color: '#9fd8e8', roughness: 0.08, transparent: true, opacity: 0.72, clearcoat: 1});
  if (n === 'fuse_body') return P({color: '#e8f4f7', roughness: 0.12, clearcoat: 1});
  if (n === 'battery_body') return P({color: '#23282d', roughness: 0.45, clearcoat: 0.4});
  if (n === 'crystal_body')
    return P({
      color: '#8feaff',
      roughness: 0.05,
      emissive: '#29b6e8',
      emissiveIntensity: 0.7,
      clearcoat: 1,
    });
  if (n === 'vessel_tube')
    return look === LOOK.space
      ? cable()
      : look === LOOK.sushi || look === LOOK.cave
        ? ember()
        : look === LOOK.tower
          ? P({color: '#331018', emissive: '#ff2e4d', emissiveIntensity: 0.9})
          : P({color: '#c4141e', roughness: 0.2, clearcoat: 1});
  if (n.startsWith('pad_')) return P({color: '#14191c', roughness: 0.7});
  if (['shoulder', 'elbow', 'wrist_hub', 'palm', 'base_column'].includes(n))
    return P({color: '#20272c', roughness: 0.32, metalness: 0.55, clearcoat: 0.6});
  return P({color: '#f1f3f4', roughness: 0.28, clearcoat: 0.9, clearcoatRoughness: 0.15});
}
