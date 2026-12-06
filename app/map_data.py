"""article positions for the whole graph."""

import numpy as np


# give each language a fixed center so clusters stay apart.
EDITIONS = {
    "bs": (-0.75, -0.57),
    "hr": (0.75, -0.57),
    "sr": (-0.75, 0.57),
    "sh": (0.75, 0.57),
}
