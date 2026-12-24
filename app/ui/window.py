"""the window and everything it asks fpr."""

from io import BytesIO
from pathlib import Path
from subprocess import CalledProcessError
from urllib.parse import quote

import webview
from bottle import Bottle, abort, request, response, static_file

from ..graph import MODES, ROOT, Graph
from ..map_data import MapData
from ..wiki import empty_page, fetch

graph = Graph(ROOT / "data")
titles = graph.titles
places = MapData(graph)
app = Bottle()


def pages(ids):
    return [{"id": id, "label": f"({lang}) {title}", "url": f"/x/{lang}.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}"}
            for id, lang, title in titles.articles(ids)]


def blocked():
    return graph.mask(request.query.getall("exclude"))


@app.get("/")
@app.get("/<name>")
def file(name="index.html"):
    return static_file(name, Path(__file__).parent)


@app.get("/api/setup")
def setup():
    return {"methods": list(MODES), "editions": places.editions}


@app.get("/api/points")
def points():
    # raw numbers are fastet than json. a file gets sent in small parts.
    return BytesIO(places.points.tobytes())


@app.get("/api/suggest")
def suggest():
    return {"names": titles.suggestions(request.query.lang, request.query.text)}


@app.get("/api/find/x/<lang>.wikipedia.org/wiki/<title:path>")
def find(lang, title):
    return pages([titles.find(lang, title)])[0]


@app.get("/api/names/<id:int>")
def names(id):
    # a link can use an old name of the articlr.
    return {"names": [title.replace(" ", "_") for title in [titles.articles([id])[0][2], *titles.aliases(id)]]}


@app.get("/api/links/<id:int>")
def links(id):
    return {"page": pages([id])[0], "links": sorted(pages(graph.neighbors(id, blocked())), key=lambda page: page["label"])}


@app.get("/api/search")
def search():
    ask = request.query
    start, goal = titles.find(ask.from_lang, ask.from_title), titles.find(ask.to_lang, ask.to_title)
    route, stats = graph.run(start, goal, blocked(), MODES[ask.method])
    # first the tested articles, then the finished routr.
    steps = list(stats.playback(start)) if ask.slow else []
    steps += [(route, [], row, stats.explored, stats.milliseconds) for row in range(len(route))]
    ids = {id for path, back, *_ in steps for id in path + back}
    return {"route": route, "steps": steps, "explored": stats.explored, "time": stats.milliseconds,
            "visits": stats.visits.tolist() if ask.slow else [], "pages": {page["id"]: page for page in pages(ids)}}


@app.get("/x/<host:re:[a-z]+[.]wiki(pedia|media)[.]org>/<path:path>")
def wiki(host, path):
    # wikipedia scripts dont work here, so turn them ofc.
    response.set_header("Content-Security-Policy", "script-src 'none'")
    try:
        body, response.content_type = fetch(f"https://{host}/{quote(path, '/:,@')}?{request.query_string}")
        return body
    except CalledProcessError:
        # no internet. articles get the empty page, pictures get nothinh.
        return empty_page(host, path.removeprefix("wiki/")) if path.startswith("wiki/") else abort(404)


@app.error(404)
@app.error(500)
def failed(error):
    return str(error.exception or "this is not an article")


if __name__ == "__main__":
    webview.create_window("wikipedia race", app, width=1500, height=900)
    webview.start()
