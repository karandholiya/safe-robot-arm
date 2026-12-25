// Draws the robot in 3D from the simulator's own shapes and positions, inside the scene's surroundings.
import * as THREE from 'three';
import {OrbitControls} from './vendor/OrbitControls.js';
import {RoomEnvironment} from './vendor/RoomEnvironment.js';
import {RoundedBoxGeometry} from './vendor/RoundedBoxGeometry.js';
import {Post} from './post.js';
import {light, ready} from './assets.js';
import {names} from './i18n.js';
import {cap} from './page.js';
import {tabletop, tray} from './real.js';
import {LOOK, detail, skin} from './kits.js';
import {PHOTO, TURN, surroundings} from './rooms.js';
import {Paper, Spill} from './play.js';
import {thing} from './stuff.js';

const DELAY = 70; // ms behind the newest pose, so movement stays smooth
const VIEW = {
  free: [new THREE.Vector3(1.02, -0.58, 0.46).normalize(), new THREE.Vector3(0.22, 0.0, 0.17)],
  pilot: [new THREE.Vector3(1.0, 0, 0.98).normalize(), new THREE.Vector3(0.175, 0, 0.165)],
}; // straight on: right is right
const STATUS = {
  ready: '#3ddc97',
  busy: '#4da3ff',
  think: '#ffb020',
  stop: '#ff3b30',
  live: '#ffffff',
};
const flat = (c, o) =>
  new THREE.MeshBasicMaterial({
    color: c,
    transparent: true,
    opacity: o,
    depthWrite: false,
    toneMapped: false,
  });

// A ring of light that stands on the table: bright at the bottom, fading upwards. White with a dark edge, so it shows on every table.
function pointer(ring) {
  const g = new THREE.Group(),
    c = document.createElement('canvas');
  c.width = 4;
  c.height = 64;
  const x = c.getContext('2d'),
    fade = x.createLinearGradient(0, 0, 0, 64);
  fade.addColorStop(0, '#ffffff00');
  fade.addColorStop(1, '#ffffffb0');
  x.fillStyle = fade;
  x.fillRect(0, 0, 4, 64);
  const wall = new THREE.Mesh(
    new THREE.CylinderGeometry(0.034, 0.034, 0.05, 48, 1, true).rotateX(Math.PI / 2),
    new THREE.MeshBasicMaterial({
      map: new THREE.CanvasTexture(c),
      transparent: true,
      side: THREE.DoubleSide,
      depthWrite: false,
      toneMapped: false,
    }),
  );
  wall.position.z = 0.025;
  g.add(ring(0.0295, 0.0385, '#0b1114', 0.75), ring(0.031, 0.037, '#fff', 1), wall);
  return g;
}

