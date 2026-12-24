"""open the race in a desktop window."""

import sqlite3
import sys
from threading import Thread

import webview

from ..graph import Graph, ROOT
from .server import serve

if __name__ == "__main__":
    try:
        # you can give anither data folder.
        graph = Graph(sys.argv[1] if len(sys.argv) > 1 else ROOT / "data")
    except (OSError, ValueError, MemoryError, sqlite3.Error) as error:
        sys.exit(f"could not load the graph or search engine. {error}")
    server = serve(graph)
    # the mac window must own the main thread.
    Thread(target=server.serve_forever, daemon=True).start()
    webview.create_window("wikipedia race", f"http://127.0.0.1:{server.server_port}", width=1500, height=900)
    webview.start()
