import {Stage} from './stage.js';
import {LOOK} from './kits.js';
import {Sound} from './play.js';
import {GapChart} from './chart.js';
import {names, setLanguage, t} from './i18n.js';

const $ = id => document.getElementById(id), wait = ms => new Promise(r => setTimeout(r, ms)), cap = s => s ? s[0].toUpperCase() + s.slice(1) : '';
const call = async (u, b) => { const r = await fetch(u, b === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(b)}); if (!r.ok) throw Error(r.status); return r.json(); };
const store = {get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private window */ } }};
const make = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
const VERDICT = {execute: 'Approved.', ask: 'I need more detail.', refuse: 'Refused.', answer: ''}, CHECKS = ['Action allowed', 'Matches your words', 'Object and place', 'Workspace', 'Whole path'];
const ICON = {y: '<svg viewBox="0 0 24 24"><path d="M4 12.500l5.500 5.500L20 6.500"/></svg>', n: '<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>', s: '<svg viewBox="0 0 24 24"><path d="M6 12h12"/></svg>'};
let pose = null, info = null, state = null, sending = false, shown, selected = null, lastPath = 0, wasStopped = false, chipKey = '', holdTimer = 0, camOn = false, lastMsg = 0, wasDone = null, wasHolding = null, wanted = null, switching = false, haltNote = '', cheers = null, heard = null, lang = '';

// ---- sound ----
const sound = new Sound(store.get('muted') === '1'), tone = (...n) => sound.tone(...n); addEventListener('pointerdown', () => sound.wake(), {capture: true});
const SOUND = {execute: () => tone([660, 0], [880, 0.08]), answer: () => tone([700, 0, 0.09]), ask: () => tone([520, 0, 0.16]), refuse: () => tone([220, 0, 0.16, 'square', 0.03], [165, 0.13, 0.22, 'square', 0.03]), grab: () => tone([430, 0, 0.07, 'triangle']), drop: () => tone([300, 0, 0.09, 'triangle']), goal: () => tone([784, 0], [1047, 0.09, 0.2]), win: () => tone([523, 0], [659, 0.11], [784, 0.22], [1047, 0.33, 0.45]), stop: () => tone([180, 0, 0.3, 'sawtooth', 0.04])};
const showMute = () => $('mute').setAttribute('aria-pressed', sound.muted); showMute(); $('mute').onclick = () => { sound.muted = !sound.muted; store.set('muted', sound.muted ? '1' : '0'); showMute(); };

// ---- 3D view ----
const stage = (() => { try { return new Stage($('stage'), {hover, click, press, aim: p => { wanted = p; }}); } catch (e) { console.error(e); say('refuse', 'No 3D graphics.', 'This browser cannot show the robot.'); return null; } })();
const live = () => pose && pose.live !== 'off', ready = () => pose && !pose.stopped && !pose.busy && !pose.thinking && !sending && !live() && !switching, carried = () => pose?.holding || selected;
function hover(h) {
  const tip = $('tip'), a = carried(), isObj = h && info?.objects.includes(h.part); let s = null;
  if (h && ready()) {
    if (h.part === 'vessel') s = t('{z:Le}. The robot keeps 1.5 cm away.', {z: info.zone}); else if (h.part === 'arm') s = null;
    else if (a) s = h.part === 'table' ? stage.reachable(h) ? t('Put {a:le} here', {a}) : t('Out of reach') : isObj ? info.stack ? t('Put {a:le} on {b:le}', {a, b: h.part}) : cap(names(h.part)) : info.places[h.part] ? t('Put {a:le} here: {b}', {a, b: h.part}) : null;
    else if (isObj) s = t('{b}. Click to choose it.', {b: h.part}); else if (h.part === 'tray') s = cap(names(info.tray));
  }
  tip.hidden = !s; if (s) { tip.textContent = cap(s); tip.style.left = Math.min(h.px, innerWidth - tip.offsetWidth - 24) + 'px'; tip.style.top = h.py + 'px'; }
}
function select(n) { selected = n; if (n) { say('', cap(names(n)) + '.', t('Now click where it should go.')); SOUND.grab(); } }
function click(h) {
  $('tip').hidden = true; if (!ready()) return; const c = carried(), isObj = h && info.objects.includes(h.part);
  if (!h || h.part === 'arm') return select(null);
  if (isObj && !pose.holding && !(info.stack && selected && selected !== h.part)) return select(h.part);
  if (!c) return h.part === 'vessel' ? act({action: 'move', target: 'vessel'}) : info.objects.length && say('', 'Nothing chosen.', 'Click an object first.');
  if (h.part === 'table') act({action: 'pick_and_place', object: c, position_cm: {x: h.x, y: h.y}}); else act({action: 'pick_and_place', object: c, target: h.part});
}
// The mouse button: over paper it draws, over a key it plays. When it is not used for that, it picks up or puts down.
let pressing = null;
async function press(down, p) {
  if (pose?.live !== 'mouse') return; wanted = p; if (stage) stage.drawing = down;
  if (down) { pressing = call('/api/press', {down: true, ...p}).catch(() => ({used: true})); return; }
  const used = (await pressing)?.used; pressing = null; if (used) return call('/api/press', {down: false, ...p}).catch(() => {}); if (used === undefined || pose.busy) return;
  try { const r = await call('/api/grab', {}); if (r.decision) answer(r); } catch { /* the pose loop reports lost connections */ }
}

