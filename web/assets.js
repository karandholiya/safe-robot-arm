// Loads photos, surfaces, room light and models. The files are made by scripts/make_assets.py; CREDITS.md names the sources.
import * as THREE from 'three';

const BASE = new URL('./assets/', import.meta.url).href,
  loader = new THREE.ImageLoader(),
  jobs = new Set(),
  kept = new Map();
const job = p => {
  const q = p
    .catch(e => console.warn('A picture is missing:', e?.message || e))
    .finally(() => jobs.delete(q));
  jobs.add(q);
  return q;
};
export const ready = async () => {
  while (jobs.size) await Promise.all([...jobs]);
}; // everything asked for so far is there
const once = (key, make) => {
  if (!kept.has(key)) kept.set(key, make());
  return kept.get(key);
};
const image = file => once('image ' + file, () => loader.loadAsync(BASE + file)),
  info = () => once('rooms', () => fetch(BASE + 'rooms.json').then(r => r.json()));

export function picture(file, color, x = 0, y = x, turn = 0) {
  // x and y: how often it repeats
  return once([file, color, x, y, turn].join(), () => {
    const t = new THREE.Texture();
    t.anisotropy = 8;
    if (color) t.colorSpace = THREE.SRGBColorSpace;
    if (x) {
      t.wrapS = t.wrapT = THREE.RepeatWrapping;
      t.repeat.set(x, y);
      t.rotation = turn;
    }
    job(
      image(file).then(i => {
        t.image = i;
        t.needsUpdate = true;
      }),
    );
    return t;
  });
}
// A photographed surface. "tint" multiplies the photo; "relief" is how deep its bumps look.
export function surface(
  name,
  x = 1,
  {y = x, turn = 0, tint = '#fff', relief = 1, rough = 1, photo = true, ...more} = {},
) {
  return new THREE.MeshPhysicalMaterial({
    color: tint,
    ...(photo && {map: picture(name + '_c.jpg', true, x, y, turn)}),
    normalMap: picture(name + '_n.jpg', false, x, y, turn),
    normalScale: new THREE.Vector2(relief, relief),
    roughnessMap: picture(name + '_r.jpg', false, x, y, turn),
    roughness: rough,
    ...more,
  });
}

// The light of the photographed room, so metal and glass reflect the room they stand in.
export function light(key, r) {
  return once('light ' + key, async () => {
    const [{k, rooms}, img] = await Promise.all([info(), image(`light_${key}.jpg`)]),
      w = img.width,
      h = img.height,
      c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    const g = c.getContext('2d', {willReadFrequently: true});
    g.drawImage(img, 0, 0);
    const d = g.getImageData(0, 0, w, h).data,
      out = new Uint16Array(w * h * 4),
      one = THREE.DataUtils.toHalfFloat(1),
      full = Math.log1p(rooms[key].top * k);
    const table = Uint16Array.from({length: 256}, (_, i) =>
      THREE.DataUtils.toHalfFloat(Math.expm1((i / 255) * full) / k),
    );
    for (let y = 0; y < h; y++)
      for (let x = 0; x < w; x++) {
        const a = (y * w + x) * 4,
          b = ((h - 1 - y) * w + x) * 4;
        out[b] = table[d[a]];
        out[b + 1] = table[d[a + 1]];
        out[b + 2] = table[d[a + 2]];
        out[b + 3] = one;
      }
    const t = new THREE.DataTexture(out, w, h, THREE.RGBAFormat, THREE.HalfFloatType);
    t.mapping = THREE.EquirectangularReflectionMapping;
    t.magFilter = t.minFilter = THREE.LinearFilter;
    t.wrapS = THREE.RepeatWrapping;
    t.needsUpdate = true;
    const p = new THREE.PMREMGenerator(r),
      map = p.fromEquirectangular(t).texture;
    p.dispose();
    t.dispose();
    return map;
  });
}

// The room itself: a 360 degree photo on a dome whose lower half is pressed flat into a floor.
export function room(key, {floor = -0.78, eye = 1.6, size = 7, gain = 1, turn = 0}) {
  const geo = new THREE.SphereGeometry(1, 128, 96),
    p = geo.attributes.position,
    uv = geo.attributes.uv,
    v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i).normalize();
    uv.setY(i, Math.asin(Math.max(-1, Math.min(1, v.z))) / Math.PI + 0.5);
    uv.setX(i, Math.atan2(-v.y, v.x) / (2 * Math.PI) + 0.5);
    let far = size;
    if (v.z < 0) {
      const hit = eye / -v.z;
      far = hit < size * 0.8 ? hit : size - (size * 0.2) ** 2 / (hit - size * 0.6);
    } // on the floor, then a soft bend up into the wall
    p.setXYZ(i, v.x * far, v.y * far, v.z * far);
  }
  const ix = [...geo.index.array],
    P = [],
    U = []; // cut the seam, where the photo starts again
  for (let i = 0; i < ix.length; i += 3) {
    const u = [0, 1, 2].map(j => uv.getX(ix[i + j])),
      split = Math.max(...u) - Math.min(...u) > 0.5;
    for (let j = 0; j < 3; j++) {
      const n = ix[i + j];
      P.push(p.getX(n), p.getY(n), p.getZ(n));
      U.push(split && u[j] < 0.5 ? u[j] + 1 : u[j], uv.getY(n));
    }
  }
  const g = new THREE.BufferGeometry()
      .setAttribute('position', new THREE.Float32BufferAttribute(P, 3))
      .setAttribute('uv', new THREE.Float32BufferAttribute(U, 2)),
    map = picture(`room_${key}.jpg`, true, 1);
  const m = new THREE.Mesh(
    g,
    new THREE.MeshBasicMaterial({
      map,
      side: THREE.DoubleSide,
      fog: false,
      color: new THREE.Color().setScalar(gain),
    }),
  );
  m.position.set(0.25, 0, floor + eye);
  m.rotation.z = turn;
  geo.dispose();
  return m;
}

