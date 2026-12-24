import {Stage} from './stage.js';
import {LOOK} from './kits.js';

const $ = id => document.getElementById(id), wait = ms => new Promise(r => setTimeout(r, ms)), cap = s => s[0].toUpperCase() + s.slice(1);
const call = async (u, b) => { const r = await fetch(u, b === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(b)}); if (!r.ok) throw Error(r.status); return r.json(); };
const store = {get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private window */ } }};
const VERDICT = {execute: 'Approved.', ask: 'I need more detail.', refuse: 'Refused.'}, CHECKS = ['Action allowed', 'Matches your words', 'Object and place', 'Workspace', 'Whole path'];
const ICON = {y: '<svg viewBox="0 0 24 24"><path d="M4 12.500l5.500 5.500L20 6.500"/></svg>', n: '<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>', s: '<svg viewBox="0 0 24 24"><path d="M6 12h12"/></svg>'};
let pose = null, info = null, state = null, sending = false, shown, selected = null, lastPath = 0, wasStopped = false, chipKey = '', holdTimer = 0, camOn = false, lastMsg = 0, wasDone = null, wasHolding = null, wanted = null, switching = false, liveMode = 'off';

// ---- sound: short tones made in the browser ----
let audio = null, muted = store.get('muted') === '1';
function tone(...notes) { if (muted || !audio) return; notes.forEach(([f, at, len = 0.12, type = 'sine', vol = 0.07]) => { const o = audio.createOscillator(), g = audio.createGain(), t = audio.currentTime + at; o.type = type; o.frequency.value = f; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol, t + 0.01); g.gain.exponentialRampToValueAtTime(0.0001, t + len); o.connect(g).connect(audio.destination); o.start(t); o.stop(t + len + 0.02); }); }
addEventListener('pointerdown', () => { audio ??= new AudioContext(); audio.resume(); }, {capture: true});
const SOUND = {execute: () => tone([660, 0], [880, 0.08]), ask: () => tone([520, 0, 0.16]), refuse: () => tone([220, 0, 0.16, 'square', 0.03], [165, 0.13, 0.22, 'square', 0.03]), grab: () => tone([430, 0, 0.07, 'triangle']), drop: () => tone([300, 0, 0.09, 'triangle']), goal: () => tone([784, 0], [1047, 0.09, 0.2]), win: () => tone([523, 0], [659, 0.11], [784, 0.22], [1047, 0.33, 0.45]), stop: () => tone([180, 0, 0.3, 'sawtooth', 0.04])};
const showMute = () => $('mute').setAttribute('aria-pressed', muted); showMute(); $('mute').onclick = () => { muted = !muted; store.set('muted', muted ? '1' : '0'); showMute(); };

// ---- 3D view ----
const stage = (() => { try { return new Stage($('stage'), {hover, click, aim: p => { wanted = p; }, grab}); } catch (e) { console.error(e); say('refuse', 'No 3D graphics.', 'This browser cannot show the robot.'); return null; } })();
const live = () => pose && pose.live !== 'off', ready = () => pose && !pose.stopped && !pose.busy && !pose.thinking && !sending && !live() && !switching, carried = () => pose?.holding || selected;
function hover(h) {
  const tip = $('tip'), c = carried(), isObj = h && info?.objects.includes(h.part); let t = null;
  if (h && ready()) {
    if (h.part === 'vessel') t = `${cap(info.zone)}. The robot keeps 1.5 cm away.`; else if (h.part === 'arm') t = null;
    else if (c) t = h.part === 'table' ? stage.reachable(h) ? `Put the ${c} here` : 'Out of reach' : isObj ? info.stack ? `Put the ${c} on the ${h.part}` : cap(h.part) : `Put the ${c} ${info.places[h.part] || 'here'}`;
    else if (isObj) t = `${cap(h.part)}. Click to choose it.`; else if (h.part === 'tray') t = cap(info.tray);
  }
  tip.hidden = !t; if (t) { tip.textContent = t; tip.style.left = Math.min(h.px, innerWidth - tip.offsetWidth - 24) + 'px'; tip.style.top = h.py + 'px'; }
}
function select(n) { selected = n; if (n) { say('', cap(n) + '.', `Now click where the ${n} should go.`); SOUND.grab(); } }
function click(h) {
  $('tip').hidden = true; if (!ready()) return; const c = carried(), isObj = h && info.objects.includes(h.part);
  if (!h || h.part === 'arm') return select(null);
  if (isObj && !pose.holding && !(info.stack && selected && selected !== h.part)) return select(h.part);
  if (!c) return h.part === 'vessel' ? act({action: 'move', target: 'vessel'}) : say('', 'Nothing chosen.', 'Click an object first.');
  if (h.part === 'table') act({action: 'pick_and_place', object: c, position_cm: {x: h.x, y: h.y}}); else act({action: 'pick_and_place', object: c, target: h.part});
}
async function grab() { if (pose?.live !== 'mouse' || pose.busy) return; try { const r = await call('/api/grab', {}); if (r.decision) answer(r); } catch { /* the pose loop reports lost connections */ } }