// ---- the camera on the arm: a small picture that can change places with the big one ----
let eyeOn = store.get('eye') !== '0', big = false, look = 0;
$('eye').onclick = () => { look = 0; big = !big; }; $('eyeBtn').onclick = () => { eyeOn = !eyeOn; big = false; store.set('eye', eyeOn ? '1' : '0'); };
// During a scan the small window shows the robot's own picture: outlines mark what it has recognised.
let seeUntil = 0, foundAt = -1, marksUntil = 0;
$('sightBtn').onclick = async () => { const on = $('sightBtn').getAttribute('aria-pressed') !== 'true', r = await call('/api/sight', {on}).catch(() => null); if (r && !r.ok) say('refuse', 'Not now.', r.message); };
function sight(s) {
  const v = s.sight, key = v.id + lang; $('sightBtn').hidden = !v.able; $('sightBtn').setAttribute('aria-pressed', v.on); if (marksUntil && performance.now() > marksUntil) mark([]);
  if (key === foundAt || !info || info.world !== pose?.world) return; const fresh = v.id !== parseInt(foundAt); foundAt = key; const list = v.found;
  if (fresh || marksUntil) mark(list);
  $('seenBox').hidden = !list.length && !v.missing.length; const row = (a, b, cls) => { const r = make('tr', undefined, cls); r.append(make('td', a), make('td', b)); return r; };
  $('seen').replaceChildren(...v.found.map(f => row(cap(names(f.name)), t('{n} mm off, {m} % match', {n: f.mm.toFixed(1), m: Math.round(f.match * 100)}))), ...v.missing.map(n => row(cap(names(n)), t('Not found'), 'no')));
}
// For a while after a scan every thing it found carries its name and the error the simulator measured.
function mark(list) {
  marksUntil = list.length ? performance.now() + 14000 : 0; stage?.setFound(list);
  $('marks').replaceChildren(...list.map(f => { const e = make('span', cap(names(f.name))); e.append(make('em', f.mm.toFixed(1) + ' mm')); e.at = f; return e; }));
}
function placeMarks() {
  $('marks').hidden = !marksUntil || !stage || stage.swap; if ($('marks').hidden) return; const put = [];
  const all = [...$('marks').children].map(e => { const [x, y] = stage.screen(e.at.x, e.at.y, 0); return {e, x, y, w: e.offsetWidth, h: e.offsetHeight}; }).sort((a, b) => b.y - a.y);
  for (const m of all) {                    // the nearest thing first; a name that would cover another one moves up
    let top = m.y - m.h - 40, q; while ((q = put.find(o => Math.abs(o.x - m.x) < (o.w + m.w) / 2 + 6 && Math.abs(o.top - top) < m.h + 4))) top = q.top - m.h - 5;
    m.top = top; put.push(m); m.e.style.transform = `translate(${m.x - m.w / 2}px,${top}px)`; m.e.style.setProperty('--line', Math.max(0, m.y - 14 - top - m.h) + 'px');
  }
}
function eye(p) {
  const has = !!info?.camera && !!stage; $('eyeBtn').hidden = !has; $('eyeBtn').setAttribute('aria-pressed', eyeOn); if (p.looking || p.step === 'scan') seeUntil = performance.now() + 2500; const seeing = has && performance.now() < seeUntil; const on = has && (eyeOn || look || seeing); $('eye').hidden = !on; if (p.live !== 'off') { big = false; look = 0; }
  if (look && !p.busy && performance.now() > look) { look = 0; big = false; } if (look && p.busy) look = performance.now() + 4500;
  if (!stage) return; const b = on && $('eyeView').getBoundingClientRect(); stage.setEye(on ? {x: b.left, y: b.top, w: b.width, h: b.height} : null, big); $('viewName').hidden = !stage.swap;
  $('eye').classList.toggle('seeing', seeing && !stage.swap); $('vision').hidden = !(seeing && !stage.swap && $('vision').src); if (!seeing && $('vision').src) { URL.revokeObjectURL($('vision').src); $('vision').removeAttribute('src'); }
  $('eyeName').textContent = t(stage.swap ? 'Room view' : seeing ? 'What the robot recognises' : state?.sight.on ? 'The robot works from this camera' : 'Arm camera'); const seen = on ? stage.inView() : [], now = state?.sight.now || [], text = seeing && !stage.swap ? now.length ? cap(now.map(n => names(n)).join(', ')) : '…' : stage.swap ? t('Click to swap back') : info?.objects.length ? seen.length ? t('In the picture: {l}', {l: seen.map(n => names(n)).join(', ')}) : t('Nothing to pick up in the picture') : t('Click to enlarge'); if ($('eyeSees').textContent !== text) $('eyeSees').textContent = text;
}

