// Detailed models for the robot, the objects and the tables. Each one stays inside the simulated shape it
// stands for (the arm's cable sticks out by 2 mm). "Show measured shapes" in the details panel draws the real thing.
import * as THREE from 'three';
import {RoundedBoxGeometry} from './vendor/RoundedBoxGeometry.js';
import {surface} from './assets.js';

// ---- surfaces painted in code ----
const rand = (x, y, s) => {
  const v = Math.sin(x * 127.1 + y * 311.7 + s * 74.7) * 43758.5453;
  return v - Math.floor(v);
};
function noise(x, y, n, s = 0) {
  const X = Math.floor(x),
    Y = Math.floor(y),
    f = x - X,
    g = y - Y,
    a = f * f * (3 - 2 * f),
    b = g * g * (3 - 2 * g),
    m = v => ((v % n) + n) % n,
    r = (i, j) => rand(m(i), m(j), s);
  return (
    (r(X, Y) * (1 - a) + r(X + 1, Y) * a) * (1 - b) +
    (r(X, Y + 1) * (1 - a) + r(X + 1, Y + 1) * a) * b
  );
}
const fbm = (u, v, n, s, oct = 4) => {
  let t = 0,
    a = 0.5,
    k = n;
  for (let i = 0; i < oct; i++) {
    t += a * noise(u * k, v * k, k, s + i);
    k *= 2;
    a /= 2;
  }
  return t;
}; // repeats at the edges
const made = {},
  once = (k, f) => (made[k] ??= f());
function texture(size, fn, color, rep = 1) {
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const g = c.getContext('2d'),
    d = g.createImageData(size, size);
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const p = fn(x / size, y / size),
        i = (y * size + x) * 4;
      d.data[i] = p[0] * 255;
      d.data[i + 1] = p[1] * 255;
      d.data[i + 2] = p[2] * 255;
      d.data[i + 3] = 255;
    }
  g.putImageData(d, 0, 0);
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = 8;
  t.repeat.set(rep, rep);
  if (color) t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
const bumps = (size, h, k) => {
  const H = new Float32Array(size * size);
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) H[y * size + x] = h(x / size, y / size);
  const at = (x, y) => H[((y + size) % size) * size + ((x + size) % size)];
  return texture(size, (u, v) => {
    const x = Math.round(u * size),
      y = Math.round(v * size),
      a = (at(x - 1, y) - at(x + 1, y)) * k,
      b = (at(x, y + 1) - at(x, y - 1)) * k,
      l = Math.hypot(a, b, 1);
    return [a / l / 2 + 0.5, -b / l / 2 + 0.5, 1 / l / 2 + 0.5];
  });
};
const hex = c => new THREE.Color(c).convertLinearToSRGB().toArray(),
  mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
export const S = {
  weave: () =>
    once('weave', () =>
      bumps(
        256,
        (u, v) => {
          const n = 32,
            a = Math.sin(u * n * 6.2832),
            b = Math.sin(v * n * 6.2832),
            over = (Math.floor(u * n * 2) + Math.floor(v * n * 2)) % 2;
          return (over ? Math.abs(a) : Math.abs(b)) * 0.5;
        },
        1.4,
      ),
    ),
  cloth: () =>
    once('cloth', () =>
      bumps(
        512,
        (u, v) => {
          const r = Math.abs(fbm(u, v, 3, 5) - 0.47) * 2,
            fold =
              Math.exp(-((((u * 3) % 1) - 0.5) ** 2) * 9000) +
              Math.exp(-((((v * 3) % 1) - 0.5) ** 2) * 9000);
          return r * 3.2 + fbm(u, v, 5, 9, 3) * 2 - fold * 0.35;
        },
        3,
      ),
    ),
  brushed: () =>
    once('brushed', () =>
      texture(256, (u, v) => {
        const g =
          0.62 + 0.3 * noise(u * 4, v * 128, 128, 3) + 0.08 * noise(u * 16, v * 256, 256, 4);
        return [g, g, g];
      }),
    ),
  smudge: () =>
    once('smudge', () =>
      texture(256, (u, v) => {
        const g = 0.72 + 0.4 * (fbm(u, v, 5, 12) - 0.3);
        return [g, g, g];
      }),
    ),
  grain: c =>
    once('grain' + c, () => {
      const A = hex(c);
      return texture(
        256,
        (u, v) => {
          const n =
            0.8 +
            0.22 * noise(u * 5, v * 90, 90, 6) +
            0.12 * noise(u * 9, v * 200, 200, 7) -
            0.1 * (fbm(u, v, 6, 8) > 0.62);
          return A.map(x => Math.min(1, x * n));
        },
        true,
      );
    }),
  stone: () =>
    once('stone', () =>
      texture(
        512,
        (u, v) => {
          const g = 0.18 + 0.34 * fbm(u, v, 6, 41, 5),
            crack = 0.72 + 0.28 * Math.min(1, Math.abs(fbm(u, v, 5, 51) - 0.47) / 0.02),
            spot = 0.86 + 0.28 * noise(u * 90, v * 90, 90, 44),
            k = g * crack * spot;
          return [k * 1.04, k * 0.97, k * 1.03];
        },
        true,
      ),
    ),
  stoneN: () =>
    once('stoneN', () =>
      bumps(
        512,
        (u, v) =>
          fbm(u, v, 6, 41, 6) * 11 -
          Math.max(0, 1 - Math.abs(fbm(u, v, 5, 51) - 0.47) / 0.02) * 0.5 +
          noise(u * 90, v * 90, 90, 44) * 0.4,
        1.8,
      ),
    ),
  plate: () =>
    once('plate', () =>
      bumps(
        512,
        (u, v) => {
          const x = (u * 4) % 1,
            y = (v * 4) % 1,
            seam = Math.min(x, 1 - x, y, 1 - y) < 0.012 ? -1 : 0,
            r = Math.min(
              ...[
                [0.07, 0.07],
                [0.93, 0.07],
                [0.07, 0.93],
                [0.93, 0.93],
              ].map(([a, b]) => Math.hypot(x - a, y - b)),
            );
          return seam + (r < 0.022 ? 0.8 : 0);
        },
        1.1,
      ),
    ),
  holes: () =>
    once('holes', () =>
      texture(
        256,
        (u, v) => {
          const x = ((u * 4) % 1) - 0.5,
            y = ((v * 4) % 1) - 0.5,
            r = Math.hypot(x, y),
            g = r < 0.15 ? 0.02 : r < 0.19 ? 0.4 : 0.22 + 0.04 * noise(u * 8, v * 128, 128, 3);
          return [g, g * 1.01, g * 1.04];
        },
        true,
      ),
    ),
  flesh: () =>
    once('flesh', () =>
      texture(
        512,
        (u, v) => {
          const n = fbm(u, v, 7, 61, 5),
            vein = Math.abs(fbm(u, v, 4, 71) - 0.47) < 0.012;
          return vein
            ? [0.55, 0.16, 0.2]
            : mix([0.62, 0.2, 0.19], [0.93, 0.56, 0.47], Math.min(1, n * 1.25));
        },
        true,
      ),
    ),
  fleshN: () => once('fleshN', () => bumps(512, (u, v) => fbm(u, v, 9, 61, 5) * 7, 2)),
};
export const rep = (t, x, y = x) => {
  const c = t.clone();
  c.repeat.set(x, y);
  return c;
};
export const P = o => new THREE.MeshPhysicalMaterial(o),
  std = (color, roughness = 0.5, metalness = 0, more = {}) =>
    new THREE.MeshStandardMaterial({color, roughness, metalness, ...more});
