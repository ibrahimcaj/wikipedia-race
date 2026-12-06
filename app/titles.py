"""article names and redirects from the local catalog."""

import sqlite3
from pathlib import Path


class Titles:
    def __init__(self, folder):
        # open read-only so searches cannot change the catalog.
        self.db = sqlite3.connect((Path(folder).resolve() / "titles.db").as_uri() + "?mode=ro", uri=True)
        # use the snapshot totals to check the graph files.
        self.size, self.edges = self.db.execute("select vertices, edges from snapshot").fetchone()
        # keep the end just past the last id for easy slicing.
        self.bounds = {lang: (low, high + 1) for lang, low, high in self.db.execute(
            "select lang,min(id),max(id) from articles group by lang")}
