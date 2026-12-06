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
