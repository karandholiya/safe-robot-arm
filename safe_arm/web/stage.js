// Draws the robot in 3D from the simulator's own shapes and positions.
import * as THREE from 'three';
import {OrbitControls} from './vendor/OrbitControls.js';
import {RoomEnvironment} from './vendor/RoomEnvironment.js';
import {RoundedBoxGeometry} from './vendor/RoundedBoxGeometry.js';

const DELAY = 70;                    // ms behind the newest pose, so movement stays smooth
const HOME = new THREE.Vector3(1.02, -0.66, 0.66).normalize(), AIM = new THREE.Vector3(0.24, 0.01, 0.185);
export const STATUS = {ready: '#19a974', busy: '#2f80ed', think: '#f0a500', stop: '#e0312a'};

function weave() {                   // cloth texture for the gauze and the drape
  const c = document.createElement('canvas'); c.width = c.height = 64;
  const g = c.getContext('2d'); g.fillStyle = '#808080'; g.fillRect(0, 0, 64, 64);
  for (let i = 0; i < 64; i += 8) { g.fillStyle = '#b8b8b8'; g.fillRect(i, 0, 4, 64); g.fillStyle = '#d8d8d8aa'; g.fillRect(0, i, 64, 4); }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; return t;
}

export class Stage {
  constructor(box, handlers) {
    this.box = box; this.on = handlers; this.poses = []; this.bodies = []; this.pickable = []; this.mode = null; this.offset = null; this.flash = -1e9; this.trailEnd = 0;
    const r = this.r = new THREE.WebGLRenderer({antialias: true, powerPreference: 'high-performance'});
    r.setPixelRatio(Math.min(devicePixelRatio, 2)); r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap;
    r.toneMapping = THREE.NeutralToneMapping; r.toneMappingExposure = 0.95; box.prepend(r.domElement);
    const s = this.scene = new THREE.Scene(); s.background = new THREE.Color('#dfe7e8'); s.fog = new THREE.Fog('#dfe7e8', 2.6, 5);
    s.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), 0.04).texture;
    s.environmentIntensity = 0.55; s.environmentRotation.x = Math.PI / 2;
    const sun = new THREE.DirectionalLight('#fff6ea', 2.6); sun.position.set(0.9, -0.9, 1.9); sun.target.position.copy(AIM);
    sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.radius = 5; sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.004;
    Object.assign(sun.shadow.camera, {left: -0.85, right: 0.85, top: 0.85, bottom: -0.85, near: 0.5, far: 4}); s.add(sun, sun.target);
    this.cam = new THREE.PerspectiveCamera(32, 1, 0.05, 20); this.cam.up.set(0, 0, 1);
    this.orbit = new OrbitControls(this.cam, r.domElement);
    Object.assign(this.orbit, {enableDamping: true, dampingFactor: 0.09, minDistance: 0.6, maxDistance: 3.2, maxPolarAngle: 1.5, enablePan: false});
    this.ray = new THREE.Raycaster(); this.weave = weave();
    new ResizeObserver(() => this.resize()).observe(box); this.view(); this.resize();
    r.domElement.addEventListener('webglcontextlost', e => { e.preventDefault(); setTimeout(() => location.reload(), 500); });
    let down = null; const el = r.domElement;
    el.addEventListener('pointerdown', e => { down = [e.clientX, e.clientY]; });
    el.addEventListener('pointerup', e => { if (down && Math.hypot(e.clientX - down[0], e.clientY - down[1]) < 6) this.click(e); down = null; });
    el.addEventListener('pointermove', e => this.hover(e)); el.addEventListener('pointerleave', () => { this.ghost.visible = false; this.on.hover(null); });
    this.extras(); r.setAnimationLoop(() => this.frame());
  }

  view() { this.orbit.target.copy(AIM); this.fit = true; this.resize(); }
  resize() {
    const w = this.box.clientWidth, h = this.box.clientHeight; if (!w || !h) return;
    this.r.setSize(w, h); this.cam.aspect = w / h; this.cam.updateProjectionMatrix();
    if (this.fit) {
      const v = THREE.MathUtils.degToRad(this.cam.fov) / 2, half = Math.min(v, Math.atan(Math.tan(v) * w / h));
      this.cam.position.copy(AIM).addScaledVector(HOME, Math.min(3.1, 0.6 / Math.sin(half))); this.orbit.update();
    }
  }

  extras() {
    const floor = new THREE.Mesh(new THREE.CircleGeometry(4, 64), new THREE.ShadowMaterial({opacity: 0.12})); floor.position.z = -0.045; floor.receiveShadow = true;
    this.ghost = new THREE.Group();
    const ring = (a, b, o) => new THREE.Mesh(new THREE.RingGeometry(a, b, 48), new THREE.MeshBasicMaterial({color: '#0b5d64', transparent: true, opacity: o, depthWrite: false}));
    this.ghost.add(ring(0.021, 0.026, 0.95), ring(0, 0.021, 0.25)); this.ghost.visible = false; this.ghost.position.z = 0.001;
    this.halo = ring(0.036, 0.041, 0.95); this.halo.visible = false; this.halo.position.z = 0.0012;
    this.trail = new THREE.Group();
    this.scene.add(floor, this.ghost, this.halo, this.trail);
  }

  material(n) {
    const P = o => new THREE.MeshPhysicalMaterial(o);
    if (n === 'table') return P({color: '#3f8a8c', roughness: 0.92, bumpMap: this.tile(26), bumpScale: 0.35});
    if (n.startsWith('tray')) return P({color: '#cdd5d9', metalness: 0.92, roughness: 0.28});
    if (n === 'needle_hub') return P({color: '#f2a900', roughness: 0.35, clearcoat: 0.6});
    if (n === 'needle_shaft') return P({color: '#d7dde2', metalness: 1, roughness: 0.16});
    if (n === 'gauze_pad') return P({color: '#fdfdf8', roughness: 1, bumpMap: this.tile(3), bumpScale: 1.6});
    if (n === 'vessel_tube') return P({color: '#b3121b', roughness: 0.22, clearcoat: 1, clearcoatRoughness: 0.12});
    if (n.startsWith('pad_')) return P({color: '#20292d', roughness: 0.7});
    if (['shoulder', 'elbow', 'wrist_hub', 'palm', 'base_column'].includes(n)) return P({color: '#24474f', roughness: 0.36, metalness: 0.35, clearcoat: 0.5});
    return P({color: '#f6f8f9', roughness: 0.3, clearcoat: 0.8, clearcoatRoughness: 0.2});
  }
  tile(n) { const t = this.weave.clone(); t.repeat.set(n, n); t.needsUpdate = true; return t; }

  shape(g) {
    const [a, b, c] = g.size;
    if (g.kind === 'box') return new RoundedBoxGeometry(a * 2, b * 2, c * 2, 4, Math.min(a, b, c) * (g.name === 'gauze_pad' ? 0.75 : 0.35));
    if (g.kind === 'capsule') return new THREE.CapsuleGeometry(a, b * 2, 12, 36).rotateX(Math.PI / 2);
    const e = Math.min(a, b) * 0.16, pts = [[0, -b], [a - e, -b]];
    for (let i = 1; i <= 5; i++) { const t = i / 5 * Math.PI / 2; pts.push([a - e + e * Math.sin(t), -b + e - e * Math.cos(t)]); }
    for (let i = 0; i <= 5; i++) { const t = i / 5 * Math.PI / 2; pts.push([a - e + e * Math.cos(t), b - e + e * Math.sin(t)]); }
    pts.push([0, b]);
    return new THREE.LatheGeometry(pts.map(p => new THREE.Vector2(...p)), 56).rotateX(Math.PI / 2);
  }

  build(data) {
    this.info = data; this.names = data.bodies;
    this.lamp = new THREE.MeshStandardMaterial({color: '#0b1a1d', emissive: STATUS.ready, emissiveIntensity: 1.5});
    this.bodies = data.bodies.map(n => { const o = new THREE.Group(); o.name = n; o.visible = false; this.scene.add(o); return o; });
    for (const g of data.geoms) {
      const zone = g.name === 'vessel_zone';
      const m = new THREE.Mesh(zone ? new THREE.BoxGeometry(...g.size.map(v => v * 2)) : this.shape(g),
        zone ? new THREE.MeshBasicMaterial({color: '#e0312a', transparent: true, opacity: 0.16, depthWrite: false, side: THREE.DoubleSide}) : this.material(g.name));
      m.position.set(...g.pos); m.quaternion.set(g.quat[1], g.quat[2], g.quat[3], g.quat[0]);
      m.castShadow = !zone && g.name !== 'table'; m.receiveShadow = !zone;
      const part = zone || g.name === 'vessel_tube' ? 'vessel' : g.name.startsWith('tray') ? 'tray' : g.name.startsWith('needle') ? 'needle' : g.name.startsWith('gauze') ? 'gauze' : g.name === 'table' ? 'table' : 'arm';
      m.userData.part = part; this.pickable.push(m); this.bodies[g.body].add(m);
      if (zone) { this.zone = m; m.add(new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry), new THREE.LineBasicMaterial({color: '#c9271f', transparent: true, opacity: 0.55}))); }
      if (['shoulder', 'elbow', 'wrist_hub'].includes(g.name)) for (const s of [-1, 1]) {   // status lights on the joints
        const ring = new THREE.Mesh(new THREE.TorusGeometry(g.size[0] * 0.62, g.size[0] * 0.055, 12, 48), this.lamp); ring.position.z = s * g.size[1]; m.add(ring);
        const cap = new THREE.Mesh(new THREE.CylinderGeometry(g.size[0] * 0.5, g.size[0] * 0.5, 0.002, 40).rotateX(Math.PI / 2), this.material('')); cap.position.z = s * g.size[1]; m.add(cap);
      }
      if (g.name === 'base_column') {
        const foot = new THREE.Mesh(new THREE.CylinderGeometry(0.078, 0.084, 0.014, 56).rotateX(Math.PI / 2), this.material('base_column')); foot.position.z = -g.size[1] + 0.007; foot.castShadow = foot.receiveShadow = true;
        const band = new THREE.Mesh(new THREE.TorusGeometry(g.size[0] + 0.0005, 0.0025, 10, 64), this.lamp); band.position.z = g.size[1] - 0.022; m.add(foot, band);
      }
    }
    // Where the gripper can reach on the table. Shown while choosing a spot.
    const [r0, r1] = data.reach, Y = data.y_max, pts = [], N = 72;
    const rim = (r, a) => new THREE.Vector2(r * Math.cos(a), Math.max(-Y, Math.min(Y, r * Math.sin(a))));
    for (let i = 0; i <= N; i++) pts.push(rim(r1, -Math.PI / 2 + Math.PI * i / N));
    for (let i = N; i >= 0; i--) pts.push(rim(r0, -Math.PI / 2 + Math.PI * i / N));
    this.reach = new THREE.Mesh(new THREE.ShapeGeometry(new THREE.Shape(pts)), new THREE.MeshBasicMaterial({color: '#ffffff', transparent: true, opacity: 0.22, depthWrite: false}));
    this.reach.position.z = 0.0007; this.reach.visible = false; this.scene.add(this.reach);
    // A big invisible target around the small needle, so it is easy to click.
    const easy = new THREE.Mesh(new THREE.SphereGeometry(0.036), new THREE.MeshBasicMaterial({transparent: true, opacity: 0, depthWrite: false}));
    easy.userData.part = 'needle'; easy.position.x = 0.02; this.bodies[this.names.indexOf('needle')].add(easy); this.pickable.push(easy);
  }

  push(p) {                          // newest pose from the simulator
    const now = performance.now(), off = now - p.t * 1000;
    this.offset = this.offset === null || Math.abs(off - this.offset) > 400 ? off : Math.min(off, this.offset + 0.2);
    p.at = p.t * 1000 + this.offset; this.poses.push(p); if (this.poses.length > 12) this.poses.shift();
  }

  setPath(path) {
    this.trail.traverse(o => { o.geometry?.dispose(); o.material?.dispose(); }); this.trail.clear(); if (!path || path.points.length < 2) return;
    const pts = []; for (const p of path.points) { const v = new THREE.Vector3(...p); if (!pts.length || v.distanceTo(pts.at(-1)) > 0.004) pts.push(v); }
    if (pts.length < 2) return;
    const curve = new THREE.CurvePath(); for (let i = 1; i < pts.length; i++) curve.add(new THREE.LineCurve3(pts[i - 1], pts[i]));
    const line = new THREE.Mesh(new THREE.TubeGeometry(curve, Math.min(700, pts.length * 3), path.ok ? 0.0018 : 0.0028, 8), new THREE.MeshBasicMaterial({color: path.ok ? '#1c6fd1' : '#d4261f', transparent: true, opacity: 0.85}));
    this.trail.add(line); this.trailOk = path.ok; if (!path.ok) { this.flash = performance.now(); this.trailEnd = performance.now() + 6000; } else this.trailEnd = Infinity;
  }
  warn() { this.flash = performance.now(); }

  hit(e) {
    const b = this.r.domElement.getBoundingClientRect(); this.ray.setFromCamera(new THREE.Vector2((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2), this.cam);
    const all = this.ray.intersectObjects(this.pickable, false), small = all.find(h => ['needle', 'gauze'].includes(h.object.userData.part) && h.object.userData.part !== this.mode);
    const first = all.find(h => h.object.userData.part !== this.mode); if (!first) return null;
    const blocked = first.object.userData.part === 'arm';
    const h = small && !blocked && first.object.userData.part !== 'vessel' ? small : first;
    // Coming from the side, the see-through zone must not block a click on what is behind it.
    const solid = h.object === this.zone ? all.find(x => x.object !== this.zone && x.object.userData.part !== this.mode) : null;
    const use = solid && solid.object.userData.part !== 'table' ? solid : solid && !this.over(solid.point) ? solid : h;
    return {part: use.object.userData.part, x: Math.round(use.point.x * 100), y: Math.round(use.point.y * 100), px: e.clientX - b.left, py: e.clientY - b.top};
  }
  reachable(h) { const r = Math.hypot(h.x, h.y) / 100, [a, b] = this.info.reach; return r >= a && r <= b && Math.abs(h.y) / 100 <= this.info.y_max && h.x >= 0; }
  over(p) { const z = this.zone, g = z.geometry.parameters; return Math.abs(p.x - z.position.x) < g.width / 2 && Math.abs(p.y - z.position.y) < g.height / 2; }
  hover(e) {
    if (e.buttons) return; const h = this.hit(e); this.r.domElement.style.cursor = !h || h.part === 'arm' ? 'grab' : 'pointer';
    this.ghost.visible = !!(this.mode && h && h.part === 'table'); if (this.ghost.visible) this.ghost.position.set(h.x / 100, h.y / 100, 0.001);
    this.on.hover(h);
  }
  click(e) { const h = this.hit(e); this.ghost.visible = false; this.on.click(h); }
  screen(name) {
    const v = this.bodies[this.names.indexOf(name)].position.clone().project(this.cam), w = this.box.clientWidth, h = this.box.clientHeight;
    return [Math.min(w - 95, Math.max(95, (v.x + 1) / 2 * w)), Math.max(185, (1 - v.y) / 2 * h)];
  }

  frame() {
    const now = performance.now(), t = now - DELAY, P = this.poses;
    if (P.length && this.bodies.length) {
      let i = P.length - 1; while (i > 0 && P[i - 1].at > t) i--;
      const b = P[i], a = P[Math.max(0, i - 1)], k = b.at > a.at ? Math.min(1, Math.max(0, (t - a.at) / (b.at - a.at))) : 1, q = this.q ??= new THREE.Quaternion(), v = this.v ??= new THREE.Vector3();
      this.bodies.forEach((o, n) => { const A = a.bodies[n], B = b.bodies[n]; o.visible = true;
        o.position.set(A[0], A[1], A[2]).lerp(v.set(B[0], B[1], B[2]), k); o.quaternion.set(A[4], A[5], A[6], A[3]).slerp(q.set(B[4], B[5], B[6], B[3]), k); });
      const s = b.stopped ? 'stop' : b.thinking ? 'think' : b.busy ? 'busy' : 'ready';
      this.lamp.emissive.lerp((this.c ??= new THREE.Color()).set(STATUS[s]), 0.2); this.lamp.emissiveIntensity = s === 'think' ? 1.1 + Math.sin(now / 160) * 0.8 : 1.6;
      if (!b.busy && this.trailEnd === Infinity && P[0].path === b.path && !P[0].busy) this.trailEnd = now + 700;
    }
    if (this.mode && this.bodies.length) { const o = this.bodies[this.names.indexOf(this.mode)]; this.halo.visible = !!o; if (o) this.halo.position.set(o.position.x, o.position.y, Math.max(0.0012, o.position.z - 0.011)); } else this.halo.visible = false;
    if (this.reach) this.reach.visible = !!this.mode;
    const line = this.trail.children[0]; if (line) { const left = this.trailEnd - now; line.material.opacity = Math.min(0.85, Math.max(0, left / 700 * 0.85)); if (left <= 0) this.setPath(null); }
    if (this.zone) { const f = Math.max(0, 1 - (now - this.flash) / 1800); this.zone.material.opacity = 0.16 + 0.35 * f * (0.6 + 0.4 * Math.cos((now - this.flash) / 90)); }
    this.orbit.update(); this.r.render(this.scene, this.cam);
  }
}
