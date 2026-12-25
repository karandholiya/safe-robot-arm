// The room around each table. Decoration only: nothing here is used by the safety checks,
// and everything stands where the arm cannot reach.
import * as THREE from 'three';
import {RoundedBoxGeometry} from './vendor/RoundedBoxGeometry.js';
import {picture, prop, room, surface} from './assets.js';
import {ember, tissue} from './real.js';

const FLOOR = -0.78,
  V = (...a) => new THREE.Vector3(...a);
const std = (color, roughness = 0.6, metalness = 0, more = {}) =>
  new THREE.MeshStandardMaterial({color, roughness, metalness, ...more});
const lit = (color, k = 1) =>
  new THREE.MeshBasicMaterial({color: new THREE.Color(color).multiplyScalar(k), toneMapped: false});
const at = (o, x, y, z) => {
    o.position.set(x, y, z);
    return o;
  },
  solid = o => {
    o.castShadow = o.receiveShadow = true;
    return o;
  };
function box(w, d, h, m, r = 0.006, k = 0) {
  // k: photo repeats per metre, the same on every side
  const g = new RoundedBoxGeometry(w, d, h, 3, r);
  if (k) {
    const p = g.attributes.position,
      n = g.attributes.normal,
      u = g.attributes.uv;
    for (let i = 0; i < p.count; i++) {
      const X = Math.abs(n.getX(i)),
        Y = Math.abs(n.getY(i)),
        Z = Math.abs(n.getZ(i));
      Z >= X && Z >= Y
        ? u.setXY(i, p.getX(i) * k, p.getY(i) * k)
        : X > Y
          ? u.setXY(i, p.getZ(i) * k, p.getY(i) * k)
          : u.setXY(i, p.getZ(i) * k, p.getX(i) * k);
    }
  }
  return solid(new THREE.Mesh(g, m));
}
const rod = (a, b, r, m) => {
  const A = V(...a),
    B = V(...b),
    d = B.clone().sub(A),
    o = solid(new THREE.Mesh(new THREE.CylinderGeometry(r, r, d.length(), 24), m));
  o.position.copy(A).addScaledVector(d, 0.5);
  o.quaternion.setFromUnitVectors(V(0, 1, 0), d.normalize());
  return o;
};
export const paint = (w, h, fn) => {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  fn(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
};
function pill(w, h) {
  const s = new THREE.Shape(),
    r = h / 2,
    x = w / 2 - r;
  s.absarc(x, 0, r, -Math.PI / 2, Math.PI / 2);
  s.absarc(-x, 0, r, Math.PI / 2, Math.PI * 1.5);
  return s;
}
const patch = (w, h, z, m) => {
  const o = at(new THREE.Mesh(new THREE.ShapeGeometry(pill(w, h)), m), 0.4, 0, z);
  o.receiveShadow = true;
  return o;
};

let halo;
export function glow(color, size, opacity = 0.6, soft = false) {
  // a soft light spot, or a puff of steam
  halo ??= paint(128, 128, g => {
    const r = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    r.addColorStop(0, '#fff');
    r.addColorStop(0.25, '#ffffff88');
    r.addColorStop(1, '#ffffff00');
    g.fillStyle = r;
    g.fillRect(0, 0, 128, 128);
  });
  const s = new THREE.Sprite(
    new THREE.SpriteMaterial({
      map: halo,
      color,
      transparent: true,
      opacity,
      ...(!soft && {blending: THREE.AdditiveBlending}),
      depthWrite: false,
    }),
  );
  s.scale.setScalar(size);
  return s;
}

// ---- what every photographed room needs ----
function place(g, key, opts) {
  g.add(room(key, opts));
  const shade = at(
    new THREE.Mesh(new THREE.CircleGeometry(3, 48), new THREE.ShadowMaterial({opacity: 0.38})),
    0.2,
    0,
    FLOOR + 0.004,
  );
  shade.receiveShadow = true;
  const dark = at(
    new THREE.Mesh(
      new THREE.PlaneGeometry(2.6, 2.6),
      new THREE.MeshBasicMaterial({
        map: paint(128, 128, c => {
          const r = c.createRadialGradient(64, 64, 8, 64, 64, 62);
          r.addColorStop(0, '#000000b0');
          r.addColorStop(0.5, '#00000060');
          r.addColorStop(1, '#0000');
          c.fillStyle = r;
          c.fillRect(0, 0, 128, 128);
        }),
        transparent: true,
        depthWrite: false,
      }),
    ),
    0.12,
    0,
    FLOOR + 0.006,
  );
  g.add(shade, dark);
}
const TOP = [-0.15, 0.65, -0.48, 0.48],
  BACK = [-0.62, -0.19, -0.62, 0.62];
function legs(g, m, [x0, x1, y0, y1], {t = 0.05, k = 0, z = -0.04, apron = 0.09} = {}) {
  for (const x of [x0 + t, x1 - t])
    for (const y of [y0 + t, y1 - t])
      g.add(at(box(t, t, z - FLOOR, m, 0.004, k), x, y, (z + FLOOR) / 2));
  if (apron) {
    for (const y of [y0 + t, y1 - t])
      g.add(at(box(x1 - x0 - 3 * t, 0.018, apron, m, 0.003, k), (x0 + x1) / 2, y, z - apron / 2));
    for (const x of [x0 + t, x1 - t])
      g.add(at(box(0.018, y1 - y0 - 3 * t, apron, m, 0.003, k), x, (y0 + y1) / 2, z - apron / 2));
  }
}
function shelf(g, top, leg, k = 0, t = 0.03) {
  // a second table behind the robot, for the things that belong to the room
  const [x0, x1, y0, y1] = BACK;
  g.add(at(box(x1 - x0, y1 - y0, t, top, 0.005, k), (x0 + x1) / 2, (y0 + y1) / 2, -0.012 - t / 2));
  legs(g, leg, BACK, {t: 0.04, k, z: -0.012 - t, apron: 0.05});
}
const onShelf = (name, opts) =>
  prop(name, {...opts, inside: BACK.map((v, i) => v + (i % 2 ? -0.015 : 0.015))}); // things on that table
const Z = -0.012; // the height of that second table

function screen(g, x, y, z, turn, tilt, draw) {
  const c = document.createElement('canvas');
  c.width = 640;
  c.height = 400;
  const ctx = c.getContext('2d'),
    t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  const o = new THREE.Group(),
    shell = std('#d9dedd', 0.45),
    dark = std('#1a1f22', 0.4, 0.2);
  o.add(
    box(0.36, 0.045, 0.245, shell, 0.012),
    at(box(0.335, 0.006, 0.215, dark, 0.003), 0, -0.021, 0.004),
  );
  const s = at(
    new THREE.Mesh(new THREE.PlaneGeometry(0.32, 0.2), new THREE.MeshBasicMaterial({map: t})),
    0,
    -0.0245,
    0.004,
  );
  s.rotation.x = Math.PI / 2;
  o.add(s);
  o.position.set(x, y, z);
  o.rotation.set(tilt, 0, turn, 'ZYX');
  g.add(o);
  let last = 0;
  draw(ctx, 0);
  return now => {
    if (now - last < 60) return;
    last = now;
    draw(ctx, now / 1000);
    t.needsUpdate = true;
  };
}

function theatre(g) {
  place(g, 'theatre', {turn: TURN.theatre, gain: 0.95});
  const steel = std('#c9d0d2', 0.3, 1),
    white = std('#e8ecec', 0.4);
  const foot = std('#6f797d', 0.55, 0.8);
  g.add(
    at(box(0.09, 0.09, 0.62, foot, 0.01), 0.25, 0, -0.42),
    at(box(0.62, 0.07, 0.045, foot, 0.01), 0.25, 0, -0.7),
    at(box(0.07, 0.56, 0.045, foot, 0.01), 0.25, 0, -0.7),
  );
  for (const [x, y] of [
    [-0.02, 0],
    [0.52, 0],
    [0.25, -0.24],
    [0.25, 0.24],
  ]) {
    const w = solid(
      new THREE.Mesh(new THREE.CylinderGeometry(0.033, 0.033, 0.022, 28), std('#24292b', 0.7)),
    );
    g.add(at(w, x, y, FLOOR + 0.034));
  }
  shelf(g, steel, steel);
  g.add(
    onShelf('medical_box', {
      at: [-0.44, -0.4, Z],
      turn: 1.9,
      scale: 0.62,
      only: ['latch', 'rings', 'lid', 'box', 'handle'],
    }),
  );
  for (let i = 0; i < 3; i++)
    g.add(
      at(
        box(
          0.11,
          0.15,
          0.022,
          surface('scuba_suede', 2, {tint: ['#4e9da4', '#59a9ae', '#478f97'][i]}),
          0.009,
          6,
        ),
        -0.36,
        0.02 + i * 0.003,
        Z + 0.012 + i * 0.022,
      ),
    ); // folded drapes
  const dish = solid(
    new THREE.Mesh(
      new THREE.LatheGeometry(
        [
          [0, 0.002],
          [0.03, 0.002],
          [0.045, 0.012],
          [0.05, 0.03],
          [0.054, 0.031],
          [0.054, 0.034],
          [0.048, 0.033],
          [0.042, 0.014],
          [0.028, 0.005],
          [0, 0.005],
        ].map(p => new THREE.Vector2(...p)),
        48,
      ).rotateX(Math.PI / 2),
      std('#cfd6d8', 0.18, 1, {side: THREE.DoubleSide}),
    ),
  );
  g.add(at(dish, -0.33, -0.17, Z));
  g.add(
    at(box(0.05, 0.07, 0.1, white, 0.012), -0.45, 0.34, Z + 0.05),
    rod([-0.45, 0.34, Z + 0.1], [-0.45, 0.34, Z + 0.14], 0.012, steel),
  );
  const beat = t => {
    const p = t % 1;
    return p < 0.08
      ? Math.sin((p / 0.08) * Math.PI) * 0.12
      : p > 0.18 && p < 0.21
        ? -0.15
        : p >= 0.21 && p < 0.26
          ? 1 - Math.abs(p - 0.235) * 40
          : p >= 0.26 && p < 0.3
            ? -0.28
            : p > 0.42 && p < 0.58
              ? Math.sin(((p - 0.42) / 0.16) * Math.PI) * 0.22
              : 0;
  };
  const tick = screen(g, -0.45, 0.34, Z + 0.255, 1.18, -0.12, (c, t) => {
    c.fillStyle = '#050d0f';
    c.fillRect(0, 0, 640, 400);
    c.font = '600 25px Segoe UI';
    c.fillStyle = '#7d9a9c';
    c.fillText('SIMULATED PATIENT', 26, 44);
    const wave = (y, h, col, f, s) => {
      c.strokeStyle = col;
      c.lineWidth = 4.5;
      c.beginPath();
      for (let x = 0; x < 440; x += 2) {
        const age = (x / 440 - ((t / 3) % 1) + 1) % 1;
        if (age < 0.05) {
          c.moveTo(x + 26, y);
          continue;
        }
        c.lineTo(x + 26, y - h * f((t - (1 - age) * 3 + 300) * s));
      }
      c.stroke();
    };
    wave(165, 78, '#58e08c', beat, 1.15);
    wave(265, 32, '#62c4ff', x => Math.sin(x * 6.28) * 0.7 + Math.sin(x * 12.56) * 0.3, 1.15);
    wave(352, 24, '#ffd166', x => Math.sin(x * 6.28), 0.3);
    c.font = '700 70px Segoe UI';
    c.fillStyle = '#58e08c';
    c.fillText('69', 505, 168);
    c.fillStyle = '#62c4ff';
    c.fillText('98', 505, 272);
    c.fillStyle = '#ffd166';
    c.fillText('18', 505, 372);
  });
  g.add(patch(0.285, 0.122, 0.0003, std('#8fb9bd', 0.95)), patch(0.25, 0.092, 0.0006, tissue()));
  return tick;
}

function studio(g) {
  place(g, 'studio', {turn: TURN.studio});
  const wood = surface('wood_table_worn', 1, {rough: 0.9});
  legs(g, wood, TOP, {k: 1.6});
  shelf(g, wood, wood, 1.6);
  g.add(
    onShelf('marble_bust_01', {at: [-0.4, 0.42, Z], turn: Math.PI / 2 + 0.35, scale: 0.62}),
    onShelf('stationery_supplies', {at: [-0.31, 0.12, Z], turn: 0.4, scale: 1.0}),
    onShelf('spray_paint_bottles', {at: [-0.45, -0.02, Z], scale: 0.9}),
    onShelf('potted_plant_04', {at: [-0.45, -0.46, Z], scale: 1.05}),
  );
  for (const [i, c] of [
    ['#d8342c', 0],
    ['#2a5fd0', 1],
    ['#e8b52a', 2],
    ['#2a9558', 3],
  ].map(([c, i]) => [i, c])) {
    const pot = solid(
        new THREE.Mesh(
          new THREE.CylinderGeometry(0.019, 0.019, 0.03, 32).rotateX(Math.PI / 2),
          std('#eef0ee', 0.35),
        ),
      ),
      top = new THREE.Mesh(new THREE.CircleGeometry(0.0165, 32), std(c, 0.12));
    g.add(
      at(pot, -0.27 - (i % 2) * 0.045, -0.13 - Math.floor(i / 2) * 0.05, Z + 0.015),
      at(top, -0.27 - (i % 2) * 0.045, -0.13 - Math.floor(i / 2) * 0.05, Z + 0.0303),
    );
  }
  // the old scroll lies on dark velvet, with one end rolled out
  const map = paint(1024, 384, (c, w, h) => {
    c.fillStyle = '#c9a56b';
    c.fillRect(0, 0, w, h);
    for (let i = 0; i < 2600; i++) {
      c.fillStyle = Math.random() < 0.5 ? '#a87d3f22' : '#f1d9a22c';
      const x = Math.random() * w,
        y = Math.random() * h;
      c.fillRect(x, y, 4 + Math.random() * 46, 1 + Math.random() * 2);
    }
    c.strokeStyle = '#4a2c12';
    c.fillStyle = '#4a2c12';
    c.lineCap = 'round';
    c.lineWidth = 5;
    for (let row = 0; row < 2; row++)
      for (let i = 0; i < 17; i++) {
        const x = 70 + i * 55,
          y = row ? 318 : 66,
          s = 15;
        c.beginPath();
        const k = (i * 7 + row * 3) % 6;
        if (k === 0) {
          c.arc(x, y, s, 0, 7);
          c.moveTo(x + 4, y);
          c.arc(x, y, 3, 0, 7);
        } else if (k === 1) {
          c.moveTo(x - s, y + s);
          c.lineTo(x, y - s);
          c.lineTo(x + s, y + s);
          c.closePath();
        } else if (k === 2) {
          for (let q = -1; q < 2; q++) {
            c.moveTo(x - s, y + q * 9);
            c.quadraticCurveTo(x - 7, y + q * 9 - 8, x, y + q * 9);
            c.quadraticCurveTo(x + 7, y + q * 9 + 8, x + s, y + q * 9);
          }
        } else if (k === 3) {
          c.moveTo(x, y + s);
          c.lineTo(x, y);
          c.arc(x, y - 6, 7, Math.PI / 2, Math.PI * 2.5);
          c.moveTo(x - 9, y + 5);
          c.lineTo(x + 9, y + 5);
        } else if (k === 4) {
          c.ellipse(x, y, s, 8, 0, 0, 7);
          c.moveTo(x - 4, y);
          c.arc(x, y, 5, 0, 7);
        } else {
          c.moveTo(x - s, y + 10);
          c.lineTo(x - 5, y - 12);
          c.lineTo(x + 5, y + 6);
          c.lineTo(x + s, y - 10);
        }
        c.stroke();
      }
  });
  g.add(patch(0.285, 0.122, 0.0003, surface('scuba_suede', 9, {tint: '#7a2030', photo: false})));
  const sheet = at(
    new THREE.Mesh(new THREE.PlaneGeometry(0.225, 0.084), std('#fff', 0.85, 0, {map})),
    0.4,
    0,
    0.0008,
  );
  sheet.receiveShadow = true;
  g.add(sheet);
  return () => {};
}

function music(g) {
  place(g, 'music', {turn: TURN.music, gain: 0.9});
  const wood = surface('oak_veneer_01', 1, {
    tint: '#8d5a34',
    rough: 0.55,
    clearcoat: 0.5,
    clearcoatRoughness: 0.25,
  });
  legs(g, wood, TOP, {k: 1.6});
  shelf(g, wood, wood, 1.6);
  const uke = onShelf('Ukulele_01', {scale: 0.86});
  const lie = new THREE.Group();
  lie.add(uke);
  lie.rotation.set(-1.18, 0, 1.25, 'ZYX');
  lie.position.set(-0.36, 0.38, Z + 0.03);
  g.add(lie, rod([-0.44, 0.34, Z], [-0.44, 0.34, Z + 0.16], 0.004, std('#22272a', 0.4, 0.6)));
  g.add(
    onShelf('brass_goblets', {at: [-0.42, -0.42, Z], scale: 0.8, only: ['02']}),
    onShelf('potted_plant_04', {at: [-0.5, -0.14, Z], scale: 0.9}),
  );
  const t = paint(700, 960, (c, w, h) => {
    c.fillStyle = '#f6f1e2';
    c.fillRect(0, 0, w, h);
    c.fillStyle = c.strokeStyle = '#201d1a';
    c.font = '700 44px Georgia';
    c.textAlign = 'center';
    c.fillText('Twinkle Twinkle', w / 2, 84);
    c.lineWidth = 2;
    const notes = [0, 0, 4, 4, 5, 5, 4, 3, 3, 2, 2, 1, 1, 0];
    for (let s = 0; s < 6; s++) {
      const y = 150 + s * 132;
      for (let i = 0; i < 5; i++) {
        c.beginPath();
        c.moveTo(50, y + i * 15);
        c.lineTo(w - 50, y + i * 15);
        c.stroke();
      }
      for (let i = 0; i < 7; i++) {
        const x = 130 + i * 74,
          n = notes[(s % 2) * 7 + i],
          Y = y + 75 - n * 7.5;
        c.beginPath();
        c.ellipse(x, Y, 11, 8, -0.35, 0, 7);
        c.fill();
        c.lineWidth = 3;
        c.beginPath();
        c.moveTo(x + 10, Y);
        c.lineTo(x + 10, Y - 50);
        c.stroke();
        c.lineWidth = 2;
      }
    }
  });
  const page = at(
    new THREE.Mesh(
      new THREE.PlaneGeometry(0.16, 0.22),
      std('#fff', 0.8, 0, {map: t, side: THREE.DoubleSide}),
    ),
    -0.3,
    0.03,
    Z + 0.115,
  );
  page.rotation.set(Math.PI / 2 - 0.28, Math.PI / 2, 0, 'ZYX');
  page.rotation.set(0, 0, 0);
  page.quaternion.setFromRotationMatrix(
    new THREE.Matrix4().makeBasis(V(0, 1, 0), V(-0.3, 0, 0.954), V(0.954, 0, 0.3)),
  );
  page.castShadow = true;
  g.add(page, at(box(0.02, 0.18, 0.012, std('#1d1a18', 0.3), 0.003), -0.262, 0.03, Z + 0.006));
  g.add(patch(0.285, 0.122, 0.0003, surface('scuba_suede', 9, {tint: '#26306e', photo: false})));
  const rim = std('#c9a44c', 0.3, 0.9);
  for (const s of [-1, 1])
    g.add(at(box(0.225, 0.0024, 0.003, rim, 0.001), 0.4, s * 0.0595, 0.0015));
  return () => {};
}

function cafe(g) {
  place(g, 'cafe', {turn: TURN.cafe});
  const wood = surface('american_walnut_veneer', 1, {tint: '#a9764a', rough: 0.6}),
    panel = surface('oak_veneer_01', 1, {tint: '#39443f', rough: 0.9}),
    brass = std('#c79a4a', 0.28, 1);
  g.add(
    at(box(0.72, 0.88, 0.68, panel, 0.008, 1.4), 0.25, 0, -0.385),
    at(box(0.7, 0.86, 0.08, std('#15191a', 0.8), 0.004), 0.25, 0, FLOOR + 0.04),
  );
  for (let y = -0.38; y < 0.4; y += 0.095)
    g.add(at(box(0.012, 0.012, 0.6, panel, 0.003, 1.4), 0.614, y, -0.37));
  g.add(rod([0.655, -0.42, -0.6], [0.655, 0.42, -0.6], 0.011, brass));
  for (const y of [-0.36, 0.36]) g.add(rod([0.61, y, -0.6], [0.655, y, -0.6], 0.008, brass));
  shelf(g, wood, panel, 1.6);
  g.add(
    onShelf('tea_set_01', {at: [-0.4, 0.4, Z], turn: 1.2, scale: 0.85}),
    onShelf('carrot_cake', {at: [-0.4, -0.03, Z + 0.055], turn: 0.6, scale: 0.8}),
    onShelf('potted_plant_04', {at: [-0.48, -0.47, Z], scale: 0.95}),
  );
  const stand = solid(
    new THREE.Mesh(
      new THREE.LatheGeometry(
        [
          [0, 0],
          [0.05, 0],
          [0.046, 0.006],
          [0.012, 0.014],
          [0.011, 0.046],
          [0.115, 0.05],
          [0.118, 0.055],
          [0, 0.0548],
        ].map(p => new THREE.Vector2(...p)),
        56,
      ).rotateX(Math.PI / 2),
      std('#f1efe9', 0.2),
    ),
  );
  g.add(at(stand, -0.4, -0.03, Z));
  for (let i = 0; i < 3; i++)
    g.add(
      onShelf('croissant', {
        at: [-0.27, -0.29 + i * 0.075, Z + 0.004],
        turn: 0.2 + i * 0.35,
        scale: 0.55,
      }),
    );
  g.add(
    at(
      box(0.15, 0.26, 0.006, surface('oak_veneer_01', 1, {tint: '#caa072'}), 0.003, 3),
      -0.27,
      -0.215,
      Z + 0.002,
    ),
  );
  g.add(patch(0.285, 0.122, 0.0003, std('#4c5356', 0.35, 0.9)));
  const puffs = Array.from({length: 13}, (_, i) => {
    const s = glow('#e9f1f3', 0.05, 0, true);
    s.userData = {x: 0.31 + (((i * 7) % 13) / 13) * 0.18, p: i / 13, v: 0.8 + (i % 4) * 0.12};
    g.add(s);
    return s;
  }); // steam
  return now => {
    for (const s of puffs) {
      const {x, p, v} = s.userData,
        u = ((now / 2600) * v + p) % 1;
      s.position.set(
        x + Math.sin(u * 4 + p * 20) * 0.012,
        Math.sin(u * 3 + p * 9) * 0.006,
        0.026 + u * 0.21,
      );
      s.scale.setScalar(0.035 + u * 0.085);
      s.material.opacity = Math.sin(Math.PI * Math.min(1, u * 1.15)) * 0.2;
    }
  };
}

function space(g) {
  const n = 2600,
    p = new Float32Array(n * 3),
    col = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    const u = Math.random() * 2 - 1,
      a = Math.random() * 6.283,
      r = 40,
      q = Math.sqrt(1 - u * u),
      b = 0.25 + Math.random() ** 5 * 1.6,
      warm = Math.random();
    p.set([r * q * Math.cos(a), r * q * Math.sin(a), r * u], i * 3);
    col.set([b * (0.8 + warm * 0.3), b * 0.92, b * (1.15 - warm * 0.3)], i * 3);
  }
  g.add(
    new THREE.Points(
      new THREE.BufferGeometry()
        .setAttribute('position', new THREE.BufferAttribute(p, 3))
        .setAttribute('color', new THREE.BufferAttribute(col, 3)),
      new THREE.PointsMaterial({vertexColors: true, size: 1.6, sizeAttenuation: false}),
    ),
  );
  const R = 6.5,
    mid = V(-10.5, 3.9, -7.0),
    sun = V(0.75, -0.75, 0.55).normalize(),
    earth = new THREE.Mesh(
      new THREE.SphereGeometry(R, 128, 96).rotateX(Math.PI / 2),
      new THREE.ShaderMaterial({
        uniforms: {map: {value: picture('earth.jpg', true, 1)}, sun: {value: sun}},
        vertexShader:
          'varying vec2 u; varying vec3 n, w; void main(){ u = uv; n = normalize(mat3(modelMatrix) * normal); vec4 p = modelMatrix * vec4(position, 1.0); w = p.xyz; gl_Position = projectionMatrix * viewMatrix * p; }',
        fragmentShader:
          'uniform sampler2D map; uniform vec3 sun; varying vec2 u; varying vec3 n, w; void main(){ vec3 N = normalize(n), v = normalize(cameraPosition - w), c = texture2D(map, u).rgb; float d = dot(N, sun), day = smoothstep(-0.12, 0.45, d), rim = pow(1.0 - max(0.0, dot(N, v)), 3.0), sea = smoothstep(0.02, 0.12, c.b - c.r) * (1.0 - smoothstep(0.2, 0.5, c.r)); vec3 col = c * (0.02 + 1.9 * day) + vec3(1.0, 0.9, 0.7) * sea * pow(max(0.0, dot(reflect(-sun, N), v)), 26.0) * 0.8; col += vec3(0.16, 0.42, 1.0) * rim * (0.05 + 1.5 * day); gl_FragColor = vec4(col, 1.0); }',
      }),
    );
  earth.position.copy(mid);
  earth.rotation.set(0.5, 0.25, 0);
  const air = new THREE.Mesh(
    new THREE.SphereGeometry(R * 1.035, 96, 64),
    new THREE.ShaderMaterial({
      uniforms: {sun: {value: sun}},
      transparent: true,
      depthWrite: false,
      side: THREE.BackSide,
      blending: THREE.AdditiveBlending,
      vertexShader:
        'varying vec3 n, w; void main(){ n = normalize(mat3(modelMatrix) * normal); vec4 p = modelMatrix * vec4(position, 1.0); w = p.xyz; gl_Position = projectionMatrix * viewMatrix * p; }',
      fragmentShader:
        'uniform vec3 sun; varying vec3 n, w; void main(){ vec3 N = normalize(n), v = normalize(cameraPosition - w); float e = clamp(-dot(N, v) / 0.26, 0.0, 1.0), day = smoothstep(-0.25, 0.5, dot(N, sun)); gl_FragColor = vec4(vec3(0.22, 0.52, 1.0) * pow(e, 2.6) * day * 1.6, 1.0); }',
    }),
  );
  air.position.copy(mid);
  g.add(earth, air);
  const hull = surface('blue_metal_plate', 1, {
      tint: '#b9c2cc',
      photo: false,
      metalness: 0.75,
      rough: 0.8,
    }),
    dark = std('#2a3037', 0.5, 0.6),
    foil = std('#c9973a', 0.32, 1, {
      normalMap: picture('rock_boulder_cracked_n.jpg', false, 2),
      normalScale: new THREE.Vector2(1.4, 1.4),
    });
  g.add(
    at(box(0.92, 1.12, 0.1, hull, 0.012, 1.4), 0.25, 0, -0.095),
    at(box(0.62, 0.74, 0.44, foil, 0.02, 1.6), 0.25, 0, -0.36),
  );
  const cell = paint(512, 512, (c, w) => {
      const s = c.createLinearGradient(0, 0, w, w);
      s.addColorStop(0, '#0c1c46');
      s.addColorStop(0.5, '#152e6b');
      s.addColorStop(1, '#0a1738');
      c.fillStyle = s;
      c.fillRect(0, 0, w, w);
      c.strokeStyle = '#8ea4cf';
      c.lineWidth = 3;
      for (let k = 0; k <= w; k += 64) {
        c.beginPath();
        c.moveTo(k, 0);
        c.lineTo(k, w);
        c.moveTo(0, k);
        c.lineTo(w, k);
        c.stroke();
      }
      c.strokeStyle = '#5d74a855';
      c.lineWidth = 1;
      for (let k = 0; k <= w; k += 16) {
        c.beginPath();
        c.moveTo(k, 0);
        c.lineTo(k, w);
        c.stroke();
      }
    }),
    wing = new THREE.MeshPhysicalMaterial({
      map: cell,
      roughness: 0.22,
      metalness: 0.55,
      clearcoat: 1,
    });
  for (const y of [-1, 1])
    for (let i = 0; i < 4; i++) {
      const x = -0.12,
        Y = y * (0.92 + i * 0.47);
      g.add(
        at(solid(new THREE.Mesh(new THREE.BoxGeometry(0.78, 0.44, 0.012), wing)), x, Y, -0.32),
        at(box(0.8, 0.014, 0.022, dark, 0.004), x, Y + y * 0.227, -0.32),
      );
    }
  g.add(rod([-0.12, -2.6, -0.335], [-0.12, 2.6, -0.335], 0.02, hull));
  const lamp = [lit('#ff4a3a', 2), lit('#4aff9a', 2)];
  [-1, 1].forEach((y, i) =>
    g.add(
      at(new THREE.Mesh(new THREE.SphereGeometry(0.011, 16, 12), lamp[i]), -0.19, y * 0.53, -0.04),
    ),
  );
  for (const x of [-0.17, 0.67])
    for (let y = -0.5; y <= 0.51; y += 0.2)
      g.add(
        at(
          solid(
            new THREE.Mesh(
              new THREE.CylinderGeometry(0.008, 0.008, 0.008, 6).rotateX(Math.PI / 2),
              dark,
            ),
          ),
          x,
          y,
          -0.042,
        ),
      );
  for (const y of [-0.52, 0.52])
    g.add(
      rod([-0.1, y, -0.015], [0.6, y, -0.015], 0.009, std('#e8b43a', 0.45)),
      ...[-0.1, 0.25, 0.6].map(x => rod([x, y, -0.05], [x, y, -0.015], 0.008, dark)),
    ); // hand rails
  g.add(patch(0.285, 0.122, 0.0003, std('#1c2126', 0.6, 0.5)));
  const sparks = [0, 1, 2].map(() => {
    const s = glow('#ffd27a', 0.075, 0.9);
    g.add(s);
    return s;
  });
  return now => {
    earth.rotation.z = now * 0.000009;
    lamp.forEach((m, i) =>
      m.color
        .set(i ? '#4aff9a' : '#ff4a3a')
        .multiplyScalar((now / 1400 + i / 2) % 1 < 0.12 ? 3 : 0.25),
    );
    sparks.forEach((s, i) => {
      const u = (now / 1500 + i / 3) % 1;
      s.position.set(0.29 + u * 0.22, 0, 0.026);
      s.material.opacity = Math.sin(u * Math.PI) * 0.9;
    });
  };
}

