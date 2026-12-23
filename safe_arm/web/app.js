import {Stage} from './stage.js';

const $ = id => document.getElementById(id), wait = ms => new Promise(r => setTimeout(r, ms));
const call = async (u, b) => { const r = await fetch(u, b === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(b)}); if (!r.ok) throw Error(r.status); return r.json(); };
const VERDICT = {execute: 'Approved', ask: 'I need more detail', refuse: 'Refused'};
const CHECKS = ['Action allowed', 'Matches your words', 'Object and place', 'Workspace', 'Whole path'];
const ICON = {y: '<svg viewBox="0 0 24 24"><path d="M4 12.500l5.500 5.500L20 6.500"/></svg>', n: '<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>', s: '<svg viewBox="0 0 24 24"><path d="M6 12h12"/></svg>'};
let pose = null, sending = false, shown, selected = null, lastPath = 0, wasStopped = false, chipKey = '', holdTimer = 0, camOn = false;

// ---- 3D view ----
const stage = (() => { try { return new Stage($('stage'), {hover, click}); } catch (e) { console.error(e); $('guide').hidden = false; $('guide').textContent = 'This browser cannot show 3D graphics.'; return null; } })();
const LABEL = {needle: 'Needle', gauze: 'Gauze', tray: 'Tray', vessel: 'Vessel zone. The robot keeps 1.5 cm away.'};
const ready = () => pose && !pose.stopped && !pose.busy && !pose.thinking && !sending;
const carried = () => pose?.holding || selected;

function hover(h) {
  const tip = $('tip'); let t = h && LABEL[h.part];
  if (h && ready() && carried()) t = h.part === 'table' ? !stage.reachable(h) ? 'Out of reach' : `Put the ${carried()} here: x ${h.x}, y ${h.y}` : h.part === 'tray' ? `Put the ${carried()} in the tray` : t;
  tip.hidden = !t; if (t) { tip.textContent = t; tip.style.left = Math.min(h.px, $('stage').clientWidth - tip.offsetWidth - 24) + 'px'; tip.style.top = h.py + 'px'; }
}
function select(name) { selected = name; showMenu(); guide(); }
function guide() {
  const c = carried(), show = !!c && ready() && $('menu').hidden; stage.mode = c && ready() ? c : null;
  $('guide').hidden = !show; if (show) $('guide').textContent = `Click the tray or the table to put the ${c} there`;
}
function showMenu() {
  const m = $('menu'); m.hidden = !selected || !!pose?.holding || !ready(); if (m.hidden) return;
  const item = (text, fn) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = text; b.onclick = fn; return b; };
  const title = document.createElement('b'); title.textContent = selected; const o = selected;
  m.replaceChildren(title, item('Put in the tray', () => act({action: 'pick_and_place', object: o, target: 'tray'})), item('Choose a spot', () => { m.hidden = true; guide(); }), item('Just pick it up', () => act({action: 'pick', object: o})));
  const [x, y] = stage.screen(o); m.style.left = x + 'px'; m.style.top = y + 'px';
}
function click(h) {
  $('tip').hidden = true; if (!ready()) return;
  const c = carried();
  if (!h || h.part === 'arm') return select(null);
  if ((h.part === 'needle' || h.part === 'gauze') && !pose.holding) return select(h.part);
  if (!c) { if (h.part === 'vessel') act({action: 'move', target: 'vessel'}); return select(null); }
  if (h.part === 'table') act({action: 'pick_and_place', object: c, position_cm: {x: h.x, y: h.y}});
  else act({action: 'pick_and_place', object: c, target: h.part});
}

// ---- commands ----
async function run(said, request) {
  if (sending) return; sending = true; select(null);
  $('said').textContent = `“${said}”`; $('kind').className = ''; $('kind').textContent = 'Understanding…'; $('reason').textContent = ''; $('checks').replaceChildren(); $('why').hidden = true;
  try { answer(await request()); } catch (e) { $('kind').textContent = 'That did not reach the robot'; $('reason').textContent = 'Check that the robot program is running, then try again.'; } finally { sending = false; }
}
const send = t => t && run(t, () => call('/api/command', {text: t}));
const act = c => run('…', () => call('/api/act', c));

