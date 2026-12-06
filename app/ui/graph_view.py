"""draw the graph and the current route."""

import tkinter as tk

import numpy as np

from ..map_data import MapData, pixels


def photo(shades):
    # tkinter can read these grey pixels as a single image.
    h, w = shades.shape
    return tk.PhotoImage(data=f"P5\n{w} {h}\n255\n".encode() + shades.tobytes())


class GraphView(tk.Canvas):
    def __init__(self, parent, graph):
        super().__init__(parent, width=640, height=490, background="black", highlightthickness=0)
        # keep article positions so searches can reuse the same map.
        self.graph = graph
        self.map = MapData(graph)
        # keep both branches separate until playback shows them joined.
        self.route = []
        self.backward = ()
        self.visits = ()
        # track the search highlight separately from the user's click.
        self.current = None
        self.selected = None
        # wait for the canvas size before building the background.
        self.pending = None
        self.image = None
        # resize and mouse clicks both need screen coordinates.
        self.bind("<Configure>", self.schedule_resize)
        self.bind("<Button-1>", self.inspect)

    def schedule_resize(self, _):
        # several resize events can share one redraw.
        if self.pending is None:
            self.pending = self.after_idle(self.resize)

    def inspect(self, event):
        # picking a point needs the first map to be ready.
        if self.image is None:
            return
        # squared distance finds the nearest article without square roots.
        diff = self.points - (event.x, event.y)
        distances = np.einsum("ij,ij->i", diff, diff)
        article = int(np.argmin(distances))
        # eight pixels is close enough to count as a hit.
        self.selected = article if distances[article] <= 64 else None
        self.draw()

    def resize(self):
        # another resize can now be scheduled.
        self.pending = None
        w, h = self.winfo_width(), self.winfo_height()
        # one scale for both axes keeps the clouds round.
        scale = min(w / 3.0, h / 2.35)
        self.center = (w // 2, h // 2)
        # place article ids and edition labels in the same coordinate system.
        self.points = self.map.points * scale + self.center
        self.labels = {lang: np.array(pos) * scale + self.center for lang, pos in self.map.editions.items()}
        # save the grey background for the next playback frame.
        self.shades = pixels(self.points, w, h).reshape(h, w)
        self.image = photo(self.shades)
        self.draw()

    def highlight(self, route, row=None):
        # split at the meeting row so each side can draw its own path.
        self.route = route if row is None else route[:row + 1]
        self.backward = () if row is None else route[row:]
        # discard marks from the previous search or click.
        self.visits = ()
        self.current = None if row is None else route[row]
        self.selected = None
        self.draw()
