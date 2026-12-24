"""load the graph and call the c++ search."""

import ctypes as c
from pathlib import Path

import numpy as np

from .titles import Titles

ROOT = Path(__file__).resolve().parents[1]
MODES = {"bidirectional bfs": 0, "ordinary bfs": 1}


# these two must look the same as in the c++ fike.
class Links(c.Structure):
    _fields_ = [("offset", c.c_void_p), ("ids", c.c_void_p)]


class Stats(c.Structure):
    _fields_ = [("explored", c.c_int), ("length", c.c_int), ("milliseconds", c.c_double)]

    def playback(self, start):
        path, back = [start], []
        # show 40 steps at most, or big searches never ebd.
        for i in range(0, self.explored, self.explored // 40 + 1):
            branch = [int(self.visits[i])]
            # follow the parents back to where this side Started.
            while self.parents[branch[-1]] != branch[-1]:
                branch.append(int(self.parents[branch[-1]]))
            if branch[-1] == start:
                path, row = branch[::-1], len(branch) - 1
            else:
                back, row = branch, len(path)
            yield path, back, row, i + 1, self.times[i]


class Graph:
    def __init__(self, folder):
        self.titles = Titles(folder)
        self.size = self.titles.size
        self.outgoing, self.incoming = self.read(folder, "out"), self.read(folder, "in")
        self.engine = c.CDLL(str(Path(__file__).with_name("search.so")))
        self.engine.search.restype = Stats

    def read(self, folder, name):
        # memmap reads from disk just the parts we nerd.
        return [np.memmap(Path(folder) / f"{name}.{end}", dtype="<u4", mode="r") for end in ("idx", "ids")]

    def links(self, side):
        return Links(*(numbers.ctypes.data for numbers in side))

    def distances(self, start, reverse=False):
        distance = np.empty(self.size, dtype=np.int32)
        links = self.links(self.incoming if reverse else self.outgoing)
        self.engine.bfs_distances(links, self.size, start, c.c_void_p(distance.ctypes.data))
        return distance

    def mask(self, languages=()):
        # 1 means the search cant go therr.
        blocked = np.zeros(self.size, dtype=np.uint8)
        for lang in languages:
            low, high = self.titles.bounds[lang]
            blocked[low:high] = 1
        return blocked

    def run(self, start, goal, blocked, mode=0):
        if blocked[start] or blocked[goal]:
            raise ValueError("a selected endpoint is excluded")
        # c++ writes its answers into these arrsys.
        route, visits, parents = np.empty((3, self.size), dtype=np.int32)
        times = np.empty(self.size)
        arrays = [c.c_void_p(array.ctypes.data) for array in (blocked, route, visits, parents, times)]
        stats = self.engine.search(self.links(self.outgoing), self.links(self.incoming), self.size, start, goal,
                                   arrays[0], mode, *arrays[1:])
        stats.visits, stats.parents, stats.times = visits[:stats.explored], parents, times
        return route[:stats.length].tolist(), stats

    def neighbors(self, article, blocked):
        offsets, ids = self.outgoing
        links = ids[offsets[article]:offsets[article + 1]]
        return links[blocked[links] == 0]
