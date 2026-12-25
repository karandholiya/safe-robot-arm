// Detailed models for the art studio, the music room and the bubble tea bar, plus the arm's own camera.
// Like in real.js, each one stays inside the simulated shape it stands for.
import * as THREE from 'three';
import {surface} from './assets.js';
import {M, P, S, box, cyl, model, print, rep, std, steel, turned} from './real.js';

export const INK = ['#d3302a', '#2350c0', '#1d8a4a', '#23262b'];
const none = () => new THREE.Group(),
  move = (o, x, y, z) => {
    o.position.set(x, y, z);
    return o;
  };
const photo = (o, k) => {
  const g = o.geometry,
    p = g.attributes.position,
    n = g.attributes.normal,
    u = g.attributes.uv;
  for (let i = 0; i < p.count; i++)
    Math.abs(n.getZ(i)) > 0.6
      ? u.setXY(i, p.getX(i) * k, p.getY(i) * k)
      : Math.abs(n.getX(i)) > 0.6
        ? u.setXY(i, p.getZ(i) * k, p.getY(i) * k)
        : u.setXY(i, p.getZ(i) * k, p.getX(i) * k);
  return o;
};

function marker(color, [a, , c]) {
  // a felt pen: white body, coloured end and tip
  const g = new THREE.Group(),
    r = a * 0.96,
    body = P({color: '#f2f2ef', roughness: 0.32, clearcoat: 0.6}),
    ink = P({color, roughness: 0.3, clearcoat: 0.7});
  g.add(
    turned(
      [
        [0, -c + 0.001],
        [r * 0.42, -c + 0.001],
        [r * 0.5, -c + 0.007],
        [r * 0.86, -c + 0.013],
        [r * 0.86, -c + 0.02],
        [0, -c + 0.02],
      ],
      ink,
    ),
    turned(
      [
        [0, -c + 0.02],
        [r, -c + 0.02],
        [r, c - 0.016],
        [0, c - 0.016],
      ],
      body,
    ),
    turned(
      [
        [0, c - 0.016],
        [r * 0.97, c - 0.016],
        [r * 0.95, c - 0.001, 1],
        [r * 0.7, c],
        [0, c],
      ],
      ink,
    ),
  );
  const l = print(0.011, 0.045, 128, 512, (x, w, h) => {
      x.fillStyle = color;
      x.fillRect(0, 0, w, 60);
      x.fillRect(0, h - 26, w, 26);
      x.save();
      x.translate(w * 0.3, 90);
      x.rotate(Math.PI / 2);
      x.fillStyle = '#23292d';
      x.font = '700 58px Segoe UI';
      x.fillText('SAFE ARM', 0, 0);
      x.restore();
    }),
    p = l.geometry.parameters;
  l.geometry.dispose();
  l.geometry = new THREE.CylinderGeometry(
    r + 0.0002,
    r + 0.0002,
    p.height,
    24,
    1,
    true,
    0.7,
    1.7,
  ).rotateX(Math.PI / 2);
  g.add(l);
  return g;
}
const nib =
  color =>
  ([r, h]) => {
    const g = new THREE.Group(),
      m = std(color, 0.9);
    g.add(
      turned(
        [
          [0, -h - r],
          [r * 0.45, -h - r * 0.8],
          [r * 0.8, -h * 0.3],
          [r * 0.9, h + r],
          [0, h + r],
        ],
        m,
      ),
    );
    return g;
  };