export const steel = (r = 0.28) => std('#d3d9dc', r, 1, {roughnessMap: S.brushed()}),
  dark = () =>
    P({
      color: '#23292e',
      roughness: 0.5,
      metalness: 0.35,
      roughnessMap: S.smudge(),
      clearcoat: 0.25,
      clearcoatRoughness: 0.4,
    }),
  paintw = () =>
    P({
      color: '#e9ebea',
      roughness: 0.5,
      roughnessMap: S.smudge(),
      clearcoat: 0.45,
      clearcoatRoughness: 0.3,
    }),
  rubber = () => std('#15181a', 0.85);
export const M = (g, m, x = 0, y = 0, z = 0) => {
  const o = new THREE.Mesh(g, m);
  o.position.set(x, y, z);
  o.castShadow = o.receiveShadow = true;
  return o;
};
export const box = (w, d, h, m, r = 0.001, ...at) =>
  M(new RoundedBoxGeometry(w, d, h, 3, Math.min(r, w / 2.01, d / 2.01, h / 2.01)), m, ...at);
export const cyl = (r, h, m, ...at) =>
    M(new THREE.CylinderGeometry(r, r, h, 40).rotateX(Math.PI / 2), m, ...at),
  ball = (r, m, ...at) => M(new THREE.SphereGeometry(r, 24, 18), m, ...at);
export function turned(pts, m, seg = 64) {
  // a turned part: [radius, height] pairs, with small bevels at every corner
  const out = [];
  pts.forEach((p, i) => {
    const a = pts[i - 1],
      b = pts[i + 1];
    if (!a || !b || p[2]) return out.push([p[0], p[1]]);
    const e = 0.0009,
      d = q => {
        const l = Math.hypot(q[0] - p[0], q[1] - p[1]),
          k = Math.min(e, l / 3) / (l || 1);
        return [p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k];
      };
    out.push(d(a), d(b));
  });
  return M(
    new THREE.LatheGeometry(
      out.map(p => new THREE.Vector2(Math.max(0, p[0]), p[1])),
      seg,
    )
      .rotateX(Math.PI / 2)
      .rotateZ(0.001),
    m,
  );
}
export const both = (f, ...a) => {
  const g = new THREE.Group();
  for (const s of [-1, 1]) g.add(f(s, ...a));
  return g;
};
export const path = (pts, r, m, n = 40, closed = false) =>
  M(
    new THREE.TubeGeometry(
      new THREE.CatmullRomCurve3(
        pts.map(p => new THREE.Vector3(...p)),
        closed,
      ),
      n,
      r,
      10,
      closed,
    ),
    m,
  );
export function print(w, h, W, H, fn, more = {}) {
  const c = document.createElement('canvas');
  c.width = W;
  c.height = H;
  fn(c.getContext('2d'), W, H);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return new THREE.Mesh(
    new THREE.PlaneGeometry(w, h),
    std('#fff', 0.55, 0, {
      map: t,
      transparent: true,
      polygonOffset: true,
      polygonOffsetFactor: -2,
      ...more,
    }),
  );
}
const wrap = (o, r, a = 0, arc = 1) => {
  const p = o.geometry.parameters,
    g = new THREE.CylinderGeometry(r, r, p.height, 24, 1, true, a - arc / 2, arc).rotateX(
      Math.PI / 2,
    );
  o.geometry.dispose();
  o.geometry = g;
  return o;
};

