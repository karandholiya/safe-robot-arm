// Sends commands and shows the answers: the verdict, the safety checks and the steps of a longer job.
import {call} from 'server';
import {t} from './i18n.js';
import {$, ICON, live, make, now, say} from './page.js';
import {SOUND} from './play.js';
import {showArmCamera, stage} from './view.js';

const VERDICT = {execute: 'Approved.', ask: 'I need more detail.', refuse: 'Refused.', answer: ''},
  CHECKS = ['Action allowed', 'Matches your words', 'Object and place', 'Workspace', 'Whole path'];

export async function run(said, request) {
  if (now.sending) return;
  now.sending = true;
  now.selected = null;
  say('think', 'Understanding…', '', said && `“${said}”`);
  try {
    answer(await request());
  } catch {
    say('refuse', 'Not sent.', 'Check that the robot program is running, then try again.');
  } finally {
    now.sending = false;
  }
}
export const send = s => s && run(s, () => call('/api/command', {text: s})),
  act = c => run('', () => call('/api/act', c));
export function answer(d, quiet) {
  if (!d || d.at === now.shown) return;
  now.shown = d.at;
  const stop = d.source === 'stop words';
  say(
    stop ? 'refuse' : d.decision,
    stop ? 'Stopped.' : VERDICT[d.decision],
    stop ? '' : d.reason,
    `“${d.text}”${d.via === 'spoken' ? ` (${t('heard')})` : d.via === 'demo' ? ` (${t('demo')})` : ''}`,
  );
  if (!quiet) SOUND[stop ? 'stop' : d.decision]?.();
  const seen = Object.fromEntries(d.checks.map(c => [c.name, c])),
    rows = d.checks.some(c => CHECKS.includes(c.name))
      ? [
          ...CHECKS.map(n => seen[n] || {name: n, skip: true}),
          ...d.checks.filter(c => c.name === 'All steps'),
        ]
      : [];
  $('checks').replaceChildren(
    ...rows.map(c => {
      const li = make('li', undefined, c.skip ? 'skip' : c.ok ? 'y' : 'n'),
        box = make('div');
      li.innerHTML = c.skip ? ICON.s : c.ok ? ICON.y : ICON.n;
      box.append(
        make('b', t(c.name)),
        make(
          'span',
          c.skip ? t('Not reached') : c.ok ? c.detail : t('This is where it was stopped'),
        ),
      );
      li.append(box);
      return li;
    }),
  );
  const from = [
    d.english && d.english !== d.text ? `${t('Read as')}: ${d.english}` : '',
    `${t('From')}: ${t(d.source)}${d.parse_ms >= 1 ? `, ${(d.parse_ms / 1000).toFixed(1)} s` : ''}`,
    `${t('Safety check')}: ${Math.round(d.check_ms)} ms`,
    d.note,
  ]
    .filter(Boolean)
    .join('\n');
  $('json').textContent = `${d.command ? JSON.stringify(d.command, null, 1) + '\n\n' : ''}${from}`;
  if (d.decision === 'refuse' && d.zone) stage?.warn();
  if (!quiet && d.decision === 'execute' && d.command?.action === 'look' && now.info?.camera) {
    showArmCamera();
  }
}
let jobsKey = '';
export function jobs(j) {
  // the steps of a longer command
  const key = JSON.stringify(j || 0);
  if (key === jobsKey) return;
  jobsKey = key;
  $('jobs').hidden = !j;
  if (!j) return;
  $('jobs').replaceChildren(
    ...j.texts.map((s, i) => {
      const done = i < j.at || j.state === 'done',
        li = make(
          'li',
          s,
          done
            ? 'y'
            : i > j.at || j.state === 'ended'
              ? j.state === 'ended'
                ? 'off'
                : 'later'
              : 'now',
        );
      if (i === j.at) li.setAttribute('aria-current', 'step');
      return li;
    }),
  );
}
export const hello = () => {
  $('checks').replaceChildren();
  $('json').textContent = t('No command yet.');
  say('', 'Ready.', live() ? '' : 'Click an object, type, or use your hand.');
};
