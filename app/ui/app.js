// connect the buttons, the map and wikioedia.
import { draw, drawLinks, startMap } from './map.js';
import { load, pointAt, show, sleep } from './wiki.js';

const $ = id => document.getElementById(id);
const list = $('list');
let result, position = 0, onRow;
// every new action adds one, so the old one knows to stpp.
let run = 0;

// a stopped action waits here Forever.
async function wait(promise) {
  const mine = run;
  const value = await promise;
  return mine === run ? value : new Promise(() => {});
}

async function get(name) {
  const answer = await fetch(`/api/${name}`);
  const text = await answer.text();
  $('note').textContent = answer.ok ? '' : text;
  return JSON.parse(text);
}

const settings = () => new URLSearchParams(new FormData($('controls')));
const pause = () => sleep($('slow').checked ? 450 : 160);
const labels = ids => ids.map(id => result.pages[id].label);

function rows(names, selected) {
  list.replaceChildren(...names.map(name => new Option(name)));
  list.selectedIndex = selected;
}

function status(path, explored, time) {
  const clicks = path.length ? `${path.length - 1} clicks` : 'no path exists with these settings';
  $('status').textContent = `${clicks}, ${explored} explored, ${time.toFixed(2)} ms`;
}

async function search() {
  run++;
  result = await wait(get(`search?${settings()}`));
  rows([]);
  status(result.route, result.explored, result.time);
  // the route is at the end of the stepd.
  onRow = row => play(result.steps.length - result.route.length + row);
  play(0);
}

// show the steps one by onr.
async function play(from) {
  run++;
  const { steps, pages, visits, route } = result;
  const page = i => pages[[...steps[i][0], ...steps[i][1]][steps[i][2]]];
  let ready = load(page(from));
  for (position = from; position < steps.length; position++) {
    const [path, back, row, explored, time] = steps[position];
    await wait(ready);
    show(browse);
    const last = position + 1 === steps.length;
    if (!last) ready = load(page(position + 1));
    // get one more page early so it dont wait for the internrt.
    if (position + 5 < steps.length) fetch(page(position + 5).url);
    const onRoute = position >= steps.length - route.length;
    draw(path, back, onRoute ? [] : visits.slice(0, explored), page(position).id);
    // the empty row splits the two sidws.
    rows([...labels(path), '', ...labels(back)], row < path.length ? row : row + 1);
    status(row < path.length ? path : back, explored, time);
    if (onRoute) status(route, explored, time);
    if (onRoute && !last) await wait(pointAt(page(position + 1), $('slow').checked));
    await wait(onRoute ? pause() : sleep(160));
  }
  position = steps.length - route.length;
}

// a click on a link when there is no racr.
async function browse(path) {
  run++;
  const page = await wait(get(`find${path}`));
  await wait(load(page));
  show(browse);
}

async function race() {
  run++;
  result = await wait(get(`search?${settings()}`));
  const best = result.route, goal = best.at(-1), trail = [];
  if (best.length) visit(result.pages[best[0]]);

  // one move in the rsce.
  async function visit(page) {
    run++;
    trail.push(page);
    rows([]);
    draw(trail.map(page => page.id), [], [], page.id);
    $('status').textContent = `${trail.length - 1} clicks, ${page.label} → ${result.pages[goal].label}`;
    const { links } = await wait(get(`links/${page.id}?${settings()}`));
    if (page.id === goal) {
      $('status').textContent += `, shortest route: ${best.length - 1}`;
      rows(['your route', ...trail.map(page => page.label), 'shortest route', ...labels(best)]);
      onRow = () => {};
    } else {
      rows(links.map(link => link.label));
      onRow = async row => {
        await wait(pointAt(links[row], $('slow').checked));
        await wait(pause());
        visit(links[row]);
      };
    }
    await wait(load(page));
    show(async path => {
      const next = await wait(get(`find${path}`));
      if (page.id !== goal && links.some(link => link.id === next.id)) visit(next);
      else $('note').textContent = 'this link is not in the graph';
    });
  }
}

// a click on the mao.
async function pick(id) {
  const { page, links } = await get(`links/${id}`);
  $('selected').textContent = `${page.label} (${links.length})`;
  drawLinks(id, links.map(link => link.id));
}

const { methods, editions } = await get('setup');
$('method').append(...methods.map(name => new Option(name)));
for (const lang in editions) $('exclude').insertAdjacentHTML('beforeend', ` <input type="checkbox" name="exclude" value="${lang}">${lang}`);
for (const [box, start] of [['from', 'bs'], ['to', 'hr']]) {
  const [select, input] = [$('controls')[`${box}_lang`], $('controls')[`${box}_title`]];
  const menu = input.nextElementSibling;
  select.append(...Object.keys(editions).map(lang => new Option(lang)));
  select.value = start;
  input.onfocus = input.oninput = async () => {
    const { names } = await get(`suggest?${new URLSearchParams({ lang: select.value, text: input.value })}`);
    menu.replaceChildren(...names.map(name => Object.assign(document.createElement('li'), { textContent: name })));
  };
  menu.onmousedown = event => input.value = event.target.textContent;
}
startMap(new Float32Array(await (await fetch('/api/points')).arrayBuffer()), editions, pick);

$('controls').onsubmit = event => {
  event.preventDefault();
  search();
};
$('race').onclick = race;
$('pause').onclick = () => run++;
$('play').onclick = () => play(position);
list.ondblclick = () => onRow(list.selectedIndex);
search();
