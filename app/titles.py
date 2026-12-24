"""article names and redirects from the local catalog."""

import sqlite3
from pathlib import Path


class Titles:
    def __init__(self, folder):
        # open read-only so searches cannot change the catalog.
        self.db = sqlite3.connect((Path(folder).resolve() / "titles.db").as_uri() + "?mode=ro", uri=True,
                                  # the server answers each request in its own thread.
                                  check_same_thread=False)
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

    def find(self, lang, name):
        # accept the spelling used in wiki links too.
        name = name.strip().replace("_", " ")
        # prefer the exact spelling if several titles differ only in case.
        row = self.db.execute("select id,title from articles where lang=? and folded=? "
                              "order by (title=?) desc, id limit 1", (lang, name.casefold(), name)).fetchone()
        if row and row[1] == name:
            return row[0]
        # old names may still work.
        alias = self.db.execute("select id from aliases where lang=? and title=?", (lang, name)).fetchone()
        # use the redirect first, then fall back to the case-free match.
        if alias or row:
            return (alias or row)[0]
        # tell the caller which edition and title failed.
        raise ValueError(f'article not found in {lang}: {name or "(empty)"}')

    def aliases(self, article):
        # a page may link to an old name of the next article.
        return [row[0] for row in self.db.execute("select title from aliases where id=?", (article,))]

    def articles(self, ids):
        # sqlite needs regular integers for the id lookups.
        ids = [int(v) for v in ids]
        found = {}
        # small batches fit the query limit.
        for i in range(0, len(ids), 500):
            batch = ids[i:i + 500]
            marks = ",".join("?" for _ in batch)
            for row in self.db.execute(f"select id,lang,title from articles where id in ({marks})", batch):
                found[row[0]] = row
        # sqlite returns rows out of order, but a route needs its own order.
        return [found[v] for v in ids]

    def labels(self, ids):
        # include the edition to tell same-named articles apart.
        return [f"({lang}) {title}" for _, lang, title in self.articles(ids)]
