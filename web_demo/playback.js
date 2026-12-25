// Takes the place of server.js in the 3D page on the web. There is no robot program behind that page:
// it plays recordings of the real one (made by record.py), so nothing here thinks, plans or checks.
// It answers the same addresses with the same data, and the rest of the page does not notice.
import {learn, names} from './i18n.js';

const LANGS = ['en', 'fr', 'es', 'hi'],
  wish = new URLSearchParams(location.search); // ?scene=cave&lang=fr
// The page's own words that only this version needs: English, French, Spanish, Hindi.
const SAY = {
  unknown: [
    'This page plays recordings of the real program, so it only knows the sentences on the buttons. The full version understands your own words, your voice and your hand. It runs free on your own computer.',
    'Cette page rejoue des enregistrements du vrai programme, elle ne connaît donc que les phrases des boutons. La version complète comprend tes propres mots, ta voix et ta main. Elle tourne gratuitement sur ton ordinateur.',
    'Esta página reproduce grabaciones del programa real, así que solo conoce las frases de los botones. La versión completa entiende tus propias palabras, tu voz y tu mano. Funciona gratis en tu ordenador.',
    'यह पेज असली प्रोग्राम की रिकॉर्डिंग चलाता है, इसलिए यह सिर्फ़ बटनों वाले वाक्य जानता है। पूरा प्रोग्राम आपके अपने शब्द, आपकी आवाज़ और आपका हाथ समझता है। वह आपके कंप्यूटर पर मुफ़्त चलता है।',
  ],
  order: [
    'That recording comes a little later. The first button is next.',
    'Cet enregistrement vient un peu plus tard. Le premier bouton est le suivant.',
    'Esa grabación viene un poco después. El primer botón es el siguiente.',
    'वह रिकॉर्डिंग थोड़ी देर बाद आती है। अगला पहला बटन है।',
  ],
  over: [
    'You have seen that one. Press Reset to start this scene again.',
    'Tu as déjà vu celui-là. Appuie sur Recommencer pour relancer la scène.',
    'Esa ya la has visto. Pulsa Reiniciar para empezar la escena de nuevo.',
    'यह आप देख चुके हैं। दृश्य फिर से शुरू करने के लिए "फिर से शुरू" दबाएँ।',
  ],
  busy: [
    'The robot is still moving. Wait until it finishes, or say stop.',
    "Le robot bouge encore. Attends qu'il ait fini, ou dis stop.",
    'El robot todavía se mueve. Espera a que termine o di alto.',
    'रोबोट अभी चल रहा है। उसके रुकने तक रुकें, या "रुको" कहें।',
  ],
  live: [
    'This needs the full program: every small step is measured while you steer. It runs free on your own computer.',
    'Il faut le programme complet : chaque petit pas est mesuré pendant que tu pilotes. Il tourne gratuitement sur ton ordinateur.',
    'Para esto hace falta el programa completo: cada pequeño paso se mide mientras lo guías. Funciona gratis en tu ordenador.',
    'इसके लिए पूरा प्रोग्राम चाहिए: आपके चलाते समय हर छोटा कदम नापा जाता है। वह आपके कंप्यूटर पर मुफ़्त चलता है।',
  ],
  goesOn: [
    'The recording goes on. The real robot would now forget this movement and wait for a new command.',
    "L'enregistrement continue. Le vrai robot oublierait maintenant ce mouvement et attendrait un nouvel ordre.",
    'La grabación continúa. El robot real olvidaría ahora este movimiento y esperaría una orden nueva.',
    'रिकॉर्डिंग आगे चलती है। असली रोबोट अब यह हरकत भूल जाता और नए आदेश का इंतज़ार करता।',
  ],
};
learn([
  'Recorded from the real program|Enregistré depuis le vrai programme|Grabado del programa real|असली प्रोग्राम से रिकॉर्ड किया गया',
  'Code on GitHub|Code sur GitHub|Código en GitHub|GitHub पर कोड',
]);
const STOP =
  /^(please )?(stop|halt|freeze|wait|arrête|arrete|alto|para|parar|detente|रुको|रुक जाओ|बस)(?![\p{L}\p{M}])/iu;