function tower(g) {
  place(g, 'tower', {turn: TURN.tower, gain: 0.85});
  const wood = surface('oak_veneer_01', 1, {tint: '#e6bd8c', rough: 0.8});
  legs(g, wood, TOP, {k: 1.6});
  shelf(g, wood, wood, 1.6);
  const paints = ['#d9483b', '#3a78cf', '#3f9f63', '#eeb733', '#8a5fc0'].map(c =>
    surface('oak_veneer_01', 0.5, {
      tint: c,
      photo: false,
      relief: 0.8,
      rough: 0.55,
      clearcoat: 0.35,
      clearcoatRoughness: 0.35,
    }),
  );
  const cube = (x, y, z, s, i, turn = 0) => {
    const o = at(box(s, s, s, paints[i], 0.004), x, y, z);
    o.rotation.z = turn;
    g.add(o);
  };
  cube(-0.33, 0.4, Z + 0.03, 0.06, 0, 0.2);
  cube(-0.4, 0.38, Z + 0.03, 0.06, 1, 0.5);
  cube(-0.365, 0.395, Z + 0.09, 0.06, 3, 0.35);
  cube(-0.28, -0.44, Z + 0.03, 0.06, 2, 0.7);
  for (const [r, z, i] of [
    [0.058, 0.01, 1],
    [0.048, 0.03, 2],
    [0.038, 0.05, 3],
    [0.028, 0.07, 0],
  ])
    g.add(
      at(
        solid(new THREE.Mesh(new THREE.TorusGeometry(r - 0.011, 0.011, 18, 48), paints[i])),
        -0.36,
        0.13,
        Z + z,
      ),
    );
  g.add(rod([-0.36, 0.13, Z], [-0.36, 0.13, Z + 0.1], 0.008, wood));
  g.add(onShelf('desk_lamp_arm_01', {at: [-0.42, -0.36, Z], turn: -1.0, scale: 0.55}));
  g.add(patch(0.285, 0.122, 0.0003, std('#241a1e', 0.5, 0.4)));
  const frame = std('#1b1719', 0.35, 0.7),
    lines = [0.04, 0.09, 0.14, 0.19, 0.24].map(z => {
      const l = at(
        new THREE.Mesh(new THREE.BoxGeometry(0.236, 0.0026, 0.0026), lit('#ff2e4d', 1.6)),
        0.4,
        0,
        z,
      );
      g.add(l);
      return l;
    });
  for (const x of [0.275, 0.525]) {
    g.add(at(box(0.016, 0.03, 0.275, frame, 0.004), x, 0, 0.1375));
    for (const z of [0.04, 0.09, 0.14, 0.19, 0.24])
      g.add(
        at(
          new THREE.Mesh(new THREE.SphereGeometry(0.004, 14, 10), lit('#ff5a70', 2)),
          x + (x < 0.4 ? 0.008 : -0.008),
          0,
          z,
        ),
      );
  }
  return now =>
    lines.forEach((l, i) => {
      l.scale.y = l.scale.z = 1 + 0.4 * Math.sin(now / 130 + i);
    });
}

