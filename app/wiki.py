"""get wikipedia pages and keep them on disk."""

import re
import subprocess
from hashlib import md5
from html import escape
from pathlib import Path
from tempfile import mktemp

# assets come with the project, the cache fills up as you brpwse.
ASSETS = Path(__file__).with_name("assets")
CACHE = Path(__file__).parents[1] / ".cache" / "wiki"
CACHE.mkdir(parents=True, exist_ok=True)


def fetch(url):
    # titles can be too long for a file nsme, so use a hash.
    name = md5(url.encode()).hexdigest()
    file = ASSETS / name if (ASSETS / name).exists() else CACHE / name
    if not file.exists():
        # write to a temp file first, so nobody reads half a pagr. curl adds the file type as the last line.
        new = Path(mktemp(dir=CACHE))
        new.write_bytes(subprocess.run(
            ["curl", "-gfsSL", "--compressed", "--max-time", "10", "-A", "WikipediaRace/1.0 (ETF student graph project)",
             "-w", "\n%{content_type}", url + "&useskin=vector-2022"], check=True, capture_output=True).stdout)
        new.rename(file)
    body, kind = file.read_bytes().rsplit(b"\n", 1)
    if kind.startswith(b"text"):
        body = local_links(body.decode(), url.split("/")[2])
    return body, kind.decode()


def local_links(text, host):
    # make all links go to our own servet.
    text = re.sub(r'((?:href|src|srcset)="|url\()/(?!/)', rf"\1/x/{host}/", text)
    text = re.sub(r"(https?:)?//([a-z]+\.wiki(pedia|media)\.org)/", r"/x/\2/", text)
    return text.replace("client-nojs", "client-js")


def empty_page(host, title):
    # the real layout with just the title filled im.
    page = (ASSETS / f"{host}.html").read_text().replace("{{title}}", escape(title.replace("_", " ")))
    return local_links(page, host)