const stand = () => {
  // one block of wood with four square holes
  const s = new THREE.Shape(
    [
      [-0.022, -0.103],
      [0.022, -0.103],
      [0.022, 0.103],
      [-0.022, 0.103],
    ].map(p => new THREE.Vector2(...p)),
  );
  for (let i = 0; i < 4; i++) {
    const y = -0.075 + i * 0.05,
      a = 0.0095;
    s.holes.push(
      new THREE.Path(
        [
          [-a, y - a],
          [-a, y + a],
          [a, y + a],
          [a, y - a],
        ].map(p => new THREE.Vector2(...p)),
      ),
    );
  }
  const wood = surface('oak_veneer_01', 7, {tint: '#c89a68', rough: 0.8}),
    o = M(
      new THREE.ExtrudeGeometry(s, {
        depth: 0.0163,
        bevelEnabled: true,
        bevelSize: 0.0009,
        bevelThickness: 0.0009,
        bevelOffset: -0.0009,
        bevelSegments: 3,
        curveSegments: 2,
      }),
      wood,
    ),
    g = new THREE.Group();
  o.position.z = 0.0063 + 0.0009;
  const low = photo(
    box(0.044, 0.206, 0.0125, surface('oak_veneer_01', 7, {tint: '#c89a68', rough: 0.8}), 0.001),
    1,
  );
  g.add(low, o);
  return g;
};

const lacquer = () =>
    P({color: '#0b0c0e', roughness: 0.12, clearcoat: 1, clearcoatRoughness: 0.04}),
  ivory = () => P({color: '#f4f1e6', roughness: 0.22, clearcoat: 0.8, clearcoatRoughness: 0.12}),
  brass = (r = 0.24) => std('#d1a24c', r, 1, {roughnessMap: S.smudge()}),
  chrome = () => std('#e2e6e8', 0.12, 1);
const pianoBack = ([a, b, c]) => {
  const g = new THREE.Group();
  g.add(
    box(a * 2, b * 2, c * 2, lacquer(), 0.004),
    box(0.0012, b * 1.94, 0.003, std('#8e1f2b', 0.9), 0.0004, a, 0, -c + 0.053),
  );
  const l = print(
    0.1,
    0.02,
    800,
    160,
    (x, w, h) => {
      x.fillStyle = '#d9b35c';
      x.font = 'italic 700 104px Georgia';
      x.textAlign = 'center';
      x.fillText('Safe Arm', w / 2, 112);
    },
    {metalness: 0.8, roughness: 0.3},
  );
  l.quaternion.setFromRotationMatrix(
    new THREE.Matrix4().makeBasis(
      new THREE.Vector3(0, 1, 0),
      new THREE.Vector3(0, 0, 1),
      new THREE.Vector3(1, 0, 0),
    ),
  );
  l.position.set(a + 0.0004, 0, c - 0.008);
  l.scale.setScalar(0.62);
  g.add(l);
  return g;
};
const slab = ([a, b, c]) => box(a * 2, b * 2, c * 2, lacquer(), 0.003);
const whiteKey = ([a, b, c]) => {
  const g = new THREE.Group();
  g.add(
    box(a * 2, b * 2, c * 0.9, ivory(), 0.0011, 0, 0, c * 0.55),
    box(a * 1.97, b * 1.9, c * 1.05, std('#cdb892', 0.8), 0.0006, 0, 0, -c * 0.42),
  );
  return g;
};
const blackKey = ([a, b, c]) => {
  const geo = new THREE.BoxGeometry(a * 2, b * 2, c * 2, 10, 6, 6),
    p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const t = (p.getZ(i) + c) / (2 * c);
    p.setY(i, p.getY(i) * (1 - 0.22 * t));
    if (p.getX(i) > a * 0.5) p.setX(i, p.getX(i) - 0.004 * t * (p.getX(i) / a - 0.5) * 2);
  }
  geo.computeVertexNormals();
  return M(geo, P({color: '#101113', roughness: 0.28, clearcoat: 0.8}));
};
function drumShell([r, h]) {
  const g = new THREE.Group(),
    wrap = P({
      color: '#b3202c',
      roughness: 0.28,
      metalness: 0.35,
      clearcoat: 1,
      clearcoatRoughness: 0.08,
      roughnessMap: S.smudge(),
    });
  g.add(
    turned(
      [
        [0, -h + 0.002],
        [r * 0.955, -h + 0.002],
        [r * 0.955, h - 0.001],
        [r * 0.9, h - 0.001],
        [0, h - 0.004],
      ],
      wrap,
      96,
    ),
  );
  for (const s of [-1, 1]) {
    const t = M(
      new THREE.TorusGeometry(r * 0.965, 0.0022, 12, 96),
      chrome(),
      0,
      0,
      s * (h - 0.0024),
    );
    g.add(t);
  }
  for (let i = 0; i < 8; i++) {
    const a = (i * Math.PI) / 4 + 0.2,
      l = new THREE.Group();
    l.add(
      box(0.0035, 0.006, 0.013, chrome(), 0.0012),
      cyl(0.0011, h * 1.85, chrome(), 0.0006, 0, 0),
    );
    l.position.set(r * 0.968 * Math.cos(a), r * 0.968 * Math.sin(a), 0);
    l.rotation.z = a;
    g.add(l);
  }
  return g;
}
const drumSkin = ([r, h]) => {
  const g = new THREE.Group();
  g.add(
    M(
      new THREE.CylinderGeometry(r, r, h * 2, 72).rotateX(Math.PI / 2),
      std('#efe9da', 0.75, 0, {roughnessMap: S.smudge()}),
    ),
    M(new THREE.TorusGeometry(r * 0.985, 0.0013, 10, 80), chrome(), 0, 0, h * 0.8),
  );
  const c = new THREE.Mesh(new THREE.CircleGeometry(r * 0.3, 48), std('#d8cfba', 0.8));
  c.position.z = h + 0.0002;
  g.add(c);
  return g;
};