// ---- commands and answers ----
function say(kind, head, text, said = '') { $('said').textContent = said; $('kind').className = kind; $('kind').textContent = head; $('reason').textContent = text; }
async function run(said, request) {
  if (sending) return; sending = true; selected = null; say('think', 'Understanding…', '', said && `“${said}”`);
  try { answer(await request()); } catch { say('refuse', 'Not sent.', 'Check that the robot program is running, then try again.'); } finally { sending = false; }
}
const send = t => t && run(t, () => call('/api/command', {text: t})), act = c => run('', () => call('/api/act', c));
function answer(d, quiet) {
  if (!d || d.at === shown) return; shown = d.at; const stop = d.source === 'stop words';
  say(stop ? 'refuse' : d.decision, stop ? 'Stopped.' : VERDICT[d.decision], stop ? '' : d.reason, `“${d.text}”${d.via === 'spoken' ? ' (heard)' : d.via === 'demo' ? ' (demo)' : ''}`); if (!quiet) SOUND[stop ? 'stop' : d.decision]?.();
  const seen = Object.fromEntries(d.checks.map(c => [c.name, c])), rows = d.checks.some(c => CHECKS.includes(c.name)) ? CHECKS.map(n => seen[n] || {name: n, skip: true}) : [];
  $('checks').replaceChildren(...rows.map(c => { const li = document.createElement('li'); li.className = c.skip ? 'skip' : c.ok ? 'y' : 'n'; li.innerHTML = c.skip ? ICON.s : c.ok ? ICON.y : ICON.n; const t = document.createElement('div'), b = document.createElement('b'), s = document.createElement('span'); b.textContent = c.name; s.textContent = c.skip ? 'Not reached' : c.ok ? c.detail : 'This is where it was stopped'; t.append(b, s); li.append(t); return li; }));
  $('json').textContent = `${JSON.stringify(d.command, null, 1)}\n\nFrom: ${d.source}${d.parse_ms >= 1 ? `, ${(d.parse_ms / 1000).toFixed(1)} s` : ''}\nSafety check: ${Math.round(d.check_ms)} ms${d.note ? '\n' + d.note : ''}`;
  if (d.decision === 'refuse' && /zone|wall|cable/i.test(d.reason)) stage?.warn();
}
const hello = () => { $('checks').replaceChildren(); $('json').textContent = 'No command yet.'; say('', 'Ready.', live() ? '' : 'Click an object, type, or use your hand.'); };

// ---- stop and resume ----
const halt = () => call('/api/stop', {}).catch(() => {}); $('stop').onclick = halt;
addEventListener('keydown', e => { if (e.key === 'Escape') halt(); });
const resume = $('resume'), up = () => { if (holdTimer) { clearTimeout(holdTimer); holdTimer = 0; resume.classList.remove('held'); $('haltText').textContent = 'Keep holding until the button is full.'; } };
const down = () => { if (resume.disabled || holdTimer) return; resume.classList.add('held'); holdTimer = setTimeout(async () => { holdTimer = 0; resume.classList.remove('held'); const r = await call('/api/resume', {confirm: 'RESUME'}).catch(() => null); if (r && !r.ok) $('haltText').textContent = r.message; else if (r && liveMode !== 'off') { const back = await call('/api/live', {mode: liveMode}).catch(() => null); if (back?.ok) introduce(liveMode); } }, 1100); };
resume.onpointerdown = down; resume.onpointerup = resume.onpointerleave = resume.onpointercancel = resume.onblur = up;
resume.onkeydown = e => { if ((e.key === ' ' || e.key === 'Enter') && !e.repeat) { e.preventDefault(); down(); } }; resume.onkeyup = up;

