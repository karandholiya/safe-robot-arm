// Starts the page, connects the controls, and keeps everything up to date with the robot program.
import {call, image} from 'server';
import {coach, coachAgain} from './coach.js';
import {answer, act, hello, jobs, send} from './commands.js';
import {events} from './details.js';
import {names, setLanguage, t} from './i18n.js';
import {LOOK} from './kits.js';
import {byDemo, forget, mission, stars} from './mission.js';
import {$, carried, live, make, now, ready, say, store, wait, wide} from './page.js';
import {SOUND, sound} from './play.js';
import {chat} from './talk.js';
import {calm, eye, follow, onClick, placeMarks, sight, stage, takeAim, watching} from './view.js';

let lastPath = 0,
  wasStopped = false,
  chipKey = '',
  holdTimer = 0,
  camOn = false,
  lastMsg = 0,
  wasHolding = null,
  haltNote = '',
  cheers = null,
  heard = null;

addEventListener('pointerdown', () => sound.wake(), {capture: true});
const showMute = () => $('mute').setAttribute('aria-pressed', sound.muted);
showMute();
$('mute').onclick = () => {
  sound.muted = !sound.muted;
  store.set('muted', sound.muted ? '1' : '0');
  showMute();
};

// ---- stop and resume ----
const halt = () => call('/api/stop', {}).catch(() => {});
$('stop').onclick = halt;
addEventListener('keydown', e => {
  if (e.key === 'Escape') halt();
});
const resume = $('resume'),
  up = () => {
    if (holdTimer) {
      clearTimeout(holdTimer);
      holdTimer = 0;
      resume.classList.remove('held');
      haltNote = 'Keep holding until the button is full.';
    }
  };
const down = () => {
  if (resume.disabled || holdTimer) return;
  resume.classList.add('held');
  holdTimer = setTimeout(async () => {
    holdTimer = 0;
    resume.classList.remove('held');
    const r = await call('/api/resume', {confirm: 'RESUME'}).catch(() => null);
    if (r && !r.ok) haltNote = r.message;
  }, 1100);
};
resume.onpointerdown = down;
resume.onpointerup = resume.onpointerleave = resume.onpointercancel = resume.onblur = up;
resume.onkeydown = e => {
  if ((e.key === ' ' || e.key === 'Enter') && !e.repeat) {
    e.preventDefault();
    down();
  }
};
resume.onkeyup = up;

// ---- controls ----
$('form').onsubmit = e => {
  e.preventDefault();
  const s = $('text').value.trim();
  if (!s || !now.pose || now.pose.stopped) return;
  $('text').value = '';
  now.sending ? call('/api/command', {text: s}).catch(() => {}) : send(s);
}; // stop words and questions never wait behind another command
$('mic').onclick = () => call('/api/voice', {on: $('mic').getAttribute('aria-pressed') !== 'true'});
$('shapes').onchange = e => stage?.measured(e.target.checked);
$('palm').onchange = e => call('/api/camera', {on: e.target.checked});
// A new start: the same scene again, or another one.
async function fresh(fn) {
  calm();
  forget();
  $('win').hidden = true;
  now.selected = null;
  await fn();
  now.shown = undefined;
  hello();
}
$('reset').onclick = $('again').onclick = () => fresh(() => call('/api/reset', {}));
$('viewBtn').onclick = () => {
  calm();
  stage?.view();
};
$('demo').onclick = () =>
  fresh(async () => {
    await call('/api/reset', {});
    await call('/api/demo', {});
  });
async function open(key) {
  if (now.switching) return;
  now.switching = true;
  try {
    await fresh(() => call('/api/world', {key}));
  } finally {
    now.switching = false;
  }
}
$('next').onclick = () => {
  const w = now.state.worlds;
  open(w[(w.findIndex(x => x.key === now.state.world.key) + 1) % w.length].key);
};
for (const b of $('modes').children)
  b.onclick = async () => {
    const m = b.dataset.m,
      wasHand = now.pose?.live === 'hand';
    now.selected = null;
    const r = await call('/api/live', {mode: m});
    if (!r.ok) return say('refuse', 'Not now.', r.message);
    if (wasHand && m !== 'hand') call('/api/camera', {on: false});
    introduce(m);
  };
