"""title lookup and the small python/c++ interface used by the desktop window."""

import ctypes as c
from pathlib import Path

import numpy as np

from .titles import Titles

# find the data relative to the project folder.
ROOT = Path(__file__).resolve().parents[1]
# these numbers select the matching c++ search.
MODES = {"bidirectional bfs": 0, "ordinary bfs": 1}


class Links(c.Structure):
    # pass the start of each array without copying the links.
    _fields_ = [("offset", c.c_void_p), ("ids", c.c_void_p)]


class Stats(c.Structure):
    # match the c++ field order so python reads the right numbers.
    _fields_ = [("explored", c.c_int32),
                ("length", c.c_int32), ("meeting", c.c_int32),
                ("milliseconds", c.c_double)]

    def playback(self, source, route):
        # keep the start branch visible while the other side moves.
        shown = [source]
        toward_goal = route[-1:] if self.meeting >= 0 else []
        end = 0
        # group later visits so a large search still finishes playing.
        batch = (self.explored + 39) // 40
        while end < self.explored:
            # show the first eight visits one by one.
            end = min(self.explored, end + (1 if end < 8 else batch))
            branch = [int(self.visits[end - 1])]
            # parents lead from the current article back to its root.
            while (parent := int(self.parents[branch[-1]])) != branch[-1]:
                branch.append(parent)
            if branch[-1] == source:
                # reverse the start branch so its links read forward.
                shown = branch[::-1]
                row = len(shown) - 1
            else:
                # the target branch already points toward the goal.
                toward_goal = branch
                row = len(shown)
            # use the time recorded when this article was explored.
            yield shown, toward_goal, row, end, self.times[end - 1]

        # the finished view joins both sides at their meeting page.
        if self.meeting >= 0:
            return

        # reveal the joined route from the last shared article.
        shared = 0
        while shared < min(len(shown), len(route)) and shown[shared] == route[shared]:
            shared += 1
        remaining = len(route) - shared
        # show a long ending in at most forty more frames.
        stride = max(1, (remaining + 39) // 40)
        for i in range(shared, len(route), stride):
            path = route[:i + stride]
            yield path, (), len(path) - 1, self.explored, self.milliseconds


class Graph:
    def __init__(self, folder):
        # the catalog gives the size needed for the search arrays.
        self.titles = Titles(folder)
        self.size = self.titles.size
        # backwards search needs pages that link into an article.
        self.outgoing = self.read_links(folder, "out")
        self.incoming = self.read_links(folder, "in")
        # c++ reads the same arrays as python.
        self.links = [Links(offsets.ctypes.data, ids.ctypes.data)
                      for offsets, ids in (self.outgoing, self.incoming)]
        # load the compiled search from beside this module.
        library = c.CDLL(str(Path(__file__).with_name("search.so")))
        self.engine = library.search_with_steps
        # match the c++ arguments so addresses keep their full size.
        self.engine.argtypes = [Links, Links, c.c_int, c.c_int32, c.c_int32,
                                c.c_void_p, c.c_int, c.c_void_p, c.c_void_p, c.c_void_p, c.c_void_p]
        self.engine.restype = Stats
        self.scan = library.bfs_distances
        self.scan.argtypes = [Links, Links, c.c_int, c.c_int32, c.c_void_p]
        self.scan.restype = None

    def distances(self, start, reverse=False):
        if not 0 <= start < self.size:
            raise ValueError("unknown article id")
        # swapping the link files gives distances to the start page.
        links = self.links[::-1] if reverse else self.links
        distance = np.empty(self.size, dtype=np.int32)
        self.scan(*links, self.size, start, distance.ctypes.data)
        return distance

    def read_links(self, folder, direction):
        prefix = Path(folder) / direction
        # read link data as the search needs it.
        offsets = np.memmap(prefix.with_suffix(".idx"), dtype="<u4", mode="r")
        ids = np.memmap(prefix.with_suffix(".ids"), dtype="<u4", mode="r")
        # the last offset must land exactly at the end of the links.
        if len(offsets) != self.size + 1 or len(ids) != self.titles.edges or offsets[-1] != len(ids):
            raise ValueError("incomplete graph files")
        return offsets, ids

    def mask(self, languages=()):
        # zero means the search may visit this article.
        blocked = np.zeros(self.size, dtype=np.uint8)
        for lang in languages:
            # each edition owns one continuous range of ids.
            low, high = self.titles.bounds[lang]
            blocked[low:high] = 1
        return blocked

    def run(self, start, goal, blocked, mode=0, record=False):
        # reject bad endpoints before c++ uses them as array indexes.
        if not (0 <= start < self.size and 0 <= goal < self.size):
            raise ValueError("unknown article id")
        # both ends must be allowed for a route to exist.
        if blocked[start] or blocked[goal]:
            raise ValueError("a selected endpoint is excluded")
        # the menu and the engine must agree on the method.
        if mode not in MODES.values():
            raise ValueError("unknown search method")
        # a shortest path can use each page at most once.
        result = np.empty(self.size, dtype=np.int32)
        visits = parents = times = None
        # only playback needs the order, parents and times.
        if record:
            visits = np.empty_like(result)
            parents = np.empty_like(result)
            times = np.empty(self.size, dtype=np.float64)
        # missing buffers tell c++ to skip recording.
        buffers = [arr.ctypes.data if arr is not None else None for arr in (visits, parents, times)]
        stats = self.engine(*self.links, self.size, start, goal, blocked.ctypes.data,
                            mode, result.ctypes.data, *buffers)
        # only the filled part of each buffer belongs to this search.
        stats.visits = visits[:stats.explored] if record else ()
        if record:
            stats.parents = parents
            stats.times = times[:stats.explored]
        # return just the article ids on the finished route.
        return result[:stats.length].tolist(), stats

    def neighbors(self, article, blocked):
        # two offsets give all the links the player can follow here.
        offsets, ids = self.outgoing
        links = ids[offsets[article]:offsets[article + 1]]
        # apply the same language filter as the search.
        return links[blocked[links] == 0]