// ---- controls ----
$('form').onsubmit = e => { e.preventDefault(); const t = $('text').value.trim(); if (!t || !(ready() || /stop|halt/i.test(t))) return; $('text').value = ''; send(t); };
$('mic').onclick = () => call('/api/voice', {on: $('mic').getAttribute('aria-pressed') !== 'true'}); $('shapes').onchange = e => stage?.measured(e.target.checked); $('palm').onchange = e => call('/api/camera', {on: e.target.checked});
async function fresh(fn) { $('win').hidden = true; selected = null; wasDone = null; await fn(); shown = undefined; hello(); }
$('reset').onclick = $('again').onclick = () => fresh(() => call('/api/reset', {})); $('viewBtn').onclick = () => stage?.view(); $('demo').onclick = () => fresh(async () => { await call('/api/reset', {}); await call('/api/demo', {}); });
async function open(key) { if (switching) return; liveMode = 'off'; switching = true; try { await fresh(() => call('/api/world', {key})); } finally { switching = false; } }
$('next').onclick = () => { const w = state.worlds; open(w[(w.findIndex(x => x.key === state.world.key) + 1) % w.length].key); };
for (const b of $('modes').children) b.onclick = async () => { const m = b.dataset.m, wasHand = pose?.live === 'hand'; selected = null; liveMode = m; const r = await call('/api/live', {mode: m}); if (!r.ok) return say('refuse', 'Not now.', r.message); if (wasHand && m !== 'hand') call('/api/camera', {on: false}); introduce(m); };
function introduce(m) { say('', {off: 'Ready.', hand: 'Your hand is in control.', mouse: 'You have control.'}[m], {off: 'Type, speak, or click an object.', hand: 'Follow the instructions below.', mouse: 'Move over the table. The robot follows and keeps out of the red zone.'}[m]); }
// ---- hand control explains itself: one instruction at a time, and a first practice ----
const STEPS = ['Show hand', 'Move', 'Pinch', 'Let go', 'Stop'];
let practice = store.get('taught') === '1' ? 9 : 0, coachKey = '', praise = false;
$('cBtn').onclick = () => { practice = practice < 5 ? 9 : 0; store.set('taught', practice === 9 ? '1' : '0'); };
function coach(p) {
  const on = p.live === 'hand'; if (document.body.classList.toggle('byhand', on) !== ($('pip').parentNode === $('coach'))) on ? $('coach').prepend($('pip')) : $('tip').before($('pip'));
  if (p.live !== 'hand') { if (practice === 4 && p.stopped && liveMode === 'hand' && p.stop_source === 'open palm') { practice = 9; store.set('taught', '1'); SOUND.win(); praise = true; } if (praise) { praise = p.stopped; $('haltTitle').textContent = 'Practice complete. That is how you stop.'; } return; }
  const obj = p.hint?.startsWith('grab') ? p.hint.slice(5) : '';
  if (practice === 0 && p.hand) step(); else if (practice === 1 && obj) step(); else if (practice === 2 && p.holding) step(); else if (practice === 3 && !p.holding && !p.busy) step();
  const [pic, head, text] = !p.hand && !p.busy ? ['🤏', 'Show one hand to the camera', 'Hold it inside the white box in the camera picture.']
    : p.busy ? ['⏳', p.holding || /close|lower|open/.test(p.step) ? 'The robot is working' : 'The robot is moving', 'Relax your hand and wait. It will follow you again in a moment.']
    : practice === 4 ? ['🖐️', 'Last one: spread your hand wide', 'All five fingers apart. This stops the robot at any time.']
    : p.holding ? /down here/.test(p.hint) ? ['🤏', `Carry the ${p.holding} to its place`, 'Keep pinching and move your hand. The label on the table shows where it will go.'] : ['👐', `Open your fingers to ${p.hint}`, 'Just let go of the pinch.']
    : obj ? ['👌', `Pinch to grab ${obj}`, 'Touch your thumb with your first finger and hold for a moment.']
    : ['✋', 'Move your hand to an object', 'Left and right moves sideways. Down brings the robot towards you.'].map((s, i) => i ? s : '🤏');
  const key = pic + head + practice; if (key === coachKey) return; coachKey = key; $('cPic').textContent = pic; $('cHead').textContent = head; $('cText').textContent = text;
  $('cSteps').hidden = practice > 4; $('cSteps').replaceChildren(...STEPS.map((s, i) => { const li = document.createElement('li'); li.textContent = s; li.className = i < practice ? 'ok' : i === practice ? 'at' : ''; return li; })); $('cBtn').textContent = practice > 4 ? 'Practise' : 'Skip practice';
}
function step() { practice++; SOUND.goal(); }
const side = on => { $('side').hidden = !on; $('whyBtn').setAttribute('aria-expanded', on); }; $('whyBtn').onclick = () => side($('side').hidden); $('closeSide').onclick = () => side(false);

