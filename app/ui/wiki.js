// show wikipedia pages and point at the link to the next one.
const frame = document.querySelector('#wiki');
export const sleep = time => new Promise(done => setTimeout(done, time));
const address = ({ lang, title }) => `/x/${lang}.wikipedia.org/wiki/${encodeURIComponent(title.replaceAll(' ', '_'))}`;
let latest = 0;

// load early so the next step does not wait for the network.
export const preload = article => fetch(address(article)).then(answer => answer.ok, () => false);

export async function openPage(article, onLink) {
  const mine = ++latest;
  // keep the old page visible until the new one is ready.
  const ready = await preload(article);
  // a newer click wins over a slow download.
  if (mine !== latest) return false;
  frame.style.pointerEvents = '';
  if (!ready) {
    frame.srcdoc = '<p style="font:16px sans-serif">this page is not saved and wikipedia did not send it.</p>';
    return false;
  }
  frame.removeAttribute('srcdoc');
  const old = frame.contentDocument;
  // an early click would leave the page before the race can count it.
  frame.style.pointerEvents = 'none';
  frame.contentWindow.location.replace(address(article));
  // pictures may take long, but scrolling needs just the text and styles.
  for (let tries = 0; tries < 400; tries++) {
    await sleep(50);
    if (mine !== latest) return false;
    const page = frame.contentDocument;
    if (page && page !== old && page.readyState !== 'loading' && page.querySelector('#content') &&
        [...page.querySelectorAll('link[rel=stylesheet]')].every(link => link.sheet)) break;
  }
  const page = frame.contentDocument;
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
  frame.style.pointerEvents = '';
  return true;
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
  const links = [...frame.contentDocument.querySelectorAll('a[href]')].filter(link => {
    const target = parse(link);
    return target && target.lang === lang && names.has(target.title);
  });
  // a link in the article text is easier to follow than one in a menu.
  const text = links.filter(link => link.closest('.mw-parser-output'));
  return text.find(link => link.getClientRects().length) || text[0] || links[0];
}

export async function pointAt({ id, lang, title }) {
  const link = findLink(lang, [title]) ||
    findLink(lang, await fetch(`/api/aliases?id=${id}`).then(answer => answer.json()));
  if (!link) return false;
  // the link may sit in a closed menu or a folded table.
  for (let box = link.parentElement; box; box = box.parentElement) {
    box.classList.remove('mw-collapsed');
    if (box.matches('.vector-dropdown')) box.querySelector('input[type=checkbox]').checked = true;
  }
  link.style.cssText += ';background:#ffe066;outline:3px solid #ffb700;border-radius:2px';
  link.scrollIntoView({ behavior: 'smooth', block: 'center' });
  // move on once the page has stopped moving.
  let last = null, still = 0;
  for (let tries = 0; tries < 50 && still < 4; tries++) {
    await sleep(100);
    const { top } = link.getBoundingClientRect();
    still = top === last ? still + 1 : 0;
    last = top;
  }
  return true;
}
