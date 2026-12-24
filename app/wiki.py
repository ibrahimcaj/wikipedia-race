"""get wikipedia pages and keep them on disk."""

import re
import subprocess
from hashlib import sha256
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

# assets come with the project, the cache fills up as you brpwse.
ASSETS = Path(__file__).with_name("assets")
CACHE = Path(__file__).resolve().parents[1] / ".cache" / "wiki"
# never downlosd from other sites.
HOST = r"[\w.-]+\.(?:wikipedia|wikimedia)\.org"
ROOT_URL = re.compile(rb"""((?:href|src|srcset|action|poster)=["']|url\(["']?)/(?!/)""")
FULL_URL = re.compile(rb"""(?<=["'(\s,])(?:https?:)?//(""" + HOST.encode() + rb""")/""")


def file_name(host, path):
    # some titles are too long for a file nsme, a hash is not.
    return sha256(f"https://{host}/{path}".encode()).hexdigest()


def fetch(host, path):
    if not re.fullmatch(HOST, host):
        raise ValueError("not a wikipedia address")
    name = file_name(host, path)
    file = ASSETS / name if (ASSETS / name).exists() else CACHE / name
    if not file.exists():
        # ask for the same new layoit in all four languages.
        skin = ("&" if "?" in path else "?") + "useskin=vector-2022" if path.startswith("wiki/") else ""
        download(f"https://{host}/{path}{skin}", file)
    # the first line is the type, the Rest is the file.
    kind, body = file.read_bytes().split(b"\n", 1)
    if kind.startswith((b"text/html", b"text/css")):
        body = localize(host, body)
    return kind.decode(), body


def download(url, file):
    CACHE.mkdir(parents=True, exist_ok=True)
    # work in a temp folder so a brokrn download is never saved.
    with TemporaryDirectory(dir=CACHE) as temp:
        body, saved = Path(temp) / "body", Path(temp) / "saved"
        body.touch()
        kind = subprocess.run(
            ["curl", "-gfsSL", "--compressed", "--retry", "2", "--connect-timeout", "5", "--max-time", "30",
             "-A", "WikipediaRace/1.0 (ETF student graph project)", "-w", "%{content_type}", "-o", body, url],
            check=True, capture_output=True).stdout
        saved.write_bytes(kind + b"\n" + body.read_bytes())
        saved.replace(file)


def localize(host, body):
    # point all links to our own servet.
    body = ROOT_URL.sub(rb"\1/x/" + host.encode() + rb"/", body)
    body = FULL_URL.sub(rb"/x/\1/", body)
    # without this wikipedia shows its plain no script layout.
    return body.replace(b"client-nojs", b"client-js", 1)


def shell(lang, title):
    # the real layout with just the title filled im.
    page = (ASSETS / f"{lang}.html").read_text().replace("{{title}}", escape(title))
    return localize(f"{lang}.wikipedia.org", page.encode())