// A model from one of the .bin files. Returned at once and filled when it has arrived. "only" picks single pieces by name.
export function prop(
  name,
  {only, scale = 1, at = [0, 0, 0], turn = 0, shadow = true, tint, change, inside} = {},
) {
  const g = new THREE.Group();
  g.position.set(...at);
  g.rotation.z = turn;
  g.scale.setScalar(scale);
  job(
    once('prop ' + name, () =>
      fetch(BASE + name + '.bin').then(r => {
        if (!r.ok) throw Error(name);
        return r.arrayBuffer();
      }),
    ).then(buf => {
      const n = new DataView(buf).getUint32(0, true),
        from = 4 + n;
      for (const h of JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n)))) {
        const use = h.pieces.filter(p => !only || only.some(o => p[0].endsWith(o)));
        if (!use.length) continue;
        const q = new Uint16Array(buf, from + h.at[0], h.vertices * 4),
          pos = new Float32Array(h.vertices * 3),
          t = new Uint16Array(buf, from + h.at[2], h.vertices * 2),
          uv = new Float32Array(h.vertices * 2);
        for (let i = 0; i < h.vertices; i++) {
          for (let j = 0; j < 3; j++) pos[i * 3 + j] = h.lo[j] + (q[i * 4 + j] / 65535) * h.span[j];
          for (let j = 0; j < 2; j++)
            uv[i * 2 + j] = h.ulo[j] + (t[i * 2 + j] / 65535) * h.uspan[j];
        }
        const all = new (h.wide ? Uint32Array : Uint16Array)(buf, from + h.at[3], h.indices),
          geo = new THREE.BufferGeometry(),
          nor = new THREE.InterleavedBuffer(new Int8Array(buf, from + h.at[1], h.vertices * 4), 4);
        geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
        geo.setAttribute('normal', new THREE.InterleavedBufferAttribute(nor, 3, 0, true));
        geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
        const m = once(`mat ${h.name}${tint || ''}`, () => {
          const [cr, cg, cb] = h.color,
            map = (k, c) => h.maps[k] && picture(h.maps[k], c, 1),
            arm = map('a');
          const x = new THREE.MeshPhysicalMaterial({
            color: new THREE.Color(cr, cg, cb),
            roughness: arm ? 1 : 0.6,
            metalness: arm ? 1 : 0,
            ...(h.maps.c && {map: map('c', true)}),
            ...(h.maps.n && {normalMap: map('n')}),
            ...(arm && {roughnessMap: arm, metalnessMap: arm}),
            ...(h.blend && {
              transparent: true,
              opacity: 0.28,
              roughness: 0.05,
              roughnessMap: null,
              metalness: 0,
              metalnessMap: null,
              depthWrite: false,
              side: THREE.DoubleSide,
            }),
          });
          if (tint) x.color.multiply(new THREE.Color(tint));
          return x;
        });
        const part = (first, count, label) => {
          const b = new THREE.BufferGeometry();
          b.attributes = geo.attributes;
          b.setIndex(new THREE.BufferAttribute(all.subarray(first, first + count), 1));
          const o = new THREE.Mesh(b, m);
          o.name = label;
          o.castShadow = shadow && !h.blend;
          o.receiveShadow = true;
          g.add(o);
          return o;
        };
        if (use.length === h.pieces.length && !change) part(0, h.indices, h.name);
        else for (const [label, a, c] of use) part(a, c, label);
      }
      change?.(g);
      if (inside) {
        // nothing may hang over the edge of its shelf
        const b = new THREE.Box3().setFromObject(g),
          [x0, x1, y0, y1] = inside,
          fit = (lo, hi, a, z) =>
            hi - lo > z - a ? (a + z - lo - hi) / 2 : lo < a ? a - lo : hi > z ? z - hi : 0;
        g.position.x += fit(b.min.x, b.max.x, x0, x1);
        g.position.y += fit(b.min.y, b.max.y, y0, y1);
      }
    }),
  );
  return g;
}
