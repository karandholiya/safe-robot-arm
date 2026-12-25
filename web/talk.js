// The conversation with the robot, written and, if you like, spoken aloud.
import {call} from 'server';
import {t} from './i18n.js';
import {$, make, now, say, store} from './page.js';

let chatOn = store.get('chat') !== '0' && innerWidth >= 1240,
  chatAt = 0,
  aloud = store.get('aloud') === '1',
  first = true;
const voiceFor = l => {
  const v = (window.speechSynthesis?.getVoices() || []).filter(x =>
    x.lang.toLowerCase().startsWith(l),
  );
  return v.find(x => x.localService) || v[0];
};
$('chatBtn').onclick = () => {
  chatOn = !chatOn;
  store.set('chat', chatOn ? '1' : '0');
};
$('aloud').onclick = () => {
  aloud = !aloud;
  store.set('aloud', aloud ? '1' : '0');
  if (!aloud) window.speechSynthesis?.cancel();
};
function speak(text) {
  const v = voiceFor(now.lang);
  if (!aloud || !v) return;
  const u = new SpeechSynthesisUtterance(text);
  u.voice = v;
  u.lang = v.lang;
  u.rate = 1.03;
  const quiet = on => call('/api/speaking', {on}).catch(() => {});
  u.onstart = () => quiet(true);
  u.onend = u.onerror = () => quiet(false);
  speechSynthesis.cancel();
  speechSynthesis.speak(u);
}
export function chat(s) {
  $('chat').hidden = !chatOn;
  $('chatBtn').setAttribute('aria-pressed', chatOn);
  $('aloud').setAttribute('aria-pressed', aloud);
  const none = aloud && !voiceFor(now.lang);
  $('noVoice').hidden = !none;
  if (none)
    $('noVoice').textContent = t(
      'This browser has no voice for this language. Windows can add one under Settings, Time and language, Speech.',
    );
  const list = s.chat || [],
    newest = list.at(-1)?.at || 0,
    sig = newest + now.lang + list.length;
  if ($('talk').dataset.k === sig) return;
  const fresh = list.filter(m => m.at > chatAt);
  $('talk').dataset.k = sig;
  chatAt = newest;
  $('talk').replaceChildren(
    ...list.map(m => {
      const li = make('li', m.text, m.who + (m.kind ? ' ' + m.kind : ''));
      return li;
    }),
  );
  $('talk').scrollTop = 1e6;
  if (!first) {
    const r = fresh.filter(m => m.who === 'robot').at(-1);
    if (r && !r.quiet) speak(r.text);
    const done = fresh.find(m => m.kind === 'report');
    if (done && !now.sending && !now.pose?.stopped) say('execute', 'Done.', done.text);
  }
  first = false;
}
