// show wikipedia pages and scroll to the nect link.
export const sleep = time => new Promise(done => setTimeout(done, time));
const address = ({ lang, title }) => `/x/${lang}.wikipedia.org/wiki/${encodeURIComponent(title.replaceAll(' ', '_'))}`;
// one page is visible, the other loads the next article in secrwt.
let [shown, spare] = document.querySelectorAll('#wiki iframe');
let job = null, latest = 0, onLink;

const downloads = {};
export function download(article) {
  const url = address(article);
  // dont ask twice, but try agsin if it failed.
  return downloads[url] ??= fetch(url).then(answer => answer.ok, () => false).then(ok => {
    if (!ok) delete downloads[url];
    return ok;
  });
}

export function prepare(article) {
  const url = address(article);
  if (job?.url !== url) {
    job = { url };
    job.ready = load(article, job);
  }
  return job;
}

async function load(article, mine) {
  mine.saved = await download(article);
  if (mine !== job) return;
  const old = spare.contentDocument;
  spare.contentWindow.location.replace(mine.url);
  // wait for the text and styles, not for the picrures.
  for (let tries = 0; tries < 1000 && mine === job; tries++) {
    await sleep(10);
    const page = spare.contentDocument;
    if (page !== old && page?.readyState !== 'loading' && page?.querySelector('#content') &&
        [...page.querySelectorAll('link[rel=stylesheet]')].every(link => link.sheet)) return connect(page);
  }
}

export async function openPage(article, follow) {
  const turn = ++latest;
  const mine = prepare(article);
  await mine.ready;
  // a newer click wims.
  if (turn !== latest) return false;
  job = null;
  onLink = follow;
  shown.classList.remove('shown');
  [shown, spare] = [spare, shown];
  shown.classList.add('shown');
  return mine.saved;
}

// wikipedia scripts are off, so do the small things oursekves.
function connect(page) {
  // a small pane puts the contents list in a menu.
  const contents = page.querySelector('#vector-toc');
  if (contents && !contents.offsetWidth) page.querySelector('#vector-page-titlebar-toc-unpinned-container')?.append(contents);
  // wikipedia folds the bottom tables if there are mote than one.
  const tables = page.querySelectorAll('table.autocollapse');
  if (tables.length > 1) tables.forEach(table => table.classList.add('mw-collapsed'));
  page.onsubmit = event => event.preventDefault();
  page.onclick = event => {
    const link = event.target.closest('a[href]');
    if (!link) {
      event.target.closest('.vector-toc-toggle')?.parentElement.classList.toggle('vector-toc-list-item-expanded');
      event.target.closest('th')?.closest('.mw-collapsible')?.classList.toggle('mw-collapsed');
    } else if (!link.getAttribute('href').startsWith('#')) {
      event.preventDefault();
      const target = parse(link);
      if (target) onLink(target);
    }
  };
}

// get the language and title out of a linl.
function parse(link) {
  const match = link.pathname.match(/^\/x\/(bs|hr|sr|sh)\.wikipedia\.org\/wiki\/(.+)/);
  if (match && !link.search) return { lang: match[1], title: decodeURIComponent(match[2]).replaceAll('_', ' ') };
}

function findLink(lang, titles) {
  const links = [...shown.contentDocument.querySelectorAll('a[href]')].filter(link => {
    const target = parse(link);
    return target?.lang === lang && titles.includes(target.title);
  });
  // links in the text are better than Links in a menu.
  const text = links.filter(link => link.closest('.mw-parser-output'));
  return text.find(link => link.offsetWidth) || text[0] || links[0];
}

export async function pointAt({ id, lang, title }, time) {
  const link = findLink(lang, [title]) || findLink(lang, await (await fetch(`/api/aliases?id=${id}`)).json());
  if (!link) return false;
  // open the menu or table if the link is hiddrn inside.
  for (let box = link.parentElement; box; box = box.parentElement) {
    box.classList.remove('mw-collapsed');
    if (box.matches('.vector-dropdown')) box.querySelector('input').checked = true;
  }
  link.style.cssText += ';background:#ffe066;outline:3px solid #ffb700';
  // jump there to learn the spot, then go back and scroll slowlu.
  const view = shown.contentWindow, from = view.scrollY, start = performance.now();
  link.scrollIntoView({ behavior: 'instant', block: 'center' });
  const distance = view.scrollY - from;
  for (let part = 0; part < 1;) {
    part = Math.min(1, (performance.now() - start) / time);
    view.scrollTo({ top: from + distance * part, behavior: 'instant' });
    await sleep(10);
  }
  return true;
}
