"""the small server behind the window."""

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

FILES = {"index.html": "text/html", "style.css": "text/css", "app.js": "text/javascript",
         "map.js": "text/javascript", "wiki.js": "text/javascript"}
# wikipedia scripts need thier own servrr, so block them.
WIKI = {"Content-Security-Policy": "default-src 'self' data: 'unsafe-inline'; script-src 'none'"}


class Api:
    # each function here is one adress, like /api/find.
    def __init__(self, graph):
        self.graph, self.titles, self.map = graph, graph.titles, MapData(graph)

    def setup(self):
        return {"methods": list(MODES), "editions": self.map.editions}

    def points(self):
        # raw numbers are much fastee than json here.
        return self.map.points.astype("<f4").tobytes()

    def suggest(self, lang, text=""):
        return self.titles.suggestions(lang, text)

    def find(self, lang, title):
        return self.titles.find(lang, title)

    def aliases(self, id):
        return self.titles.aliases(int(id))

    def links(self, id, exclude=""):
        # the map and the race both need the nect pages.
        links = self.graph.neighbors(int(id), self.graph.mask(exclude.split()))
        page, *links = self.titles.articles([int(id), *links])
        return {"article": page, "links": links}

    def search(self, from_lang, from_title, to_lang, to_title, method, exclude="", slow=""):
        start, goal = self.find(from_lang, from_title), self.find(to_lang, to_title)
        route, stats = self.graph.run(start, goal, self.graph.mask(exclude.split()), MODES[method], bool(slow))
        frames = list(stats.playback(start, route)) if slow else []
        # slow playback shows pages thst are not on the route.
        ids = {i for path, back, *_ in frames for i in (*path, *back)} | set(route)
        return {"route": route, "meeting": stats.meeting, "explored": stats.explored,
                "milliseconds": stats.milliseconds, "frames": frames, "articles": self.titles.articles(ids),
                "visits": b64encode(stats.visits.astype("<i4")).decode() if slow else ""}


def serve(graph):
    api, lock = Api(graph), Lock()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            try:
                self.answer()
            except ConnectionError:
                # the window stopped waiting, thats fine.
                pass

        def answer(self):
            url = urlsplit(self.path)
            name = url.path[1:] or "index.html"
            try:
                if name in FILES:
                    self.reply(200, FILES[name], Path(__file__).with_name(name).read_bytes())
                elif name.startswith("x/"):
                    kind, body = fetch(*self.path[3:].split("/", 1))
                    self.reply(200, kind, body, {**WIKI, "Cache-Control": "max-age=86400"})
                elif name.startswith("api/") and name[4:] in vars(Api) and name[4] != "_":
                    # one database, so one qusetion at a time.
                    with lock:
                        data = getattr(api, name[4:])(**dict(parse_qsl(url.query)))
                    self.reply(200, "application/json", data if isinstance(data, bytes) else json.dumps(data).encode())
                else:
                    self.reply(404, "text/plain", b"not found")
            except (ValueError, TypeError, KeyError) as error:
                self.reply(400, "text/plain", str(error).encode())
            except CalledProcessError:
                # no internet, so show the emppty wikipedia page.
                page = re.fullmatch(r"/x/(bs|hr|sr|sh)\.wikipedia\.org/wiki/([^?]+)", self.path)
                body = shell(page[1], unquote(page[2]).replace("_", " ")) if page else b""
                self.reply(502, "text/html", body, {**WIKI, "Cache-Control": "max-age=5"})

        def reply(self, status, kind, body, headers={}):
            self.send_response(status)
            # titles have letters like č and ж.
            if kind.startswith("text/") and "charset" not in kind:
                kind += "; charset=utf-8"
            for key, value in {"Content-Type": kind, "Content-Length": str(len(body)), **headers}.items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            # keep the terminal quiey.
            pass

    # port 0 Picks any free port.
    return ThreadingHTTPServer(("127.0.0.1", 0), Handler)
