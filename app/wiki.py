"""real wikipedia pages, saved on disk so a viewed route works offline."""

import re
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

CACHE = Path(__file__).resolve().parents[1] / ".cache" / "wiki"
# the server must never fetch from other sites.
HOST = r"[\w.-]+\.(?:wikipedia|wikimedia)\.org"
# styles and pictures must come from this server too, or offline pages lose them.
ROOT_URL = re.compile(rb"""((?:href|src|action|poster)=["']|url\(["']?)/(?!/)""")
FULL_URL = re.compile(rb"""(?<=["'(\s,])(?:https?:)?//(""" + HOST.encode() + rb""")/""")


def fetch(host, path):
    if not re.fullmatch(HOST, host):
        raise ValueError("not a wikipedia address")
    url = f"https://{host}/{path}"
    # hash the address because article names can be too long for a file name.
    file = CACHE / sha256(url.encode()).hexdigest()
    if not file.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        # all four editions must use the same current wikipedia layout.
        if path.startswith("wiki/"):
            url += ("&" if "?" in path else "?") + "useskin=vector-2022"
        # a broken download must not end up in the cache.
        with TemporaryDirectory(dir=CACHE) as temp:
            body = Path(temp) / "body"
            kind = subprocess.run(
                ["curl", "-gfsSL", "--compressed", "--retry", "2", "--max-time", "30",
                 "-A", "WikipediaRace/1.0 (ETF student graph project)",
                 "-w", "%{content_type}", "-o", body, url],
                check=True, capture_output=True).stdout
            # the browser needs the file type again when offline.
            saved = Path(temp) / "saved"
            saved.write_bytes(kind + b"\n" + (body.read_bytes() if body.exists() else b""))
            saved.replace(file)
    kind, body = file.read_bytes().split(b"\n", 1)
    if kind.startswith((b"text/html", b"text/css")):
        body = ROOT_URL.sub(rb"\1/x/" + host.encode() + rb"/", body)
        body = FULL_URL.sub(rb"/x/\1/", body)
        # wikipedia has a plainer layout for browsers without scripts.
        body = body.replace(b"client-nojs", b"client-js", 1)
    return kind.decode(), body
