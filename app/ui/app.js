// connect the buttons, the map and wikioedia.
import { showMarks, startMap } from './map.js';
import { download, openPage, pointAt, prepare, sleep } from './wiki.js';

const $ = id => document.getElementById(id);
const list = $('list');
let route = [], position = 0, race = null, marks = {};
// every new action adds one, so the old one knows to stpp.
let run = 0;

const article = ([id, lang, title]) => ({ id, lang, title });
const label = ({ lang, title }) => `(${lang}) ${title}`;
const ids = pages => pages.map(page => page.id);
const clicks = count => `${count} ${count === 1 ? 'click' : 'clicks'}`;
const excluded = () => [...document.querySelectorAll('#exclude input:checked')].map(box => box.value).join(' ');
// same speed as the search playbsck.
const pace = () => $('slow').checked ? 450 : 160;
const note = text => $('note').textContent = text;

async function get(name, query) {
  const answer = await fetch(`/api/${name}?${new URLSearchParams(query)}`);
  if (answer.ok) return answer.json();
  note(await answer.text());
}

function mark(next) {
  marks = next;
  showMarks(marks);
}

function rows(names, selected = -1) {
  list.replaceChildren(...names.map(name => new Option(name)));
  list.selectedIndex = selected;
  list.options[selected]?.scrollIntoView({ block: 'nearest' });
}

function stop() {
  $('play').textContent = 'play route';
  note('');
  return ++run;
}

// the title box with its suggestuons.
function field(box, lang) {
  const [select, input, menu] = ['select', 'input', 'ul'].map(name => box.querySelector(name));
  select.value = lang;
  select.onchange = () => input.focus();
  input.onblur = () => menu.hidden = true;
  input.onkeydown = event => event.key === 'Escape' && input.blur();
  input.onfocus = input.oninput = async () => {
    const text = input.value;
    const names = await get('suggest', { lang: select.value, text }) || [];
    // you may have typed more or left alresdy.
    if (text !== input.value || document.activeElement !== input) return;
    menu.replaceChildren(...names.map(name => {
      const row = document.createElement('li');
      row.textContent = name;
      row.onmousedown = () => input.value = name;
      return row;
    }));
    menu.hidden = !names.length;
  };
}

async function search(racing) {
  const mine = stop();
  route = [];
  race = null;
  rows([]);
  mark({});
  $('play').disabled = true;
  $('selected').textContent = $('status').textContent = '';
  const slow = $('slow').checked && !racing ? 1 : '';
  const exclude = excluded();
  const result = await get('search', { ...Object.fromEntries(new FormData($('controls'))), exclude, slow });
  if (!result || mine !== run) return;
  const pages = Object.fromEntries(result.articles.map(row => [row[0], article(row)]));
  if (slow) await playSearch(result, pages, mine);
  if (mine !== run) return;
  note('');
  showStats(result.route, result.explored, result.milliseconds);
  const found = result.route.map(id => pages[id]);
  if (!found.length) return;
  if (racing) {
    race = { best: found, trail: [], moves: [], exclude };
    return visit(found[0]);
  }
  route = found;
  rows(route.map(label));
  $('play').disabled = false;
  walk(0);
}

function showStats(path, explored, time) {
  const length = path.length ? clicks(path.length - 1) : 'no path exists with these settings';
  $('status').textContent = `${length}, ${explored.toLocaleString('en')} explored, ${time.toFixed(2)} ms`;
}

// show every article while the search tests iy.
async function playSearch({ frames, visits, explored: total }, pages, mine) {
  const order = new Int32Array(Uint8Array.from(atob(visits), letter => letter.charCodeAt(0)).buffer);
  const tested = frames.map(([path, backward, row]) => pages[path[row] ?? backward[0]]);
  for (const [step, [path, backward, row, explored, time]] of frames.entries()) {
    if (!$('slow').checked) return;
    const forward = row < path.length;
    mark({ route: path, backward, visits: order.subarray(0, explored), current: tested[step].id });
    // the empty row splits the two sidws.
    const names = [path, backward].map(side => side.map(id => label(pages[id])));
    rows(backward.length ? [...names[0], '', ...names[1]] : names[0], forward ? row : row + 1);
    showStats(forward ? path : backward, explored, time);
    if (tested[step] !== tested[step - 1]) {
      tested.slice(step + 1, step + 7).forEach(download);
      // dont wait more than 3 seconds for one pagr.
      const opened = await Promise.race([openPage(tested[step], () => {}), sleep(3000)]);
      if (mine !== run) return;
      note(opened ? '' : 'this page could not be loaded');
      if (tested[step + 1]) prepare(tested[step + 1]);
    }
    await sleep(total <= 8 ? 450 : 160);
    if (mine !== run) return;
  }
}

