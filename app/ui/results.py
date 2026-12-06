"""display search results and follow links during a race."""

import tkinter as tk
from tkinter import ttk


class Results(ttk.Frame):
    def __init__(self, parent, graph):
        super().__init__(parent)
        # use one catalog for race choices and search results.
        self.graph = graph
        self.labels = graph.titles.labels
        # wrap long article names inside the results column.
        self.status = ttk.Label(self, wraplength=330)
        self.status.pack(anchor="w")
        # one list serves both the route and the next race choices.
        self.rows = tk.StringVar()
        self.list = tk.Listbox(self, listvariable=self.rows, width=56, height=9, exportselection=False)
        # link the scrollbar and list so either can move the view.
        scrollbar = ttk.Scrollbar(self, command=self.list.yview)
        scrollbar.pack(side="right", fill="y")
        self.list.configure(yscrollcommand=scrollbar.set)
        self.list.pack(fill="both", expand=True)
        # a double click or enter follows the selected race link.
        self.list.bind("<Double-Button-1>", self.move)
        self.list.bind("<Return>", self.move)
        self.reset()

    def reset(self):
        # discard the old race and its displayed path before a new run.
        self.trail = []
        self.path = []
        self.rows.set(())

    def show_path(self, path, toward_goal=(), row=None):
        # keep the shared part when the search changes branches.
        shared = 0
        limit = min(len(self.path), len(path))
        while shared < limit and self.path[shared] == path[shared]:
            shared += 1
        # remove rows beyond the part this branch still shares.
        if shared < self.list.size():
            self.list.delete(shared, "end")
        # look up names only for the new end of the branch.
        if shared < len(path):
            self.list.insert("end", *self.labels(path[shared:]))
        # keep this path for the next frame and clear its old highlight.
        self.path = path
        self.list.selection_clear(0, "end")
        if toward_goal:
            # the blank row is the gap between the two searches.
            self.list.insert("end", "", *self.labels(toward_goal))
            # allow for the blank row when selecting the target side.
            if row is not None and row >= len(path):
                row += 1
        # ordinary bfs ends on the target row.
        if row is None and path:
            row = len(path) - 1
        if row is not None:
            # scroll the selected article into view even on a long route.
            self.list.selection_set(row)
            self.list.see(row)
