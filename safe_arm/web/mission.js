// The goals of a scene, your time, and the stars.
import {t} from './i18n.js';
import {$, clock, make, now, store} from './page.js';
import {SOUND} from './play.js';
import {stage} from './view.js';

const STAR =
  '<svg viewBox="0 0 24 24"><path d="M12 2.8l2.8 5.9 6.4.8-4.7 4.5 1.2 6.4L12 17.3l-5.7 3.1 1.2-6.4L2.8 9.5l6.4-.8z"/></svg>';
export const stars = k => +store.get('stars-' + k) || 0;
$('mission').onclick = e => {
  // On a phone the list of goals opens and closes.
  if (!e.target.closest('button')) $('mission').classList.toggle('open');
};
let wasDone = null, // what was reached when we last looked
  demo = false; // the demo earns no stars
// After a reset or in a new scene nothing has been reached yet.
export const forget = () => (wasDone = null);
export const byDemo = on => (demo = on);

export function mission(s) {
  const m = s.mission,
    key = 'best-' + s.world.key;
  $('mTitle').textContent = s.world.title;
  $('mBrief').textContent = s.world.brief;
  $('clock').textContent = `${clock(m.seconds)} / ${clock(m.par)}`;
  $('clock').title = t('Your time, and the time for a star');
  const done = m.goals.map(g => g.done),
    sig = done.join(),
    k = s.world.key + now.lang;
  if ($('goals').children.length !== done.length || $('goals').dataset.k !== k) {
    $('goals').dataset.k = k;
    $('goals').replaceChildren(
      ...m.goals.map(g => {
        const li = make('li');
        li.append(make('i'), g.text);
        return li;
      }),
    );
  }
  [...$('goals').children].forEach((li, i) => li.classList.toggle('ok', done[i]));
  if (
    wasDone &&
    wasDone.key === s.world.key &&
    sig !== wasDone.sig &&
    done.filter(Boolean).length > wasDone.n
  )
    SOUND.goal();
  if (m.complete && wasDone && !wasDone.complete && wasDone.key === s.world.key) {
    let best = parseFloat(store.get(key)),
      got = m.stars.filter(Boolean).length,
      text = t('{n}. Closest to {z:le}: {m} cm.', {
        n: clock(m.seconds),
        z: now.info.zone,
        m: m.closest_cm.toFixed(1),
      });
    if (!demo) {
      if (got > stars(s.world.key)) {
        store.set('stars-' + s.world.key, got);
        $('worlds').dataset.k = '';
      }
      if (!best || m.seconds < best) {
        store.set(key, m.seconds);
        if (best) text = `${t('New best time!')} ${text}`;
      }
    }
    $('stars').hidden = demo;
    $('stars').replaceChildren(
      ...[
        t('Finished'),
        t('Under {n}', {n: clock(m.par)}),
        m.slips ? t('Mistakes: {n}', {n: m.slips}) : t('No mistakes'),
      ].map((x, i) => {
        const li = make('li', undefined, m.stars[i] ? 'on' : '');
        li.innerHTML = STAR;
        li.append(x);
        return li;
      }),
    );
    $('winText').textContent = text;
    $('win').hidden = false;
    stage?.party();
    setTimeout(SOUND.win, 250);
  }
  wasDone = {key: s.world.key, sig, n: done.filter(Boolean).length, complete: m.complete};
  const b = parseFloat(store.get(key));
  $('best').textContent = b ? t('Best {n}', {n: clock(b)}) : '';
}
