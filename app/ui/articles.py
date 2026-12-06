"""choose a language and an article."""

import tkinter as tk
from tkinter import ttk


class ArticleField(ttk.Frame):
    def __init__(self, parent, titles, lang, title):
        # share the same title picker between the start and goal fields.
        super().__init__(parent)
        self.titles = titles
        # give extra width to the title and keep the language code narrow.
        self.columnconfigure(1, weight=1)
        # offer only editions present in this graph.
        self.language = ttk.Combobox(self, values=sorted(titles.bounds), state="readonly", width=4)
        self.language.set(lang)
        self.language.grid(row=0, column=0)
        # watch the entry text so typing can refresh the suggestions.
        self.name = tk.StringVar(self, value=title)
        self.title = ttk.Entry(self, textvariable=self.name)
        self.title.grid(row=0, column=1, sticky="ew")
        # keep the list selection when focus moves back to the entry.
        self.matches = tk.Listbox(self, exportselection=False)
        # open matches by mouse or move into them with the down key.
        self.title.bind("<Button-1>", self.open)
        self.title.bind("<Down>", self.focus_matches)
        # a new edition or a new letter needs a fresh lookup.
        self.language.bind("<<ComboboxSelected>>", self.open)
        self.name.trace_add("write", self.refresh)
        # accept the highlighted article with a click or enter.
        self.matches.bind("<ButtonRelease-1>", self.choose)
        self.matches.bind("<Return>", self.choose)
        # let escape close either half of the picker.
        for widget in (self.title, self.matches):
            widget.bind("<Escape>", lambda _: self.matches.grid_remove())
            # wait for focus to settle before deciding to hide the list.
            widget.bind("<FocusOut>", lambda _: self.after_idle(self.close_if_outside))

    def open(self, _=None):
        # keep typing in the entry while the matches are visible.
        self.title.focus_set()
        self.matches.grid(row=1, column=1, sticky="ew")
        self.refresh()

    def refresh(self, *_):
        # skip the lookup when the list is hidden.
        if not self.matches.winfo_manager():
            return
        # use the current edition and the whole typed phrase.
        names = self.titles.suggestions(self.language.get(), self.name.get())
        # fit the list to the matches and replace the old rows.
        self.matches.configure(height=max(1, len(names)))
        self.matches.delete(0, "end")
        self.matches.insert("end", *names)

    def focus_matches(self, _):
        # open the list before selecting its first match.
        self.open()
        if self.matches.size():
            self.matches.focus_set()
            self.matches.selection_set(0)
        # consume the key so the default binding cannot move twice.
        return "break"

    def choose(self, _):
        # clicking empty space may leave no article selected.
        selected = self.matches.curselection()
        if selected:
            # hide matches before changing the text to avoid another lookup.
            self.matches.grid_remove()
            self.name.set(self.matches.get(selected[0]))
            self.title.focus_set()
        return "break"

    def close_if_outside(self):
        # keep matches open when focus moves between entry and list.
        if self.focus_get() not in (self.title, self.matches):
            self.matches.grid_remove()

    def selected(self):
        # resolve typed titles too, even if no suggestion was clicked.
        self.matches.grid_remove()
        return self.titles.find(self.language.get(), self.title.get())