// ---- live data: every loop retries for ever, so the page always recovers ----
const STEP = {open: 'Opening gripper', close: 'Gripping', release: 'Letting go', lower: 'Lowering', lift: 'Lifting', retreat: 'Moving away'};
async function poseLoop() {
  let misses = 0;
  for (;;) {
    try {
      const p = await call('/api/pose'); misses = 0;
      if (!info || p.world !== info.world || p.bodies.length !== info.bodies.length) { const s = await call('/api/scene'); $('loading').hidden = false; info = null; await stage?.open(s); info = s; $('loading').hidden = true; document.documentElement.style.setProperty('--a', LOOK[s.key].accent); lastPath = p.path; continue; }
      pose = p; stage?.push(p); if (p.path !== lastPath) { lastPath = p.path; stage?.setPath(await call('/api/path')); } status();
    } catch (e) { if (++misses === 8) { info = null; $('now').dataset.s = 'stop'; $('now').lastElementChild.textContent = 'Not connected. Trying again.'; } await wait(200); }
    await wait(document.hidden ? 250 : 28);
  }
}
async function aimLoop() { for (;;) { if (wanted && pose?.live === 'mouse') { const w = wanted; wanted = null; await call('/api/aim', w).catch(() => {}); } await wait(30); } }
function status() {
  const p = pose, L = live(), s = p.stopped ? 'stop' : p.thinking ? 'think' : p.busy ? 'busy' : L ? 'live' : 'ready'; $('now').dataset.s = s;
  $('now').lastElementChild.textContent = s === 'stop' ? 'Stopped' : s === 'think' ? 'Understanding' : s === 'busy' ? `${STEP[p.step] || 'Moving'}, ${p.vessel_cm.toFixed(1)} cm from the ${info.zone}` : L ? p.live === 'hand' && !p.hand ? 'Looking for your hand' : p.blocked ? `Held back by the ${info.zone}` : p.holding ? `Following you with the ${p.holding}` : 'Following you' : p.holding ? `Holding the ${p.holding}` : 'Ready';
  if (p.holding !== wasHolding) { SOUND[p.holding ? 'grab' : 'drop'](); wasHolding = p.holding; }
  document.body.classList.toggle('stopped', p.stopped); $('halt').hidden = !p.stopped; resume.disabled = p.palm;
  if (p.stopped && !holdTimer) { $('haltTitle').textContent = {'open palm': 'Stopped by your palm', voice: 'Stopped by your voice', camera: 'Stopped: camera lost', 'runtime guard': 'Stopped: too close'}[p.stop_source] || 'Stopped';
    if (p.palm) $('haltText').textContent = 'Lower your hand first.'; else if (!wasStopped || $('haltText').textContent === 'Lower your hand first.') $('haltText').textContent = 'The motion is cancelled. Hold the button for one second to continue.'; }
  if (p.stopped !== wasStopped) { wasStopped = p.stopped; if (p.stopped) { SOUND.stop(); $('win').hidden = true; } else say('', 'Ready again.', 'Give a new command.'); $('resume').lastElementChild.textContent = p.stopped && liveMode === 'hand' ? 'Hold to resume hand control' : 'Hold to resume'; }
  for (const b of $('modes').children) { b.setAttribute('aria-selected', b.dataset.m === p.live); b.disabled = p.stopped; } for (const e of document.querySelectorAll('[data-for]')) e.hidden = e.dataset.for !== p.live;
  const ok = ready(); $('send').disabled = !ok; $('text').disabled = p.stopped; $('text').placeholder = p.stopped ? 'Resume first' : p.busy ? 'The robot is moving' : 'Tell the robot what to do'; for (const b of $('chips').children) b.disabled = !ok;
  $('demo').disabled = p.stopped || p.demo || p.busy; $('demo').textContent = p.demo ? 'Demo running' : 'Watch demo';
  $('side').style.bottom = innerHeight - $('dock').getBoundingClientRect().top + 8 + 'px';      // never over the Stop button
  if (stage) { stage.mode = ok ? carried() : null; stage.setPilot(L); const top = innerWidth > 860 ? 70 : 108; stage.setInset(top, innerHeight - $('dock').getBoundingClientRect().top + 6, innerWidth > 1100 ? 120 : 90); }
  coach(p);
  const showHint = L && !p.stopped && p.hint && p.aim && stage && (p.live === 'mouse' || p.hand); $('hint').hidden = !showHint;
  if (showHint) { $('hint').textContent = `${p.live === 'mouse' ? 'Click' : p.holding ? 'Open your fingers' : 'Pinch'} to ${p.hint}`; const [x, y] = stage.screen(p.aim[0], p.aim[1], 0.02), w = $('hint').offsetWidth; $('hint').style.transform = `translate(${Math.max(8, Math.min(innerWidth - w - 8, x - w / 2))}px,${y + 26}px)`; }
  $('pip').classList.toggle('on', p.palm); $('pip').classList.toggle('seen', p.hand && p.live === 'hand' && !p.palm);
}
const STAR = '<svg viewBox="0 0 24 24"><path d="M12 2.800l2.800 5.900 6.400.8-4.700 4.500 1.200 6.400L12 17.300l-5.700 3.100 1.200-6.400L2.800 9.500l6.400-.8z"/></svg>', stars = k => +store.get('stars-' + k) || 0;
const time = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
function mission(s) {
  const m = s.mission, key = 'best-' + s.world.key; $('mTitle').textContent = s.world.title; $('mBrief').textContent = s.world.brief; $('clock').textContent = `${time(m.seconds)} / ${time(m.par)}`; $('clock').title = 'Your time, and the time for a star';
  const done = m.goals.map(g => g.done), sig = done.join(); if ($('goals').children.length !== done.length || $('goals').dataset.k !== s.world.key) { $('goals').dataset.k = s.world.key; $('goals').replaceChildren(...m.goals.map(g => { const li = document.createElement('li'); li.append(document.createElement('i'), g.text); return li; })); }
  [...$('goals').children].forEach((li, i) => li.classList.toggle('ok', done[i]));
  if (wasDone && wasDone.key === s.world.key && sig !== wasDone.sig && done.filter(Boolean).length > wasDone.n) SOUND.goal();
  if (m.complete && wasDone && !wasDone.complete && wasDone.key === s.world.key) {
    let best = parseFloat(store.get(key)), got = m.stars.filter(Boolean).length, text = `${time(m.seconds)}. Closest to the ${info.zone}: ${m.closest_cm.toFixed(1)} cm.`;
    if (!demoRan) { if (got > stars(s.world.key)) { store.set('stars-' + s.world.key, got); $('worlds').dataset.k = ''; } if (!best || m.seconds < best) { store.set(key, m.seconds); if (best) text = `New best time! ${text}`; } } $('stars').hidden = demoRan; $('stars').replaceChildren(...['Finished', `Under ${time(m.par)}`, m.slips ? `${m.slips} mistake${m.slips > 1 ? 's' : ''}` : 'No mistakes'].map((t, i) => { const li = document.createElement('li'); li.className = m.stars[i] ? 'on' : ''; li.innerHTML = STAR; li.append(t); return li; })); $('winText').textContent = text; $('win').hidden = false; stage?.party(); setTimeout(SOUND.win, 250); }
  wasDone = {key: s.world.key, sig, n: done.filter(Boolean).length, complete: m.complete}; const b = parseFloat(store.get(key)); $('best').textContent = b ? `Best ${time(b)}` : '';
}
let demoRan = false;
async function stateLoop() {
  for (;;) {
    try {
      const s = state = await call('/api/state'); if (pose?.demo) demoRan = true; else if (s.mission.seconds === 0) demoRan = false;
      if (!switching) { if (!sending) { if (s.last) answer(s.last, shown === undefined && !pose?.busy); else if (shown === undefined) { shown = null; hello(); } } mission(s); }
      if (s.message && s.message.at !== lastMsg) { if (lastMsg) { const bad = s.message.kind === 'failed'; say(bad ? 'refuse' : 'ask', bad ? 'That did not work.' : 'Not yet.', s.message.text); if (bad) SOUND.refuse(); } lastMsg = s.message.at; } else if (!s.message) lastMsg = 1;
      const wk = s.world.key; if ($('worlds').dataset.k !== wk) { $('worlds').dataset.k = wk; $('worlds').replaceChildren(...s.worlds.map(w => { const b = document.createElement('button'); b.type = 'button'; const n = stars(w.key), e = document.createElement('em'); b.textContent = w.short; b.title = w.title; e.textContent = n ? '★'.repeat(n) : ''; e.setAttribute('aria-label', n ? `${n} of 3 stars` : ''); b.append(e); b.setAttribute('aria-current', w.key === wk); b.onclick = () => w.key !== state.world.key && open(w.key); return b; })); }
      const key = s.suggest.join('|'); if (key !== chipKey) { chipKey = key; $('chips').replaceChildren(...s.suggest.map(t => { const b = document.createElement('button'); b.type = 'button'; b.textContent = t; b.onclick = () => send(t); return b; })); }
      const v = s.voice, on = v.status === 'listening' || v.status === 'starting'; $('mic').setAttribute('aria-pressed', on); $('mic').disabled = !v.available; $('mic').style.setProperty('--lv', on ? Math.min(12, 2 + v.level * 260) : 0); $('mic').title = !v.available ? 'The speech model is not installed' : v.status.startsWith('fault') ? 'Microphone problem: ' + v.status : on ? 'Listening. Click to turn off.' : 'Voice commands';
      camOn = s.camera.status !== 'off'; $('palm').checked = camOn; $('palm').disabled = !s.camera.available; $('pip').hidden = !camOn;
      $('camText').textContent = s.camera.palm ? 'Stop sign seen' : s.camera.status === 'watching' ? pose?.live === 'hand' ? pose.hand ? pose.pinched ? 'Pinched' : 'Following your hand' : 'No hand in the picture' : 'Open palm stops the robot' : s.camera.status === 'starting' ? 'Starting camera' : s.camera.status;
      if (!$('side').hidden) $('log').replaceChildren(...s.log.slice(0, 10).map(e => { const li = document.createElement('li'), t = document.createElement('time'), x = document.createElement('span'); t.textContent = new Date(e.at * 1000).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit', hour12: false}); x.textContent = e.text; li.append(t, x); return li; }));
    } catch (e) { await wait(500); }
    await wait(200);
  }
}
async function cameraLoop() {
  for (;;) {
    if (camOn && !document.hidden) try { const r = await fetch('/api/camera.jpg'); if (r.status === 200) { const u = URL.createObjectURL(await r.blob()), i = $('cam'), old = i.src; i.src = u; if (old.startsWith('blob:')) URL.revokeObjectURL(old); } } catch { await wait(500); }
    await wait(camOn ? 60 : 300);
  }
}
if (location.hash === '#debug') window.stage = stage;
poseLoop(); stateLoop(); aimLoop(); cameraLoop();