// ---- the robot ----
function joint(r, h, lamp) {
  const g = new THREE.Group();
  g.add(
    turned(
      [
        [0, -h + 0.004],
        [r * 0.78, -h + 0.004],
        [r * 0.78, -h],
        [r * 0.93, -h],
        [r, -h + r * 0.08],
        [r, -h * 0.34],
        [r * 0.955, -h * 0.34],
        [r * 0.955, -h * 0.28],
        [r, -h * 0.28],
        [r, h * 0.28],
        [r * 0.955, h * 0.28],
        [r * 0.955, h * 0.34],
        [r, h * 0.34],
        [r, h - r * 0.08],
        [r * 0.93, h],
        [r * 0.78, h],
        [r * 0.78, h - 0.004],
        [0, h - 0.004],
      ],
      dark(),
    ),
  );
  const cap = P({color: '#8fa3ad', roughness: 0.42, metalness: 0.75, roughnessMap: S.brushed()}),
    bolt = steel(0.3),
    hole = std('#0b0d0e', 0.9);
  for (const s of [-1, 1]) {
    g.add(
      turned(
        [
          [0, 0],
          [r * 0.66, 0],
          [r * 0.7, 0.0016],
          [r * 0.7, 0.0034],
          [0, 0.0034],
        ],
        cap,
      ).translateZ(s > 0 ? h - 0.0042 : -h + 0.0008),
    );
    const ring = new THREE.Mesh(new THREE.TorusGeometry(r * 0.745, r * 0.026, 10, 64), lamp);
    ring.position.z = s * (h - 0.0022);
    g.add(ring);
    for (let i = 0; i < 6; i++) {
      const a = (i * Math.PI) / 3 + 0.3,
        x = r * 0.52 * Math.cos(a),
        y = r * 0.52 * Math.sin(a);
      g.add(
        cyl(r * 0.065, 0.0016, bolt, x, y, s * (h - 0.0004)),
        M(
          new THREE.CylinderGeometry(r * 0.034, r * 0.034, 0.0004, 6).rotateX(Math.PI / 2),
          hole,
          x,
          y,
          s * (h + 0.0005),
        ),
      );
    }
  }
  return g;
}
function link(r, h, cable) {
  // painted tube with a clamp collar at each end
  const g = new THREE.Group(),
    L = h + r,
    seal = dark();
  g.add(
    turned(
      [
        [0, -L],
        [r * 0.7, -L * 0.985],
        [r, -h, 1],
        [r, -h * 0.72],
        [r * 0.93, -h * 0.66, 1],
        [r * 0.9, 0, 1],
        [r * 0.93, h * 0.66, 1],
        [r, h * 0.72],
        [r, h, 1],
        [r * 0.7, L * 0.985],
        [0, L],
      ],
      paintw(),
    ),
  );
  g.add(
    both(s =>
      turned(
        [
          [r * 0.9, -0.004],
          [r + 0.0004, -0.004],
          [r + 0.0004, 0.004],
          [r * 0.9, 0.004],
        ],
        seal,
      ).translateZ(s * h * 0.74),
    ),
    both(s => {
      const b = cyl(0.0024, 0.0014, steel(), 0, 0, 0);
      b.rotation.x = Math.PI / 2;
      b.position.set(0, s * (r + 0.0002), h * 0.86);
      return b;
    }),
  );
  const side = cable * (r - 0.0022);
  g.add(
    path(
      [
        [side, 0, -L * 0.92],
        [side, 0, -h * 0.5],
        [side * 0.97, 0, 0],
        [side, 0, h * 0.5],
        [side, 0, L * 0.92],
      ],
      0.0042,
      rubber(),
      48,
    ),
  );
  for (const z of [-0.42, 0.42]) g.add(box(0.006, 0.014, 0.007, seal, 0.002, side, 0, z * h));
  return g;
}
const robot = {
  base_column: ([r, h], lamp) => {
    const g = new THREE.Group(),
      m = dark();
    g.add(
      turned(
        [
          [0, -h],
          [r * 1.5, -h],
          [r * 1.5, -h + 0.009],
          [r * 1.08, -h + 0.014],
          [r, -h + 0.03],
          [r, h - 0.05],
          [r * 0.965, h - 0.049],
          [r * 0.965, h - 0.045],
          [r, h - 0.044],
          [r, h - 0.006],
          [r * 0.9, h],
          [0, h],
        ],
        m,
      ),
    );
    for (let i = 0; i < 8; i++) {
      const a = (i * Math.PI) / 4 + 0.4;
      g.add(cyl(0.0052, 0.005, steel(), r * 1.3 * Math.cos(a), r * 1.3 * Math.sin(a), -h + 0.0105));
    }
    const band = new THREE.Mesh(new THREE.TorusGeometry(r * 0.985, 0.0022, 10, 80), lamp);
    band.position.z = h - 0.047;
    g.add(band);
    for (let k = 0; k < 5; k++) {
      const v = new THREE.Mesh(
        new THREE.CylinderGeometry(r + 0.0002, r + 0.0002, 0.0022, 20, 1, true, 1.0, 0.7).rotateX(
          Math.PI / 2,
        ),
        std('#07090a', 0.9),
      );
      v.position.z = -h + 0.052 + k * 0.006;
      g.add(v);
    }
    const label = wrap(
      print(0.06, 0.03, 512, 256, (c, w, H) => {
        c.fillStyle = '#e9ebea';
        c.font = '700 92px Segoe UI';
        c.fillText('SAFE ARM', 14, 104);
        c.font = '500 50px Segoe UI';
        c.fillStyle = '#9fb0b8';
        c.fillText('5 axis  simulated', 16, 178);
      }),
      r + 0.0004,
      1.25,
      1.15,
    );
    label.position.z = 0.012;
    g.add(label);
    return g;
  },
  turret_col: ([r, h]) =>
    turned(
      [
        [0, -h],
        [r * 1.12, -h],
        [r * 1.12, -h + 0.008],
        [r, -h + 0.014],
        [r, h * 0.3],
        [r * 0.96, h * 0.34],
        [r * 0.96, h * 0.4],
        [r, h * 0.44],
        [r, h - 0.006],
        [r * 0.9, h],
        [0, h],
      ],
      paintw(),
    ),
  shoulder: ([r, h], lamp) => joint(r, h, lamp),
  elbow: ([r, h], lamp) => joint(r, h, lamp),
  wrist_hub: ([r, h], lamp) => joint(r, h, lamp),
  upper_link: ([r, h]) => {
    const g = link(r, h, -1),
      l = wrap(
        print(0.02, 0.07, 128, 448, (c, w, H) => {
          c.save();
          c.translate(w * 0.72, 12);
          c.rotate(Math.PI / 2);
          c.fillStyle = '#2a3238';
          c.font = '700 62px Segoe UI';
          c.fillText('PAYLOAD 0.5 kg', 0, 0, H - 24);
          c.restore();
        }),
        r * 0.905 + 0.0004,
        1.57,
        0.8,
      );
    g.add(l);
    return g;
  },
  fore_link: ([r, h]) => link(r, h, -1),
  hand_neck: ([r, h]) => {
    const g = new THREE.Group();
    g.add(
      turned(
        [
          [0, -h],
          [r * 0.82, -h],
          [r * 0.82, -h * 0.3],
          [r, -h * 0.25],
          [r, h * 0.6],
          [r * 0.9, h * 0.65],
          [r * 0.9, h],
          [0, h],
        ],
        steel(0.4),
      ),
    );
    for (let i = 0; i < 6; i++) {
      const a = (i * Math.PI) / 3;
      g.add(cyl(0.0018, 0.001, dark(), r * 0.93 * Math.cos(a), r * 0.93 * Math.sin(a), h * 0.62));
    }
    return g;
  },
  palm: ([a, b, c]) => {
    const g = new THREE.Group(),
      m = dark();
    g.add(
      box(a * 1.9, b * 1.96, c * 1.35, m, 0.005, 0, 0, -c * 0.3),
      box(a * 1.45, b * 2, c * 0.6, steel(0.35), 0.0015, 0, 0, c * 0.68),
    );
    g.add(
      both(s =>
        box(a * 0.5, b * 1.9, 0.0016, std('#0c0e10', 0.8), 0.0005, s * a * 0.33, 0, c * 0.985),
      ),
    );
    for (const s of [-1, 1]) {
      const p = print(0.05, 0.012, 384, 92, (x, W, H) => {
        x.fillStyle = '#ffc52e';
        x.fillRect(0, 0, W, H);
        x.fillStyle = '#15181a';
        for (let i = -1; i < 9; i++) {
          x.beginPath();
          x.moveTo(i * 48, H);
          x.lineTo(i * 48 + 24, H);
          x.lineTo(i * 48 + 70, 0);
          x.lineTo(i * 48 + 46, 0);
          x.fill();
        }
      });
      p.rotation.set(Math.PI / 2, s > 0 ? Math.PI / 2 : -Math.PI / 2, 0);
      p.position.set(s * (a * 0.95 + 0.0003), 0, -c * 0.3);
      g.add(p);
      for (const y of [-0.8, 0.8]) {
        const q = cyl(0.0022, 0.001, steel(), s * a * 0.95, y * b, -c * 0.3);
        q.rotation.y = Math.PI / 2;
        g.add(q);
      }
    }
    return g;
  },
};
function finger([a, b, c], inner) {
  // inner: the side that touches the object
  const g = new THREE.Group(),
    alu = steel(0.36),
    s = new THREE.Shape(),
    w = b * 2;
  s.moveTo(0, -c);
  s.lineTo(w * 0.62, -c);
  s.lineTo(w * 0.62, c * 0.1);
  s.lineTo(w * 0.3, c * 0.92);
  s.lineTo(w * 0.22, c);
  s.lineTo(0, c);
  s.closePath();
  const body = M(
    new THREE.ExtrudeGeometry(s, {
      depth: a * 1.86,
      bevelEnabled: true,
      bevelSize: 0.0004,
      bevelThickness: 0.0006,
      bevelSegments: 2,
    }),
    alu,
  );
  body.geometry
    .translate(0, 0, -a * 0.93)
    .rotateY(Math.PI / 2)
    .rotateX(Math.PI / 2)
    .rotateZ(0);
  body.geometry.computeBoundingBox();
  // after the turns: thickness along y, height along z, width along x
  const bb = body.geometry.boundingBox,
    cen = bb.getCenter(new THREE.Vector3());
  body.geometry.translate(-cen.x, -cen.y, -cen.z);
  body.scale.y = -inner;
  body.position.y = -inner * w * 0.16;
  g.add(body);
  const pad = rubber();
  g.add(box(a * 1.9, w * 0.2, c * 0.92, pad, 0.0006, 0, inner * w * 0.32, c * 0.52));
  for (let i = 0; i < 11; i++)
    g.add(box(a * 1.9, w * 0.1, 0.0016, pad, 0.0004, 0, inner * w * 0.45, c * 0.12 + i * 0.003));
  g.add(
    both(q =>
      cyl(0.0021, 0.001, dark(), q * a * 0.45, 0, 0)
        .rotateX(Math.PI / 2)
        .translateY(-c * 0.62)
        .translateZ(inner * w * 0.46),
    ),
  );
  return g;
}
robot.pad_l = s => finger(s, -1);
robot.pad_r = s => finger(s, 1);