addEventListener('resize', () => pose && eye(pose));

// ---- the view moves closer while the robot draws, plays, pours or wipes ----
let near = null, until = 0;
function follow(p) {
  const mid = b => [(b[0] + b[1]) / 2, (b[2] + b[3]) / 2], k = info.keys, ink = p.step === 'draw' || p.step === 'write', c = ink ? mid(info.paper) : p.step === 'wipe' ? mid(info.spill) : p.step === 'pour' ? info.glass : p.step === 'press' || p.step === 'play' ? k.F && Math.hypot(k.drum[0] - p.tcp[0], k.drum[1] - p.tcp[1]) > 0.09 ? k.F : k.drum || k.bell : null;
  if (c && p.busy) { near = [c[0], c[1], ink ? 0.56 : 0.66]; until = performance.now() + 3500; } else if (p.live !== 'off' || p.stopped || performance.now() > until) near = null; stage?.look_at(near);
}

// ---- commands and answers ----
function say(kind, head, text, said = '') { $('said').textContent = said; $('kind').className = kind; $('kind').textContent = t(head); $('reason').textContent = kind === 'execute' || kind === 'answer' ? text : t(text); }
async function run(said, request) {
  if (sending) return; sending = true; selected = null; say('think', 'Understanding…', '', said && `“${said}”`);
  try { answer(await request()); } catch { say('refuse', 'Not sent.', 'Check that the robot program is running, then try again.'); } finally { sending = false; }
}
const send = s => s && run(s, () => call('/api/command', {text: s})), act = c => run('', () => call('/api/act', c));
function answer(d, quiet) {
  if (!d || d.at === shown) return; shown = d.at; const stop = d.source === 'stop words';
  say(stop ? 'refuse' : d.decision, stop ? 'Stopped.' : VERDICT[d.decision], stop ? '' : d.reason, `“${d.text}”${d.via === 'spoken' ? ` (${t('heard')})` : d.via === 'demo' ? ` (${t('demo')})` : ''}`); if (!quiet) SOUND[stop ? 'stop' : d.decision]?.();
  const seen = Object.fromEntries(d.checks.map(c => [c.name, c])), rows = d.checks.some(c => CHECKS.includes(c.name)) ? [...CHECKS.map(n => seen[n] || {name: n, skip: true}), ...d.checks.filter(c => c.name === 'All steps')] : [];
  $('checks').replaceChildren(...rows.map(c => { const li = make('li', undefined, c.skip ? 'skip' : c.ok ? 'y' : 'n'), box = make('div'); li.innerHTML = c.skip ? ICON.s : c.ok ? ICON.y : ICON.n; box.append(make('b', t(c.name)), make('span', c.skip ? t('Not reached') : c.ok ? c.detail : t('This is where it was stopped'))); li.append(box); return li; }));
  const from = [d.english && d.english !== d.text ? `${t('Read as')}: ${d.english}` : '', `${t('From')}: ${t(d.source)}${d.parse_ms >= 1 ? `, ${(d.parse_ms / 1000).toFixed(1)} s` : ''}`, `${t('Safety check')}: ${Math.round(d.check_ms)} ms`, d.note].filter(Boolean).join('\n');
  $('json').textContent = `${d.command ? JSON.stringify(d.command, null, 1) + '\n\n' : ''}${from}`;
  if (d.decision === 'refuse' && d.zone) stage?.warn(); if (!quiet && d.decision === 'execute' && d.command?.action === 'look' && info?.camera) { look = performance.now() + 4500; big = true; }
}
let jobsKey = '';
function jobs(j) {                                  // the steps of a longer command
  const key = JSON.stringify(j || 0); if (key === jobsKey) return; jobsKey = key; $('jobs').hidden = !j; if (!j) return;
  $('jobs').replaceChildren(...j.texts.map((s, i) => { const done = i < j.at || j.state === 'done', li = make('li', s, done ? 'y' : i > j.at || j.state === 'ended' ? j.state === 'ended' ? 'off' : 'later' : 'now'); if (i === j.at) li.setAttribute('aria-current', 'step'); return li; }));
}
const hello = () => { $('checks').replaceChildren(); $('json').textContent = t('No command yet.'); say('', 'Ready.', live() ? '' : 'Click an object, type, or use your hand.'); };

// ---- stop and resume ----
const halt = () => call('/api/stop', {}).catch(() => {}); $('stop').onclick = halt;
addEventListener('keydown', e => { if (e.key === 'Escape') halt(); });
const resume = $('resume'), up = () => { if (holdTimer) { clearTimeout(holdTimer); holdTimer = 0; resume.classList.remove('held'); haltNote = 'Keep holding until the button is full.'; } };
const down = () => { if (resume.disabled || holdTimer) return; resume.classList.add('held'); holdTimer = setTimeout(async () => { holdTimer = 0; resume.classList.remove('held'); const r = await call('/api/resume', {confirm: 'RESUME'}).catch(() => null); if (r && !r.ok) haltNote = r.message; }, 1100); };
resume.onpointerdown = down; resume.onpointerup = resume.onpointerleave = resume.onpointercancel = resume.onblur = up;
resume.onkeydown = e => { if ((e.key === ' ' || e.key === 'Enter') && !e.repeat) { e.preventDefault(); down(); } }; resume.onkeyup = up;

