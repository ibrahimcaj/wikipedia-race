"""draw the graph and the current route."""

import tkinter as tk

import numpy as np

from ..map_data import MapData, pixels


MARKER_WIDTH = 1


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
        self.selected_title = tk.StringVar(self)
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
        label = ""
        if self.selected is not None:
            name, = self.graph.titles.labels([article])
            # adjacent offsets count the links drawn for this page.
            offsets, _ = self.graph.outgoing
            count = int(offsets[article + 1] - offsets[article])
            label = f"{name} ({count})"
        self.selected_title.set(label)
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
        self.selected_title.set("")
        self.draw()

    def draw(self):
        # wait until there is an image to draw on.
        if self.image is None:
            return
        # clear old marks and reuse the background image.
        self.delete("all")
        self.frame = self.image
        if len(self.visits):
            # many articles can share one pixel.
            layer = self.shades.copy()
            h, w = layer.shape
            # turn explored ids into pixels and keep them inside the image.
            x, y = self.points[self.visits].astype(int).T
            layer[y.clip(0, h-1), x.clip(0, w-1)] = 255
            self.frame = photo(layer)
        # draw the map first so its links and labels stay visible on top.
        self.create_image(*self.center, image=self.frame)
        if self.selected is not None:
            x, y = self.points[self.selected]
            # the two offsets select links from just the clicked article.
            offsets, ids = self.graph.outgoing
            links = ids[offsets[self.selected]:offsets[self.selected + 1]]
            if len(links):
                # one stroke draws all the spokes of the selected article.
                spokes = np.empty((len(links), 4))
                # each pair runs from the click to one linked page.
                spokes[:, :2] = (x, y)
                spokes[:, 2:] = self.points[links]
                self.create_line(spokes.tolist(), fill="#909090")
            # a square marks which page the user picked.
            self.create_rectangle(x-5, y-5, x+5, y+5, outline="white", width=MARKER_WIDTH)
        if self.route:
            points = self.points[self.route]
            # an arrow needs at least two points.
            if len(points) > 1:
                self.create_line(points.tolist(), fill="white", arrow="last")
            # mark only the ends when too many dots would cover the line.
            for x, y in (points if len(points) <= 32 else points[[0, -1]]):
                self.create_oval(x-3, y-3, x+3, y+3, fill="white", outline="white", width=MARKER_WIDTH)
            # a ring identifies the start of the forward branch.
            x, y = points[0]
            self.create_oval(x-7, y-7, x+7, y+7, outline="white", width=MARKER_WIDTH)
        if self.backward:
            # reverse the points so the dashes lead out from the target.
            points = self.points[self.backward[::-1]]
            if len(points) > 1:
                self.create_line(points.tolist(), fill="white", dash=(5, 3), arrow="last")
            # a square marks where the backward search began.
            x, y = points[0]
            self.create_rectangle(x-4, y-4, x+4, y+4, outline="white", width=MARKER_WIDTH)
        if self.current is not None:
            # ring the same article that the list highlights.
            x, y = self.points[self.current]
            self.create_oval(x-7, y-7, x+7, y+7, outline="white", width=MARKER_WIDTH)
        # draw edition names last so they stay readable.
        for lang, point in self.labels.items():
            self.create_text(*point, text=lang, fill="white")