let scene = null, // the recording of the open scene
  key = wish.get('scene') || 'theatre',
  world = 0,
  turn = 0, // counts every new start
  lang = LANGS.find(l => l === wish.get('lang')) || 'en',
  node = 0, // how many steps of the story are done
  clip = null, // the step that is playing
  since = 0, // when it began
  held = 0, // when it was stopped
  thinking = false,
  demo = 0,
  asked = null, // the last answer that moved nothing
  state = {}, // everything slower, as recorded
  pose = {},
  chat = [],
  log = [],
  ink = [],
  notes = [],
  points = [],
  lines = 0,
  mistakes = 0,
  began = 0,
  ended = 0,
  picture = null,
  sheet = 1;
const files = new Map(),
  ms = () => performance.now(),
  wait = t => new Promise(r => setTimeout(r, t)),
  // {"$": [four texts]} becomes the one in the chosen language
  read = x => {
    if (Array.isArray(x)) return x.map(read);
    if (!x || typeof x !== 'object') return x;
    if (x.$) return x.$[LANGS.indexOf(lang)];
    return Object.fromEntries(Object.entries(x).map(([k, v]) => [k, read(v)]));
  },
  texts = x => (x?.$ ? x.$ : [x]),
  plain = s =>
    s
      .toLowerCase()
      .replace(/[.!?¿¡।,’'"«»]/g, ' ')
      .replace(/\s+/g, ' ')
      .trim(),
  same = (a, say) => texts(say).some(b => plain(a) === plain(b));

// ---- opening a scene ----
const load = k => {
  if (!files.has(k))
    files.set(
      k,
      fetch(new URL(`../recordings/${k}.json`, import.meta.url)).then(r => {
        if (!r.ok) throw Error(r.status);
        return r.json();
      }),
    );
  return files.get(k);
};
async function open(k) {
  const next = await load(k);
  if (scene !== next) world++;
  scene = next;
  key = k;
  turn++;
  node = lines = mistakes = began = ended = held = demo = 0;
  clip = asked = picture = null;
  thinking = false;
  state = structuredClone(scene.begin);
  pose = structuredClone(scene.pose);
  [chat, log, ink, notes, points] = [[], [], [], [], []];
  sheet++;
  tell(state.chat);
  note(state.log);
}
const ready = open(key).catch(() => open('theatre'));

const tell = list => list.forEach(m => chat.push({...m, at: ++lines})),
  note = list => list.forEach(e => log.unshift({...e, at: Date.now() / 1000})),
  robot = say => tell([{who: 'robot', kind: '', text: {$: say}, quiet: false}]);

// ---- playing a step ----
function begin(step) {
  if (!began) began = ms();
  asked = null;
  clip = {step, frame: 0, event: 0, shot: 0, drawn: 0, from: points.at(-1)?.[0] ?? 0};
  since = ms();
}
// Brings everything up to the present moment.
function play() {
  if (!clip || held) return;
  const at = ms() - since,
    {frames, events, pictures, trace} = clip.step;
  for (; clip.frame < frames.length && frames[clip.frame][0] <= at; clip.frame++) {
    const {bodies, ink: more, notes: sounds, ...rest} = frames[clip.frame][1];
    Object.assign(pose, rest);
    for (const i in bodies) pose.bodies[i] = bodies[i];
    if (rest.ink_from === 0 && more) ink = [];
    if (more) ink.push(...more);
    if (sounds) notes.push(...sounds);
  }
  for (; clip.event < events.length && events[clip.event][0] <= at; clip.event++) {
    const {chat: said = [], log: noted = [], ...rest} = events[clip.event][1];
    Object.assign(state, rest);
    tell(said);
    note(noted);
    if (state.mission.complete && !ended) ended = ms();
  }
  for (; clip.shot < pictures.length && pictures[clip.shot][0] <= at; clip.shot++)
    picture = pictures[clip.shot][1];
  const n = trace.points.filter(p => p[0] * 1000 <= at).length;
  points.push(...trace.points.slice(clip.drawn, n).map(([t, mm]) => [clip.from + t, mm]));
  clip.drawn = n;
  if (clip.frame === frames.length && clip.event === events.length) {
    node++;
    clip = null;
  }
}
const pathId = () => state.path.id + turn * 1000;
// The pose between two recorded ones, so that the movement is smooth on every screen.
function between() {
  const bodies = pose.bodies.map(b => b.slice()),
    f = clip && !held && clip.step.frames[clip.frame],
    last = f && clip.frame && clip.step.frames[clip.frame - 1][0];
  if (f) {
    const k = Math.min(1, Math.max(0, (ms() - since - last) / (f[0] - last)));
    for (const i in f[1].bodies) {
      const a = bodies[i],
        b = f[1].bodies[i],
        turn = a[3] * b[3] + a[4] * b[4] + a[5] * b[5] + a[6] * b[6] < 0 ? -1 : 1;
      for (let j = 0; j < 7; j++) a[j] += ((j > 2 ? turn : 1) * b[j] - a[j]) * k;
      const size = Math.hypot(a[3], a[4], a[5], a[6]);
      for (let j = 3; j < 7; j++) a[j] /= size;
    }
  }
  return bodies;
}

// ---- what the page asks for ----
function poseNow(q) {
  play();
  const {bodies, ...rest} = pose,
    more = {};
  if (scene.scene.paper) {
    const from = +q.get('paper') === sheet ? Math.min(+q.get('ink'), ink.length) : 0;
    Object.assign(more, {paper: sheet, ink: ink.slice(from, from + 400), ink_from: from});
  }
  if (scene.scene.keys)
    Object.assign(more, {
      notes: notes.slice(Math.min(+q.get('note'), notes.length)),
      note: notes.length,
    });
  return {
    ...rest,
    ...more,
    t: ms() / 1000,
    bodies: between(),
    world,
    path: pathId(),
    stopped: !!held,
    stop_source: held ? 'button' : '',
    thinking,
    demo: !!demo,
  };
}
function stateNow() {
  play();
  const now = scene.nodes[node],
    next = scene.steps[node],
    m = state.mission,
    seconds = began ? ((ended || ms()) - began) / 1000 : 0,
    refused = asked?.last.decision === 'refuse',
    [refusal, why, ...questions] = now.ask,
    after = scene.steps.length === node;
  return read({
    ...state,
    last: asked ? asked.last : state.last,
    lang,
    langs: {en: 'English', fr: 'Français', es: 'Español', hi: 'हिन्दी'},
    ...scene.texts[lang],
    mission: {
      ...m,
      seconds,
      slips: mistakes,
      stars: m.complete ? [true, seconds <= m.par, !mistakes] : [],
    },
    chat: chat.slice(-24),
    log: log.slice(0, 12),
    suggest: [...(after ? [] : [next.say]), refusal.say],
    ask: [...(refused ? [why.say] : []), ...questions.map(a => a.say)].slice(0, 3),
    model: 'recording',
    camera: {status: 'off', palm: false, fps: 0, available: false},
    voice: {status: 'off', level: 0, text: '', available: false},
  });
}
function traceNow(after) {
  play();
  const rest = points.at(-1) || [0, pose.vessel_cm * 10],
    t = clip?.step.trace || (node ? scene.steps[node - 1].trace : scene.steps[0].trace),
    so = clip ? points.filter(p => p[0] >= clip.from).map(p => p[1]) : null;
  if (!clip && !held) points.push([rest[0] + 0.25, rest[1]]); // nothing moves: the same distance
  if (points.length > 2400) points.splice(0, 600);
  return {
    points: points.filter(p => p[0] > after),
    limit: t.limit,
    guard: t.guard,
    planned: clip || node ? t.planned : null,
    measured: so?.length ? Math.min(...so) : node ? t.measured : null,
    running: !!clip && pose.busy,
  };
}

// ---- what the visitor does ----
const answer = (text, say) => {
  tell([{who: 'you', kind: '', text}]);
  robot(say);
  asked = {
    last: {
      at: Date.now() / 1000,
      text,
      english: text,
      via: 'typed',
      source: 'this page',
      decision: 'answer',
      reason: {$: say},
      checks: [],
      command: null,
      parse_ms: 0,
      check_ms: 0,
      note: '',
      row: [],
    },
  };
  return read(asked.last);
};
async function command(text, via = 'typed') {
  play();
  if (via !== 'demo') demo = 0;
  if (STOP.test(text.trim())) {
    tell([{who: 'you', kind: '', text}]);
    stop();
    return read({...state.last, at: Date.now() / 1000, text, source: 'stop words', checks: []});
  }
  const now = scene.nodes[node],
    question = now.ask.find(a => same(text, a.say)),
    step = scene.steps.findIndex(s => same(text, s.say));
  if (question && !(clip && question === now.ask[0])) {
    if (question.last.decision === 'refuse') {
      await consider(question.last);
      if (via !== 'demo') mistakes++; // the demo shows a refusal on purpose
      began ||= ms();
      state.path = {...question.path, id: state.path.id + 1};
    }
    tell(question.chat);
    asked = {...question, last: {...question.last, at: Date.now() / 1000}};
    return read(asked.last);
  }
  if (step < 0) return answer(text, SAY.unknown);
  if (clip || thinking) return answer(text, SAY.busy);
  if (step !== node) return answer(text, step < node ? SAY.over : SAY.order);
  const s = scene.steps[node],
    mine = turn,
    first = opening(s);
  await consider(first);
  if (mine !== turn || held) return read(state.last || first);
  begin(s);
  play();
  return read(first);
}
// The first decision of a step.
const opening = step => step.events.find(e => e[1].last)[1].last;
// As long as the real program took to understand the sentence and to check the path.
async function consider(last) {
  thinking = true;
  await wait(Math.min(2500, read(last.parse_ms) + last.check_ms));
  thinking = false;
}
// A click on an object and then on a place.
function act(c) {
  const fits = l => l?.command && ['action', 'object', 'target'].every(k => l.command[k] === c[k]),
    next = scene.steps[node],
    refusal = scene.nodes[node].ask[0];
  if (next && fits(opening(next))) return command(texts(next.say)[0]);
  if (fits(refusal.last)) return command(texts(refusal.say)[0]);
  const text = [c.object, c.target]
    .filter(Boolean)
    .map(n => names(n))
    .join(' → ');
  return answer(text, SAY.unknown);
}
function stop() {
  play();
  demo = 0;
  if (!held) held = ms();
}
function resume() {
  if (clip) robot(SAY.goesOn);
  since += ms() - held;
  if (began && !ended) began += ms() - held;
  held = 0;
}
async function show() {
  const me = (demo = ms()),
    mine = turn;
  for (let i = 0; i < scene.steps.length; i++) {
    for (const s of i === 1 ? [scene.nodes[1].ask[0], scene.steps[1]] : [scene.steps[i]]) {
      await command(texts(s.say)[LANGS.indexOf(lang)] ?? texts(s.say)[0], 'demo');
      await wait(s.frames ? 400 : 3200);
      while (demo === me && mine === turn && (clip || held)) await wait(100);
      if (demo !== me || mine !== turn) return;
    }
  }
  demo = 0;
}

const no = say => ({ok: false, message: read({$: say})});
const ANSWERS = {
  scene: () => ({...scene.scene, world}),
  pose: poseNow,
  path: () => ({...state.path, id: pathId()}),
  trace: q => traceNow(+q.get('since')),
  state: stateNow,
  command: (q, b) => command(b.text),
  act: (q, b) => act(b),
  stop,
  resume: () => (resume(), {ok: true, message: ''}),
  reset: () => open(key),
  world: (q, b) => open(b.key),
  demo: () => void show(),
  lang: (q, b) => void (lang = LANGS.includes(b.lang) ? b.lang : 'en'),
  live: (q, b) => (b.mode === 'off' ? {ok: true} : no(SAY.live)),
  sight: () => no(SAY.live),
};
export async function call(url, body) {
  await ready;
  const {pathname, searchParams} = new URL(url, location.origin),
    f = ANSWERS[pathname.split('/').pop()];
  return (f && (await f(searchParams, body))) || {ok: true};
}
export async function image(url) {
  if (!url.endsWith('eye.jpg') || !picture) return null;
  return `data:image/jpeg;base64,${picture}`;
}