function answer(d) {
  if (!d || d.at === shown) return; shown = d.at;
  $('said').textContent = `“${d.text}”` + (d.via === 'spoken' ? ' (heard)' : ''); const stop = d.source === 'stop words';
  $('kind').className = stop ? 'refuse' : d.decision; $('kind').textContent = stop ? 'Stopped' : VERDICT[d.decision]; $('reason').textContent = d.reason;
  const seen = Object.fromEntries(d.checks.map(c => [c.name, c])), rows = d.checks.some(c => CHECKS.includes(c.name)) ? CHECKS.map(n => seen[n] || {name: n, skip: true}) : [];
  $('checks').replaceChildren(...rows.map((c, i) => { const li = document.createElement('li'); li.className = c.skip ? 'skip' : c.ok ? 'y' : 'n'; li.style.setProperty('--i', i); li.innerHTML = c.skip ? ICON.s : c.ok ? ICON.y : ICON.n;
    const t = document.createElement('div'), b = document.createElement('b'), s = document.createElement('span'); b.textContent = c.name; s.textContent = c.skip ? 'Not reached' : c.ok ? c.detail : 'This is where it was stopped'; t.append(b, s); li.append(t); return li; }));
  $('why').hidden = !d.command || stop; $('json').textContent = `${JSON.stringify(d.command, null, 1)}\n\nFrom: ${d.source}${d.parse_ms >= 1 ? `, ${(d.parse_ms / 1000).toFixed(1)} s` : ''}\nSafety check: ${Math.round(d.check_ms)} ms${d.note ? '\n' + d.note : ''}`;
  if (d.decision === 'refuse' && /vessel/i.test(d.reason)) stage?.warn();
}

// ---- stop and resume ----
const halt = () => call('/api/stop', {}).catch(() => {});
$('stop').onclick = halt;
addEventListener('keydown', e => { if (e.key === 'Escape') { if (selected && ready()) select(null); else halt(); } });
const resume = $('resume'), up = () => { if (holdTimer) { clearTimeout(holdTimer); holdTimer = 0; resume.classList.remove('held'); $('haltText').textContent = 'Keep holding until the button is full.'; } };
const down = () => { if (resume.disabled || holdTimer) return; resume.classList.add('held'); holdTimer = setTimeout(async () => { holdTimer = 0; resume.classList.remove('held'); const r = await call('/api/resume', {confirm: 'RESUME'}).catch(() => null); if (r && !r.ok) $('haltText').textContent = r.message; }, 1100); };
resume.onpointerdown = down; resume.onpointerup = resume.onpointerleave = resume.onpointercancel = resume.onblur = up;
resume.onkeydown = e => { if ((e.key === ' ' || e.key === 'Enter') && !e.repeat) { e.preventDefault(); down(); } }; resume.onkeyup = up;

// ---- controls ----
$('form').onsubmit = e => { e.preventDefault(); const t = $('text').value.trim(); if (!t || !(ready() || /stop|halt/i.test(t))) return; $('text').value = ''; send(t); };
$('mic').onclick = () => call('/api/voice', {on: $('mic').getAttribute('aria-pressed') !== 'true'}); $('palm').onclick = () => call('/api/camera', {on: !camOn});
$('reset').onclick = async () => { await call('/api/reset', {}); select(null); }; $('viewBtn').onclick = () => stage?.view();

