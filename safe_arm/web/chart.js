// The measured distance to the forbidden zone over the last 30 seconds, with the two limits. One series, so no legend.
import {t} from './i18n.js';

const NS = 'http://www.w3.org/2000/svg',
  SPAN = 30,
  H = 132,
  PAD = {l: 30, r: 10, t: 12, b: 18};
const el = (tag, at = {}, text) => {
  const e = document.createElementNS(NS, tag);
  for (const k in at) e.setAttribute(k, at[k]);
  if (text !== undefined) e.textContent = text;
  return e;
};
const cm = (mm, lang) =>
  (mm / 10).toLocaleString(lang, {minimumFractionDigits: 1, maximumFractionDigits: 1});

export class GapChart {
  constructor(box) {
    this.box = box;
    this.points = [];
    this.at = null;
    this.top = 100;
    this.svg = el('svg', {role: 'img', tabindex: 0, class: 'plot'});
    this.tip = document.createElement('div');
    this.tip.className = 'tip';
    this.tip.hidden = true;
    this.note = document.createElement('p');
    this.note.className = 'gapNote';
    box.replaceChildren(this.svg, this.tip, this.note);
    this.svg.addEventListener('pointermove', e => {
      const b = this.svg.getBoundingClientRect();
      this.at = this.time(e.clientX - b.left);
      this.point();
    });
    this.svg.addEventListener('pointerleave', () => {
      this.at = null;
      this.point();
    });
    this.svg.addEventListener('keydown', e => {
      const d = {ArrowLeft: -1, ArrowRight: 1}[e.key];
      if (!d || !this.points.length) return;
      e.preventDefault();
      this.at = Math.min(this.now, Math.max(this.now - SPAN, (this.at ?? this.now) + d * 0.5));
      this.point();
    });
    this.svg.addEventListener('blur', () => {
      this.at = null;
      this.point();
    });
  }
  get last() {
    return this.points.length ? this.points[this.points.length - 1][0] : -1;
  }
  clear() {
    this.points = [];
  }
  x(s) {
    return PAD.l + (1 - (this.now - s) / SPAN) * (this.w - PAD.l - PAD.r);
  }
  y(mm) {
    return H - PAD.b - (mm / this.top) * (H - PAD.t - PAD.b);
  }
  time(px) {
    return this.now - SPAN + ((px - PAD.l) / (this.w - PAD.l - PAD.r)) * SPAN;
  }

  add(d, zone, lang) {
    if (d.points.length && d.points[0][0] < this.last) this.points = []; // a new scene starts at zero again
    this.points.push(...d.points);
    while (this.points.length && this.points[0][0] < this.last - SPAN - 1) this.points.shift();
    Object.assign(this, {limits: d, zone, lang});
    this.draw();
  }
  draw() {
    const p = this.points,
      d = this.limits;
    this.w = Math.max(200, this.box.clientWidth);
    this.now = Math.max(this.last, 0);
    if (!d) return;
    // Near the zone is what matters, so the scale ends at 15 cm. A line that goes higher leaves the picture; the pointer still shows its value.
    this.top = Math.min(150, Math.max(50, Math.ceil(Math.max(...p.map(v => v[1]), 0) / 50) * 50));
    const s = this.svg;
    s.setAttribute('viewBox', `0 0 ${this.w} ${H}`);
    s.replaceChildren();
    const clip = el('clipPath', {id: 'gapClip'});
    clip.append(
      el('rect', {
        x: PAD.l,
        y: PAD.t - 2,
        width: this.w - PAD.l - PAD.r,
        height: H - PAD.t - PAD.b + 3,
      }),
    );
    s.append(clip);
    for (let v = 0; v <= this.top; v += 50)
      s.append(
        el('line', {
          x1: PAD.l,
          x2: this.w - PAD.r,
          y1: this.y(v),
          y2: this.y(v),
          class: v ? 'grid' : 'base',
        }),
        el('text', {x: PAD.l - 6, y: this.y(v) + 4, class: 'tick', 'text-anchor': 'end'}, v / 10),
      );
    for (const back of [30, 20, 10, 0])
      s.append(
        el(
          'text',
          {
            x: this.x(this.now - back),
            y: H - 4,
            class: 'tick',
            'text-anchor': back === 30 ? 'start' : back ? 'middle' : 'end',
          },
          back ? `\u2212${back} s` : t('now'),
        ),
      );
    s.append(
      el('rect', {
        x: PAD.l,
        width: this.w - PAD.l - PAD.r,
        y: this.y(d.guard),
        height: this.y(0) - this.y(d.guard),
        class: 'guard',
      }),
    );
    s.append(
      el('line', {
        x1: PAD.l,
        x2: this.w - PAD.r,
        y1: this.y(d.limit),
        y2: this.y(d.limit),
        class: 'limit',
      }),
    );
    s.append(
      el(
        'text',
        {x: PAD.l + 4, y: this.y(d.limit) - 5, class: 'name'},
        t('Plans stay above {n} cm', {n: cm(d.limit, this.lang)}),
      ),
    );
    if (p.length > 1)
      s.append(
        el('path', {
          d: 'M' + p.map(v => `${this.x(v[0]).toFixed(1)},${this.y(v[1]).toFixed(1)}`).join('L'),
          class: 'gap',
          'clip-path': 'url(#gapClip)',
        }),
      );
    this.hair = el('g', {class: 'hair'});
    s.append(this.hair);
    s.setAttribute(
      'aria-label',
      `${t('Distance to the {z}, in centimetres', {z: this.zone})}: ${p.length ? cm(p[p.length - 1][1], this.lang) : ''} cm`,
    );
    this.note.textContent =
      d.planned == null
        ? t('The curve moves as soon as the robot does.')
        : d.running
          ? t('Planned: at least {a} cm. Closest so far: {b} cm.', {
              a: cm(d.planned, this.lang),
              b: cm(d.measured, this.lang),
            })
          : t('Last job: planned at least {a} cm, measured {b} cm.', {
              a: cm(d.planned, this.lang),
              b: cm(d.measured, this.lang),
            });
    this.point();
  }
  point() {
    if (!this.hair) return;
    this.hair.replaceChildren();
    const p = this.points;
    if (this.at === null || !p.length || this.at < p[0][0] - 1) {
      this.tip.hidden = true;
      return;
    }
    const v = p.reduce((a, b) => (Math.abs(b[0] - this.at) < Math.abs(a[0] - this.at) ? b : a)),
      x = this.x(v[0]),
      y = Math.max(PAD.t, this.y(v[1]));
    this.hair.append(
      el('line', {x1: x, x2: x, y1: PAD.t, y2: H - PAD.b}),
      el('circle', {cx: x, cy: y, r: 4}),
    );
    const b = document.createElement('b'),
      i = document.createElement('span');
    b.textContent = `${cm(v[1], this.lang)} cm`;
    i.textContent = v[0] >= this.now - 0.2 ? t('now') : `\u2212${(this.now - v[0]).toFixed(1)} s`;
    this.tip.replaceChildren(b, i);
    this.tip.hidden = false;
    const w = this.tip.offsetWidth;
    this.tip.style.left = `${Math.min(this.w - w - 2, Math.max(2, x + (x > this.w - w - 16 ? -w - 10 : 10)))}px`;
    this.tip.style.top = `${Math.min(H - PAD.b - 30, Math.max(0, y - 34))}px`;
  }
}
