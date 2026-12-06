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
