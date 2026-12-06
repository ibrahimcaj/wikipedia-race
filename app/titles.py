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

    def suggestions(self, lang, text):
        # match titles with spaces or underscores and any letter case.
        term = text.strip().replace("_", " ").casefold()
        # keep the exact title first.
        exact = self.db.execute("select title from articles where lang=? and folded=? order by id limit 5",
                                (lang, term)).fetchall()
        # fill the remaining spots with matches anywhere in the title.
        more = self.db.execute("select title from articles where lang=? and folded<>? and instr(folded,?)>0 "
                               "order by folded,id limit ?", (lang, term, term, 5 - len(exact)))
        return [row[0] for row in exact] + [row[0] for row in more]
