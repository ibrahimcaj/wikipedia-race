"""read the one-row-per-line sql exports published by wikimedia."""

import gzip
import re
import subprocess
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

# use one dated snapshot for all four language editions.
EDITIONS = ("bs", "hr", "sr", "sh")
DATE = "20261201"
BASE = "https://dumps.wikimedia.org"
# allow escaped quotes inside a title from the sql dump.
TITLE = rb"'((?:[^'\\]|\\.)*)'"
# keep article rows, local redirects, link targets and shared topic ids.
PATTERNS = {
    "page": rb"\((\d+),0," + TITLE + rb",([01]),",
    "redirect": rb"\((\d+),0," + TITLE + rb",(?:''|NULL),",
    "linktarget": rb"\((\d+),0," + TITLE + rb"\)",
    "page_props": rb"\((\d+),'wikibase_item','Q(\d+)',",
}