// ---- things on the table ----
const glass = (color = '#dff1f4', opacity = 0.28) =>
  P({
    color,
    roughness: 0.03,
    transparent: true,
    opacity,
    clearcoat: 1,
    side: THREE.DoubleSide,
    depthWrite: false,
    envMapIntensity: 2.2,
  });
const lying = o => {
  o.rotation.y = Math.PI / 2;
  return o;
}; // parts turned on z, laid along x
function rice(g, n, inside) {
  const grain = new THREE.SphereGeometry(1, 7, 5),
    m = new THREE.InstancedMesh(grain, P({color: '#fbf8ee', roughness: 0.38, clearcoat: 0.25}), n),
    o = new THREE.Object3D();
  for (let i = 0; i < n; i++) {
    const [x, y, z] = inside(i, n);
    o.position.set(x, y, z);
    o.rotation.set(Math.random() * 6.3, Math.random() * 6.3, Math.random() * 6.3);
    o.scale.set(0.0031, 0.00135, 0.00135);
    o.updateMatrix();
    m.setMatrixAt(i, o.matrix);
  }
  m.castShadow = m.receiveShadow = true;
  g.add(m);
}
function nigiri(kind) {
  const g = new THREE.Group();
  g.add(
    M(new RoundedBoxGeometry(0.034, 0.0185, 0.013, 4, 0.006), std('#efe9da', 0.8), 0, 0, -0.0045),
  );
  rice(g, 190, () => {
    const a = Math.random() * 6.283,
      e = Math.random(),
      top = e < 0.25;
    const x = 0.0168 * Math.sign(Math.cos(a)) * Math.abs(Math.cos(a)) ** 0.6,
      y = 0.0088 * Math.sign(Math.sin(a)) * Math.abs(Math.sin(a)) ** 0.6;
    return top
      ? [x * Math.random(), y * Math.random(), 0.002]
      : [x, y, -0.0102 + Math.random() * 0.012];
  });
  const t = once('fish' + kind, () =>
    texture(
      256,
      (u, v) => {
        const wave = v + 0.05 * Math.sin(u * 9) + 0.03 * fbm(u, v, 5, 3),
          line = Math.abs(((u * 7 + (v - 0.5) ** 2 * 3 + wave * 0.6) % 1) - 0.5);
        if (kind === 'salmon')
          return mix(
            [0.98, 0.82, 0.7],
            [0.97, 0.44, 0.22],
            Math.min(1, line < 0.42 ? 1 - Math.max(0, line - 0.34) * 5 : 0.25),
          );
        if (kind === 'tuna')
          return mix(
            [0.62, 0.06, 0.1],
            [0.8, 0.16, 0.19],
            fbm(u, v, 9, 7) + (line > 0.46 ? 0.5 : 0),
          );
        return mix([0.99, 0.93, 0.88], [0.95, 0.42, 0.24], line > 0.27 ? 1 : 0.12);
      },
      true,
    ),
  );
  const f = new THREE.BoxGeometry(0.0392, 0.0232, 0.0056, 28, 16, 2),
    p = f.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i),
      y = p.getY(i),
      z = p.getZ(i),
      r = kind === 'shrimp' ? 1 - Math.max(0, x / 0.0196) ** 3 * 0.55 : 1;
    p.setXYZ(
      i,
      x,
      y * r * (1 - 0.12 * (x / 0.0196) ** 4),
      z +
        0.0088 -
        (x / 0.0196) ** 4 * 0.0052 -
        (y / 0.0116) ** 4 * 0.0035 +
        (z > 0 ? 0.0004 * Math.sin(x * 900) : 0),
    );
  }
  f.computeVertexNormals();
  g.add(M(f, P({map: t, roughness: 0.24, clearcoat: 0.8, clearcoatRoughness: 0.18})));
  if (kind === 'shrimp')
    for (const s of [-1, 1]) {
      const w = M(
        new THREE.SphereGeometry(0.0042, 14, 8),
        P({color: '#e2502a', roughness: 0.3, clearcoat: 0.6}),
        0.0165,
        s * 0.0038,
        0.0048,
      );
      w.scale.set(1, 0.6, 0.25);
      w.rotation.z = s * 0.45;
      g.add(w);
    }
  return g;
}
function gem(color, glowc, [a, , c]) {
  const ring = (r, z) =>
      Array.from({length: 8}, (_, i) => {
        const t = ((i + 0.5) * Math.PI) / 4,
          q = r / Math.cos(Math.PI / 8);
        return [q * Math.cos(t), q * Math.sin(t), z];
      }),
    R = [
      ring(a * 0.45, -c),
      ring(a * 0.8, -c * 0.45),
      ring(a * 0.98, c * 0.12),
      ring(a * 0.86, c * 0.6),
      ring(a * 0.58, c),
    ],
    v = [],
    tri = (...p) => p.forEach(q => v.push(...q));
  for (let k = 0; k < 4; k++)
    for (let i = 0; i < 8; i++) {
      const j = (i + 1) % 8;
      tri(R[k][i], R[k][j], R[k + 1][j]);
      tri(R[k][i], R[k + 1][j], R[k + 1][i]);
    }
  for (let i = 1; i < 7; i++) {
    tri(R[4][0], R[4][i], R[4][i + 1]);
    tri(R[0][0], R[0][i + 1], R[0][i]);
  }
  const geo = new THREE.BufferGeometry().setAttribute(
    'position',
    new THREE.Float32BufferAttribute(v, 3),
  );
  geo.computeVertexNormals();
  return M(
    geo,
    P({
      color,
      emissive: glowc,
      emissiveIntensity: 0.1,
      metalness: 0.82,
      roughness: 0.04,
      clearcoat: 1,
      clearcoatRoughness: 0.02,
      flatShading: true,
    }),
  );
}
function letterCube(color, letter, [a]) {
  const g = new THREE.Group();
  g.add(
    box(
      a * 2,
      a * 2,
      a * 2,
      surface('oak_veneer_01', 0.5, {
        tint: color,
        photo: false,
        relief: 0.9,
        rough: 0.55,
        clearcoat: 0.45,
        clearcoatRoughness: 0.3,
      }),
      0.0022,
    ),
  );
  const faces = [
    [0, 0, 1, 0, 0],
    [0, 0, -1, Math.PI, 0],
    [1, 0, 0, 0, Math.PI / 2],
    [-1, 0, 0, 0, -Math.PI / 2],
    [0, 1, 0, -Math.PI / 2, 0],
    [0, -1, 0, Math.PI / 2, 0],
  ];
  for (const [x, y, z, rx, ry] of faces) {
    const p = print(a * 1.5, a * 1.5, 128, 128, (c, w) => {
      c.strokeStyle = c.fillStyle = '#fff6e2';
      c.lineWidth = 7;
      c.strokeRect(9, 9, w - 18, w - 18);
      c.font = '800 88px Segoe UI';
      c.textAlign = 'center';
      c.fillText(letter, 64, 96);
    });
    p.position.set(x * (a + 0.0001), y * (a + 0.0001), z * (a + 0.0001));
    p.rotation.set(rx, ry, 0);
    if (x) p.rotation.set(0, (x * Math.PI) / 2, (x * Math.PI) / 2, 'YXZ');
    g.add(p);
  }
  return g;
}
const thing = {
  gauze_pad: ([a, b, c]) => {
    const g = new THREE.Group(),
      m = std('#f7f6f0', 1, 0, {
        normalMap: rep(S.weave(), 1),
        normalScale: new THREE.Vector2(1.6, 1.6),
      });
    for (let i = 0; i < 6; i++) {
      const o = box(
        a * 2 * (0.94 + rand(i, 1, 1) * 0.06),
        b * 2 * (0.93 + rand(i, 2, 1) * 0.07),
        c * 0.37,
        m,
        c * 0.17,
        (rand(i, 3, 1) - 0.5) * 0.0012,
        (rand(i, 4, 1) - 0.5) * 0.0012,
        -c + c * 0.17 + i * c * 0.332,
      );
      g.add(o);
    }
    const f = M(new THREE.CapsuleGeometry(c * 0.33, b * 1.86, 6, 14), m, -a * 0.86, 0, c * 0.3);
    g.add(f);
    return g;
  },
  needle_hub: ([a, b, c]) => (a < 0.015 ? turnedHub(a, b, c) : syringe(a, b, c)),
  needle_shaft: ([r, h]) => {
    const g = new THREE.Group(),
      m = steel(0.12);
    g.add(cyl(r * 0.62, h * 1.9, m));
    return g;
  },
  needle_push: ([a, b, c]) => {
    const g = new THREE.Group(),
      m = std('#eef1f0', 0.4);
    g.add(
      box(a * 1.8, 0.0026, c * 1.1, m, 0.0005, a * 0.2, 0, 0),
      box(a * 1.8, b * 1.1, 0.0026, m, 0.0005, a * 0.2, 0, 0),
      lying(cyl(Math.min(b, c) * 0.98, 0.0022, m, -a + 0.0011, 0, 0)),
    );
    return g;
  },
  clamp_grip: s => (s[0] < 0.015 ? null : forceps(s)),
  clamp_rings: () => new THREE.Group(),
  clamp_a: () => new THREE.Group(),
  clamp_b: () => new THREE.Group(),
  vial_glass: ([a, , c]) => {
    const g = new THREE.Group(),
      top = c - 0.0095,
      wall = [
        [0, -c],
        [a * 0.94, -c],
        [a * 0.99, -c + 0.0015],
        [a * 0.99, top - 0.011, 1],
        [a * 0.8, top - 0.005, 1],
        [a * 0.5, top - 0.003, 1],
        [a * 0.5, top],
      ];
    g.add(
      turned(
        [
          [0, -c + 0.0012],
          [a * 0.9, -c + 0.0012],
          [a * 0.9, -c + 0.021],
          [0, -c + 0.021],
        ],
        P({color: '#9fd9ef', roughness: 0.05, transparent: true, opacity: 0.6, clearcoat: 1}),
      ),
    );
    const sh = turned(wall, glass());
    sh.castShadow = true;
    g.add(sh);
    g.add(
      turned(
        [
          [0, top],
          [a * 0.62, top],
          [a * 0.62, top + 0.007],
          [a * 0.56, top + 0.0085],
          [a * 0.3, top + 0.0085],
          [a * 0.3, top + 0.0078],
          [0, top + 0.0078],
        ],
        steel(0.3),
      ),
      cyl(a * 0.29, 0.0012, std('#7e8a90', 0.8), 0, 0, top + 0.0082),
    );
    const l = wrap(
      print(
        0.02,
        0.0155,
        512,
        220,
        (x, W, H) => {
          x.fillStyle = '#fbfcfb';
          x.fillRect(0, 0, W, H);
          x.fillStyle = '#1f7f8b';
          x.fillRect(0, 0, W, 46);
          x.fillStyle = '#1c2529';
          x.font = '700 50px Segoe UI';
          x.fillText('SALINE 0.9 %', 26, 108);
          x.font = '500 34px Segoe UI';
          x.fillText('10 ml   training use', 26, 156);
          for (let i = 0; i < 40; i++) x.fillRect(26 + i * 6, 172, 1 + rand(i, 1, 1) * 4, 34);
        },
        {side: THREE.DoubleSide, transparent: false},
      ),
      a * 0.995,
      1.2,
      3.9,
    );
    l.position.z = -0.0065;
    g.add(l);
    return g;
  },
  fuse_body: ([a, , c]) => {
    const g = new THREE.Group(),
      m = steel(0.2);
    g.add(
      both(s =>
        turned(
          [
            [0, -0.0055],
            [a * 0.93, -0.0055],
            [a * 0.99, -0.0045],
            [a * 0.99, 0.0045],
            [a * 0.93, 0.0055],
            [0, 0.0055],
          ],
          m,
        ).translateZ(s * (c - 0.0056)),
      ),
      turned(
        [
          [a * 0.9, -c + 0.008],
          [a * 0.9, c - 0.008],
        ],
        glass('#e9f6f8', 0.32),
      ),
    );
    const w = [];
    for (let i = 0; i <= 60; i++) {
      const t = i / 60;
      w.push([Math.cos(t * 38) * 0.0016, Math.sin(t * 38) * 0.0016, (t - 0.5) * (c * 2 - 0.018)]);
    }
    g.add(
      path(
        w,
        0.00035,
        std('#ffb347', 0.3, 0.6, {emissive: '#ff8a1f', emissiveIntensity: 1.6}),
        160,
      ),
    );
    const p = print(0.012, 0.006, 160, 80, x => {
      x.fillStyle = '#22303a';
      x.font = '700 54px Segoe UI';
      x.fillText('13 A', 14, 58);
    });
    g.add(wrap(p, a * 0.915, 1.57, 1.2));
    return g;
  },
  battery_body: ([a, b, c]) => {
    const g = new THREE.Group(),
      m = std('#1b2024', 0.55, 0.1, {roughnessMap: S.smudge()});
    g.add(
      box(a * 2, b * 2, c * 1.55, m, 0.0022, 0, 0, -c * 0.2),
      box(a * 1.94, b * 1.94, c * 0.2, std('#ff9a24', 0.45), 0.001, 0, 0, c * 0.66),
    );
    g.add(both(s => cyl(0.0042, 0.0032, steel(0.2), s * a * 0.55, 0, c * 0.88)));
    for (let i = -3; i <= 3; i++)
      g.add(
        both(s =>
          box(0.0022, 0.0006, c * 1.1, std('#0d1012', 0.7), 0.0002, i * 0.0052, s * b, -c * 0.25),
        ),
      );
    const l = print(a * 1.5, b * 1.1, 400, 200, (x, W, H) => {
      x.fillStyle = '#ffffff';
      x.font = '800 74px Segoe UI';
      x.fillText('+', 40, 130);
      x.fillText('–', 318, 130);
    });
    l.position.z = c * 0.765;
    g.add(l);
    return g;
  },
  crystal_body: ([a, , c]) => {
    const g = new THREE.Group(),
      col = '#7fe6ff';
    const spike = (r, h, x, y, tx, ty) => {
      const v = new THREE.CylinderGeometry(r, r * 0.92, h * 0.7, 6).translate(0, h * 0.35, 0),
        t = new THREE.ConeGeometry(r, h * 0.3, 6).translate(0, h * 0.85, 0),
        m = P({
          color: col,
          roughness: 0.03,
          transparent: true,
          opacity: 0.8,
          emissive: '#1597d6',
          emissiveIntensity: 0.55,
          flatShading: true,
          envMapIntensity: 3,
        }),
        o = new THREE.Group();
      o.add(M(v, m), M(t, m));
      o.rotation.set(Math.PI / 2 + tx, ty, 0);
      o.position.set(x, y, -c);
      return o;
    };
    g.add(
      spike(a * 0.42, c * 1.98, 0, 0, 0, 0),
      spike(a * 0.3, c * 1.25, a * 0.35, a * 0.2, 0.06, 0),
      spike(a * 0.28, c * 1.05, -a * 0.4, a * 0.25, 0.08, 0.02),
      spike(a * 0.26, c * 0.85, -a * 0.1, -a * 0.55, -0.06, 0),
      box(a * 1.7, a * 1.7, c * 0.16, std('#3f4a55', 0.9), 0.002, 0, 0, -c * 0.92),
    );
    return g;
  },
  red_cube: s => letterCube('#e2463a', 'A', s),
  blue_cube: s => letterCube('#3377d6', 'B', s),
  green_cube: s => letterCube('#38a862', 'C', s),
  yellow_cube: s => letterCube('#f2b92c', 'D', s),
  salmon_body: () => nigiri('salmon'),
  tuna_body: () => nigiri('tuna'),
  shrimp_body: () => nigiri('shrimp'),
  roll_body: ([a, , c]) => {
    const g = new THREE.Group();
    g.add(
      turned(
        [
          [0, -c],
          [a * 0.96, -c],
          [a * 0.99, -c * 0.9, 1],
          [a * 0.97, 0, 1],
          [a * 0.99, c * 0.9, 1],
          [a * 0.9, c * 0.93],
          [a * 0.9, c * 0.72],
          [0, c * 0.72],
        ],
        std('#152118', 0.55, 0, {
          normalMap: rep(S.weave(), 1),
          normalScale: new THREE.Vector2(0.7, 0.7),
        }),
      ),
    );
    rice(g, 150, () => {
      const r = a * (0.42 + 0.45 * Math.sqrt(Math.random())),
        t = Math.random() * 6.283;
      return [r * Math.cos(t), r * Math.sin(t), c * 0.8 + Math.random() * 0.0012];
    });
    g.add(
      box(
        a * 0.62,
        a * 0.34,
        c * 0.3,
        P({color: '#f4703a', roughness: 0.3, clearcoat: 0.6}),
        0.001,
        0,
        a * 0.16,
        c * 0.82,
      ),
      box(
        a * 0.62,
        a * 0.26,
        c * 0.3,
        P({color: '#7fb84c', roughness: 0.35, clearcoat: 0.4}),
        0.001,
        0,
        -a * 0.2,
        c * 0.82,
      ),
    );
    return g;
  },
  ruby_body: s => gem('#e0103a', '#ff2a55', s),
  emerald_body: s => gem('#0a9a55', '#20e08a', s),
  gold_bar_body: ([a, b, c]) => {
    const g = new THREE.Group(),
      geo = new RoundedBoxGeometry(a * 2, b * 2, c * 2, 4, 0.0012),
      p = geo.attributes.position;
    for (let i = 0; i < p.count; i++)
      if (p.getZ(i) > 0) p.setXY(i, p.getX(i) * 0.86, p.getY(i) * 0.76);
    geo.computeVertexNormals();
    g.add(M(geo, std('#f5b52e', 0.26, 1, {roughnessMap: S.smudge()})));
    const l = print(
      a * 1.5,
      b * 1.15,
      512,
      200,
      (x, W, H) => {
        x.strokeStyle = x.fillStyle = '#8a5a08';
        x.lineWidth = 6;
        x.strokeRect(8, 8, W - 16, H - 16);
        x.textAlign = 'center';
        x.font = '800 68px Segoe UI';
        x.fillText('FINE GOLD', W / 2, 92);
        x.font = '700 58px Segoe UI';
        x.fillText('999.9', W / 2, 162);
      },
      {metalness: 0.7, roughness: 0.4},
    );
    l.position.z = c + 0.0002;
    g.add(l);
    return g;
  },
  idol_body: ([a, , c]) => {
    const g = new THREE.Group(),
      m = std('#e8a727', 0.32, 1, {roughnessMap: S.smudge()}),
      jade = P({color: '#2fd6a0', roughness: 0.1, emissive: '#0f8f68', emissiveIntensity: 0.6});
    g.add(
      box(a * 1.95, a * 1.95, 0.005, m, 0.001, 0, 0, -c + 0.0025),
      box(a * 1.5, a * 1.6, 0.014, m, 0.004, 0, 0, -c + 0.012),
      box(a * 1.55, a * 1.75, 0.0175, m, 0.0045, 0, 0, c - 0.0135),
    );
    g.add(both(s => box(a * 0.7, a * 0.34, 0.012, m, 0.0018, a * 0.3, s * a * 0.8, -c + 0.013)));
    for (const s of [-1, 1]) g.add(ball(0.0021, jade, a * 0.76, s * 0.0042, c - 0.011));
    g.add(
      box(0.003, 0.0032, 0.0065, m, 0.001, a * 0.8, 0, c - 0.0145),
      box(0.0016, 0.0092, 0.0018, std('#5d3a05', 0.6), 0.0005, a * 0.775, 0, c - 0.0195),
    );
    for (let i = -2; i <= 2; i++)
      g.add(
        box(a * 1.1, 0.0032, 0.0052 - Math.abs(i) * 0.0008, m, 0.0012, 0, i * 0.0041, c - 0.0032),
      );
    g.add(cyl(0.0028, 0.0012, jade, a * 0.78, 0, -c + 0.013).rotateY(Math.PI / 2));
    return g;
  },
};
function turnedHub(a, b, c) {
  // the short training needle used by the lab: a colour coded hub
  const g = new THREE.Group(),
    m = P({color: '#f3b21c', roughness: 0.38, clearcoat: 0.5});
  g.add(
    lying(
      turned(
        [
          [0, -a],
          [b * 0.98, -a],
          [b * 0.98, -a * 0.6],
          [b * 0.8, -a * 0.5],
          [b * 0.62, a * 0.55],
          [b * 0.35, a],
          [0, a],
        ],
        m,
      ),
    ),
  );
  for (let i = 0; i < 8; i++) {
    const t = (i * Math.PI) / 4,
      r = box(
        a * 1.1,
        0.0012,
        0.0012,
        m,
        0.0004,
        -a * 0.1,
        b * 0.8 * Math.cos(t),
        b * 0.8 * Math.sin(t),
      );
    g.add(r);
  }
  g.add(
    box(a * 1.7, b * 1.96, c * 0.5, m, 0.002, 0, 0, -c * 0.74),
    box(a * 0.5, b * 1.96, c * 1.96, m, 0.002, -a * 0.6, 0, 0),
  );
  return g;
}
function syringe(a, b, c) {
  const g = new THREE.Group(),
    r = Math.min(b, c) * 0.98;
  g.add(
    lying(
      turned(
        [
          [r * 0.96, -a],
          [r, -a + 0.001],
          [r, a - 0.008],
          [r * 0.55, a - 0.005, 1],
          [r * 0.34, a - 0.004],
        ],
        glass('#eaf5f6', 0.34),
      ),
    ),
    lying(
      turned(
        [
          [0, -a * 0.35],
          [r * 0.86, -a * 0.35],
          [r * 0.86, a - 0.009],
          [r * 0.4, a - 0.006],
          [0, a - 0.006],
        ],
        P({color: '#bfe9f7', roughness: 0.05, transparent: true, opacity: 0.55}),
      ),
    ),
    lying(
      turned(
        [
          [0, -a * 0.35 - 0.005],
          [r * 0.9, -a * 0.35 - 0.005],
          [r * 0.9, -a * 0.35 - 0.001],
          [r * 0.5, -a * 0.35 + 0.001],
          [0, -a * 0.35 + 0.001],
        ],
        rubber(),
      ),
    ),
    lying(
      turned(
        [
          [0, a - 0.007],
          [r * 0.52, a - 0.007],
          [r * 0.4, a - 0.001],
          [0, a],
        ],
        P({color: '#f3b21c', roughness: 0.35, clearcoat: 0.5}),
      ),
    ),
  );
  const rod = std('#eef1f0', 0.4);
  g.add(
    box(a * 0.62, 0.0024, r * 1.5, rod, 0.0004, -a * 0.72, 0, 0),
    box(a * 0.62, r * 1.5, 0.0024, rod, 0.0004, -a * 0.72, 0, 0),
    box(0.0018, b * 2, c * 2, rod, 0.0006, -a + 0.0009, 0, 0),
  );
  const l = wrap(
    print(0.012, a * 1.5, 160, 512, (x, W, H) => {
      x.fillStyle = '#17323b';
      for (let i = 0; i <= 20; i++) x.fillRect(20, 20 + i * 23, i % 5 ? 34 : 62, 5);
      x.font = '700 38px Segoe UI';
      for (let i = 0; i <= 4; i++) x.fillText(String(5 - i), 92, 34 + i * 115);
    }),
    r + 0.0002,
    -0.2,
    1.4,
  );
  g.add(lying(l));
  return g;
}
function forceps([a, b, c]) {
  // artery forceps: finger rings, shanks, box joint and jaws
  const g = new THREE.Group(),
    m = steel(0.2),
    t = 0.0021;
  for (const s of [-1, 1]) {
    const z = s * 0.0016;
    const ring = M(new THREE.TorusGeometry(0.0082, t, 12, 36), m, -a - 0.0165, s * 0.0088, z);
    ring.scale.x = 1.22;
    g.add(
      ring,
      path(
        [
          [-a - 0.008, s * 0.0062, z],
          [-a * 0.7, s * 0.0044, z],
          [0, s * 0.0034, z],
          [a * 0.6, s * 0.0016, z * 0.5],
        ],
        0.0023,
        m,
      ),
      path(
        [
          [a * 0.6, -s * 0.0014, z * 0.4],
          [a + 0.012, -s * 0.0019, 0],
          [a + 0.03, -s * 0.0012, 0],
        ],
        0.0017,
        m,
      ),
    );
  }
  g.add(
    box(a * 0.42, b * 1.5, c * 1.1, m, 0.0016, a * 0.72, 0, 0),
    cyl(0.0024, c * 1.3, steel(0.4), a * 0.72, 0, 0),
  );
  g.add(
    both(s => box(a * 0.36, b * 0.6, c * 0.75, m, 0.001, -a * 0.75, s * b * 0.62, 0)),
    both(s => box(a * 1.1, b * 0.55, c * 1.5, m, 0.002, -a * 0.02, s * b * 0.72, 0)),
  );
  return g;
}
export function model(name, size, lamp) {
  return (robot[name] || thing[name])?.(size, lamp) || null;
}

