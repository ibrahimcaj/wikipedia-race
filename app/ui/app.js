// connect the controls, the map and the wikipedia pane.
import { showLinks, showMarks, startMap } from './map.js';
import { download, openPage, pointAt, prepare, sleep } from './wiki.js';

const $ = id => document.getElementById(id);
const list = $('list');
let route = [], position = 0, race = null;
// a new action changes this number, which stops the older one.
let run = 0;

async function ask(name, query = {}) {
  const answer = await fetch(`/api/${name}?${new URLSearchParams(query)}`);
  if (!answer.ok) throw Error(await answer.text());
  return answer;
}
const get = async (name, query) => (await ask(name, query)).json();
const article = ([id, lang, title]) => ({ id, lang, title });
const label = ({ lang, title }) => `(${lang}) ${title}`;
const excluded = () => [...document.querySelectorAll('#exclude input:checked')].map(box => box.value).join(' ');
// the route moves at the same speed as the search playback.
const pace = () => $('slow').checked ? 450 : 160;
const clicks = count => `${count} ${count === 1 ? 'click' : 'clicks'}`;

function rows(names, selected = -1) {
  list.replaceChildren(...names.map(name => new Option(name)));
  list.selectedIndex = selected;
  list.options[selected]?.scrollIntoView({ block: 'nearest' });
}

function stop() {
  $('play').textContent = 'play route';
  $('note').textContent = '';
  return ++run;
}

function field(box, lang) {
  const [select, input, menu] = ['select', 'input', 'ul'].map(name => box.querySelector(name));
  let latest = 0;
  const refresh = async () => {
    const mine = ++latest;
    const names = await get('suggest', { lang: select.value, text: input.value });
    // slow answers for older text must not replace the new ones.
    if (mine !== latest || document.activeElement !== input) return;
    menu.replaceChildren(...names.map(name => {
      const row = document.createElement('li');
      row.textContent = name;
      // mousedown comes before the input loses focus and hides the menu.
      row.onmousedown = () => { input.value = name; };
      return row;
    }));
    menu.hidden = !names.length;
  };
  select.value = lang;
  input.onfocus = input.oninput = refresh;
  select.onchange = () => input.focus();
  input.onblur = () => { latest++; menu.hidden = true; };
  input.onkeydown = event => { if (event.key === 'Escape') input.blur(); };
}

async function search(racing) {
  const mine = stop();
  [route, race] = [[], null];
  $('play').disabled = true;
  $('selected').textContent = '';
  $('status').textContent = 'searching';
  rows([]);
  showMarks({});
  const value = (box, name) => $(box).querySelector(name).value;
  const slow = $('slow').checked && !racing;
  let result;
  try {
    result = await get('search', {
      from_lang: value('from', 'select'), from_title: value('from', 'input'),
      to_lang: value('to', 'select'), to_title: value('to', 'input'),
      method: $('method').value, exclude: excluded(), slow: slow ? 1 : '',
    });
  } catch (error) {
    if (mine === run) $('status').textContent = error.message;
    return;
  }
  if (mine !== run) return;
  const names = new Map(result.articles.map(row => [row[0], article(row)]));
  const summary = (path, explored, time) =>
    `${path.length ? clicks(path.length - 1) : 'no path exists with these settings'}, ` +
    `${explored.toLocaleString('en')} explored, ${time.toFixed(2)} ms`;

  if (slow) {
    const bytes = Uint8Array.from(atob(result.visits), letter => letter.charCodeAt(0));
    const visits = new Int32Array(bytes.buffer);
    const tested = result.frames.map(([path, backward, row]) => names.get(row < path.length ? path[row] : backward[0]));
    for (const [step, [path, backward, row, explored, time]] of result.frames.entries()) {
      // switching slow playback off skips to the result.
      if (!$('slow').checked) break;
      const forward = row < path.length;
      showMarks({ route: path, backward, visits: visits.subarray(0, explored), current: tested[step].id });
      const shown = path.map(id => label(names.get(id)));
      // the empty row is the gap between the two searches.
      if (backward.length) shown.push('', ...backward.map(id => label(names.get(id))));
      rows(shown, forward ? row : row + 1);
      $('status').textContent = summary(forward ? path : backward, explored, time);
      if (tested[step] !== tested[step - 1]) {
        tested.slice(step + 1, step + 7).forEach(download);
        // one slow page must not hold up the whole search.
        const opened = await Promise.race([openPage(tested[step], () => {}), sleep(3000)]);
        if (mine !== run) return;
        $('note').textContent = opened ? '' : 'this page could not be loaded';
        if (tested[step + 1]) prepare(tested[step + 1]);
      }
      // start the pause after loading, or heavy pages just flash by.
      await sleep(result.explored <= 8 ? 450 : 160);
      if (mine !== run) return;
    }
  }
  $('note').textContent = '';
  $('status').textContent = summary(result.route, result.explored, result.milliseconds);
  const found = result.route.map(id => names.get(id));
  if (!found.length) return;
  if (racing) {
    race = { best: found, trail: [], moves: [], exclude: excluded() };
    return visit(found[0]);
  }
  route = found;
  rows(route.map(label), route.findIndex(({ id }) => id === result.meeting));
  $('play').disabled = false;
  walk(0);
}