function lab(g) {
  place(g, 'lab', {turn: TURN.lab});
  const steel = std('#8d979b', 0.42, 0.9),
    top = surface('american_walnut_veneer', 1, {tint: '#e6e2d8', rough: 0.8});
  legs(g, steel, TOP, {t: 0.04, apron: 0.05});
  shelf(g, top, steel, 1.6);
  g.add(
    onShelf('vintage_microscope', {at: [-0.4, 0.36, Z], turn: 1.9, scale: 0.9}),
    onShelf('chemistry_set', {at: [-0.42, -0.34, Z], turn: Math.PI / 2, scale: 0.8}),
  );
  g.add(patch(0.285, 0.122, 0.0003, std('#8fb9bd', 0.95)), patch(0.25, 0.092, 0.0006, tissue()));
  return () => {};
}

// Flames or bubbles inside the forbidden zone: soft lights that rise and fade.
function embers(g, n, height, colors, size = 1) {
  const bits = Array.from({length: n}, (_, i) => {
    const s = glow(colors[i % colors.length], 0.06, 0);
    s.userData = {
      x: 0.295 + Math.random() * 0.21,
      y: (Math.random() - 0.5) * 0.06,
      p: Math.random(),
      v: 0.5 + Math.random() * 0.6,
    };
    g.add(s);
    return s;
  });
  return now => {
    for (const s of bits) {
      const {x, y, p, v} = s.userData,
        u = ((now / 1400) * v + p) % 1;
      s.position.set(x + Math.sin(u * 5 + p * 9) * 0.006, y, 0.012 + u * height);
      s.scale.set(0.075 * size * (1 - u * 0.65), 0.075 * size * (1.5 - u * 0.6), 1);
      s.material.opacity = Math.sin((Math.min(1, u * 3) * Math.PI) / 2) * (1 - u) * 0.75;
    }
  };
}
const metres = m => {
  for (const k of ['map', 'normalMap', 'emissiveMap'])
    if (m[k]) {
      m[k] = m[k].clone();
      m[k].repeat.set(9, 9);
    }
  return m;
}; // for shapes measured in metres

