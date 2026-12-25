// Hand control explains itself: one instruction at a time, and a short first practice.
import {t} from './i18n.js';
import {$, cap, make, now, store, wide} from './page.js';
import {SOUND} from './play.js';

const STEPS = ['Show hand', 'Move', 'Pinch', 'Let go', 'Stop'],
  TAUGHT = 9; // the practice is over
let practice = store.get('taught') === '1' ? TAUGHT : 0,
  shownKey = '',
  praise = false;
$('cBtn').onclick = () => {
  practice = practice < STEPS.length ? TAUGHT : 0;
  store.set('taught', practice === TAUGHT ? '1' : '0');
};
// Another language or scene: write the instruction again.
export const coachAgain = () => (shownKey = '');

const next = () => {
  practice++;
  SOUND.goal();
};

// What the hand is about: the thing it holds, and what a pinch would do here.
function situation(p) {
  const hint = p.hint || '',
    held = p.holding;
  return {
    hint,
    held,
    pen: now.info?.pens.includes(held),
    thing: hint.startsWith('grab ') ? hint.slice(9) : '',
    key: /^(play|hit|ring) /.test(hint),
    wet: now.info?.wipes?.includes(held) && /[1-9a-f]/.test(p.wet || ''),
  };
}

// The one instruction that helps now: [sign, headline, explanation, names in the text]
function advice(p, {hint, held, pen, thing, key, wet}) {
  if (p.stopped && p.palm) return ['✋', 'Stopped', 'Lower your hand first.'];
  if (p.stopped) return ['👍', 'Stopped', 'Nothing moves until you give the sign.'];
  if (p.thumb && !p.busy) return ['👍', 'Good. Now relax your hand', 'The robot follows it again.'];
  if (p.busy)
    return [
      '⏳',
      'The robot is working',
      'Relax your hand and wait. It will follow you again in a moment.',
    ];
  if (!p.hand)
    return [
      '🤏',
      'Show one hand to the camera',
      'Hold it inside the white frame in the camera picture.',
    ];
  if (practice === 4)
    return [
      '🖐️',
      'Last one: spread your hand wide',
      'All five fingers apart. This stops the robot at any time.',
    ];
  if (pen) {
    if (hint === 'draw')
      return p.pinched
        ? ['✍️', 'You are drawing', 'Open your fingers to lift the pen.']
        : [
            '👌',
            'Pinch and draw',
            'Keep your fingers together and move your hand. The pen follows your line.',
          ];
    return hint
      ? ['👌', 'Pinch to put the pen back', 'It goes into its own place in the stand.']
      : ['✋', 'Move over the paper', 'Or move over the pen stand to put the pen back.'];
  }
  if (held) {
    if (!p.pinched)
      return [
        '👌',
        'Pinch to take hold again',
        'Then open your fingers where {a:le} should go.',
        {a: held},
      ];
    if (hint === 'pour the pearls')
      return ['👐', 'Open your fingers to pour', 'The robot tips the cup over the glass.'];
    if (wet)
      return [
        '🤏',
        'Wipe the wet patch',
        'Keep pinching and move your hand over it. The sponge goes down by itself.',
      ];
    return hint === 'put it down here'
      ? [
          '🤏',
          'Carry {a:le} to its place',
          'Keep pinching and move your hand. The label on the table shows where it will go.',
          {a: held},
        ]
      : ['👐', 'Open your fingers to let go', p.hint_text + '.'];
  }
  if (key) return ['👌', 'Pinch to press', p.hint_text + '.'];
  if (thing)
    return [
      '👌',
      'Pinch to grab {a:le}',
      'Touch your thumb with your first finger and hold for a moment.',
      {a: thing},
    ];
  return [
    '✋',
    now.info?.objects.length ? 'Move your hand to an object' : 'Move your hand over a key',
    'Left and right moves sideways. Down brings the robot towards you.',
  ];
}

export function coach(p) {
  const on = p.mode === 'hand' && !p.demo,
    inside = on && !wide();
  document.body.classList.toggle('byhand', on);
  // On a small screen the camera picture sits inside the instructions.
  if (inside !== ($('pip').parentNode === $('coach'))) {
    if (inside) $('coach').prepend($('pip'));
    else $('tip').before($('pip'));
  }
  if (!on) return;
  if (practice === 4 && p.stopped && p.stop_source === 'open palm') {
    practice = TAUGHT;
    store.set('taught', '1');
    SOUND.win();
    praise = true;
  }
  if (praise) {
    praise = p.stopped;
    $('haltTitle').textContent = t('Practice complete. That is how you stop.');
  }
  const s = situation(p);
  if (practice === 0 && p.hand) next();
  else if (practice === 1 && (s.thing || s.key)) next();
  else if (practice === 2 && (s.held || (s.key && p.pinched))) next();
  else if (practice === 3 && !p.busy && (s.pen || !s.held) && !p.pinched) next();
  const [sign, head, text, names = {a: s.held}] = advice(p, s),
    k = [sign, head, text, names.a, practice, now.lang].join('|');
  if (k === shownKey) return;
  shownKey = k;
  $('cPic').textContent = sign;
  $('cHead').textContent = t(head, names);
  $('cText').textContent = cap(t(text, names));
  $('cSteps').hidden = practice >= STEPS.length;
  $('cSteps').replaceChildren(
    ...STEPS.map((x, i) => make('li', t(x), i < practice ? 'ok' : i === practice ? 'at' : '')),
  );
  $('cBtn').textContent = t(practice >= STEPS.length ? 'Practise' : 'Skip practice');
}
