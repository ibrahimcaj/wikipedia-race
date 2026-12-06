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