function introduce(m) {
  say(
    '',
    {off: 'Ready.', hand: 'Your hand is in control.', mouse: 'You have control.'}[m],
    {
      off: 'Type, speak, or click an object.',
      hand: 'Follow the instructions below.',
      mouse: 'Move over the table. The robot follows and keeps out of the red zone.',
    }[m],
  );
}
$('lang').onchange = e => {
  store.set('lang', e.target.value);
  call('/api/lang', {lang: e.target.value});
};

// ---- live data: every loop retries for ever, so the page always recovers ----
const STEP = {
  open: 'Opening gripper',
  close: 'Gripping',
  release: 'Letting go',
  lower: 'Lowering',
  lift: 'Lifting',
  retreat: 'Moving away',
  draw: 'Drawing',
  write: 'Writing',
  play: 'Playing',
  press: 'Pressing',
  'close hand': 'Making a fist',
  pour: 'Pouring',
  wipe: 'Wiping',
  look: 'Looking',
  wave: 'Waving',
  dance: 'Dancing',
  scan: 'Scanning the table',
};
// A mistake in one part of the page must not stop the rest, but it must not stay hidden either.
const reported = new Set();
function report(e) {
  if (reported.has(e.message)) return;
  reported.add(e.message);
  console.error(e);
}
async function poseLoop() {
  let misses = 0;
  for (;;) {
    try {
      const k = stage?.paper,
        p = await call(`/api/pose?paper=${k?.id || 0}&ink=${k?.n || 0}&note=${heard ?? 1e6}`);
      misses = 0;
      if (!now.info || p.world !== now.info.world || p.bodies.length !== now.info.bodies.length) {
        const s = await call('/api/scene');
        $('loading').hidden = false;
        now.info = null;
        await stage?.open(s);
        now.info = s;
        heard = null;
        if (now.pose && !now.sending) {
          now.shown = undefined;
          hello();
        }
        $('loading').hidden = true;
        document.documentElement.style.setProperty('--a', (LOOK[s.key] || LOOK.lab).accent);
        lastPath = p.path;
        continue;
      }
      now.pose = p;
      stage?.push(p);
      if (p.note !== undefined) {
        if (heard !== null) for (const n of p.notes) sound.key(n.key, stage ? stage.heard(n) : 0);
        heard = p.note;
      }
      if (p.path !== lastPath) {
        lastPath = p.path;
        stage?.setPath(await call('/api/path'));
      }
      try {
        status();
      } catch (e) {
        report(e);
      }
    } catch (e) {
      if (++misses === 8) {
        console.error(e);
        now.info = null;
        $('now').dataset.s = 'stop';
        $('now').lastElementChild.textContent = t('Not connected. Trying again.');
      }
      await wait(200);
    }
    await wait(document.hidden ? 250 : 28);
  }
}
async function aimLoop() {
  for (;;) {
    const aim = live() && now.pose.live === 'mouse' && takeAim();
    if (aim) await call('/api/aim', aim).catch(() => {});
    await wait(30);
  }
}
// ---- what the newest pose means for the page ----
function status() {
  const p = now.pose;
  statusLine(p);
  if (p.holding !== wasHolding) {
    SOUND[p.holding ? 'grab' : 'drop']();
    wasHolding = p.holding;
  }
  const mode = p.demo ? 'off' : p.mode,
    byHand = p.sign != null; // the webcam is on: a thumbs up is the way back
  stopScreen(p, mode, byHand);
  $('winSign').hidden = !(byHand && mode === 'hand');
  $('next').style.setProperty('--p', $('win').hidden ? 0 : p.sign || 0);
  if (cheers !== null && p.cheers > cheers && !$('win').hidden && !p.stopped) $('next').click();
  cheers = p.cheers;
  buttons(p, mode);
  coach(p);
  eye(p);
  follow(p);
  placeMarks();
  hint(p);
  $('pip').classList.toggle('on', p.palm);
  $('pip').classList.toggle('seen', p.hand && p.live === 'hand' && !p.palm);
  $('pip').classList.toggle('up', p.thumb);
}