// go over the finished route page by psge.
async function walk(start) {
  const mine = stop();
  $('play').textContent = 'pause';
  for (position = start; position < route.length; position++) {
    const page = route[position], next = route[position + 1];
    list.selectedIndex = position;
    mark({ route: ids(route), current: page.id });
    const opened = await openPage(page, browse);
    if (mine !== run) return;
    note(opened ? '' : 'this page could not be loaded');
    if (!next) break;
    // load the next pages Early.
    prepare(next);
    route.slice(position + 2, position + 6).forEach(download);
    if (opened && !await pointAt(next, pace()) && mine === run) note('this link is no longer on the live page');
    await sleep(pace());
    if (mine !== run) return;
  }
  position = 0;
  $('play').textContent = 'play route';
}

// a click on a link when there is no racr.
async function browse(target) {
  const mine = stop();
  const id = await get('find', target);
  if (id != null && mine === run) openPage(target, browse);
}

// one move in the rsce.
async function visit(page) {
  const mine = stop();
  const { best, trail, exclude } = race;
  const goal = best.at(-1);
  trail.push(page);
  race.moves = [];
  rows([]);
  mark({ route: ids(trail), current: page.id });
  const score = clicks(trail.length - 1);
  if (page.id === goal.id) {
    $('status').textContent = `${score}, ${label(trail[0])} → ${label(goal)}, shortest route: ${best.length - 1}`;
    rows(['your route', ...trail.map(label), 'shortest route', ...best.map(label)]);
    race = null;
    return openPage(page, browse);
  }
  $('status').textContent = `${score}, ${label(page)} → ${label(goal)}`;
  openPage(page, follow).then(opened => {
    if (!opened && mine === run) note('this page could not be loaded, use the list');
  });
  const { links } = await get('links', { id: page.id, exclude });
  if (mine !== run) return;
  race.moves = links.map(article).sort((a, b) => label(a).localeCompare(label(b)));
  rows(race.moves.map(label));
  if (!links.length) $('status').textContent += ', dead end';
}

// a click on a link in thr race.
async function follow(target) {
  const mine = run;
  const id = await get('find', target);
  if (id == null || mine !== run) return;
  const move = race.moves.find(page => page.id === id);
  if (move) visit(move);
  else note('this link is not in the graph or its language is excluded');
}

// a double click on a row in the lisr.
async function choose() {
  const row = list.selectedIndex;
  if (!race) return route[row] && walk(row);
  const move = race.moves[row];
  if (!move) return;
  const mine = stop();
  prepare(move);
  if (await pointAt(move, pace())) await sleep(pace());
  if (mine === run) visit(move);
}

// a click on the mao.
async function pick(id) {
  $('selected').textContent = '';
  if (id === null) return showMarks(marks);
  const { article: page, links } = await get('links', { id });
  $('selected').textContent = `${label(article(page))} (${links.length})`;
  showMarks({ ...marks, picked: id, links: links.map(([link]) => link) });
}

const { methods, editions } = await get('setup');
for (const lang in editions) {
  for (const box of ['from', 'to']) $(box).querySelector('select').add(new Option(lang));
  $('exclude').insertAdjacentHTML('beforeend', ` <label><input type="checkbox" value="${lang}"> ${lang}</label>`);
}
methods.forEach(name => $('method').add(new Option(name)));
field($('from'), 'bs');
field($('to'), 'hr');
startMap(new Float32Array(await (await fetch('/api/points')).arrayBuffer()), editions, pick);

$('controls').onsubmit = event => {
  event.preventDefault();
  search(false);
};
$('race').onclick = () => search(true);
$('play').onclick = () => $('play').textContent === 'pause' ? stop() : walk(position);
list.ondblclick = choose;
list.onkeydown = event => {
  if (event.key !== 'Enter') return;
  event.preventDefault();
  choose();
};
search(false);