function cup() {
  // the square cup, open at the top, drawn in the frame of its floor
  const g = new THREE.Group(),
    out = 0.0149,
    inn = 0.0122,
    shape = (a, r) => {
      const s = new THREE.Shape();
      s.moveTo(-a + r, -a);
      s.lineTo(a - r, -a);
      s.quadraticCurveTo(a, -a, a, -a + r);
      s.lineTo(a, a - r);
      s.quadraticCurveTo(a, a, a - r, a);
      s.lineTo(-a + r, a);
      s.quadraticCurveTo(-a, a, -a, a - r);
      s.lineTo(-a, -a + r);
      s.quadraticCurveTo(-a, -a, -a + r, -a);
      return s;
    };
  const wall = shape(out, 0.0045);
  wall.holes.push(shape(inn, 0.0035));
  const glaze = P({color: '#f3f0e8', roughness: 0.2, clearcoat: 1, clearcoatRoughness: 0.08}),
    z = -0.0015;
  g.add(
    M(
      new THREE.ExtrudeGeometry(wall, {
        depth: 0.0478,
        bevelEnabled: true,
        bevelSize: 0.0004,
        bevelThickness: 0.0008,
        bevelOffset: -0.0004,
        bevelSegments: 3,
        curveSegments: 8,
      }),
      glaze,
      0,
      0,
      z + 0.0008,
    ),
    M(
      new THREE.ExtrudeGeometry(shape(out - 0.0002, 0.0045), {
        depth: 0.0026,
        bevelEnabled: false,
        curveSegments: 8,
      }),
      glaze,
      0,
      0,
      z,
    ),
  );
  const band = shape(out + 0.00005, 0.0045);
  band.holes.push(shape(out - 0.0004, 0.0044));
  g.add(
    M(
      new THREE.ExtrudeGeometry(band, {depth: 0.006, bevelEnabled: false, curveSegments: 8}),
      P({color: '#3d8f88', roughness: 0.25, clearcoat: 1}),
      0,
      0,
      z + 0.034,
    ),
  );
  return g;
}
const tumbler = ([r]) => {
  const g = new THREE.Group(),
    z = -0.004,
    m = P({
      color: '#eaf6f7',
      roughness: 0.02,
      transparent: true,
      opacity: 0.24,
      clearcoat: 1,
      side: THREE.DoubleSide,
      depthWrite: false,
      envMapIntensity: 2.4,
    }),
    a = r + 0.0008;
  const o = turned(
    [
      [0, z + 0.0004],
      [a * 0.94, z + 0.0004],
      [a, z + 0.003],
      [a, z + 0.0598],
      [a - 0.001, z + 0.06],
      [a - 0.0022, z + 0.059],
      [a - 0.0022, z + 0.0085],
      [0, z + 0.0078],
    ],
    m,
    96,
  );
  o.castShadow = false;
  g.add(o);
  g.add(
    M(
      new THREE.TorusGeometry(a - 0.0011, 0.0007, 8, 96),
      P({color: '#ffffff', roughness: 0.05, transparent: true, opacity: 0.55}),
      0,
      0,
      z + 0.0597,
    ),
  );
  return g;
};
function sponge([a, b, c]) {
  const pores = S.stoneN(),
    g = new THREE.Group(),
    y = std('#f0c63a', 0.98, 0, {
      normalMap: rep(pores, 1.5),
      normalScale: new THREE.Vector2(2.2, 2.2),
    });
  g.add(
    box(a * 1.98, b * 1.98, c * 1.5, y, 0.0035, 0, 0, -c * 0.24),
    box(
      a * 1.98,
      b * 1.98,
      c * 0.5,
      std('#2f7a4b', 1, 0, {
        normalMap: rep(S.weave(), 1),
        normalScale: new THREE.Vector2(1.6, 1.6),
      }),
      0.0018,
      0,
      0,
      c * 0.74,
    ),
  );
  const dot = new THREE.InstancedMesh(new THREE.CircleGeometry(1, 10), std('#b98d17', 1), 90),
    O = new THREE.Object3D();
  for (let i = 0; i < 90; i++) {
    const s = i % 4,
      u = Math.random() * 2 - 1,
      z = -c * 0.9 + Math.random() * c * 1.2;
    O.position.set(
      s < 2 ? u * a * 0.9 : (s === 2 ? 1 : -1) * a * 0.9915,
      s < 2 ? (s ? 1 : -1) * b * 0.9915 : u * b * 0.88,
      z,
    );
    O.rotation.set(
      s < 2 ? ((s ? -1 : 1) * Math.PI) / 2 : 0,
      s < 2 ? 0 : ((s === 2 ? 1 : -1) * Math.PI) / 2,
      0,
    );
    O.scale.set(0.0005 + Math.random() * 0.0011, 0.0005 + Math.random() * 0.0009, 1);
    O.updateMatrix();
    dot.setMatrixAt(i, O.matrix);
  }
  g.add(dot);
  return g;
}
const pearl = ([r]) =>
  M(
    new THREE.SphereGeometry(r, 24, 18),
    P({color: '#22100b', roughness: 0.12, clearcoat: 1, clearcoatRoughness: 0.05}),
  );