function statusLine(p) {
  const z = now.info.zone,
    a = p.holding;
  let kind = 'ready',
    text;
  if (p.stopped) [kind, text] = ['stop', t('Stopped')];
  else if (p.thinking) [kind, text] = ['think', t('Understanding')];
  else if (p.busy) {
    const s = t(STEP[p.step] || 'Moving');
    [kind, text] = ['busy', t('{s}, {n} cm from {z:le}', {s, n: p.vessel_cm.toFixed(1), z})];
  } else if (live()) {
    kind = 'live';
    if (p.live === 'hand' && !p.hand) text = t('Looking for your hand');
    else if (p.blocked) text = t('Held back by {z:le}', {z});
    else if (a && innerWidth > 1480) text = t('Following you with {a:le}', {a});
    else text = t('Following you');
  } else if (a) text = t('Holding {a:le}', {a});
  else text = t(now.state?.model === 'loading' ? 'Ready. The language model is loading.' : 'Ready');
  $('now').dataset.s = kind;
  $('now').lastElementChild.textContent = text;
}

const STOPPED_BY = {
  'open palm': 'Stopped by your palm',
  voice: 'Stopped by your voice',
  camera: 'Stopped: camera lost',
  'runtime guard': 'Stopped: too close',
};
function stopScreen(p, mode, byHand) {
  document.body.classList.toggle('stopped', p.stopped);
  $('halt').hidden = !p.stopped;
  $('halt').classList.toggle('byhand', byHand);
  $('halt').classList.toggle('wait', p.palm);
  $('sign').hidden = !byHand;
  $('sign').classList.toggle('up', p.thumb);
  $('sign').style.setProperty('--p', p.sign || 0);
  resume.disabled = p.palm;
  if (p.stopped && !holdTimer) {
    if (p.palm || !wasStopped) haltNote = '';
    $('haltTitle').textContent = t(STOPPED_BY[p.stop_source] || 'Stopped');
    const goOn = byHand
      ? 'Hold a thumbs up to go on.'
      : 'The motion is cancelled. Hold the button for one second to continue.';
    $('haltText').textContent = t(p.palm ? 'Lower your hand first.' : haltNote || goOn);
  }
  if (p.stopped !== wasStopped) {
    wasStopped = p.stopped;
    if (p.stopped) {
      SOUND.stop();
      $('win').hidden = true;
    } else {
      SOUND.goal();
      if (mode === 'off') say('', 'Ready again.', 'Give a new command.');
      else introduce(mode);
    }
  }
  const hold = mode === 'hand' ? 'Hold to resume hand control' : 'Hold to resume';
  $('resume').lastElementChild.textContent = t(byHand ? 'Or hold here' : hold);
}

function buttons(p, mode) {
  for (const b of $('modes').children) {
    b.setAttribute('aria-selected', b.dataset.m === mode);
    b.disabled = p.stopped;
  }
  for (const e of document.querySelectorAll('[data-for]')) e.hidden = e.dataset.for !== mode;
  const ok = ready(),
    busy = 'The robot is moving. You can still ask or say stop.',
    free = 'Tell the robot what to do, or ask it something';
  $('send').disabled = $('text').disabled = p.stopped;
  $('text').placeholder = t(p.stopped ? 'Resume first' : p.busy ? busy : free);
  for (const b of $('chips').children) b.disabled = !ok && !b.dataset.ask;
  $('demo').disabled = p.stopped || p.demo || p.busy;
  $('demo').textContent = t(p.demo ? 'Demo running' : 'Watch demo');
  const top = $('dock').getBoundingClientRect().top;
  $('side').style.bottom = innerWidth >= 1240 ? '14px' : innerHeight - top + 8 + 'px'; // never over the Stop button
  if (!stage) return;
  stage.mode = ok ? carried() : null;
  stage.setPilot(mode !== 'off');
  stage.setInset(
    innerWidth > 860 ? 70 : innerWidth > 640 ? head : head + 76,
    innerHeight - top + 6,
    innerWidth > 1100 ? 60 : 90,
  );
}
// Everything below the top bar moves down when it needs more lines, on a phone or in another language.
let head = 108;
new ResizeObserver(() => {
  head = Math.round($('top').getBoundingClientRect().bottom);
  document.documentElement.style.setProperty('--head', head + 'px');
}).observe($('top'));

