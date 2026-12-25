// The 3D view on the page: pointing and clicking, the arm's camera, and coming closer to the work.
import {call} from 'server';
import {names, t} from './i18n.js';
import {$, cap, carried, make, now, ready, say, store, wait} from './page.js';
import {SOUND} from './play.js';
import {Stage} from './stage.js';

// ---- pointing and clicking ----
let act = () => {},
  answer = () => {},
  wanted = null;
export const onClick = (send, show) => {
  act = send;
  answer = show;
};
// The newest point the mouse asks for, once.
export const takeAim = () => {
  const w = wanted;
  wanted = null;
  return w;
};
// A browser that has only just started, or is short of memory, may not give us a 3D picture at once.
async function openStage() {
  for (let i = 0; i < 6; i++) {
    try {
      return new Stage($('stage'), {hover, click, press, aim: p => (wanted = p)});
    } catch (e) {
      if (!i) console.warn('No 3D picture yet, trying again.', e);
      $('stage').querySelector('canvas')?.remove();
      await wait(700);
    }
  }
  $('try3d').onclick = () => location.reload();
  $('no3d').hidden = false;
  return null;
}
export const stage = await openStage();

function hover(h) {
  const tip = $('tip'),
    a = carried(),
    isObj = h && now.info?.objects.includes(h.part);
  let s = null;
  if (h && ready()) {
    if (h.part === 'vessel') s = t('{z:Le}. The robot keeps 1.5 cm away.', {z: now.info.zone});
    else if (h.part === 'arm') s = null;
    else if (a)
      s =
        h.part === 'table'
          ? stage.reachable(h)
            ? t('Put {a:le} here', {a})
            : t('Out of reach')
          : isObj
            ? now.info.stack
              ? t('Put {a:le} on {b:le}', {a, b: h.part})
              : cap(names(h.part))
            : now.info.places[h.part]
              ? t('Put {a:le} here: {b}', {a, b: h.part})
              : null;
    else if (isObj) s = t('{b}. Click to choose it.', {b: h.part});
    else if (h.part === 'tray') s = cap(names(now.info.tray));
  }
  tip.hidden = !s;
  if (s) {
    tip.textContent = cap(s);
    tip.style.left = Math.min(h.px, innerWidth - tip.offsetWidth - 24) + 'px';
    tip.style.top = h.py + 'px';
  }
}
function select(n) {
  now.selected = n;
  if (n) {
    say('', cap(names(n)) + '.', t('Now click where it should go.'));
    SOUND.grab();
  }
}
function click(h) {
  $('tip').hidden = true;
  if (!ready()) return;
  const c = carried(),
    isObj = h && now.info.objects.includes(h.part);
  if (!h || h.part === 'arm') return select(null);
  if (isObj && !now.pose.holding && !(now.info.stack && now.selected && now.selected !== h.part))
    return select(h.part);
  if (!c)
    return h.part === 'vessel'
      ? act({action: 'move', target: 'vessel'})
      : now.info.objects.length && say('', 'Nothing chosen.', 'Click an object first.');
  if (h.part === 'table') act({action: 'pick_and_place', object: c, position_cm: {x: h.x, y: h.y}});
  else act({action: 'pick_and_place', object: c, target: h.part});
}
// The mouse button: over paper it draws, over a key it plays. When it is not used for that, it picks up or puts down.
let pressing = null;
async function press(down, p) {
  if (now.pose?.live !== 'mouse') return;
  wanted = p;
  if (stage) stage.drawing = down;
  if (down) {
    pressing = call('/api/press', {down: true, ...p}).catch(() => ({used: true}));
    return;
  }
  const used = (await pressing)?.used;
  pressing = null;
  if (used) return call('/api/press', {down: false, ...p}).catch(() => {});
  if (used === undefined || now.pose.busy) return;
  try {
    const r = await call('/api/grab', {});
    if (r.decision) answer(r);
  } catch {
    /* the now.pose loop reports lost connections */
  }
}

// ---- the camera on the arm: a small picture that can change places with the big one ----
let eyeOn = store.get('eye') !== '0',
  big = false,
  look = 0;
// "Look around" shows the arm's camera large for a moment.
export const showArmCamera = () => {
  look = performance.now() + 4500;
  big = true;
};
// Back to the normal view, for example after a reset.
export const calm = () => {
  near = null;
  until = 0;
  big = false;
  look = 0;
};
$('eye').onclick = () => {
  look = 0;
  big = !big;
};
$('eyeBtn').onclick = () => {
  eyeOn = !eyeOn;
  big = false;
  store.set('eye', eyeOn ? '1' : '0');
};
// During a scan the small window shows the robot's own picture: outlines mark what it has recognised.
let seeUntil = 0,
  foundAt = -1,
  marksUntil = 0;