function sushi(g) {
  place(g, 'sushi', {turn: TURN.sushi, gain: 0.7});
  const wood = surface('oak_veneer_01', 1, {tint: '#7b4d2c', rough: 0.75}),
    dark = surface('oak_veneer_01', 1, {tint: '#3a251a', rough: 0.8});
  g.add(at(box(0.74, 0.9, 0.7, wood, 0.008, 1.4), 0.25, 0, -0.41));
  for (let y = -0.42; y <= 0.43; y += 0.07)
    g.add(at(box(0.014, 0.026, 0.62, dark, 0.004, 1.4), 0.625, y, -0.4));
  shelf(g, wood, dark, 1.6);
  g.add(
    onShelf('tea_set_01', {
      at: [-0.4, -0.4, Z],
      turn: 0.5,
      scale: 0.85,
      only: [
        'teapot_01',
        'teapot_01_lid',
        'cup_small_01',
        'cup_small_02',
        'saucer_circular_03',
        'saucer_circular_04',
      ],
    }),
    onShelf('wooden_bowl_01', {at: [-0.38, 0.0, Z], scale: 0.62}),
  );
  const lamps = [
    [-0.44, 0.42, 0.34, 0.075],
    [-0.52, 0.18, 0.47, 0.06],
  ].map(([x, y, z, r]) => {
    // paper lanterns
    const o = new THREE.Group();
    o.position.set(x, y, z);
    const ball = new THREE.Mesh(
      new THREE.SphereGeometry(r, 40, 24),
      std('#e4512f', 0.85, 0, {emissive: '#ff5a26', emissiveIntensity: 0.9}),
    );
    ball.scale.z = 1.25;
    o.add(ball);
    for (let k = -4; k <= 4; k++) {
      const a = Math.sqrt(1 - (k / 5) ** 2) * r * 1.008;
      o.add(
        at(new THREE.Mesh(new THREE.TorusGeometry(a, 0.0013, 6, 48), dark), 0, 0, k * r * 0.25),
      );
    }
    for (const s of [-1, 1])
      o.add(
        at(
          new THREE.Mesh(
            new THREE.CylinderGeometry(r * 0.45, r * 0.45, 0.014, 28).rotateX(Math.PI / 2),
            dark,
          ),
          0,
          0,
          s * r * 1.22,
        ),
      );
    o.add(glow('#ff7a40', r * 5, 0.28), rod([0, 0, r * 1.2], [0, 0, 1.6], 0.002, dark));
    g.add(o);
    return o;
  });
  const coals = patch(0.25, 0.092, 0.0006, metres(ember()));
  g.add(patch(0.285, 0.122, 0.0003, std('#17120f', 0.5, 0.6)), coals);
  const steel = std('#5b5552', 0.35, 0.9);
  for (let i = 0; i < 11; i++)
    g.add(rod([0.29 + i * 0.022, -0.043, 0.022], [0.29 + i * 0.022, 0.043, 0.022], 0.0016, steel));
  g.add(
    at(
      solid(
        new THREE.Mesh(
          new THREE.LatheGeometry(
            [
              [0, 0],
              [0.03, 0],
              [0.036, 0.0024],
              [0.0365, 0.0028],
              [0.033, 0.0022],
              [0, 0.0012],
            ].map(p => new THREE.Vector2(...p)),
            56,
          ).rotateX(Math.PI / 2),
          new THREE.MeshPhysicalMaterial({color: '#e9e4da', roughness: 0.25, clearcoat: 1}),
        ),
      ),
      0.14,
      -0.33,
      0.0002,
    ),
    at(
      new THREE.Mesh(
        new THREE.CircleGeometry(0.0325, 56),
        new THREE.MeshPhysicalMaterial({color: '#210a05', roughness: 0.05, clearcoat: 1}),
      ),
      0.14,
      -0.33,
      0.0022,
    ),
  ); // soy dish
  const fire = embers(g, 24, 0.12, ['#ff8a2a', '#ffc04a', '#ff5a1a'], 1.3);
  return now => {
    fire(now);
    lamps.forEach((o, i) => {
      o.rotation.x = Math.sin(now / 1700 + i) * 0.02;
    });
    coals.material.emissiveIntensity = 2.6 + 0.7 * Math.sin(now / 260);
  };
}