const bellDome = ([r, h]) => {
  const g = new THREE.Group();
  g.add(
    turned(
      [
        [0, -h],
        [r, -h],
        [r, -h + 0.0032],
        [r * 0.93, -h + 0.0036],
        [0, -h + 0.0036],
      ],
      std('#17191b', 0.4),
      72,
    ),
  );
  const pts = [[r * 0.93, -h + 0.0036, 1]];
  for (let i = 1; i <= 9; i++) {
    const t = ((i / 9) * Math.PI) / 2;
    pts.push([r * 0.92 * Math.cos(t) ** 0.8, -h + 0.0036 + (h * 2 - 0.0038) * Math.sin(t), 1]);
  }
  g.add(turned(pts, brass(0.16), 72));
  return g;
};
const bellButton = ([r, h]) => {
  const g = new THREE.Group();
  g.add(
    cyl(r * 0.42, h * 1.7, brass(), 0, 0, -h * 0.1),
    turned(
      [
        [0, -h * 0.15],
        [r * 0.8, -h * 0.15],
        [r * 0.95, h * 0.3, 1],
        [r * 0.7, h * 0.85, 1],
        [0, h],
      ],
      brass(0.14),
      48,
    ),
  );
  return g;
};

function eyeHousing([a, b, c]) {
  // the camera the arm carries: the lens looks towards the tip
  const g = new THREE.Group(),
    dark = P({color: '#15191c', roughness: 0.45, metalness: 0.4, clearcoat: 0.3});
  g.add(box(a * 2, b * 2, c * 2, dark, 0.0022));
  const l = new THREE.Group();
  l.position.set(0, 0, c);
  const R = Math.min(a, b) * 0.78;
  l.add(
    turned(
      [
        [R * 0.62, -0.003],
        [R, -0.003],
        [R, 0.0006],
        [R * 0.78, 0.001],
        [R * 0.62, -0.0004],
      ],
      steel(0.3),
      48,
    ),
    M(
      new THREE.SphereGeometry(R * 0.62, 32, 16, 0, 6.2832, 0, 1.0)
        .rotateX(Math.PI / 2)
        .translate(0, 0, -R * 0.42),
      P({color: '#0a1430', roughness: 0.02, clearcoat: 1, metalness: 0.3, envMapIntensity: 2}),
    ),
  );
  g.add(
    l,
    new THREE.Mesh(
      new THREE.SphereGeometry(0.0009, 10, 8).translate(a * 0.7, b * 0.7, c),
      new THREE.MeshBasicMaterial({color: '#ff5a4a'}),
    ),
  );
  return g;
}