// The robot's own picture is only fetched while the window shows it.
export const watching = () => performance.now() < seeUntil;
$('sightBtn').onclick = async () => {
  const on = $('sightBtn').getAttribute('aria-pressed') !== 'true',
    r = await call('/api/sight', {on}).catch(() => null);
  if (r && !r.ok) say('refuse', 'Not now.', r.message);
};
export function sight(s) {
  const v = s.sight,
    key = v.id + now.lang;
  $('sightBtn').hidden = !v.able;
  $('sightBtn').setAttribute('aria-pressed', v.on);
  if (marksUntil && performance.now() > marksUntil) mark([]);
  if (key === foundAt || !now.info || now.info.world !== now.pose?.world) return;
  const fresh = v.id !== parseInt(foundAt);
  foundAt = key;
  const list = v.found;
  if (fresh || marksUntil) mark(list);
  $('seenBox').hidden = !list.length && !v.missing.length;
  const row = (a, b, cls) => {
    const r = make('tr', undefined, cls);
    r.append(make('td', a), make('td', b));
    return r;
  };
  $('seen').replaceChildren(
    ...v.found.map(f =>
      row(
        cap(names(f.name)),
        t('{n} mm off, {m} % match', {n: f.mm.toFixed(1), m: Math.round(f.match * 100)}),
      ),
    ),
    ...v.missing.map(n => row(cap(names(n)), t('Not found'), 'no')),
  );
}
// For a while after a scan every thing it found carries its name and the error the simulator measured.
function mark(list) {
  marksUntil = list.length ? performance.now() + 14000 : 0;
  stage?.setFound(list);
  $('marks').replaceChildren(
    ...list.map(f => {
      const e = make('span', cap(names(f.name)));
      e.append(make('em', f.mm.toFixed(1) + ' mm'));
      e.at = f;
      return e;
    }),
  );
}
export function placeMarks() {
  $('marks').hidden = !marksUntil || !stage || stage.swap;
  if ($('marks').hidden) return;
  const put = [];
  const all = [...$('marks').children]
    .map(e => {
      const [x, y] = stage.screen(e.at.x, e.at.y, 0);
      return {e, x, y, w: e.offsetWidth, h: e.offsetHeight};
    })
    .sort((a, b) => b.y - a.y);
  for (const m of all) {
    // the nearest thing first; a name that would cover another one moves up
    let top = m.y - m.h - 40,
      q;
    while (
      (q = put.find(
        o => Math.abs(o.x - m.x) < (o.w + m.w) / 2 + 6 && Math.abs(o.top - top) < m.h + 4,
      ))
    )
      top = q.top - m.h - 5;
    m.top = top;
    put.push(m);
    m.e.style.transform = `translate(${m.x - m.w / 2}px,${top}px)`;
    m.e.style.setProperty('--line', Math.max(0, m.y - 14 - top - m.h) + 'px');
  }
}
export function eye(p) {
  const has = !!now.info?.camera && !!stage;
  $('eyeBtn').hidden = !has;
  $('eyeBtn').setAttribute('aria-pressed', eyeOn);
  if (p.looking || p.step === 'scan') seeUntil = performance.now() + 2500;
  const seeing = has && performance.now() < seeUntil;
  const on = has && (eyeOn || look || seeing);
  $('eye').hidden = !on;
  if (p.live !== 'off') {
    big = false;
    look = 0;
  }
  if (look && !p.busy && performance.now() > look) {
    look = 0;
    big = false;
  }
  if (look && p.busy) look = performance.now() + 4500;
  if (!stage) return;
  const b = on && $('eyeView').getBoundingClientRect();
  stage.setEye(on ? {x: b.left, y: b.top, w: b.width, h: b.height} : null, big);
  $('viewName').hidden = !stage.swap;
  $('eye').classList.toggle('seeing', seeing && !stage.swap);
  $('vision').hidden = !(seeing && !stage.swap && $('vision').src);
  if (!seeing && $('vision').src) {
    URL.revokeObjectURL($('vision').src);
    $('vision').removeAttribute('src');
  }
  $('eyeName').textContent = t(
    stage.swap
      ? 'Room view'
      : seeing
        ? 'What the robot recognises'
        : now.state?.sight.on
          ? 'The robot works from this camera'
          : 'Arm camera',
  );
  const seen = on ? stage.inView() : [],
    found = now.state?.sight.now || [],
    text =
      seeing && !stage.swap
        ? found.length
          ? cap(found.map(n => names(n)).join(', '))
          : '…'
        : stage.swap
          ? t('Click to swap back')
          : now.info?.objects.length
            ? seen.length
              ? t('In the picture: {l}', {l: seen.map(n => names(n)).join(', ')})
              : t('Nothing to pick up in the picture')
            : t('Click to enlarge');
  if ($('eyeSees').textContent !== text) $('eyeSees').textContent = text;
}

addEventListener('resize', () => now.pose && eye(now.pose));

// ---- the view moves closer while the robot draws, plays, pours or wipes ----
let near = null,
  until = 0;
export function follow(p) {
  const mid = b => [(b[0] + b[1]) / 2, (b[2] + b[3]) / 2],
    k = now.info.keys,
    ink = p.step === 'draw' || p.step === 'write',
    c = ink
      ? mid(now.info.paper)
      : p.step === 'wipe'
        ? mid(now.info.spill)
        : p.step === 'pour'
          ? now.info.glass
          : p.step === 'press' || p.step === 'play'
            ? k.F && Math.hypot(k.drum[0] - p.tcp[0], k.drum[1] - p.tcp[1]) > 0.09
              ? k.F
              : k.drum || k.bell
            : null;
  if (c && p.busy) {
    near = [c[0], c[1], ink ? 0.56 : 0.66];
    until = performance.now() + 3500;
  } else if (p.live !== 'off' || p.stopped || performance.now() > until) near = null;
  stage?.look_at(near);
}
