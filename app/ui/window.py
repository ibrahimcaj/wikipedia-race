"""select two articles and start a search or race."""

import sqlite3
import sys
import tkinter as tk
from tkinter import ttk

from .articles import ArticleField
from .graph_view import GraphView
from ..graph import Graph, MODES, ROOT
from .results import Results


class Window:
    def __init__(self, root, graph):
        # share the graph and keep the pending playback timer.
        self.graph = graph
        self.timer = None
        # start with a fast search unless playback is requested.
        self.slow = tk.BooleanVar(value=False)
        root.title("wikipedia race")
        # give spare window space to the map and results.
        root.columnconfigure(2, weight=1)
        root.rowconfigure(5, weight=1)

        # fill both endpoints so the first search is ready to run.
        self.start = ArticleField(root, graph.titles, "bs", "Sarajevo")
        self.goal = ArticleField(root, graph.titles, "hr", "Zagreb")
        # start with bidirectional bfs for the default search.
        self.method = ttk.Combobox(root, values=tuple(MODES), state="readonly")
        self.method.current(0)
        filters = ttk.Frame(root)
        # one checkbox per edition lets the player block a whole language.
        self.languages = {lang: tk.BooleanVar() for lang in graph.titles.bounds}
        for lang, enabled in self.languages.items():
            ttk.Checkbutton(filters, text=lang, variable=enabled).pack(side="left")
        # line up the field labels with their controls.
        for row, (label, control) in enumerate((("from", self.start), ("to", self.goal),
                                                ("method", self.method), ("exclude languages", filters))):
            ttk.Label(root, text=label).grid(row=row, column=0, sticky="w")
            control.grid(row=row, column=1, sticky="ew")

        # keep the two actions together under the input fields.
        actions = ttk.Frame(root)
        actions.grid(row=4, columnspan=2, sticky="w")
        ttk.Checkbutton(actions, text="slow playback", variable=self.slow).pack(anchor="w")
        # race and search use the same endpoints and exclusions.
        ttk.Button(actions, text="search", command=self.search).pack(fill="x")
        ttk.Button(actions, text="race", command=lambda: self.search(race=True)).pack(fill="x")
        # leave room for the route or the player's next moves.
        self.results = Results(root, graph)
        self.results.grid(row=5, columnspan=2, sticky="nsew")

        # let the map span the full height of the controls.
        self.canvas = GraphView(root, graph)
        self.canvas.grid(row=0, column=2, rowspan=6, sticky="nsew")

    def search(self, race=False):
        # stop the old timer before it can overwrite a new result.
        if self.timer is not None:
            self.canvas.after_cancel(self.timer)
            self.timer = None
        # clear the last route from both the list and the map.
        self.results.reset()
        self.canvas.highlight([])
        # use one exclusion mask for search and race moves.
        languages = [lang for lang, checked in self.languages.items() if checked.get()]
        blocked = self.graph.mask(languages)
        # races count clicks.
        mode = 0 if race else MODES[self.method.get()]
        try:
            # resolve both typed names before starting the search.
            start, goal = self.start.selected(), self.goal.selected()
            # save the visit order only when it will be played back.
            route, stats = self.graph.run(start, goal, blocked, mode,
                                          record=self.slow.get() and not race)
        except ValueError as error:
            # show input errors beside the controls so the user can retry.
            self.results.status.configure(text=str(error))
            return
        # animate recorded visits or show the finished route right away.
        if len(stats.visits):
            self.play(stats, start, route, mode, lambda: self.show_result(route, stats, race, blocked))
        else:
            self.show_result(route, stats, race, blocked)

    def play(self, stats, source, route, mode, finish):
        # use the real visit order, with longer pauses for short searches.
        frames = stats.playback(source, route)
        delay = 450 if stats.explored <= 8 else 160

        def frame():
            # this timer has fired and can no longer be cancelled.
            self.timer = None
            step = next(frames, None) if self.slow.get() else None
            # finish early if the user switches playback off.
            if step is None:
                finish()
                return
            # keep the map and the list on the same recorded visit.
            path, toward_goal, row, explored, elapsed = step
            self.canvas.visits = stats.visits[:explored]
            self.canvas.current = path[row] if row < len(path) else toward_goal[0]
            # draw each live branch in its own direction.
            self.canvas.route = path if mode == 0 else []
            self.canvas.backward = toward_goal
            self.canvas.draw()
            # use the active branch for the click count in this frame.
            self.results.show_path(path, toward_goal, row)
            self.show_stats(path if row < len(path) else toward_goal, explored, elapsed)
            # let the window handle clicks before drawing the next frane.
            self.timer = self.canvas.after(delay, frame)

        # show the first visit without waiting for a timer.
        frame()

    def show_stats(self, route, explored, milliseconds):
        # count links between pages, including zero for a single page.
        summary = f"{len(route)-1} clicks" if route else "no path exists with these settings"
        self.results.status.configure(text=f"{summary}, {explored:,} explored, {milliseconds:.2f} ms")

    def show_result(self, route, stats, race, blocked):
        self.show_stats(route, stats.explored, stats.milliseconds)
        # highlight the meeting page only in search results.
        row = route.index(stats.meeting) if stats.meeting >= 0 and not race else None
        # keep the solution hidden while the player races.
        self.canvas.highlight([] if race else route, row if self.slow.get() else None)
        if race and route:
            self.results.start_race(route, blocked)
        # the results list selects the target if there is no meeting row.
        else:
            self.results.show_path(route, row=row)


if __name__ == "__main__":
    try:
        # allow a different snapshot folder on the command line.
        graph = Graph(sys.argv[1] if len(sys.argv) > 1 else ROOT / "data")
    except (OSError, ValueError, MemoryError, sqlite3.Error) as error:
        # stop before opening a window if the graph cannot be read.
        sys.exit(f"could not load the graph or search engine. {error}")
    root = tk.Tk()
    window = Window(root, graph)
    # wait for the first window layout before running the demo search.
    root.after_idle(window.search)
    root.mainloop()