async function walk(start) {
  const mine = stop();
  $('play').textContent = 'pause';
  for (position = start; position < route.length; position++) {
    const next = route[position + 1];
    list.selectedIndex = position;
    showMarks({ route: route.map(({ id }) => id), current: route[position].id });
    const opened = await openPage(route[position], browse);
    if (mine !== run) return;
    $('note').textContent = opened ? '' : 'this page could not be loaded';
    if (next) {
      prepare(next);
      route.slice(position + 2, position + 6).forEach(download);
      if (opened) {
        const found = await pointAt(next, pace());
        if (mine !== run) return;
        if (!found) $('note').textContent = 'this link is no longer on the live page';
      }
      await sleep(pace());
      if (mine !== run) return;
    }
  }
  position = 0;
  $('play').textContent = 'play route';
}

// outside a race the pane works like a normal browser.
async function browse(target) {
  stop();
  const mine = run;
  try {
    const id = await get('find', target);
    if (mine === run) await openPage({ id, ...target }, browse);
  } catch (error) {
    if (mine === run) $('note').textContent = error.message;
  }
}

async function visit(page) {
  const mine = stop();
  const { best, trail, exclude } = race;
  const goal = best.at(-1);
  trail.push(page);
  race.moves = [];
  showMarks({ route: trail.map(({ id }) => id), current: page.id });
  const count = clicks(trail.length - 1);
  if (page.id === goal.id) {
    $('status').textContent = `${count}, ${label(trail[0])} → ${label(goal)}, shortest route: ${best.length - 1}`;
    rows(['your route', ...trail.map(label), 'shortest route', ...best.map(label)]);
    race = null;
    openPage(page, browse);
    return;
  }
  $('status').textContent = `${count}, ${label(page)} → ${label(goal)}`;
  rows([]);
  openPage(page, follow).then(opened => {
    if (!opened && mine === run) $('note').textContent = 'this page could not be loaded, use the list';
  });
  const { links } = await get('links', { id: page.id, exclude });
  if (mine !== run) return;
  race.moves = links.map(article).sort((a, b) => label(a).localeCompare(label(b)));
  rows(race.moves.map(label));
  if (!links.length) $('status').textContent += ', dead end';
}

async function follow(target) {
  const mine = run;
  try {
    const id = await get('find', target);
    if (mine !== run) return;
    // live pages can have links that the saved graph does not.
    const move = race.moves.find(page => page.id === id);
    if (move) visit(move);
    else $('note').textContent = 'this link is not in the graph or its language is excluded';
  } catch (error) {
    if (mine === run) $('note').textContent = error.message;
  }
}

async function choose() {
  const row = list.selectedIndex;
  if (row < 0) return;
  if (!race) {
    if (route[row]) walk(row);
    return;
  }
  const move = race.moves[row];
  if (!move) return;
  const mine = stop();
  // show where the link is before leaving the page.
  prepare(move);
  if (await pointAt(move, pace())) await sleep(pace());
  if (mine === run) visit(move);
}

async function pick(id) {
  if (id === null) {
    $('selected').textContent = '';
    return showLinks(null);
  }
  const { article: page, links } = await get('links', { id });
  $('selected').textContent = `${label(article(page))} (${links.length})`;
  showLinks(id, links.map(([link]) => link));
}

const { methods, editions } = await get('setup');
for (const lang of Object.keys(editions)) {
  for (const box of ['from', 'to']) $(box).querySelector('select').add(new Option(lang));
  const choice = document.createElement('label');
  choice.innerHTML = `<input type="checkbox" value="${lang}"> ${lang}`;
  $('exclude').append(' ', choice);
}
methods.forEach(name => $('method').add(new Option(name)));
field($('from'), 'bs');
field($('to'), 'hr');
startMap(new Float32Array(await (await ask('points')).arrayBuffer()), editions, pick);

$('controls').onsubmit = event => { event.preventDefault(); search(false); };
$('race').onclick = () => search(true);
$('play').onclick = () => {
  if ($('play').textContent === 'pause') stop();
  else walk(position);
};
list.ondblclick = choose;
list.onkeydown = event => { if (event.key === 'Enter') { event.preventDefault(); choose(); } };
search(false);