// ---- live data: every loop retries for ever, so the page always recovers ----
const STEP = {open: 'Opening gripper', close: 'Gripping', release: 'Letting go', lower: 'Lowering', lift: 'Lifting', retreat: 'Moving away'};
async function poseLoop() {
  let built = false, misses = 0;
  for (;;) {
    try {
      if (!built && stage) { stage.build(await call('/api/scene')); built = true; }
      pose = await call('/api/pose'); misses = 0; stage?.push(pose);
      if (pose.path !== lastPath) { lastPath = pose.path; stage?.setPath(await call('/api/path')); }
      status();
    } catch (e) { if (++misses === 8) { $('status').dataset.s = 'stop'; $('status').lastElementChild.textContent = 'Not connected. Trying again.'; } await wait(200); }
    await wait(document.hidden ? 250 : 28);
  }
}
function status() {
  const p = pose, s = p.stopped ? 'stop' : p.thinking ? 'think' : p.busy ? 'busy' : 'ready'; $('status').dataset.s = s;
  $('status').lastElementChild.textContent = s === 'stop' ? 'Stopped' : s === 'think' ? 'Understanding' : s === 'busy' ? `${STEP[p.step] || 'Moving'}, ${p.vessel_cm.toFixed(1)} cm from vessel zone` : p.holding ? `Ready, holding the ${p.holding}` : 'Ready';
  $('stage').classList.toggle('stopped', p.stopped); $('halt').hidden = !p.stopped; resume.disabled = p.palm;
  if (p.stopped && !holdTimer) { $('haltTitle').textContent = {'stop button': 'Stopped', 'open palm': 'Stopped by your palm', voice: 'Stopped by your voice', 'stop command': 'Stopped', camera: 'Stopped: camera lost', 'runtime guard': 'Stopped: too close to the vessel'}[p.stop_source] || 'Stopped';
    if (p.palm) $('haltText').textContent = 'Lower your hand first.'; else if (!wasStopped || $('haltText').textContent === 'Lower your hand first.') $('haltText').textContent = 'The old motion is cancelled. Hold the button for one second to continue.'; }
  if (p.stopped !== wasStopped) { wasStopped = p.stopped; if (!p.stopped) { $('kind').className = ''; $('kind').textContent = 'Ready again'; $('said').textContent = ''; $('reason').textContent = 'Give a new command.'; $('checks').replaceChildren(); $('why').hidden = true; } }
  const ok = ready(); $('send').disabled = !ok; $('text').disabled = p.stopped; $('text').placeholder = p.stopped ? 'Resume first' : p.busy ? 'The robot is moving' : 'Tell the robot what to do'; for (const b of $('chips').children) b.disabled = !ok;
  if (!ok && selected) select(null); if (stage) guide(); $('pip').classList.toggle('on', p.palm);
}
async function stateLoop() {
  for (;;) {
    try {
      const s = await call('/api/state'); if (!sending) answer(s.last);
      const key = s.suggest.join('|'); if (key !== chipKey) { chipKey = key; $('chips').replaceChildren(...s.suggest.map(t => { const b = document.createElement('button'); b.type = 'button'; b.textContent = t; b.onclick = () => send(t); return b; })); }
      const v = s.voice, on = v.status === 'listening' || v.status === 'starting'; $('mic').setAttribute('aria-pressed', on); $('mic').disabled = !v.available; $('mic').style.setProperty('--lv', on ? Math.min(12, 2 + v.level * 260) : 0);
      $('mic').title = !v.available ? 'The speech model is not installed' : v.status.startsWith('fault') ? 'Microphone problem: ' + v.status : on ? 'Listening. Click to turn off.' : 'Voice commands';
      camOn = s.camera.status !== 'off'; $('palm').setAttribute('aria-pressed', camOn); $('palm').disabled = !s.camera.available; $('pip').hidden = !camOn;
      $('camText').textContent = s.camera.palm ? 'Open palm: stop' : s.camera.status === 'watching' ? 'Show your palm to stop' : s.camera.status === 'starting' ? 'Starting camera' : s.camera.status;
      $('log').replaceChildren(...(s.log.length ? s.log.slice(0, 8) : [{text: 'Nothing yet.'}]).map(e => { const li = document.createElement('li'), t = document.createElement('time'), x = document.createElement('span'); t.textContent = e.at ? new Date(e.at * 1000).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit', hour12: false}) : ''; x.textContent = e.text; li.append(t, x); return li; }));
    } catch (e) { await wait(500); }
    await wait(220);
  }
}
async function cameraLoop() {
  for (;;) {
    if (camOn && !document.hidden) try { const r = await fetch('/api/camera.jpg'); if (r.status === 200) { const u = URL.createObjectURL(await r.blob()), i = $('cam'), old = i.src; i.src = u; if (old.startsWith('blob:')) URL.revokeObjectURL(old); } } catch (e) { await wait(500); }
    await wait(camOn ? 60 : 300);
  }
}
poseLoop(); stateLoop(); cameraLoop();
