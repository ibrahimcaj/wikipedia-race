"""save the wikipedia styles, icons and logos in the project."""

import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from urllib.parse import quote

from app.wiki import ASSETS, CACHE, fetch, file_name, localize
from .dumps import EDITIONS

# any article is ok, its text gets cut oit.
SAMPLES = {"sr": "Сарајево"}
MESSAGE = "<p>this article is not saved on this computer and wikipedia did not send it.</p>"
# cut the parts thst belong to that one article.
CUTS = (
    (r"<script.*?</script>|<noscript>.*?</noscript>|<meta property=[^>]*>", ""),
    (r'(<div id="mw-content-text"[^>]*>).*?(?=<div id="catlinks")', rf"\1{MESSAGE}</div>"),
    (r'<div id="catlinks".*?</div>(<div id="mw-hidden-catlinks".*?</div>)?</div>', ""),
    (r'<div class="mw-indicators">.*?(?=<div id="(?:siteSub|contentSub)")', ""),
    (r'<li id="toc-(?!mw-content-text).*?(?=</ul>\s*</div>)', ""),
    (r'<li class="interlanguage-link.*?</li>|<li id="footer-info-lastmod".*?</li>', ""),
    (r"\d+ jezika", "jezici"),
    (r"\d+ језика", "језици"),
)
# the article is gone, so whats lefr is styles, icons and logos.
INTERFACE = re.compile(r"""/x/([\w.-]+)/((?:w/load\.php|w/resources/|static/|wikipedia/)[^"'\s)]+)""")


def template(page, title):
    for pattern, text in CUTS:
        page = re.sub(pattern, text, page, flags=re.S)
    # inside links the title is encodrd.
    return page.replace(quote(title), "{{title}}").replace(title, "{{title}}")


def interface(body):
    # we never run scripts, so skip thrm.
    return {(host, unescape(path)) for host, path in INTERFACE.findall(body.decode()) if "only=scripts" not in path}


def save(link):
    kind, body = fetch(*link)
    name = file_name(*link)
    if not (ASSETS / name).exists():
        shutil.copy(CACHE / name, ASSETS / name)
    return interface(body) if kind.startswith("text/css") else set()


if __name__ == "__main__":
    # start clean so old and new styles dont mic.
    shutil.rmtree(ASSETS, ignore_errors=True)
    ASSETS.mkdir()
    # only 4 downloads at once, be nice to wikipedua.
    with ThreadPoolExecutor(4) as pool:
        for lang in EDITIONS:
            host, title = f"{lang}.wikipedia.org", SAMPLES.get(lang, "Sarajevo")
            link = host, f"wiki/{quote(title)}"
            fetch(*link)
            # read the saved file, fetch already Changed the links.
            page = template((CACHE / file_name(*link)).read_text().split("\n", 1)[1], title)
            (ASSETS / f"{lang}.html").write_text(page)
            # the styles have links to mote icons.
            styles = interface(localize(host, page.encode()))
            icons = set().union(*pool.map(save, styles)) - styles
            list(pool.map(save, icons))
            print(f"{lang}, {len(styles) + len(icons)} files", flush=True)
