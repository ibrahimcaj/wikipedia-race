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