// ---- what fills the forbidden zone ----
const long = {
  studio: ([r, h]) => {
    const g = new THREE.Group(),
      skin = std('#cfab72', 0.9, 0, {
        map: S.grain('#cfab72'),
        normalMap: rep(S.weave(), 5, 2),
        normalScale: new THREE.Vector2(0.25, 0.25),
      }),
      wood = surface('rosewood_veneer1', 1, {rough: 0.5, clearcoat: 0.5});
    g.add(
      turned(
        [
          [0, -h * 0.98],
          [r * 0.8, -h * 0.98],
          [r * 0.8, h * 0.98],
          [0, h * 0.98],
        ],
        skin,
      ),
    );
    for (const s of [-1, 1]) {
      for (let i = 0; i < 4; i++)
        g.add(
          M(
            new THREE.TorusGeometry(r * (0.76 - i * 0.15), 0.0005, 6, 40),
            std('#a07c45', 0.95),
            0,
            0,
            s * h * 0.981,
          ),
        );
      const k = turned(
        [
          [0, 0],
          [r * 0.34, 0],
          [r * 0.34, 0.004],
          [r * 0.6, 0.0055, 1],
          [r * 0.62, 0.009, 1],
          [r * 0.3, 0.0115, 1],
          [0, 0.0118],
        ],
        wood,
      );
      k.position.z = s * h * 0.98;
      if (s < 0) k.rotation.x = Math.PI;
      g.add(k);
    }
    for (const z of [-0.022, 0.022])
      g.add(
        turned(
          [
            [r * 0.8, -0.0025],
            [r * 0.835, -0.0025],
            [r * 0.835, 0.0025],
            [r * 0.8, 0.0025],
          ],
          std('#9c1f2c', 0.6),
        ).translateZ(z),
      );
    g.add(
      M(
        new THREE.CylinderGeometry(0.0062, 0.0066, 0.0022, 24),
        P({color: '#8f1420', roughness: 0.35, clearcoat: 0.6}),
        0,
        0,
        0,
      ),
    );
    g.children.at(-1).position.set(0, -r * 0.86, 0.022);
    return g;
  },
  music: ([r, h]) => {
    const g = new THREE.Group(),
      silver = std('#dfe3e6', 0.14, 1, {roughnessMap: S.brushed()}),
      R = r * 0.62;
    g.add(
      turned(
        [
          [R * 0.82, -h],
          [R, -h],
          [R, h * 0.96],
          [R * 1.14, h * 0.96],
          [R * 1.14, h],
          [R * 0.9, h],
        ],
        silver,
      ),
    );
    for (const z of [-0.088, -0.034, 0.045])
      g.add(
        turned(
          [
            [R, -0.0025],
            [R * 1.12, -0.0022],
            [R * 1.12, 0.0022],
            [R, 0.0025],
          ],
          silver,
        ).translateZ(z),
      );
    g.add(cyl(0.0008, h * 1.02, silver, 0, R * 1.18, -h * 0.35));
    for (let i = 0; i < 11; i++) {
      const k = new THREE.Group(),
        z = -h * 0.82 + i * 0.0098 + (i > 5 ? 0.006 : 0);
      k.add(
        M(new THREE.CylinderGeometry(0.0041, 0.0041, 0.0014, 28), silver, 0, R + 0.0012, z),
        M(
          new THREE.TorusGeometry(0.0034, 0.0004, 8, 28).rotateX(Math.PI / 2),
          silver,
          0,
          R + 0.002,
          z,
        ),
      );
      k.rotation.z = -Math.PI / 2 - 0.35 * (i % 3 === 0 ? 1 : 0);
      g.add(k);
    }
    const lip = M(new THREE.CylinderGeometry(0.0062, 0.0066, 0.0016, 32), silver, 0, 0, 0);
    lip.scale.z = 1.35;
    const e = new THREE.Group();
    lip.position.set(0, R + 0.001, h * 0.62);
    const hole = M(
      new THREE.CylinderGeometry(0.0024, 0.0024, 0.0004, 24),
      std('#0b0c0d', 0.9),
      0,
      R + 0.0019,
      h * 0.62,
    );
    e.add(lip, hole);
    e.rotation.z = -Math.PI / 2;
    g.add(e);
    return g;
  },
  cafe: ([r, h]) => {
    const g = new THREE.Group(),
      copper = std('#c47a4f', 0.24, 1, {roughnessMap: S.smudge()});
    g.add(
      turned(
        [
          [0, -h],
          [r * 0.74, -h],
          [r * 0.74, h],
          [0, h],
        ],
        copper,
      ),
    );
    for (const z of [-0.085, 0, 0.085]) {
      g.add(
        turned(
          [
            [0, -0.005],
            [r * 0.98, -0.005],
            [r * 0.98, 0.005],
            [0, 0.005],
          ],
          brass(0.3),
        ).translateZ(z),
      );
      for (let i = 0; i < 6; i++) {
        const a = (i * Math.PI) / 3;
        g.add(cyl(0.0011, 0.0122, steel(), r * 0.86 * Math.cos(a), r * 0.86 * Math.sin(a), z));
      }
    }
    const l = print(0.028, 0.014, 280, 140, (x, w, H) => {
      x.fillStyle = '#ffc52e';
      x.fillRect(0, 0, w, H);
      x.strokeStyle = x.fillStyle = '#15181a';
      x.lineWidth = 7;
      x.strokeRect(6, 6, w - 12, H - 12);
      x.font = '800 74px Segoe UI';
      x.textAlign = 'center';
      x.fillText('HOT', w / 2, 96);
    });
    l.geometry.dispose();
    l.geometry = new THREE.CylinderGeometry(r * 0.75, r * 0.75, 0.028, 24, 1, true, 0, 1.6).rotateX(
      Math.PI / 2,
    );
    g.add(l);
    return g;
  },
};