// ---- table tops ----
function flatUV(geo, k) {
  const p = geo.attributes.position,
    u = geo.attributes.uv;
  for (let i = 0; i < p.count; i++) u.setXY(i, p.getX(i) * k, p.getY(i) * k);
  return geo;
}
const slab = (w, d, h, m, k, r = 0.006) => M(flatUV(new RoundedBoxGeometry(w, d, h, 4, r), k), m);
export function tabletop(key, [a, b, c]) {
  if (key === 'theatre') {
    // a surgical drape that hangs over the edges
    const g = new THREE.PlaneGeometry(2 * a + 0.5, 2 * b + 0.5, 130, 146),
      p = g.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i),
        y = p.getY(i),
        ox = Math.max(0, Math.abs(x) - a),
        oy = Math.max(0, Math.abs(y) - b),
        d = Math.max(ox, oy),
        along = ox > oy ? y : x,
        f = Math.min(1, d / 0.1),
        wave = (Math.sin(along * 34) * 0.012 + Math.sin(along * 71 + 1.3) * 0.006) * f,
        lean = Math.min(d, 0.012) + d * 0.1 + wave;
      p.setXYZ(
        i,
        Math.sign(x) * (Math.min(Math.abs(x), a) + (ox ? lean : 0)),
        Math.sign(y) * (Math.min(Math.abs(y), b) + (oy ? lean : 0)),
        c - Math.max(0, d - 0.004) * 0.97,
      );
    }
    flatUV(g, 1);
    const u = g.attributes.uv,
      q = new THREE.PlaneGeometry(2 * a + 0.5, 2 * b + 0.5, 130, 146).attributes.position;
    for (let i = 0; i < u.count; i++) u.setXY(i, q.getX(i) * 1.7, q.getY(i) * 1.7);
    g.computeVertexNormals();
    return M(
      g,
      std('#2c7d86', 0.93, 0, {
        normalMap: S.cloth(),
        normalScale: new THREE.Vector2(0.55, 0.55),
        side: THREE.DoubleSide,
      }),
    );
  }
  const coat = {specularIntensity: 0.45},
    mats = {
      sushi: () => surface('oak_veneer_01', 1, {tint: '#a9683a', rough: 0.75, ...coat}),
      tower: () => surface('oak_veneer_01', 1, {tint: '#dcb283', rough: 0.8, ...coat}),
      studio: () => surface('wood_table_worn', 1, {tint: '#e8d3c0', rough: 0.95}),
      music: () => surface('rosewood_veneer1', 1, {tint: '#c98a5c', rough: 0.9, ...coat}),
      cafe: () => surface('american_walnut_veneer', 1, {tint: '#b57f50', rough: 0.6, ...coat}),
      cave: () => surface('rock_face_03', 1, {tint: '#a89cb4', relief: 1.3}),
      space: () => surface('blue_metal_plate', 1, {tint: '#c4ccd6', rough: 0.85, metalness: 0.55}),
      lab: () => std('#fff', 0.42, 0.75, {map: S.holes()}),
    },
    k = {cave: 1.7, studio: 1.35, lab: 10};
  return slab(a * 2, b * 2, c * 2, (mats[key] || mats.lab)(), k[key] || 1.6);
}
export const tray = key =>
  key === 'sushi'
    ? P({color: '#1a1214', roughness: 0.16, clearcoat: 1})
    : key === 'cave'
      ? surface('wood_table_worn', 9, {tint: '#d8a070'})
      : key === 'space'
        ? std('#d6a03e', 0.35, 0.85, {roughnessMap: S.brushed()})
        : std('#a9b2b6', 0.42, 1, {roughnessMap: S.brushed()});
// The field of a surgical training pad: silicone tissue under the vessel.
export const ember = () =>
  std('#2a201c', 0.95, 0, {
    map: S.stone(),
    normalMap: S.stoneN(),
    emissive: '#ff5a14',
    emissiveMap: once('coal', () =>
      texture(
        256,
        (u, v) => {
          const g = Math.max(0, 1 - Math.abs(fbm(u, v, 6, 81) - 0.47) / 0.07) ** 1.5;
          return [g, g * 0.75, g * 0.5];
        },
        true,
      ),
    ),
    emissiveIntensity: 2.2,
  });
export const cable = () =>
  P({
    map: once('cable', () =>
      texture(
        256,
        (u, v) => ((v * 6 + u) % 1 < 0.5 ? [0.96, 0.5, 0.08] : [0.07, 0.07, 0.08]),
        true,
      ),
    ),
    roughness: 0.45,
    clearcoat: 0.4,
  });
export const tissue = () =>
  P({
    map: rep(S.flesh(), 5),
    normalMap: rep(S.fleshN(), 5),
    normalScale: new THREE.Vector2(0.8, 0.8),
    roughness: 0.32,
    clearcoat: 0.9,
    clearcoatRoughness: 0.2,
  });