// ---- controls ----
$('form').onsubmit = e => { e.preventDefault(); const s = $('text').value.trim(); if (!s || !pose || pose.stopped) return; $('text').value = ''; sending ? call('/api/command', {text: s}).catch(() => {}) : send(s); };      // stop words and questions never wait behind another command
$('mic').onclick = () => call('/api/voice', {on: $('mic').getAttribute('aria-pressed') !== 'true'}); $('shapes').onchange = e => stage?.measured(e.target.checked); $('palm').onchange = e => call('/api/camera', {on: e.target.checked});
async function fresh(fn) { near = null; until = 0; $('win').hidden = true; selected = null; wasDone = null; big = false; look = 0; await fn(); shown = undefined; hello(); }
$('reset').onclick = $('again').onclick = () => fresh(() => call('/api/reset', {})); $('viewBtn').onclick = () => { big = false; stage?.view(); }; $('demo').onclick = () => fresh(async () => { await call('/api/reset', {}); await call('/api/demo', {}); });
async function open(key) { if (switching) return; switching = true; try { await fresh(() => call('/api/world', {key})); } finally { switching = false; } }
$('next').onclick = () => { const w = state.worlds; open(w[(w.findIndex(x => x.key === state.world.key) + 1) % w.length].key); };
for (const b of $('modes').children) b.onclick = async () => { const m = b.dataset.m, wasHand = pose?.live === 'hand'; selected = null; const r = await call('/api/live', {mode: m}); if (!r.ok) return say('refuse', 'Not now.', r.message); if (wasHand && m !== 'hand') call('/api/camera', {on: false}); introduce(m); };
function introduce(m) { say('', {off: 'Ready.', hand: 'Your hand is in control.', mouse: 'You have control.'}[m], {off: 'Type, speak, or click an object.', hand: 'Follow the instructions below.', mouse: 'Move over the table. The robot follows and keeps out of the red zone.'}[m]); }
$('lang').onchange = e => { store.set('lang', e.target.value); call('/api/lang', {lang: e.target.value}); };