// The label on the table: what a click or a pinch would do here.
function hint(p) {
  const pen = now.info.pens.includes(p.holding),
    byMouse = p.live === 'mouse',
    draw = p.hint === 'draw',
    handReady = p.hand && !p.thumb && (p.pinched || !p.holding || pen),
    drawing = draw && (p.pinched || stage?.drawing),
    useful = stage && live() && !p.stopped && p.hint && p.aim && (byMouse || handReady) && !drawing;
  $('hint').hidden = !useful;
  if (!useful) return;
  const verb = byMouse
    ? draw
      ? 'Hold the button'
      : 'Click'
    : draw || !p.holding || pen
      ? 'Pinch'
      : 'Open your fingers';
  $('hint').textContent = `${t(verb)}: ${p.hint_text}`;
  // Never on top of the place itself, and never under the camera picture.
  const [a, b, c, d] = now.info.tray_box,
    [ax, ay] = p.aim,
    overTray = p.holding && ax > a && ax < b && ay > c && ay < d,
    [x, y] = overTray ? stage.screen(b + 0.02, (c + d) / 2, 0) : stage.screen(ax + 0.045, ay, 0),
    w = $('hint').offsetWidth,
    right = (wide() ? $('pip').getBoundingClientRect().left : innerWidth) - w - 10;
  $('hint').style.transform = `translate(${Math.max(8, Math.min(right, x - w / 2))}px,${y + 10}px)`;
}

function language(s) {
  const mine = store.get('lang');
  if (!now.lang && mine && mine !== s.lang && s.langs[mine]) call('/api/lang', {lang: mine});
  if (s.lang === now.lang && names.world === s.world.key) return;
  const changed = now.lang && now.lang !== s.lang;
  now.lang = s.lang;
  names.world = s.world.key;
  setLanguage(s.lang, s.names);
  if (!$('lang').children.length)
    $('lang').replaceChildren(
      ...Object.entries(s.langs).map(([k, n]) => {
        const o = make('option', n);
        o.value = k;
        return o;
      }),
    );
  $('lang').value = s.lang;
  stage?.write();
  coachAgain();
  $('worlds').dataset.k = '';
  if (changed) {
    now.shown = undefined;
    hello();
  }
}
// ---- everything slower, five times a second ----
async function stateLoop() {
  for (;;) {
    try {
      const s = (now.state = await call('/api/state'));
      language(s);
      if (now.pose?.demo) byDemo(true);
      else if (s.mission.seconds === 0) byDemo(false);
      if (!now.switching && now.info) {
        if (!now.sending) newestAnswer(s.last);
        jobs(s.jobs);
        mission(s);
        sight(s);
      }
      message(s.message);
      chat(s);
      sceneTabs(s);
      suggestions(s);
      microphone(s.voice);
      webcam(s.camera);
      events(s.log);
    } catch (e) {
      const offline =
        (e instanceof TypeError && /fetch/i.test(e.message)) || /^\d+$/.test(e.message);
      if (!offline) console.error(e);
      await wait(500);
    }
    await wait(200);
  }
}

function newestAnswer(last) {
  if (last) answer(last, now.shown === undefined && !now.pose?.busy);
  else if (now.shown === undefined) {
    now.shown = null;
    hello();
  }
}

