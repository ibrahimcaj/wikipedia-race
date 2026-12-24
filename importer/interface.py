"""save wikipedia's own styles, icons and logos inside the project."""

import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from html import unescape
from urllib.parse import quote

from app.wiki import ASSETS, CACHE, fetch, localize
from .dumps import EDITIONS

# any long article works, because its own text is cut out below.
SAMPLES = {"sr": "Сарајево"}
MESSAGE = "<p>this article is not saved on this computer and wikipedia did not send it.</p>"
# each rule removes a part that belongs to the sample article.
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
# the article is already cut out, so uploaded pictures here are logos from the styles.
INTERFACE = re.compile(r"""/x/([\w.-]+)/((?:w/load\.php|w/resources/|static/|wikipedia/)[^"'\s)]+)""")


def template(page, title):
    for pattern, text in CUTS:
        page = re.sub(pattern, text, page, flags=re.S)
    # links hold the title in its encoded form.
    return page.replace(quote(title), "{{title}}").replace(title, "{{title}}")


def interface(body):
    links = {(host, unescape(path)) for host, path in INTERFACE.findall(body.decode())}
    # scripts are switched off, so there is no use in saving them.
    return {link for link in links if "only=scripts" not in link[1]}


def save(link):
    kind, body = fetch(*link)
    name = sha256("https://{}/{}".format(*link).encode()).hexdigest()
    if not (ASSETS / name).exists():
        shutil.copy(CACHE / name, ASSETS / name)
    return interface(body) if kind.startswith("text/css") else set()


if __name__ == "__main__":
    # start clean so old wikipedia styles do not mix with new ones.
    shutil.rmtree(ASSETS, ignore_errors=True)
    ASSETS.mkdir()
    # a few downloads at a time stay polite to wikipedia.
    with ThreadPoolExecutor(4) as pool:
        for lang in EDITIONS:
            host, title = f"{lang}.wikipedia.org", SAMPLES.get(lang, "Sarajevo")
            fetch(host, f"wiki/{quote(title)}")
            name = sha256(f"https://{host}/wiki/{quote(title)}".encode()).hexdigest()
            page = template((CACHE / name).read_bytes().split(b"\n", 1)[1].decode(), title)
            (ASSETS / f"{lang}.html").write_text(page)
            # styles point to more icons, so follow them once.
            styles = interface(localize(host, page.encode()))
            icons = set().union(*pool.map(save, styles)) - styles
            list(pool.map(save, icons))
            print(f"{lang}, {len(styles) + len(icons)} files", flush=True)