// ---- hand control explains itself: one instruction at a time, and a first practice ----
const STEPS = ['Show hand', 'Move', 'Pinch', 'Let go', 'Stop'];
let practice = store.get('taught') === '1' ? 9 : 0, coachKey = '', praise = false;
$('cBtn').onclick = () => { practice = practice < 5 ? 9 : 0; store.set('taught', practice === 9 ? '1' : '0'); };
const wide = () => innerWidth >= 1240 && innerHeight >= 620;
function coach(p) {
  const on = p.mode === 'hand' && !p.demo, inside = on && !wide(); document.body.classList.toggle('byhand', on); if (inside !== ($('pip').parentNode === $('coach'))) inside ? $('coach').prepend($('pip')) : $('tip').before($('pip'));
  if (!on) return; if (practice === 4 && p.stopped && p.stop_source === 'open palm') { practice = 9; store.set('taught', '1'); SOUND.win(); praise = true; } if (praise) { praise = p.stopped; $('haltTitle').textContent = t('Practice complete. That is how you stop.'); }
  const hint = p.hint || '', a = p.holding, pen = info?.pens.includes(a), obj = hint.startsWith('grab ') ? hint.slice(9) : '', key = /^(play|hit|ring) /.test(hint), wet = info?.wipes?.includes(a) && /[1-9a-f]/.test(p.wet || '');
  if (practice === 0 && p.hand) step(); else if (practice === 1 && (obj || key)) step(); else if (practice === 2 && (a || key && p.pinched)) step(); else if (practice === 3 && !p.busy && (pen || !a) && !p.pinched) step();
  const [pic, head, text, v = {a}] = p.stopped ? p.palm ? ['✋', 'Stopped', 'Lower your hand first.'] : ['👍', 'Stopped', 'Nothing moves until you give the sign.']
    : p.thumb && !p.busy ? ['👍', 'Good. Now relax your hand', 'The robot follows it again.']
    : !p.hand && !p.busy ? ['🤏', 'Show one hand to the camera', 'Hold it inside the white frame in the camera picture.']
    : p.busy ? ['⏳', 'The robot is working', 'Relax your hand and wait. It will follow you again in a moment.']
    : practice === 4 ? ['🖐️', 'Last one: spread your hand wide', 'All five fingers apart. This stops the robot at any time.']
    : pen ? hint === 'draw' ? p.pinched ? ['✍️', 'You are drawing', 'Open your fingers to lift the pen.'] : ['👌', 'Pinch and draw', 'Keep your fingers together and move your hand. The pen follows your line.'] : hint ? ['👌', 'Pinch to put the pen back', 'It goes into its own place in the stand.'] : ['✋', 'Move over the paper', 'Or move over the pen stand to put the pen back.']
    : a && !p.pinched ? ['👌', 'Pinch to take hold again', 'Then open your fingers where {a:le} should go.']
    : hint === 'pour the pearls' ? ['👐', 'Open your fingers to pour', 'The robot tips the cup over the glass.']
    : wet ? ['🤏', 'Wipe the wet patch', 'Keep pinching and move your hand over it. The sponge goes down by itself.']
    : a ? hint === 'put it down here' ? ['🤏', 'Carry {a:le} to its place', 'Keep pinching and move your hand. The label on the table shows where it will go.'] : ['👐', 'Open your fingers to let go', p.hint_text + '.']
    : key ? ['👌', 'Pinch to press', p.hint_text + '.']
    : obj ? ['👌', 'Pinch to grab {a:le}', 'Touch your thumb with your first finger and hold for a moment.', {a: obj}]
    : info?.objects.length ? ['✋', 'Move your hand to an object', 'Left and right moves sideways. Down brings the robot towards you.'] : ['✋', 'Move your hand over a key', 'Left and right moves sideways. Down brings the robot towards you.'];
  const k = pic + head + text + (v.a || '') + practice + lang; if (k === coachKey) return; coachKey = k; $('cPic').textContent = pic; $('cHead').textContent = t(head, v); $('cText').textContent = cap(t(text, v));
  $('cSteps').hidden = practice > 4; $('cSteps').replaceChildren(...STEPS.map((s, i) => make('li', t(s), i < practice ? 'ok' : i === practice ? 'at' : ''))); $('cBtn').textContent = t(practice > 4 ? 'Practise' : 'Skip practice');
}
function step() { practice++; SOUND.goal(); }
const chart = new GapChart($('gap'));
async function trace() {                            // only while Details is open
  if ($('side').hidden || document.hidden || !info) return; const world = pose?.world, d = await fetch(`/api/trace?since=${chart.last}`).then(r => r.json()).catch(() => null);
  if (!d || world !== pose?.world) return; const z = names(info.zone); $('gapName').textContent = t('Distance to the {z}, in centimetres', {z}); chart.add(d, z, lang || 'en');
}
setInterval(trace, 250);
const side = on => { $('side').hidden = !on; if (on) { chart.clear(); trace(); } $('whyBtn').setAttribute('aria-expanded', on); }; $('whyBtn').onclick = () => side($('side').hidden); $('closeSide').onclick = () => side(false);

// ---- conversation ----
let chatOn = store.get('chat') !== '0' && innerWidth >= 1240, chatAt = 0, aloud = store.get('aloud') === '1', first = true;
const voiceFor = l => { const v = (window.speechSynthesis?.getVoices() || []).filter(x => x.lang.toLowerCase().startsWith(l)); return v.find(x => x.localService) || v[0]; };
$('chatBtn').onclick = () => { chatOn = !chatOn; store.set('chat', chatOn ? '1' : '0'); }; $('aloud').onclick = () => { aloud = !aloud; store.set('aloud', aloud ? '1' : '0'); if (!aloud) window.speechSynthesis?.cancel(); };
function speak(text) { const v = voiceFor(lang); if (!aloud || !v) return; const u = new SpeechSynthesisUtterance(text); u.voice = v; u.lang = v.lang; u.rate = 1.03; const quiet = on => call('/api/speaking', {on}).catch(() => {}); u.onstart = () => quiet(true); u.onend = u.onerror = () => quiet(false); speechSynthesis.cancel(); speechSynthesis.speak(u); }
function chat(s) {
  $('chat').hidden = !chatOn; $('chatBtn').setAttribute('aria-pressed', chatOn); $('aloud').setAttribute('aria-pressed', aloud); const none = aloud && !voiceFor(lang); $('noVoice').hidden = !none; if (none) $('noVoice').textContent = t('This browser has no voice for this language. Windows can add one under Settings, Time and language, Speech.');
  const list = s.chat || [], newest = list.at(-1)?.at || 0, sig = newest + lang + list.length; if ($('talk').dataset.k === sig) return; const fresh = list.filter(m => m.at > chatAt); $('talk').dataset.k = sig; chatAt = newest;
  $('talk').replaceChildren(...list.map(m => { const li = make('li', m.text, m.who + (m.kind ? ' ' + m.kind : '')); return li; })); $('talk').scrollTop = 1e6;
  if (!first) { const r = fresh.filter(m => m.who === 'robot').at(-1); if (r && !r.quiet) speak(r.text); const done = fresh.find(m => m.kind === 'report'); if (done && !sending && !pose?.stopped) say('execute', 'Done.', done.text); } first = false;
}

