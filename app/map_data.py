"""article positions for the whole graph."""

import numpy as np


# give each language a fixed center so clusters stay apart.
EDITIONS = {
    "bs": (-0.75, -0.57),
    "hr": (0.75, -0.57),
    "sr": (-0.75, 0.57),
    "sh": (0.75, 0.57),
}


class MapData:
    def __init__(self, graph):
        # index positions by article id so routes can use them directly.
        self.points = np.empty((graph.size, 2), dtype=np.float32)
        bounds = graph.titles.bounds
        self.editions = {lang: EDITIONS[lang] for lang in bounds}
        # adjacent offsets differ by the number of links for a page.
        offsets, _ = graph.outgoing
        incoming, _ = graph.incoming
        # count both incoming and outgoing links to rank the articles.
        degree = np.diff(offsets) + np.diff(incoming)
        largest = max(high - low for low, high in bounds.values())
        for lang, (x, y) in self.editions.items():
            # use just the ids belonging to this edition.
            low, high = bounds[lang]
            size = high - low
            # give larger editions more room while keeping small ones visible.
            radius = 0.20 + 0.32 * np.sqrt(size / largest)
            # the most connected articles sit near the center.
            rank = np.argsort(-degree[low:high].astype(np.int64), kind="stable")
            # use rank to pick a spot inside this cloud.
            i = np.arange(size)
            fraction = (i + 0.5) / size
            # spread the outer ranks out so the center stays dense.
            distance = radius * np.sqrt(-np.log1p(-0.995 * fraction) / -np.log(0.005))
            # turn by the golden angle to avoid rows of dots.
            angle = i * 2.399963229728653
            # turn direction and distance into a point around the cloud center.
            self.points[low + rank, 0] = x + distance * np.cos(angle)
            self.points[low + rank, 1] = y + distance * np.sin(angle)


def pixels(points, width, height):
    # a point belongs to the pixel just below its coordinates on each axis.
    x, y = np.floor(points).astype(np.int32).T
    # skip points that fall outside the window.
    visible = (x >= 0) & (x < width) & (y >= 0) & (y < height)
    # use one bin per pixel to count overlapping articles.
    density = np.bincount(y[visible] * width + x[visible], minlength=width * height)
    # brighter pixels contain more articles.
    return np.where(density, 34 + np.minimum(155, 26 * np.log1p(density)), 0).astype(np.uint8)
