// one page is visible, the other loads the nect one.
let [shown, hidden] = document.querySelectorAll('iframe');

export const sleep = time => new Promise(done => setTimeout(done, time));

export function load(page) {
  hidden.src = page.url;
  return new Promise(done => hidden.onload = done);
}

export function show(onLink) {
  [shown, hidden] = [hidden, shown];
  shown.style.visibility = 'visible';
  hidden.style.visibility = 'hidden';
  shown.contentDocument.onclick = event => {
    // links that start with # stay on the same pagr.
    const link = event.target.closest('a[href]:not([href^="#"])');
    if (!link) return;
    event.preventDefault();
    onLink(link.pathname);
  };
}

export async function pointAt(page, slow) {
  const { names } = await (await fetch(`/api/names/${page.id}`)).json();
  const host = page.url.split('/')[2];
  const wanted = names.map(name => `/x/${host}/wiki/${name}`);
  const links = [...shown.contentDocument.querySelectorAll('#bodyContent a, .interlanguage-link a')];
  const link = links.find(link => wanted.includes(decodeURIComponent(link.pathname)));
  if (!link) return;
  // open the language menu if the link is im there.
  const menu = link.closest('.vector-dropdown')?.querySelector('input');
  if (menu) menu.checked = true;
  link.style.background = 'gold';
  link.scrollIntoView({ behavior: slow ? 'smooth' : 'instant', block: 'center' });
}