// ---- live data: every loop retries for ever, so the page always recovers ----
const STEP = {open: 'Opening gripper', close: 'Gripping', release: 'Letting go', lower: 'Lowering', lift: 'Lifting', retreat: 'Moving away', draw: 'Drawing', write: 'Writing', play: 'Playing', press: 'Pressing', 'close hand': 'Making a fist', pour: 'Pouring', wipe: 'Wiping', look: 'Looking', wave: 'Waving', dance: 'Dancing', scan: 'Scanning the table'};
async function poseLoop() {
  let misses = 0;
  for (;;) {
    try {
      const k = stage?.paper, p = await call(`/api/pose?paper=${k?.id || 0}&ink=${k?.n || 0}&note=${heard ?? 1e6}`); misses = 0;
      if (!info || p.world !== info.world || p.bodies.length !== info.bodies.length) { const s = await call('/api/scene'); $('loading').hidden = false; info = null; await stage?.open(s); info = s; heard = null; if (pose && !sending) { shown = undefined; hello(); } $('loading').hidden = true; document.documentElement.style.setProperty('--a', (LOOK[s.key] || LOOK.lab).accent); lastPath = p.path; continue; }
      pose = p; stage?.push(p); if (p.note !== undefined) { if (heard !== null) for (const n of p.notes) sound.key(n.key, stage ? stage.heard(n) : 0); heard = p.note; }
      if (p.path !== lastPath) { lastPath = p.path; stage?.setPath(await call('/api/path')); } status();
    } catch (e) { if (++misses === 8) { console.error(e); info = null; $('now').dataset.s = 'stop'; $('now').lastElementChild.textContent = t('Not connected. Trying again.'); } await wait(200); }
    await wait(document.hidden ? 250 : 28);
  }
}
async function aimLoop() { for (;;) { if (wanted && pose?.live === 'mouse') { const w = wanted; wanted = null; await call('/api/aim', w).catch(() => {}); } await wait(30); } }
function status() {
  const p = pose, L = live(), s = p.stopped ? 'stop' : p.thinking ? 'think' : p.busy ? 'busy' : L ? 'live' : 'ready', a = p.holding, z = info.zone; $('now').dataset.s = s;
  $('now').lastElementChild.textContent = s === 'stop' ? t('Stopped') : s === 'think' ? t('Understanding') : s === 'busy' ? t('{s}, {n} cm from {z:le}', {s: t(STEP[p.step] || 'Moving'), n: p.vessel_cm.toFixed(1), z}) : L ? p.live === 'hand' && !p.hand ? t('Looking for your hand') : p.blocked ? t('Held back by {z:le}', {z}) : a && innerWidth > 1480 ? t('Following you with {a:le}', {a}) : t('Following you') : a ? t('Holding {a:le}', {a}) : t(state?.model === 'loading' ? 'Ready. The language model is loading.' : 'Ready');
  if (p.holding !== wasHolding) { SOUND[p.holding ? 'grab' : 'drop'](); wasHolding = p.holding; }
  const M = p.demo ? 'off' : p.mode, byHand = p.sign != null;      // the webcam is on: a thumbs up is the way back
  document.body.classList.toggle('stopped', p.stopped); $('halt').hidden = !p.stopped; $('halt').classList.toggle('byhand', byHand); $('halt').classList.toggle('wait', p.palm); $('sign').hidden = !byHand; $('sign').classList.toggle('up', p.thumb); $('sign').style.setProperty('--p', p.sign || 0); resume.disabled = p.palm;
  $('winSign').hidden = !(byHand && M === 'hand'); $('next').style.setProperty('--p', $('win').hidden ? 0 : p.sign || 0); if (cheers !== null && p.cheers > cheers && !$('win').hidden && !p.stopped) $('next').click(); cheers = p.cheers;
  if (p.stopped && !holdTimer) { $('haltTitle').textContent = t({'open palm': 'Stopped by your palm', voice: 'Stopped by your voice', camera: 'Stopped: camera lost', 'runtime guard': 'Stopped: too close'}[p.stop_source] || 'Stopped');
    if (p.palm || !wasStopped) haltNote = ''; $('haltText').textContent = t(p.palm ? 'Lower your hand first.' : haltNote || (byHand ? 'Hold a thumbs up to go on.' : 'The motion is cancelled. Hold the button for one second to continue.')); }
  if (p.stopped !== wasStopped) { wasStopped = p.stopped; if (p.stopped) { SOUND.stop(); $('win').hidden = true; } else { SOUND.goal(); if (M === 'off') say('', 'Ready again.', 'Give a new command.'); else introduce(M); } } $('resume').lastElementChild.textContent = t(byHand ? 'Or hold here' : M === 'hand' ? 'Hold to resume hand control' : 'Hold to resume');
  for (const b of $('modes').children) { b.setAttribute('aria-selected', b.dataset.m === M); b.disabled = p.stopped; } for (const e of document.querySelectorAll('[data-for]')) e.hidden = e.dataset.for !== M;
  const ok = ready(); $('send').disabled = p.stopped; $('text').disabled = p.stopped; $('text').placeholder = t(p.stopped ? 'Resume first' : p.busy ? 'The robot is moving. You can still ask or say stop.' : 'Tell the robot what to do, or ask it something'); for (const b of $('chips').children) b.disabled = !ok && !b.dataset.ask;
  $('demo').disabled = p.stopped || p.demo || p.busy; $('demo').textContent = t(p.demo ? 'Demo running' : 'Watch demo');
  const top = $('dock').getBoundingClientRect().top; $('side').style.bottom = innerWidth >= 1240 ? '14px' : innerHeight - top + 8 + 'px';      // never over the Stop button
  if (stage) { stage.mode = ok ? carried() : null; stage.setPilot(M !== 'off'); stage.setInset(innerWidth > 860 ? 70 : 108, innerHeight - top + 6, innerWidth > 1100 ? 60 : 90); }
  coach(p); eye(p); follow(p); placeMarks();
  const showHint = L && !p.stopped && p.hint && p.aim && stage && (p.live === 'mouse' || p.hand && !p.thumb && (p.pinched || !p.holding || info.pens.includes(p.holding))) && !(p.hint === 'draw' && (p.pinched || stage.drawing)); $('hint').hidden = !showHint;
  if (showHint) { const pinch = p.hint === 'draw' || !p.holding || info.pens.includes(p.holding); $('hint').textContent = `${t(p.live === 'mouse' ? p.hint === 'draw' ? 'Hold the button' : 'Click' : pinch ? 'Pinch' : 'Open your fingers')}: ${p.hint_text}`; const [a, b, c, d] = info.tray_box, over = p.holding && p.aim[0] > a && p.aim[0] < b && p.aim[1] > c && p.aim[1] < d, [x, y] = over ? stage.screen(b + 0.02, (c + d) / 2, 0) : stage.screen(p.aim[0] + 0.045, p.aim[1], 0), w = $('hint').offsetWidth;      // never on top of the place itself
     $('hint').style.transform = `translate(${Math.max(8, Math.min((wide() ? $('pip').getBoundingClientRect().left : innerWidth) - w - 10, x - w / 2))}px,${y + 10}px)`; }
  $('pip').classList.toggle('on', p.palm); $('pip').classList.toggle('seen', p.hand && p.live === 'hand' && !p.palm); $('pip').classList.toggle('up', p.thumb);
}
const STAR = '<svg viewBox="0 0 24 24"><path d="M12 2.800l2.800 5.900 6.400.8-4.700 4.500 1.200 6.400L12 17.300l-5.700 3.100 1.200-6.400L2.800 9.500l6.400-.8z"/></svg>', stars = k => +store.get('stars-' + k) || 0;
const time = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
function mission(s) {
  const m = s.mission, key = 'best-' + s.world.key; $('mTitle').textContent = s.world.title; $('mBrief').textContent = s.world.brief; $('clock').textContent = `${time(m.seconds)} / ${time(m.par)}`; $('clock').title = t('Your time, and the time for a star');
  const done = m.goals.map(g => g.done), sig = done.join(), k = s.world.key + lang; if ($('goals').children.length !== done.length || $('goals').dataset.k !== k) { $('goals').dataset.k = k; $('goals').replaceChildren(...m.goals.map(g => { const li = make('li'); li.append(make('i'), g.text); return li; })); }
  [...$('goals').children].forEach((li, i) => li.classList.toggle('ok', done[i]));
  if (wasDone && wasDone.key === s.world.key && sig !== wasDone.sig && done.filter(Boolean).length > wasDone.n) SOUND.goal();
  if (m.complete && wasDone && !wasDone.complete && wasDone.key === s.world.key) {
    let best = parseFloat(store.get(key)), got = m.stars.filter(Boolean).length, text = t('{n}. Closest to {z:le}: {m} cm.', {n: time(m.seconds), z: info.zone, m: m.closest_cm.toFixed(1)});
    if (!demoRan) { if (got > stars(s.world.key)) { store.set('stars-' + s.world.key, got); $('worlds').dataset.k = ''; } if (!best || m.seconds < best) { store.set(key, m.seconds); if (best) text = `${t('New best time!')} ${text}`; } }
    $('stars').hidden = demoRan; $('stars').replaceChildren(...[t('Finished'), t('Under {n}', {n: time(m.par)}), m.slips ? t('Mistakes: {n}', {n: m.slips}) : t('No mistakes')].map((x, i) => { const li = make('li', undefined, m.stars[i] ? 'on' : ''); li.innerHTML = STAR; li.append(x); return li; })); $('winText').textContent = text; $('win').hidden = false; stage?.party(); setTimeout(SOUND.win, 250); }
  wasDone = {key: s.world.key, sig, n: done.filter(Boolean).length, complete: m.complete}; const b = parseFloat(store.get(key)); $('best').textContent = b ? t('Best {n}', {n: time(b)}) : '';
}
let demoRan = false;
function language(s) {
  const mine = store.get('lang'); if (!lang && mine && mine !== s.lang && s.langs[mine]) call('/api/lang', {lang: mine}); if (s.lang === lang && names.world === s.world.key) return; const changed = lang && lang !== s.lang; lang = s.lang; names.world = s.world.key;
  setLanguage(s.lang, s.names); if (!$('lang').children.length) $('lang').replaceChildren(...Object.entries(s.langs).map(([k, n]) => { const o = make('option', n); o.value = k; return o; })); $('lang').value = s.lang; coachKey = ''; $('worlds').dataset.k = ''; if (changed) { shown = undefined; hello(); }
}
async function stateLoop() {
  for (;;) {
    try {
      const s = state = await call('/api/state'); language(s); if (pose?.demo) demoRan = true; else if (s.mission.seconds === 0) demoRan = false;
      if (!switching && info) { if (!sending) { if (s.last) answer(s.last, shown === undefined && !pose?.busy); else if (shown === undefined) { shown = null; hello(); } } jobs(s.jobs); mission(s); sight(s); }
      if (s.message && s.message.at !== lastMsg) { if (lastMsg) { const bad = s.message.kind === 'failed'; say(bad ? 'refuse' : 'ask', bad ? 'That did not work.' : 'Not yet.', s.message.text); if (bad) SOUND.refuse(); } lastMsg = s.message.at; } else if (!s.message) lastMsg = 1;
      chat(s); const wk = s.world.key + lang; if ($('worlds').dataset.k !== wk) { $('worlds').dataset.k = wk; $('worlds').replaceChildren(...s.worlds.map(w => { const b = make('button', w.short), n = stars(w.key), e = make('em', n ? '★'.repeat(n) : ''); b.type = 'button'; b.title = w.title; e.setAttribute('aria-label', n ? t('{n} of 3 stars', {n}) : ''); b.append(e); b.setAttribute('aria-current', w.key === s.world.key); b.onclick = () => w.key !== state.world.key && open(w.key); return b; })); }
      const key = s.suggest.join('|') + '#' + (s.ask || []).join('|'); if (key !== chipKey) { chipKey = key; const chip = ask => x => { const b = make('button', x, ask ? 'ask' : ''); b.type = 'button'; if (ask) b.dataset.ask = 1; b.onclick = () => send(x); return b; }; $('chips').replaceChildren(...s.suggest.map(chip(false)), ...(s.ask || []).map(chip(true))); }
      const v = s.voice, on = v.status === 'listening' || v.status === 'starting'; $('mic').setAttribute('aria-pressed', on); $('mic').disabled = !v.available; $('mic').style.setProperty('--lv', on ? Math.min(12, 2 + v.level * 260) : 0); $('mic').title = !v.available ? t('The speech model is not installed') : v.status.startsWith('fault') ? `${t('Microphone problem')}: ${v.status}` : t(v.status === 'starting' ? 'Loading the speech model' : on ? 'Listening. Click to turn off.' : 'Voice commands');
      camOn = s.camera.status !== 'off'; $('palm').checked = camOn; $('palm').disabled = !s.camera.available; $('pip').hidden = !camOn;
      $('camText').textContent = t(s.camera.palm ? 'Stop sign seen' : pose?.thumb ? 'Thumbs up seen' : pose?.stopped && s.camera.status === 'watching' ? 'Hold a thumbs up to go on.' : s.camera.status === 'watching' ? pose?.live === 'hand' ? pose.hand ? pose.pinched ? 'Pinched' : 'Following your hand' : 'No hand in the picture' : 'Open palm stops the robot' : s.camera.status === 'starting' ? 'Starting camera' : s.camera.status);
      if (!$('side').hidden) $('log').replaceChildren(...s.log.slice(0, 10).map(e => { const li = make('li'); li.append(make('time', new Date(e.at * 1000).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit', hour12: false})), make('span', e.text)); return li; }));
    } catch (e) { if (!(e instanceof TypeError && /fetch/i.test(e.message)) && !/^\d+$/.test(e.message)) console.error(e); await wait(500); }
    await wait(200);
  }
}
async function visionLoop() {
  for (;;) {
    if (performance.now() < seeUntil && !document.hidden) try { const r = await fetch('/api/eye.jpg'); if (r.status === 200) { const u = URL.createObjectURL(await r.blob()), old = $('vision').src; $('vision').src = u; if (old.startsWith('blob:')) URL.revokeObjectURL(old); } } catch { await wait(500); }
    await wait(150);
  }
}
async function cameraLoop() {
  for (;;) {
    if (camOn && !document.hidden) try { const r = await fetch('/api/camera.jpg'); if (r.status === 200) { const u = URL.createObjectURL(await r.blob()), i = $('cam'), old = i.src; i.src = u; if (old.startsWith('blob:')) URL.revokeObjectURL(old); } } catch { await wait(500); }
    await wait(camOn ? 60 : 300);
  }
}
if (location.hash === '#debug') window.stage = stage;
poseLoop(); stateLoop(); aimLoop(); cameraLoop(); visionLoop();