const more = {
  red_barrel: s => marker(INK[0], s),
  blue_barrel: s => marker(INK[1], s),
  green_barrel: s => marker(INK[2], s),
  black_barrel: s => marker(INK[3], s),
  red_tip: nib(INK[0]),
  blue_tip: nib(INK[1]),
  green_tip: nib(INK[2]),
  black_tip: nib(INK[3]),
  stand_floor: stand,
  piano_bed: slab,
  piano_back: pianoBack,
  piano_low: slab,
  piano_high: slab,
  drum_shell: drumShell,
  drum_skin: drumSkin,
  cup_floor: cup,
  glass_floor: tumbler,
  sponge_body: sponge,
  bell_dome: bellDome,
  bell_button: bellButton,
  camera_box: eyeHousing,
};
// The model for a simulated shape, or null when the shape itself is shown.
export function thing(name, size, lamp, scene) {
  if (name === 'vessel_tube') return long[scene]?.(size) || null;
  if (more[name]) return more[name](size, lamp);
  if (/^(stand_|cup_side|glass_)/.test(name)) return none();
  if (name.startsWith('key_')) return whiteKey(size);
  if (name.startsWith('black_')) return blackKey(size);
  if (name.startsWith('pearl_')) return pearl(size);
  return model(name, size, lamp);
}
