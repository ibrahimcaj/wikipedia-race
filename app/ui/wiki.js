// show wikipedia pages and point at the link to the next one.
const frames = [...document.querySelectorAll('#wiki iframe')];
export const sleep = time => new Promise(done => setTimeout(done, time));
const address = ({ lang, title }) => `/x/${lang}.wikipedia.org/wiki/${encodeURIComponent(title.replaceAll(' ', '_'))}`;
// the second frame loads the next page out of sight.
let [shown, spare] = frames;
let waiting = null, latest = 0, onLink;

// saving pages early hides the slow network.
const downloads = new Map();
export function download(article) {
  const url = address(article);
  if (!downloads.has(url)) downloads.set(url, fetch(url).then(answer => answer.ok, () => false).then(ok => {
    // a failed page may work once the network is back.
    if (!ok) downloads.delete(url);
    return ok;
  }));
  return downloads.get(url);
}

export function prepare(article) {
  const url = address(article);
  if (waiting?.url !== url) {
    waiting = { url };
    waiting.ready = load(article, waiting);
  }
  return waiting.ready;
}

async function load(article, job) {
  // a missing article still shows wikipedia's empty page.
  job.saved = await download(article);
  if (job !== waiting) return false;
  const old = spare.contentDocument;
  spare.contentWindow.location.replace(job.url);
  // pictures may take long, but scrolling needs just the text and styles.
  for (let end = Date.now() + 20000; Date.now() < end;) {
    await sleep(10);
    if (job !== waiting) return false;
    const page = spare.contentDocument;
    if (page && page !== old && page.readyState !== 'loading' && page.querySelector('#content') &&
        [...page.querySelectorAll('link[rel=stylesheet]')].every(link => link.sheet)) {
      connect(page);
      return true;
    }
  }
  return false;
}

export async function openPage(article, follow) {
  const mine = ++latest;
  const loading = prepare(article);
  const job = waiting;
  const ready = await loading;
  // a newer click wins over a slow download.
  if (mine !== latest) return false;
  waiting = null;
  onLink = follow;
  shown.classList.remove('shown');
  if (!ready) return false;
  [shown, spare] = [spare, shown];
  shown.classList.add('shown');
  return job.saved;
}

function connect(page) {
  restoreMenus(page);
  page.addEventListener('submit', event => event.preventDefault());
  page.addEventListener('click', event => {
    const link = event.target.closest('a[href]');
    // links inside the same page can work normally.
    if (!link || link.getAttribute('href').startsWith('#')) return;
    event.preventDefault();
    const target = parse(link);
    if (target) onLink(target);
  });
}

// wikipedia does this part with its own scripts, which are switched off.
function restoreMenus(page) {
  // a narrow pane hides the contents column behind a button by the title.
  const contents = page.querySelector('#vector-toc');
  const menu = page.querySelector('#vector-page-titlebar-toc-unpinned-container');
  if (contents && !contents.getClientRects().length) menu?.append(contents);
  // several link tables in a row start folded, a single one stays open.
  const tables = page.querySelectorAll('table.autocollapse');
  if (tables.length > 1) tables.forEach(table => table.classList.add('mw-collapsed'));
  page.addEventListener('click', event => {
    if (event.target.closest('a')) return;
    event.target.closest('.vector-toc-toggle')?.parentElement.classList.toggle('vector-toc-list-item-expanded');
    event.target.closest('th')?.closest('.mw-collapsible')?.classList.toggle('mw-collapsed');
  });
}

function parse(link) {
  const match = link.pathname.match(/^\/x\/(bs|hr|sr|sh)\.wikipedia\.org\/wiki\/(.+)/);
  if (!match || link.search) return null;
  try {
    return { lang: match[1], title: decodeURIComponent(match[2]).replaceAll('_', ' ') };
  } catch { return null; }
}

function findLink(lang, titles) {
  const names = new Set(titles);
  const links = [...shown.contentDocument.querySelectorAll('a[href]')].filter(link => {
    const target = parse(link);
    return target && target.lang === lang && names.has(target.title);
  });
  // a link in the article text is easier to follow than one in a menu.
  const text = links.filter(link => link.closest('.mw-parser-output'));
  return text.find(link => link.getClientRects().length) || text[0] || links[0];
}

export async function pointAt({ id, lang, title }, time) {
  const link = findLink(lang, [title]) ||
    findLink(lang, await fetch(`/api/aliases?id=${id}`).then(answer => answer.json()));
  if (!link) return false;
  // the link may sit in a closed menu or a folded table.
  for (let box = link.parentElement; box; box = box.parentElement) {
    box.classList.remove('mw-collapsed');
    if (box.matches('.vector-dropdown')) box.querySelector('input[type=checkbox]').checked = true;
  }
  link.style.cssText += ';background:#ffe066;outline:3px solid #ffb700;border-radius:2px';
  // let the browser find the right spot, then move there at the chosen speed.
  const view = shown.contentWindow;
  const from = view.scrollY;
  link.scrollIntoView({ behavior: 'instant', block: 'center' });
  const distance = view.scrollY - from;
  const start = performance.now();
  for (let part = 0; part < 1;) {
    part = Math.min(1, (performance.now() - start) / time);
    view.scrollTo({ top: from + distance * part * part * (3 - 2 * part), behavior: 'instant' });
    await sleep(10);
  }
  return true;
}
