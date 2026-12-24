"""answer the window's requests on this computer."""

import json
import re
from base64 import b64encode
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from subprocess import CalledProcessError
from threading import Lock
from urllib.parse import parse_qsl, unquote, urlsplit

from ..graph import MODES
from ..map_data import MapData
from ..wiki import fetch, shell

FILES = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
         "/app.js": ("app.js", "text/javascript"), "/map.js": ("map.js", "text/javascript"),
         "/wiki.js": ("wiki.js", "text/javascript")}
# wikipedia's scripts expect its own servers, so keep them off.
WIKI_POLICY = "default-src 'self' data: 'unsafe-inline'; script-src 'none'"


class Api:
    def __init__(self, graph):
        self.graph = graph
        self.titles = graph.titles
        self.map = MapData(graph)

    def setup(self):
        return {"methods": list(MODES), "editions": self.map.editions}

    def points(self):
        # raw numbers load much faster than json for 1.5 million points.
        return self.map.points.astype("<f4").tobytes()

    def suggest(self, lang, text=""):
        return self.titles.suggestions(lang, text)

    def find(self, lang, title):
        return self.titles.find(lang, title)

    def aliases(self, id):
        return self.titles.aliases(int(id))

    def links(self, id, exclude=""):
        # the map and the race both need the pages one click away.
        links = self.graph.neighbors(int(id), self.graph.mask(exclude.split()))
        names = self.titles.articles([int(id), *links])
        return {"article": names[0], "links": names[1:]}

    def search(self, from_lang, from_title, to_lang, to_title, method, exclude="", slow=""):
        start = self.titles.find(from_lang, from_title)
        goal = self.titles.find(to_lang, to_title)
        blocked = self.graph.mask(exclude.split())
        route, stats = self.graph.run(start, goal, blocked, MODES[method], bool(slow))
        frames = list(stats.playback(start, route)) if slow else []
        # playback shows branches that are not on the final route.
        ids = {i for path, back, *_ in frames for i in (*path, *back)} | set(route)
        return {"route": route, "meeting": stats.meeting, "explored": stats.explored,
                "milliseconds": stats.milliseconds, "frames": frames,
                "visits": b64encode(stats.visits.astype("<i4").tobytes()).decode() if slow else "",
                "articles": self.titles.articles(ids)}


def serve(graph):
    api, lock = Api(graph), Lock()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            try:
                self.answer()
            except ConnectionError:
                # the window drops old pictures when it opens the next page.
                pass

        def answer(self):
            url = urlsplit(self.path)
            try:
                if url.path in FILES:
                    name, kind = FILES[url.path]
                    self.reply(200, kind, (Path(__file__).parent / name).read_bytes())
                elif url.path.startswith("/x/"):
                    # page downloads run side by side, so they stay outside the lock.
                    kind, body = fetch(*self.path[3:].split("/", 1))
                    self.reply(200, kind, body, {"Content-Security-Policy": WIKI_POLICY,
                                                 "Cache-Control": "max-age=86400"})
                elif url.path in ("/api/setup", "/api/points", "/api/suggest", "/api/find",
                                  "/api/aliases", "/api/links", "/api/search"):
                    # the catalog has one shared database connection.
                    with lock:
                        data = getattr(api, url.path[5:])(**dict(parse_qsl(url.query)))
                    if isinstance(data, bytes):
                        self.reply(200, "application/octet-stream", data)
                    else:
                        self.reply(200, "application/json", json.dumps(data).encode())
                else:
                    self.reply(404, "text/plain", b"not found")
            except (ValueError, TypeError, KeyError) as error:
                self.reply(400, "text/plain", str(error).encode())
            except CalledProcessError:
                article = re.fullmatch(r"/x/(bs|hr|sr|sh)\.wikipedia\.org/wiki/([^?]+)", self.path)
                body = shell(article[1], unquote(article[2]).replace("_", " ")) if article else b""
                # the pane asks twice, so let it reuse this answer for a moment.
                self.reply(502, "text/html", body, {"Content-Security-Policy": WIKI_POLICY,
                                                    "Cache-Control": "max-age=5"})

        def reply(self, status, kind, body, headers={}):
            self.send_response(status)
            # titles use letters outside plain ascii.
            if kind.startswith("text/") and "charset" not in kind:
                kind += "; charset=utf-8"
            for name, value in {"Content-Type": kind, "Content-Length": len(body), **headers}.items():
                self.send_header(name, str(value))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            # each page loads many pictures, which would flood the terminal.
            pass

    # port zero picks a free port, so two windows can run together.
    return ThreadingHTTPServer(("127.0.0.1", 0), Handler)
