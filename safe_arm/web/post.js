// Camera effects: contact shadows, background blur, glow and a slight vignette. Drawn after the 3D picture.
import * as THREE from 'three';

const VERT = 'varying vec2 u; void main(){ u = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';
const pass = (uniforms, frag, more = {}) =>
  new THREE.ShaderMaterial({
    uniforms: Object.fromEntries(Object.entries(uniforms).map(([k, v]) => [k, {value: v}])),
    vertexShader: VERT,
    fragmentShader: 'varying vec2 u;\n' + frag,
    depthTest: false,
    depthWrite: false,
    ...more,
  });
const DEPTH = `uniform sampler2D depth; uniform mat4 inv;
vec3 at(vec2 p){ vec4 q = inv * vec4(vec3(p, texture2D(depth, p).x) * 2.0 - 1.0, 1.0); return q.xyz / q.w; }`;

export class Post {
  constructor(r) {
    this.r = r;
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2));
    this.quad.frustumCulled = false;
    this.scene = new THREE.Scene();
    this.scene.add(this.quad);
    this.cam = new THREE.Camera();
    this.main = new THREE.WebGLRenderTarget(4, 4, {
      type: THREE.HalfFloatType,
      samples: 4,
      depthTexture: new THREE.DepthTexture(4, 4),
    });
    const t = () =>
      new THREE.WebGLRenderTarget(4, 4, {type: THREE.HalfFloatType, depthBuffer: false});
    [this.ao, this.ao2, this.soft, this.soft2, this.g1, this.g2, this.g3, this.g4] = Array.from(
      {length: 8},
      t,
    );
    this.mAO = pass(
      {depth: null, inv: new THREE.Matrix4(), scale: 1, px: new THREE.Vector2()},
      `${DEPTH} uniform float scale; uniform vec2 px;
      void main(){ vec3 p = at(u); if (p.z < -6.0) { gl_FragColor = vec4(1.0); return; }
        vec3 a = at(u + vec2(px.x, 0.0)) - p, b = p - at(u - vec2(px.x, 0.0)), c = at(u + vec2(0.0, px.y)) - p, d = p - at(u - vec2(0.0, px.y));
        vec3 n = normalize(cross(abs(a.z) < abs(b.z) ? a : b, abs(c.z) < abs(d.z) ? c : d));
        float R = 0.042, rad = min(0.12, R * scale / -p.z), t = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) * 6.2832, o = 0.0;
        for (int i = 0; i < 14; i++) { float k = (float(i) + 0.5) / 14.0, w = t + k * 25.13; vec3 v = at(u + vec2(cos(w) * px.x / px.y, sin(w)) * rad * k) - p; float l = dot(v, v); o += max(0.0, dot(v, n) - 0.0012) / (l + 0.00008) * max(0.0, 1.0 - l / (R * R)) * 0.02; }
        gl_FragColor = vec4(vec3(clamp(1.0 - o * 0.95, 0.0, 1.0)), 1.0); }`,
    );
    this.mAOBlur = pass(
      {map: null, depth: null, inv: new THREE.Matrix4(), dir: new THREE.Vector2()},
      `${DEPTH} uniform sampler2D map; uniform vec2 dir;
      void main(){ float z = at(u).z, s = 0.0, w = 0.0; for (int i = -3; i <= 3; i++) { vec2 q = u + dir * float(i); float k = exp(-float(i * i) / 7.0) * exp(-abs(at(q).z - z) * 60.0); s += texture2D(map, q).x * k; w += k; } gl_FragColor = vec4(vec3(s / w), 1.0); }`,
    );
    this.mDown = pass(
      {
        map: null,
        depth: null,
        inv: new THREE.Matrix4(),
        px: new THREE.Vector2(),
        far: new THREE.Vector2(),
      },
      `${DEPTH} uniform sampler2D map; uniform vec2 px, far;
      void main(){ vec3 s = vec3(0.0); float w = 0.0; for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { vec2 q = u + vec2(float(x), float(y)) * px * 1.4; float k = 0.0005 + smoothstep(far.x, far.y, -at(q).z); s += min(texture2D(map, q).rgb, vec3(6.0)) * k; w += k; } gl_FragColor = vec4(s, w) / 9.0; }`,
    );
    this.mBright = pass(
      {map: null, px: new THREE.Vector2()},
      `uniform sampler2D map; uniform vec2 px;
      void main(){ vec3 s = vec3(0.0); for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { vec3 c = min(texture2D(map, u + vec2(float(x), float(y)) * px * 2.0).rgb, vec3(8.0)); float l = max(c.r, max(c.g, c.b)); s += c * smoothstep(1.5, 4.0, l); } gl_FragColor = vec4(s / 9.0, 1.0); }`,
    );
    this.mBlur = pass(
      {map: null, dir: new THREE.Vector2()},
      `uniform sampler2D map; uniform vec2 dir;
      void main(){ vec4 s = texture2D(map, u) * 0.1964; s += (texture2D(map, u + dir * 1.411) + texture2D(map, u - dir * 1.411)) * 0.2969; s += (texture2D(map, u + dir * 3.294) + texture2D(map, u - dir * 3.294)) * 0.0945; s += (texture2D(map, u + dir * 5.176) + texture2D(map, u - dir * 5.176)) * 0.0104; gl_FragColor = s; }`,
    );
    this.mOut = pass(
      {
        map: null,
        ao: null,
        soft: null,
        g1: null,
        g2: null,
        depth: null,
        inv: new THREE.Matrix4(),
        far: new THREE.Vector2(),
        t: 0,
      },
      `${DEPTH} uniform sampler2D map, ao, soft, g1, g2; uniform vec2 far; uniform float t;
      void main(){ float z = -at(u).z, k = smoothstep(far.x, far.y, z); vec3 c = texture2D(map, u).rgb; float o = texture2D(ao, u).x; c *= mix(vec3(0.22, 0.19, 0.20), vec3(1.0), o); vec4 f = texture2D(soft, u); c = mix(c, f.rgb / max(f.a, 1e-4), k);
        c += texture2D(g1, u).rgb * 0.10 + texture2D(g2, u).rgb * 0.13; vec2 e = u - 0.5; c *= 1.0 - dot(e, e) * 0.55; c += (fract(sin(dot(gl_FragCoord.xy + t, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) * 0.012 * (0.3 + c);
        gl_FragColor = vec4(max(c, 0.0), 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
      {toneMapped: true},
    );
  }
  // The small second picture: taken a few times a second, shown in every frame with round corners.
  shoot(scene, cam, to) {
    const s = this.r.shadowMap.autoUpdate;
    this.r.shadowMap.autoUpdate = false;
    this.r.setRenderTarget(to);
    this.r.render(scene, cam);
    this.r.setRenderTarget(null);
    this.r.shadowMap.autoUpdate = s;
  }
  inset(map, {x, y, w, h}, full) {
    this.mSmall ??= pass(
      {map: null, box: new THREE.Vector2()},
      `uniform sampler2D map; uniform vec2 box; void main(){ vec2 q = abs(u - 0.5) * box - box * 0.5 + 12.0; float d = length(max(q, 0.0)) - 12.0; if (d > 0.0) discard; vec2 e = u - 0.5; gl_FragColor = vec4(texture2D(map, u).rgb * (1.0 - dot(e, e) * 0.7), 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
      {toneMapped: true},
    );
    const r = this.r,
      auto = r.autoClear,
      v = (this.v4 ??= new THREE.Vector4());
    r.getViewport(v);
    r.autoClear = false;
    r.setViewport(x, full - y - h, w, h);
    this.go(this.mSmall, null, {map, box: [w, h]});
    r.setViewport(v);
    r.autoClear = auto;
  }
  size(w, h) {
    w = Math.max(4, Math.floor(w));
    h = Math.max(4, Math.floor(h));
    if (w === this.w && h === this.h) return;
    this.w = w;
    this.h = h;
    this.main.setSize(w, h);
    const s = (k, ...o) => o.forEach(x => x.setSize(Math.ceil(w / k), Math.ceil(h / k)));
    s(2, this.ao, this.ao2);
    s(4, this.soft, this.soft2);
    s(6, this.g1, this.g3);
    s(16, this.g2, this.g4);
  }
  go(m, to, v) {
    for (const k in v) {
      const q = m.uniforms[k];
      q.value?.isVector2 ? q.value.set(...v[k]) : (q.value = v[k]);
    }
    this.quad.material = m;
    this.r.setRenderTarget(to);
    this.r.render(this.scene, this.cam);
  }
  render(scene, cam, far) {
    const {r, main, w, h} = this,
      shadows = r.shadowMap.autoUpdate;
    r.setRenderTarget(main);
    r.render(scene, cam);
    r.shadowMap.autoUpdate = false;
    const depth = main.depthTexture,
      inv = cam.projectionMatrixInverse,
      map = main.texture,
      blur = (a, b, k) => {
        this.go(this.mBlur, b, {map: a.texture, dir: [k / a.width, 0]});
        this.go(this.mBlur, a, {map: b.texture, dir: [0, k / a.height]});
      };
    this.go(this.mAO, this.ao, {
      depth,
      inv,
      scale: cam.projectionMatrix.elements[5] / 2,
      px: [2 / w, 2 / h],
    });
    this.go(this.mAOBlur, this.ao2, {map: this.ao.texture, depth, inv, dir: [2 / w, 0]});
    this.go(this.mAOBlur, this.ao, {map: this.ao2.texture, depth, inv, dir: [0, 2 / h]});
    this.go(this.mDown, this.soft, {map, depth, inv, px: [1.4 / w, 1.4 / h], far});
    blur(this.soft, this.soft2, 1.2);
    this.go(this.mBright, this.g1, {map, px: [1 / w, 1 / h]});
    blur(this.g1, this.g3, 1);
    this.go(this.mBlur, this.g2, {map: this.g1.texture, dir: [0, 0]});
    blur(this.g2, this.g4, 1.2);
    this.go(this.mOut, null, {
      map,
      ao: this.ao.texture,
      soft: this.soft.texture,
      g1: this.g1.texture,
      g2: this.g2.texture,
      depth,
      inv,
      far,
      t: performance.now() % 1000,
    });
    r.shadowMap.autoUpdate = shadows;
  }
}
