"""draw the graph and the current route."""

import tkinter as tk

import numpy as np

from ..map_data import MapData, pixels


def photo(shades):
    # tkinter can read these grey pixels as a single image.
    h, w = shades.shape
    return tk.PhotoImage(data=f"P5\n{w} {h}\n255\n".encode() + shades.tobytes())