// ---- the cave is built, not photographed: rock that folds in and out ----
const hash = (x, y, z) => {
    const v = Math.sin(x * 127.1 + y * 311.7 + z * 74.7) * 43758.5453;
    return v - Math.floor(v);
  },
  ease = t => t * t * (3 - 2 * t);
function lumps(x, y, z) {
  let s = 0,
    a = 0.5;
  for (let o = 0; o < 4; o++) {
    const X = Math.floor(x),
      Y = Math.floor(y),
      Z = Math.floor(z),
      f = ease(x - X),
      h = ease(y - Y),
      k = ease(z - Z);
    let v = 0;
    for (let i = 0; i < 8; i++)
      v +=
        hash(X + (i & 1), Y + ((i >> 1) & 1), Z + (i >> 2)) *
        (i & 1 ? f : 1 - f) *
        (i & 2 ? h : 1 - h) *
        (i & 4 ? k : 1 - k);
    s += a * v;
    a /= 2;
    x *= 2.03;
    y *= 2.03;
    z *= 2.03;
  }
  return s;
}
function rocky(geo, rough, freq, k) {
  // pushes every point along its normal, then wraps the photo around it
  const p = geo.attributes.position,
    n = geo.attributes.normal.clone(),
    u = geo.attributes.uv;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i),
      y = p.getY(i),
      z = p.getZ(i),
      d = (lumps(x * freq + 9, y * freq + 5, z * freq + 7) - 0.47) * rough;
    p.setXYZ(i, x + n.getX(i) * d, y + n.getY(i) * d, z + n.getZ(i) * d);
    if (k) u.setXY(i, Math.atan2(y, x) * k, z * k);
  }
  geo.computeVertexNormals();
  return geo;
}
function cave(g) {
  const rock = surface('rock_face_03', 1, {tint: '#8d8296', relief: 1.6, side: THREE.DoubleSide}),
    dark = surface('dark_rock', 1, {tint: '#b0a4b8', relief: 1.5});
  const wall = at(
      new THREE.Mesh(
        rocky(
          new THREE.CylinderGeometry(3.0, 3.3, 4.6, 200, 90, true).rotateX(Math.PI / 2),
          -1.5,
          1.05,
          0,
        ),
        rock,
      ),
      0.2,
      0,
      0.7,
    ),
    wu = wall.geometry.attributes.uv;
  for (let i = 0; i < wu.count; i++) wu.setXY(i, wu.getX(i) * 9, wu.getY(i) * 2.6);
  wall.receiveShadow = true;
  g.add(wall);
  const lavaMap = paint(1024, 1024, (c, w) => {
    c.fillStyle = '#ff6a12';
    c.fillRect(0, 0, w, w);
    for (let i = 0; i < 420; i++) {
      const x = Math.random() * w,
        y = Math.random() * w,
        r = 16 + Math.random() * 58;
      for (const ox of [0, w, -w])
        for (const oy of [0, w, -w]) {
          if (Math.abs(x + ox - w / 2) > w / 2 + r || Math.abs(y + oy - w / 2) > w / 2 + r)
            continue;
          const q = c.createRadialGradient(x + ox, y + oy, 0, x + ox, y + oy, r),
            [a, b] = [
              ['#2a0c06', '#2a0c0600'],
              ['#1b0906', '#1b090600'],
              ['#ffd45a', '#ffd45a00'],
              ['#4a1206', '#4a120600'],
            ][i % 4];
          q.addColorStop(0.35, a);
          q.addColorStop(1, b);
          c.fillStyle = q;
          c.beginPath();
          c.arc(x + ox, y + oy, r, 0, 7);
          c.fill();
        }
    }
  });
  lavaMap.wrapS = lavaMap.wrapT = THREE.RepeatWrapping;
  lavaMap.repeat.set(3, 3);
  g.add(
    at(
      new THREE.Mesh(
        new THREE.CircleGeometry(4, 64),
        new THREE.MeshBasicMaterial({map: lavaMap, color: '#e0a890'}),
      ),
      0.2,
      0,
      -1.15,
    ),
  );
  const heatLight = new THREE.PointLight('#ff6a2a', 9, 6, 1.5);
  heatLight.position.set(-1.1, 0, -0.7);
  g.add(heatLight);
  const pillar = at(
    solid(
      new THREE.Mesh(
        rocky(
          new THREE.CylinderGeometry(0.66, 0.42, 1.05, 90, 40).rotateX(Math.PI / 2),
          0.16,
          4,
          1.2,
        ),
        dark,
      ),
    ),
    0.2,
    0,
    -0.6,
  );
  g.add(pillar);
  for (let i = 0; i < 16; i++) {
    const a = Math.PI * (0.5 + i / 15),
      h = 0.5 + ((i * 3) % 5) * 0.16,
      r = 0.1 + (i % 3) * 0.035,
      o = at(
        solid(
          new THREE.Mesh(
            rocky(new THREE.ConeGeometry(r, h, 26, 22).rotateX(-Math.PI / 2), 0.07, 9, 2),
            rock,
          ),
        ),
        0.2 + (1.5 + ((i * 5) % 4) * 0.2) * Math.cos(a),
        (1.5 + ((i * 5) % 4) * 0.2) * Math.sin(a),
        1.35 - h / 2 + (i % 2) * 0.1,
      );
    g.add(o);
  }
  for (const [x, y, z, c, s] of [
    [-1.35, -1.0, -0.35, '#a06bff', 1],
    [-1.5, 0.95, -0.3, '#4fd6ff', 1.1],
  ]) {
    const m = new THREE.MeshPhysicalMaterial({
      color: c,
      roughness: 0.08,
      emissive: c,
      emissiveIntensity: 0.45,
      clearcoat: 1,
      flatShading: true,
    });
    for (let k = 0; k < 7; k++) {
      const h = (0.24 + ((k * 3) % 4) * 0.09) * s,
        geo = new THREE.CylinderGeometry(0.034 * s, 0.042 * s, h * 0.75, 6).translate(
          0,
          h * 0.375,
          0,
        ),
        tip = new THREE.ConeGeometry(0.034 * s, h * 0.25, 6).translate(0, h * 0.875, 0),
        o = new THREE.Group();
      o.add(new THREE.Mesh(geo, m), new THREE.Mesh(tip, m));
      o.position.set(x + Math.cos(k * 1.3) * 0.1, y + Math.sin(k * 1.3) * 0.13, z - 0.08);
      o.quaternion.setFromUnitVectors(
        V(0, 1, 0),
        V(Math.cos(k * 1.3) * 0.45, Math.sin(k * 1.3) * 0.45, 1).normalize(),
      );
      g.add(o);
    }
    const l = new THREE.PointLight(c, 1.3, 2.2, 1.6);
    l.position.set(x + 0.2, y, z + 0.35);
    const h = glow(c, 1.0, 0.22);
    h.position.set(x, y, z + 0.12);
    g.add(l, h);
  }
  const ledge = at(
      solid(
        new THREE.Mesh(rocky(new THREE.BoxGeometry(0.62, 1.7, 0.7, 24, 60, 24), 0.16, 4, 0), rock),
      ),
      -0.62,
      0,
      -0.44,
    ),
    lu = ledge.geometry.attributes.uv;
  for (let i = 0; i < lu.count; i++) lu.setXY(i, lu.getX(i) * 1.6, lu.getY(i) * 1.1);
  g.add(ledge);
  g.add(
    prop('treasure_chest', {
      at: [-0.66, 0.5, -0.1],
      turn: 1.25,
      scale: 0.42,
      change: o => {
        for (const m of o.children) if (m.name.endsWith('lid')) m.visible = true;
      },
    }),
  );
  g.add(prop('brass_goblets', {at: [-0.5, 0.17, -0.07], scale: 0.75}));
  const torches = [[-0.55, -0.42, -0.08]].map(([x, y, z]) => {
    g.add(prop('Lantern_01', {at: [x, y, z], scale: 0.95}));
    const a = glow('#ff9a3a', 0.7, 0.5),
      b = glow('#ffe0a0', 0.1, 0.9),
      l = new THREE.PointLight('#ffa14a', 1.2, 2.5, 1.5);
    a.position.set(x, y, z + 0.13);
    b.position.set(x, y, z + 0.12);
    l.position.set(x + 0.12, y + 0.05, z + 0.24);
    g.add(a, b, l);
    return [a, b, l];
  });
  const gold = std('#f0b93a', 0.22, 1),
    coins = new THREE.InstancedMesh(
      new THREE.CylinderGeometry(0.0125, 0.0125, 0.0026, 28),
      gold,
      90,
    ),
    O = new THREE.Object3D();
  for (let i = 0; i < 90; i++) {
    const a = i * 2.4,
      r = 0.13 * Math.sqrt(1 - i / 95);
    O.position.set(-0.46 + r * Math.cos(a), 0.42 + r * Math.sin(a) * 0.9, -0.085 + i * 0.0006);
    O.rotation.set(Math.PI / 2 + Math.sin(i * 1.7) * 0.5, Math.cos(i * 2.3) * 0.5, 0);
    O.updateMatrix();
    coins.setMatrixAt(i, O.matrix);
  }
  coins.castShadow = coins.receiveShadow = true;
  g.add(coins);
  const flow = lavaMap.clone();
  flow.repeat.set(4, 4);
  g.add(
    patch(0.285, 0.122, 0.0003, surface('dark_rock', 7, {tint: '#8a7f90'})),
    patch(0.25, 0.092, 0.0006, new THREE.MeshBasicMaterial({map: flow})),
  );
  g.add(
    at(
      solid(
        new THREE.Mesh(
          new THREE.CylinderGeometry(0.036, 0.039, 0.002, 8).rotateX(Math.PI / 2),
          surface('rock_face_03', 1, {tint: '#c9bfd2'}),
        ),
      ),
      0.15,
      0.24,
      0.0005,
    ),
  ); // altar
  const heat = embers(g, 20, 0.15, ['#ff5a1a', '#ff9a2a', '#ffcf5a']);
  return now => {
    heat(now);
    flow.offset.set(now * 0.00003, Math.sin(now / 5000) * 0.1);
    lavaMap.offset.x = now * 0.000006;
    heatLight.intensity = 9 + 1.2 * Math.sin(now / 700);
    torches.forEach(([a, b, l], i) => {
      const f = 1 + 0.1 * Math.sin(now / 90 + i * 2) + 0.07 * Math.sin(now / 37 + i);
      a.scale.setScalar(0.7 * f);
      b.scale.set(0.08 * f, 0.13 * f, 1);
      l.intensity = 1.2 * f;
    });
  };
}

// Which part of the photo is behind the robot: the column of the photo (0 to 1) that the first view looks at.
const FACING = 2.62,
  SEEN = {theatre: 0.22, studio: 0.52, music: 0.5, cafe: 0.57, tower: 0.62, sushi: 0.44, lab: 0.5};
export const TURN = Object.fromEntries(
  Object.entries(SEEN).map(([k, u]) => [k, 2 * Math.PI * (u - 0.5) + FACING]),
);
export const PHOTO = new Set(Object.keys(SEEN));
export function surroundings(key) {
  const g = new THREE.Group();
  g.userData.tick = ({theatre, studio, music, cafe, space, tower, sushi, cave, lab}[key] || lab)(g);
  return g;
}