export class Stage {
  constructor(box, on) {
    Object.assign(this, {
      box,
      on,
      poses: [],
      bodies: [],
      pickable: [],
      mode: null,
      offset: null,
      flash: -1e9,
      trailEnd: 0,
      inset: [0, 0, 0],
      pilot: false,
      bits: [],
      eyeAt: null,
      swap: false,
      eyeTime: 0,
    });
    const r = (this.r = new THREE.WebGLRenderer({
      antialias: true,
      powerPreference: 'high-performance',
    }));
    this.sharp = Math.min(devicePixelRatio, 1.5);
    this.pace = {sum: 0, n: 0, good: 0, need: 4};
    r.setPixelRatio(this.sharp);
    r.shadowMap.enabled = true;
    r.shadowMap.type = THREE.PCFShadowMap;
    r.toneMapping = THREE.ACESFilmicToneMapping;
    r.toneMappingExposure = 1.12;
    box.prepend(r.domElement);
    const s = (this.scene = new THREE.Scene());
    s.environment =
      this.env =
      this.studio =
        new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), 0.04).texture;
    this.sun = new THREE.SpotLight('#fff', 9, 0, 0.52, 0.85, 0);
    this.sun.position.set(0.35, -0.75, 1.9);
    this.sun.target.position.set(0.27, 0, 0);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(4096, 4096);
    this.sun.shadow.radius = 4;
    this.sun.shadow.bias = -0.0003;
    this.sun.shadow.normalBias = 0.004;
    this.sun.shadow.camera.near = 0.5;
    this.sun.shadow.camera.far = 4;
    this.back = new THREE.DirectionalLight('#fff', 1.1);
    this.back.position.set(-1.4, 0.9, 1.1);
    s.add(this.sun, this.sun.target, this.back);
    this.cam = new THREE.PerspectiveCamera(33, 1, 0.05, 80);
    this.cam.up.set(0, 0, 1);
    this.small = new THREE.PerspectiveCamera(33, 4 / 3, 0.05, 80);
    this.cam.layers.enable(1);
    this.small.layers.enable(1); // layer 1: drawn for you, not seen by the arm's camera
    this.eye = this.lens();
    this.eyePic = new THREE.WebGLRenderTarget(480, 360, {type: THREE.HalfFloatType, samples: 4});
    this.post = new Post(r);
    this.xray = new THREE.MeshBasicMaterial({
      color: '#7fe9ff',
      transparent: true,
      opacity: 0.3,
      depthTest: false,
      depthWrite: false,
      visible: false,
    });
    this.orbit = new OrbitControls(this.cam, r.domElement);
    Object.assign(this.orbit, {
      enableDamping: true,
      dampingFactor: 0.09,
      minDistance: 0.7,
      maxDistance: 3.0,
      maxPolarAngle: 1.5,
      enablePan: false,
    });
    this.focus = null;
    this.orbit.addEventListener('start', () => {
      this.fit = false;
      this.move.t = 1;
    }); // your own view is left alone until you reset it
    this.ray = new THREE.Raycaster();
    this.plane = new THREE.Plane(new THREE.Vector3(0, 0, 1), 0);
    new ResizeObserver(() => this.resize()).observe(box);
    r.domElement.addEventListener('webglcontextlost', e => {
      e.preventDefault();
      setTimeout(() => location.reload(), 500);
    });
    let down = null;
    const el = r.domElement;
    el.addEventListener('pointerdown', e => {
      down = [e.clientX, e.clientY];
      if (this.pilot) {
        el.setPointerCapture(e.pointerId);
        this.on.press(true, this.table(e));
      }
    });
    const up = e => {
      if (this.pilot) {
        if (down) this.on.press(false, this.table(e));
      } else if (down && !this.swap && Math.hypot(e.clientX - down[0], e.clientY - down[1]) < 6)
        this.on.click(this.hit(e));
      down = null;
    };
    el.addEventListener('pointerup', up);
    el.addEventListener('pointercancel', up);
    el.addEventListener('pointermove', e =>
      this.pilot ? this.on.aim(this.table(e)) : this.hover(e),
    );
    el.addEventListener('pointerleave', () => {
      this.ghost.visible = false;
      this.on.hover(null);
    });
    const ring = (a, b, c, o) => new THREE.Mesh(new THREE.RingGeometry(a, b, 56), flat(c, o));
    this.ring = ring;
    this.ghost = new THREE.Group();
    this.ghost.add(ring(0.021, 0.026, '#fff', 0.95), ring(0, 0.021, '#fff', 0.2));
    this.halo = ring(0.036, 0.041, '#fff', 0.95);
    this.aim = new THREE.Group();
    this.closing = pointer(ring);
    this.held = ring(0, 0.0125, '#fff', 0);
    this.aim.add(
      ring(0.041, 0.0462, '#0b1114', 0.6),
      ring(0.042, 0.0452, '#fff', 0.9),
      this.closing,
      ring(0, 0.0045, '#fff', 1),
      this.held,
    );
    this.aim.traverse(o => {
      o.layers.set(1);
      if (o.material && !o.material.map) {
        o.material.depthTest = false;
        o.renderOrder = 5;
      }
    }); // where you point; the bright ring closes with your fingers
    this.drop = new THREE.Mesh(
      new THREE.CylinderGeometry(0.0011, 0.0011, 1, 8).rotateX(Math.PI / 2),
      flat('#fff', 0.45),
    );
    this.trail = new THREE.Group();
    this.ghost.position.z = this.halo.position.z = 0.0014;
    this.ghost.visible = this.halo.visible = this.aim.visible = this.drop.visible = false;
    s.add(this.ghost, this.halo, this.aim, this.drop, this.trail);
    this.view(true);
    r.setAnimationLoop(() => this.frame());
  }

  // ---- the camera on the arm: beside the gripper, tilted towards its tip ----
  lens() {
    const c = new THREE.PerspectiveCamera(70, 4 / 3, 0.012, 80),
      a = THREE.MathUtils.degToRad(24),
      back = new THREE.Vector3(-Math.sin(a), 0, -Math.cos(a)),
      up = new THREE.Vector3(-Math.cos(a), 0, Math.sin(a));
    c.position.set(-0.034, 0, 0.076);
    c.quaternion.setFromRotationMatrix(
      new THREE.Matrix4().makeBasis(up.clone().cross(back), up, back),
    );
    return c;
  }
  setEye(at, swap) {
    this.eyeAt = this.info?.camera ? at : null;
    swap = !!swap && !!this.eyeAt && !this.pilot;
    if (swap !== this.swap) {
      this.swap = swap;
      this.orbit.enabled = !swap && !this.pilot;
      this.eyeTime = 0;
      this.resize();
    }
  }
  inView() {
    // which objects the arm's camera has in its picture, taken from the simulation
    if (!this.info?.camera || !this.eye.parent) return [];
    const v = new THREE.Vector3();
    return this.info.objects.filter(o => {
      const b = this.bodies[this.names.indexOf(o)];
      if (!b) return false;
      v.copy(b.position).project(this.eye);
      return v.z < 1 && Math.abs(v.x) < 0.96 && Math.abs(v.y) < 0.96;
    });
  }

  // ---- camera ----
  setInset(...v) {
    if (v.some((x, i) => x !== this.inset[i])) {
      this.inset = v;
      this.resize();
    }
  }
  setPilot(on) {
    if (on === this.pilot) return;
    this.pilot = on;
    if (on) this.setEye(this.eyeAt, false);
    this.orbit.enabled = !on;
    this.ghost.visible = false;
    this.r.domElement.style.cursor = on ? 'crosshair' : '';
    this.view();
  }
  view(now) {
    this.move = {
      from: this.cam.position.clone(),
      aim: this.orbit.target.clone(),
      t: now ? 1 : 0,
      time: this.focus ? 1.5 : 0.8,
    };
    this.fit = true;
    this.resize();
  }
  look_at(at) {
    const k = at && at.join();
    if (k === (this.focus && this.focus.join()) || (this.pilot && at)) return;
    this.focus = at;
    if (this.fit) this.view();
  } // closer to where the work is
  spot() {
    const w = this.box.clientWidth,
      h = Math.max(200, this.box.clientHeight - this.inset[0] - this.inset[1]),
      v = THREE.MathUtils.degToRad(this.cam.fov) / 2,
      per = Math.tan(v) / (this.box.clientHeight / 2);
    const [dir, aim] = VIEW[this.pilot ? 'pilot' : 'free'],
      half = Math.min(Math.atan((per * h) / 2), Math.atan((per * (w - this.inset[2] * 0.8)) / 2));
    const at = aim.clone(),
      far = Math.min(this.orbit.maxDistance, (this.pilot ? 0.42 : 0.55) / Math.sin(half)),
      f = !this.pilot && this.focus;
    if (f) at.lerp(new THREE.Vector3(f[0], f[1], 0.05), 0.8);
    return [at.clone().addScaledVector(dir, f ? far * f[2] : far), at];
  }
  resize() {
    const w = this.box.clientWidth,
      h = this.box.clientHeight;
    if (!w || !h) return;
    this.r.setSize(w, h);
    this.post.size(w * this.r.getPixelRatio(), h * this.r.getPixelRatio());
    this.cam.aspect = w / h;
    this.cam.fov = h > 1.2 * w ? 44 : 33; // a wider lens on a phone, or the arm does not fit
    this.cam.setViewOffset(w, h, -this.inset[2] / 2, (this.inset[1] - this.inset[0]) / 2, w, h);
    this.cam.updateProjectionMatrix();
    this.eye.aspect = this.swap ? w / h : 4 / 3;
    this.eye.fov = this.swap && w > h ? 52 : 70;
    this.eye.updateProjectionMatrix();
    if (this.fit && this.move.t >= 1) {
      const [p, a] = this.spot();
      this.cam.position.copy(p);
      this.orbit.target.copy(a);
      this.orbit.update();
    }
  }

  // ---- building a scene ----
  clear() {
    for (const o of this.bits) {
      this.scene.remove(o);
      o.traverse(m => {
        m.geometry?.dispose();
        for (const x of [m.material].flat())
          if (x)
            for (const t of [
              ...Object.values(x),
              ...Object.values(x.uniforms || {}).map(u => u?.value),
            ])
              if (t?.isTexture) t.dispose();
      });
    } // the graphics card forgets the pictures of this room; materials stay, so their compiled shaders are reused
    this.eye.removeFromParent();
    this.paper = this.spill = this.zone = null;
    this.bits = [];
    this.pickable = [];
    this.poses = [];
    this.bodies = [];
    this.offset = null;
    this.setPath(null);
  }
  measured(on) {
    this.xray.visible = on;
  } // the exact shapes the safety checker uses
  shape(g) {
    const [a, b, c] = g.size;
    if (g.kind === 'box')
      return new RoundedBoxGeometry(
        a * 2,
        b * 2,
        c * 2,
        4,
        Math.min(a, b, c) *
          (g.name === 'gauze_pad' || g.name === 'roll_body'
            ? 0.75
            : g.name.endsWith('_cube')
              ? 0.16
              : 0.32),
      );
    if (g.kind === 'sphere') return new THREE.SphereGeometry(a, 20, 14);
    if (g.kind === 'capsule')
      return new THREE.CapsuleGeometry(a, b * 2, 12, 36).rotateX(Math.PI / 2);
    const e = Math.min(a, b) * 0.16,
      pts = [
        [0, -b],
        [a - e, -b],
      ];
    for (let i = 1; i <= 5; i++) {
      const t = ((i / 5) * Math.PI) / 2;
      pts.push([a - e + e * Math.sin(t), -b + e - e * Math.cos(t)]);
    }
    for (let i = 0; i <= 5; i++) {
      const t = ((i / 5) * Math.PI) / 2;
      pts.push([a - e + e * Math.cos(t), b - e + e * Math.sin(t)]);
    }
    pts.push([0, b]);
    return new THREE.LatheGeometry(
      pts.map(p => new THREE.Vector2(...p)),
      56,
    ).rotateX(Math.PI / 2);
  }
  // Compiling shaders can take seconds. Do it in the background and draw only when they are ready.
  async open(data) {
    this.hold = true;
    try {
      this.env = PHOTO.has(data.key) ? await light(data.key, this.r) : this.studio;
      this.build(data);
      await ready();
      for (const o of this.bits)
        o.traverse(m => {
          for (const x of [m.material].flat()) if (x?.map?.image) this.r.initTexture(x.map);
        });
      for (const b of this.bodies) b.visible = true;
      this.r.setRenderTarget(this.post.main);
      await this.r.compileAsync(this.scene, this.cam);
      for (const b of this.bodies) b.visible = false;
    } finally {
      this.hold = false;
    }
  }
  build(data) {
    this.setFound([]);
    this.clear();
    this.info = data;
    this.names = data.bodies;
    const look = (this.look = LOOK[data.key] || LOOK.lab),
      s = this.scene,
      turn = TURN[data.key] || 0,
      keep = o => {
        s.add(o);
        this.bits.push(o);
        return o;
      };
    s.background = new THREE.Color(look.bg);
    s.fog = new THREE.Fog(look.bg, ...look.fog);
    s.environment = this.env;
    s.environmentIntensity = look.env;
    s.environmentRotation.set(Math.PI / 2, 0, turn, 'ZYX');
    this.sun.color.set(look.sun);
    this.sun.intensity = look.sunI;
    this.back.color.set('#ffffff').lerp(new THREE.Color(look.accent), 0.3);
    this.back.intensity = 0.45;
    this.kit = keep(surroundings(data.key));
    this.lamp = new THREE.MeshBasicMaterial({color: STATUS.ready, toneMapped: false});
    this.bodies = data.bodies.map(n => {
      const o = new THREE.Group();
      o.name = n;
      o.visible = false;
      return keep(o);
    });
    for (const g of data.geoms) {
      const zone = g.name === 'vessel_zone',
        m = new THREE.Mesh(
          zone ? new THREE.BoxGeometry(...g.size.map(v => v * 2)) : this.shape(g),
          zone ? flat(look.zone, 0.12) : skin(g.name, look),
        );
      if (zone) m.material.side = THREE.DoubleSide;
      m.position.set(...g.pos);
      m.quaternion.set(g.quat[1], g.quat[2], g.quat[3], g.quat[0]);
      m.castShadow = !zone && g.name !== 'table';
      m.receiveShadow = !zone;
      const own = data.bodies[g.body];
      m.userData.part =
        zone || g.name === 'vessel_tube'
          ? 'vessel'
          : own === 'tray'
            ? 'tray'
            : data.objects.includes(own)
              ? own
              : g.name === 'table'
                ? 'table'
                : 'arm';
      this.pickable.push(m);
      this.bodies[g.body].add(m);
      const real =
        g.name === 'table'
          ? tabletop(data.key, g.size)
          : thing(g.name, g.size, this.lamp, data.key);
      if (real) {
        m.material = this.xray;
        m.castShadow = m.receiveShadow = false;
        m.renderOrder = 5;
        m.add(real);
      } else if (own === 'tray') m.material = tray(data.key);
      else detail(g.name, m, g.size);
      if (zone) {
        this.zone = m;
        m.add(
          new THREE.LineSegments(
            new THREE.EdgesGeometry(m.geometry),
            new THREE.LineBasicMaterial({
              color: look.zone,
              transparent: true,
              opacity: 0.8,
              toneMapped: false,
            }),
          ),
        );
      }
      if (!real && ['shoulder', 'elbow', 'wrist_hub'].includes(g.name))
        for (const k of [-1, 1]) {
          const ring = new THREE.Mesh(
            new THREE.TorusGeometry(g.size[0] * 0.64, g.size[0] * 0.05, 12, 48),
            this.lamp,
          );
          ring.position.z = k * g.size[1];
          m.add(ring);
          const cap = new THREE.Mesh(
            new THREE.CylinderGeometry(g.size[0] * 0.5, g.size[0] * 0.5, 0.002, 40).rotateX(
              Math.PI / 2,
            ),
            skin('', look),
          );
          cap.position.z = k * g.size[1];
          m.add(cap);
        }
      if (!real && g.name === 'base_column') {
        const foot = new THREE.Mesh(
          new THREE.CylinderGeometry(0.078, 0.084, 0.014, 56).rotateX(Math.PI / 2),
          skin('base_column', look),
        );
        foot.position.z = -g.size[1] + 0.007;
        foot.castShadow = foot.receiveShadow = true;
        const band = new THREE.Mesh(
          new THREE.TorusGeometry(g.size[0] + 0.0005, 0.0025, 10, 64),
          this.lamp,
        );
        band.position.z = g.size[1] - 0.022;
        m.add(foot, band);
      }
    }
    // Metal, glass and gems live from reflections, so they get the room at full strength.
    this.scene.traverse(o => {
      const m = o.material;
      if (!m?.isMeshStandardMaterial || !(m.metalness > 0.6 || m.envMapIntensity > 1)) return;
      m.envMap = this.env;
      m.envMapRotation.copy(s.environmentRotation);
      m.envMapIntensity =
        m.metalness > 0.6 ? (look.metal ?? 0.85) : (m.userData.k ??= 0.3 * m.envMapIntensity);
    });
    if (data.paper?.length) {
      this.paper = new Paper(data.paper);
      keep(this.paper.group);
    }
    if (data.spill?.length) {
      this.spill = new Spill(data.spill);
      keep(this.spill.group);
    }
    if (data.camera) this.bodies[data.bodies.indexOf('hand')].add(this.eye);
    for (const o of data.objects) {
      // bigger invisible targets, so small things are easy to click
      const easy = new THREE.Mesh(
        new THREE.SphereGeometry(data.stack ? 0.022 : 0.034),
        new THREE.MeshBasicMaterial({transparent: true, opacity: 0, depthWrite: false}),
      );
      easy.userData.part = o;
      this.bodies[this.names.indexOf(o)].add(easy);
      this.pickable.push(easy);
    }
    const [r0, r1] = data.reach,
      Y = data.y_max,
      pts = [],
      N = 72,
      rim = (r, a) =>
        new THREE.Vector2(r * Math.cos(a), Math.max(-Y, Math.min(Y, r * Math.sin(a))));
    for (let i = 0; i <= N; i++) pts.push(rim(r1, -Math.PI / 2 + (Math.PI * i) / N));
    for (let i = N; i >= 0; i--) pts.push(rim(r0, -Math.PI / 2 + (Math.PI * i) / N));
    this.reach = keep(
      new THREE.Mesh(new THREE.ShapeGeometry(new THREE.Shape(pts)), flat(look.accent, 0.13)),
    );
    this.reach.position.z = 0.0009;
    this.reach.visible = false;
    this.signs = Object.entries(data.spots).map(([name, [x, y]]) => {
      const g = keep(new THREE.Group()),
        sign = this.sign();
      g.position.set(x, y, 0.0012);
      g.add(this.ring(0.028, 0.033, look.accent, 0.95), this.ring(0, 0.028, look.accent, 0.16));
      sign.position.set(0, 0, 0.075);
      g.add(sign);
      return {name, sign, color: look.accent};
    });
    this.write();
    for (const o of [this.halo, ...this.ghost.children, this.drop])
      o.material.color.set(look.accent);
  }
  // Where the arm's camera found things. They are drawn at the measured place, so an error would be visible.
  setFound(list) {
    if (this.marks) {
      this.marks.traverse(o => {
        o.geometry?.dispose();
        o.material?.map?.dispose();
        o.material?.dispose();
      });
      this.scene.remove(this.marks);
      this.marks = null;
    }
    if (!list.length) return;
    const g = (this.marks = new THREE.Group());
    for (const f of list) {
      const m = new THREE.Group(),
        c = STATUS.ready;
      m.position.set(f.x, f.y, 0.0016);
      m.add(this.ring(0.031, 0.0335, c, 0.95));
      for (let i = 0; i < 4; i++) {
        const tick = new THREE.Mesh(new THREE.PlaneGeometry(0.012, 0.0022), flat(c, 0.95));
        tick.position.set(
          0.0395 * Math.cos((i * Math.PI) / 2),
          0.0395 * Math.sin((i * Math.PI) / 2),
          0,
        );
        tick.rotation.z = (i * Math.PI) / 2;
        m.add(tick);
      }
      g.add(m);
    }
    g.traverse(o => o.layers.set(1));
    this.scene.add(g);
  }
  sign() {
    const c = document.createElement('canvas');
    c.width = 256;
    c.height = 64;
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    const s = new THREE.Sprite(
      new THREE.SpriteMaterial({map: t, transparent: true, depthTest: false, toneMapped: false}),
    );
    s.scale.set(0.21, 0.0525, 1);
    s.layers.set(1);
    return s;
  }
  // The names on the table, in the language of the page.
  write() {
    for (const {name, sign, color} of this.signs || []) {
      const t = sign.material.map,
        g = t.image.getContext('2d');
      g.clearRect(0, 0, 256, 64);
      g.font = "600 34px 'Segoe UI', 'Nirmala UI', system-ui, sans-serif";
      g.textAlign = 'center';
      g.fillStyle = color;
      g.fillText(cap(names(name)), 128, 44, 250);
      t.needsUpdate = true;
    }
  }

  // ---- live data ----
  push(p) {
    const now = performance.now(),
      off = now - p.t * 1000;
    this.offset =
      this.offset === null || Math.abs(off - this.offset) > 400
        ? off
        : Math.min(off, this.offset + 0.2);
    p.at = p.t * 1000 + this.offset;
    this.paper?.update(p);
    this.paper?.trace(p, p.live === 'hand' ? p.pinched : this.drawing);
    this.spill?.update(p);
    this.poses.push(p);
    if (this.poses.length > 12) this.poses.shift();
  }
  setPath(path) {
    this.trail.traverse(o => {
      o.geometry?.dispose();
      o.material?.dispose();
    });
    this.trail.clear();
    if (!path || path.points.length < 2) return;
    const pts = [];
    for (const p of path.points) {
      const v = new THREE.Vector3(...p);
      if (!pts.length || v.distanceTo(pts.at(-1)) > 0.004) pts.push(v);
    }
    if (pts.length < 2) return;
    const curve = new THREE.CurvePath();
    for (let i = 1; i < pts.length; i++) curve.add(new THREE.LineCurve3(pts[i - 1], pts[i]));
    const c = path.ok ? '#5db4ff' : '#ff3b30',
      n = Math.min(700, pts.length * 3);
    for (const [r, o] of [
      [0.0016, 0.95],
      [0.006, 0.2],
    ]) {
      const m = new THREE.Mesh(new THREE.TubeGeometry(curve, n, r, 8), flat(c, o));
      m.userData.o = o;
      m.material.blending = THREE.AdditiveBlending;
      m.layers.set(1);
      this.trail.add(m);
    }
    if (path.ok) this.trailEnd = Infinity;
    else {
      this.flash = performance.now();
      this.trailEnd = this.flash + 6000;
    }
  }
  heard(note) {
    return (note.at * 1000 + this.offset + DELAY - performance.now()) / 1000;
  } // seconds until this note is on the screen
  warn() {
    this.flash = performance.now();
  }
  party() {
    // a short burst when a mission is complete
    const g = new THREE.Group(),
      cols = ['#ffd166', '#ff7a6b', '#7bd88f', '#6db7ff', '#ffffff'];
    for (let i = 0; i < 110; i++) {
      const m = new THREE.Mesh(
          new THREE.PlaneGeometry(0.014, 0.008),
          new THREE.MeshBasicMaterial({
            color: cols[i % 5],
            side: THREE.DoubleSide,
            transparent: true,
          }),
        ),
        a = Math.random() * 6.283,
        v = 0.25 + Math.random() * 0.5;
      m.position.set(0.28, 0, 0.32);
      m.userData.v = new THREE.Vector3(Math.cos(a) * v, Math.sin(a) * v, 0.6 + Math.random() * 0.9);
      g.add(m);
    }
    g.userData.t = performance.now();
    this.scene.add(g);
    this.confetti = g;
  }

  // ---- pointing ----
  cast(e) {
    const b = this.r.domElement.getBoundingClientRect();
    this.ray.setFromCamera(
      new THREE.Vector2(
        ((e.clientX - b.left) / b.width) * 2 - 1,
        1 - ((e.clientY - b.top) / b.height) * 2,
      ),
      this.swap ? this.eye : this.cam,
    );
    return b;
  }
  table(e) {
    this.cast(e);
    const p = this.ray.ray.intersectPlane(this.plane, new THREE.Vector3());
    return p && {x: p.x, y: p.y};
  }
  hit(e) {
    const b = this.cast(e),
      all = this.ray
        .intersectObjects(this.pickable, false)
        .filter(h => h.object.userData.part !== this.mode);
    if (!all.length) return null;
    const isObj = h => this.info.objects.includes(h.object.userData.part),
      solid = all.find(h => h.object !== this.zone),
      z = this.zone,
      over = p =>
        Math.abs(p.x - z.position.x) < z.geometry.parameters.width / 2 &&
        Math.abs(p.y - z.position.y) < z.geometry.parameters.height / 2;
    const obj = all.find(isObj);
    let use = solid || all[0];
    if (all[0].object.userData.part === 'arm') use = all[0];
    else if (obj) use = obj;
    else if (all[0].object === z && solid && over(solid.point)) use = all[0];
    const p = use.point,
      near =
        use.object.userData.part === 'table' &&
        Object.entries(this.info.spots).find(([, s]) => Math.hypot(s[0] - p.x, s[1] - p.y) < 0.045);
    return {
      part: near ? near[0] : use.object.userData.part,
      x: Math.round(p.x * 100),
      y: Math.round(p.y * 100),
      px: e.clientX - b.left,
      py: e.clientY - b.top,
    };
  }
  screen(x, y, z) {
    const v = new THREE.Vector3(x, y, z).project(this.swap ? this.eye : this.cam);
    return [((v.x + 1) / 2) * this.box.clientWidth, ((1 - v.y) / 2) * this.box.clientHeight];
  }
  reachable(h) {
    const r = Math.hypot(h.x, h.y) / 100,
      [a, b] = this.info.reach;
    return r >= a && r <= b && Math.abs(h.y) / 100 <= this.info.y_max && h.x >= 0;
  }
  hover(e) {
    if (e.buttons || !this.info || this.swap) return;
    const h = this.hit(e);
    this.r.domElement.style.cursor = !h || h.part === 'arm' ? 'grab' : 'pointer';
    this.ghost.visible = !!(this.mode && h && h.part === 'table' && this.reachable(h));
    if (this.ghost.visible) this.ghost.position.set(h.x / 100, h.y / 100, 0.0014);
    this.on.hover(h);
  }

  // Slow frames make the picture a little less sharp; a long run of fast ones makes it sharper again.
  keepPace(ms) {
    const p = this.pace;
    if (this.hold || document.hidden || ms > 250) {
      p.sum = p.n = 0;
      return;
    }
    p.sum += ms;
    if (++p.n < 45) return;
    const mean = p.sum / p.n,
      now = this.r.getPixelRatio();
    p.sum = p.n = 0;
    let to = now;
    if (mean > 24) {
      to = Math.max(
        Math.min(1, Math.max(0.7, Math.sqrt(9e5 / (this.box.clientWidth * this.box.clientHeight)))),
        now * 0.85,
      ); // small windows always stay sharp
      if (p.raised) {
        p.need = Math.min(64, p.need * 2);
        p.raised = false;
      }
      p.good = 0;
    } else if (mean < 18.5) {
      if (++p.good >= p.need) {
        to = Math.min(this.sharp, now / 0.85);
        p.raised = to > now;
        p.good = 0;
      }
    } else p.good = 0;
    if (Math.abs(to - now) > 0.001) {
      this.r.setPixelRatio(to);
      this.resize();
    }
  }
  frame() {
    if (this.hold) return;
    const now = performance.now(),
      t = now - DELAY,
      P = this.poses,
      real = Math.min(0.3, (now - (this.last || now)) / 1000),
      dt = Math.min(0.05, real);
    if (this.last) this.keepPace(now - this.last);
    this.last = now;
    if (P.length && this.bodies.length) {
      let i = P.length - 1;
      while (i > 0 && P[i - 1].at > t) i--;
      const b = P[i],
        a = P[Math.max(0, i - 1)],
        k = b.at > a.at ? Math.min(1, Math.max(0, (t - a.at) / (b.at - a.at))) : 1,
        q = (this.q ??= new THREE.Quaternion()),
        v = (this.v ??= new THREE.Vector3());
      this.bodies.forEach((o, n) => {
        const A = a.bodies[n],
          B = b.bodies[n];
        o.visible = true;
        o.position.set(A[0], A[1], A[2]).lerp(v.set(B[0], B[1], B[2]), k);
        o.quaternion.set(A[4], A[5], A[6], A[3]).slerp(q.set(B[4], B[5], B[6], B[3]), k);
      });
      const s = b.stopped
        ? 'stop'
        : b.thinking
          ? 'think'
          : b.busy
            ? 'busy'
            : b.live !== 'off'
              ? 'live'
              : 'ready';
      this.lamp.color.lerp((this.c ??= new THREE.Color()).set(STATUS[s]), 0.2);
      if (!b.busy && this.trailEnd === Infinity && P[0].path === b.path && !P[0].busy)
        this.trailEnd = now + 700;
      const live = b.live !== 'off';
      this.aim.visible = live && !!b.aim;
      if (b.aim) this.aim.position.lerp(v.set(b.aim[0], b.aim[1], 0.0016), 0.4);
      this.drop.visible = live && !b.busy;
      if (this.drop.visible) {
        const z = b.tcp[2] - 0.01;
        this.drop.scale.z = Math.max(0.01, z);
        this.drop.position.set(b.tcp[0], b.tcp[1], z / 2);
      }
      this.reach.visible = live || !!this.mode;
      if (b.blocked && live) this.flash = Math.max(this.flash, now - 900);
      if (live && !b.holding && !b.busy) {
        const [ax, ay] = b.aim || b.tcp;
        let best = 0.05,
          n = null;
        for (const o of this.info.objects) {
          const p = this.bodies[this.names.indexOf(o)].position,
            d = Math.hypot(p.x - ax, p.y - ay);
          if (d < best) {
            best = d;
            n = o;
          }
        }
        this.near = n;
      } else this.near = null;
    }
    const newest = P.at(-1),
      grip = newest?.grip ?? 0;
    const wide =
      this.closing.scale.x +
      (1 - 0.6 * (newest?.pinched && newest.grip !== null ? 1 : grip) - this.closing.scale.x) * 0.3;
    this.closing.scale.set(wide, wide, 1);
    this.held.material.opacity +=
      ((newest?.grip != null && newest.pinched ? 0.9 : 0) - this.held.material.opacity) * 0.3;
    const mark = this.mode || this.near,
      o = mark && this.bodies[this.names?.indexOf(mark)];
    this.halo.visible = !!o;
    if (o)
      this.halo.position.set(o.position.x, o.position.y, Math.max(0.0016, o.position.z - 0.02));
    for (const line of [...this.trail.children]) {
      const left = this.trailEnd - now;
      line.material.opacity = line.userData.o * Math.min(1, Math.max(0, left / 700));
      if (left <= 0) {
        this.setPath(null);
        break;
      }
    }
    if (this.zone) {
      const f = Math.max(0, 1 - (now - this.flash) / 1800);
      this.zone.material.opacity =
        0.12 + 0.4 * f * (0.65 + 0.35 * Math.cos((now - this.flash) / 90));
    }
    if (this.confetti) {
      const g = this.confetti,
        age = (now - g.userData.t) / 1000;
      for (const m of g.children) {
        m.userData.v.z -= 1.5 * dt;
        m.position.addScaledVector(m.userData.v, dt);
        m.rotation.x += 6 * dt;
        m.rotation.y += 4 * dt;
        m.material.opacity = Math.max(0, 1 - age / 2.6);
      }
      if (age > 2.6) {
        this.scene.remove(g);
        g.children.forEach(m => {
          m.geometry.dispose();
          m.material.dispose();
        });
        this.confetti = null;
      }
    }
    this.kit?.userData.tick?.(now);
    if (this.move.t < 1) {
      this.move.t = Math.min(1, this.move.t + real / this.move.time);
      const e = this.move.t ** 2 * (3 - 2 * this.move.t),
        [p, a] = this.spot();
      this.cam.position.lerpVectors(this.move.from, p, e);
      this.orbit.target.lerpVectors(this.move.aim, a, e);
      this.cam.lookAt(this.orbit.target);
      if (this.move.t >= 1) this.orbit.update();
    } else this.orbit.update();
    const far = this.look?.blur === 0 ? 1e4 : this.cam.position.distanceTo(this.orbit.target) + 0.7;
    const big = this.swap ? this.eye : this.cam,
      blur = this.swap ? [this.look?.blur === 0 ? 1e4 : 1.1, 3.2] : [far, far + 1.9];
    this.post.render(this.scene, big, blur);
    if (!this.eyeAt || !this.bodies.length) return;
    let other = this.eye;
    if (this.swap) {
      other = this.small;
      other.position.copy(this.cam.position);
      other.quaternion.copy(this.cam.quaternion);
      other.fov = 38;
      other.updateProjectionMatrix();
    }
    if (now - this.eyeTime > 62) {
      this.eyeTime = now;
      this.post.shoot(this.scene, other, this.eyePic);
    }
    this.post.inset(this.eyePic.texture, this.eyeAt, this.box.clientHeight);
  }
}
