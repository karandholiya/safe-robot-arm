// The panel "Details": the measured distance to the forbidden zone, and the latest events.
import {call} from 'server';
import {GapChart} from './chart.js';
import {names, t} from './i18n.js';
import {$, make, now} from './page.js';

const chart = new GapChart($('gap'));
async function trace() {
  // only while Details is open
  if ($('side').hidden || document.hidden || !now.info) return;
  const world = now.pose?.world,
    d = await call(`/api/trace?since=${chart.last}`).catch(() => null);
  if (!d || world !== now.pose?.world) return;
  const z = names(now.info.zone);
  $('gapName').textContent = t('Distance to the {z}, in centimetres', {z});
  chart.add(d, z, now.lang || 'en');
}
setInterval(trace, 250);
const side = on => {
  $('side').hidden = !on;
  if (on) {
    chart.clear();
    trace();
  }
  $('whyBtn').setAttribute('aria-expanded', on);
};
$('whyBtn').onclick = () => side($('side').hidden);
$('closeSide').onclick = () => side(false);

export function events(log) {
  if ($('side').hidden) return;
  const hour = {hour: '2-digit', minute: '2-digit', hour12: false};
  $('log').replaceChildren(
    ...log.slice(0, 10).map(e => {
      const li = make('li');
      li.append(
        make('time', new Date(e.at * 1000).toLocaleTimeString([], hour)),
        make('span', e.text),
      );
      return li;
    }),
  );
}
