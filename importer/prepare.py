"""build a compact, offline graph from a dated four-edition snapshot."""

import argparse
import os
import sqlite3
import tempfile
from array import array
from contextlib import ExitStack, closing
from functools import partial
from pathlib import Path

import numpy as np

from .dumps import DATE, EDITIONS, dump, link_batches, rows, title


def dense(mapping):
    # wiki ids have gaps. minus one marks the missing pages.
    result = np.full(max(mapping, default=0) + 1, -1, dtype=np.int32)
    # let a page id index directly into the table during link import.
    result[list(mapping)] = list(mapping.values())
    return result


def lookup(index, keys):
    # missing pages get no link.
    valid = (keys >= 0) & (keys < len(index))
    found = np.full(keys.shape, -1, dtype=np.int32)
    # only valid keys can safely index this edition's table.
    found[valid] = index[keys[valid]]
    return found