function message(m) {
  if (!m) return void (lastMsg = 1);
  if (m.at === lastMsg) return;
  if (lastMsg) {
    const bad = m.kind === 'failed';
    say(bad ? 'refuse' : 'ask', bad ? 'That did not work.' : 'Not yet.', m.text);
    if (bad) SOUND.refuse();
  }
  lastMsg = m.at;
}

function sceneTabs(s) {
  const key = s.world.key + now.lang;
  if ($('worlds').dataset.k === key) return;
  $('worlds').dataset.k = key;
  $('worlds').replaceChildren(
    ...s.worlds.map(w => {
      const b = make('button', w.short),
        n = stars(w.key),
        e = make('em', '★'.repeat(n));
      b.type = 'button';
      b.title = w.title;
      e.setAttribute('aria-label', n ? t('{n} of 3 stars', {n}) : '');
      b.append(e);
      b.setAttribute('aria-current', w.key === s.world.key);
      b.onclick = () => w.key !== now.state.world.key && open(w.key);
      return b;
    }),
  );
  // The open scene in the middle, when there is no room for all of them.
  const here = $('worlds').querySelector('[aria-current=true]');
  if (here)
    $('worlds').scrollLeft =
      here.offsetLeft - $('worlds').offsetLeft - ($('worlds').clientWidth - here.offsetWidth) / 2;
}

function suggestions({suggest, ask = []}) {
  const key = suggest.join('|') + '#' + ask.join('|');
  if (key === chipKey) return;
  chipKey = key;
  const chip = (text, question) => {
    const b = make('button', text, question ? 'ask' : '');
    b.type = 'button';
    if (question) b.dataset.ask = 1; // a question is welcome at any time
    b.onclick = () => send(text);
    return b;
  };
  $('chips').replaceChildren(...suggest.map(x => chip(x)), ...ask.map(x => chip(x, true)));
}

function microphone(v) {
  const on = v.status === 'listening' || v.status === 'starting';
  let title = t('Voice commands');
  if (!v.available) title = t('The speech model is not installed');
  else if (v.status.startsWith('fault')) title = `${t('Microphone problem')}: ${v.status}`;
  else if (v.status === 'starting') title = t('Loading the speech model');
  else if (on) title = t('Listening. Click to turn off.');
  $('mic').setAttribute('aria-pressed', on);
  $('mic').disabled = !v.available;
  $('mic').style.setProperty('--lv', on ? Math.min(12, 2 + v.level * 260) : 0);
  $('mic').title = title;
}

function webcam(c) {
  camOn = c.status !== 'off';
  $('palm').checked = camOn;
  $('palm').disabled = !c.available;
  $('pip').hidden = !camOn;
  $('camText').textContent = t(sees(c, now.pose || {}));
}
function sees(c, p) {
  if (c.palm) return 'Stop sign seen';
  if (p.thumb) return 'Thumbs up seen';
  if (c.status === 'starting') return 'Starting camera';
  if (c.status !== 'watching') return c.status;
  if (p.stopped) return 'Hold a thumbs up to go on.';
  if (p.live !== 'hand') return 'Open palm stops the robot';
  if (!p.hand) return 'No hand in the picture';
  return p.pinched ? 'Pinched' : 'Following your hand';
}

// Pictures: what the robot recognises during a scan, and your webcam.
function show(img, url) {
  if (!url) return;
  const old = img.src;
  img.src = url;
  if (old.startsWith('blob:')) URL.revokeObjectURL(old);
}
async function visionLoop() {
  for (;;) {
    if (watching() && !document.hidden)
      await image('/api/eye.jpg').then(
        u => show($('vision'), u),
        () => wait(500),
      );
    await wait(150);
  }
}
async function cameraLoop() {
  for (;;) {
    if (camOn && !document.hidden)
      await image('/api/camera.jpg').then(
        u => show($('cam'), u),
        () => wait(500),
      );
    await wait(camOn ? 60 : 300);
  }
}
if (location.hash === '#debug') window.stage = stage;
onClick(act, answer);
poseLoop();
stateLoop();
aimLoop();
cameraLoop();
visionLoop();
