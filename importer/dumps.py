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


@contextmanager
def dump(lang, table, cache, date):
    # keep files from different dump dates apart.
    folder = Path(cache) / date
    folder.mkdir(parents=True, exist_ok=True)
    # reuse a local table if it is already available.
    path = folder / f"{lang}-{table}.gz"
    # close and remove a temporary download even if parsing fails.
    with ExitStack() as stack:
        if not path.exists():
            # give each download its own file.
            scratch = stack.enter_context(NamedTemporaryFile(dir=folder))
            path = Path(scratch.name)
            # request the same table and date for this edition.
            url = f"{BASE}/{lang}wiki/{date}/{lang}wiki-{date}-{table}.sql.gz"
            # identify the downloader and retry a failed transfer.
            subprocess.run(["curl", "-fsSL", "--retry", "4", "-A",
                            "WikipediaRace/1.0 (ETF student graph project)", "-o", path, url], check=True)
        # show which table is being read during the long import.
        print(f"{lang}, {table}", flush=True)
        # decompress as the importer reads to keep disk use small.
        with gzip.open(path, "rb") as stream:
            yield stream


def rows(stream, table):
    # pick the fields needed from this table.
    pattern = re.compile(PATTERNS[table])
    for line in stream:
        # stop if the dump packs rows into an unsupported format.
        if line.startswith(b"INSERT ") and not line.rstrip().endswith(b"VALUES"):
            raise ValueError("Expected the dated Wikimedia multiline SQL format")
        # skip headers and rows outside the chosen fields.
        match = pattern.match(line)
        if match:
            yield match.groups()


def title(raw):
    # undo sql escapes and show spaces as in article titles.
    return re.sub(rb"\\(.)", rb"\1", raw).decode().replace("_", " ")


def link_batches(stream):
    # read about two megabytes at a time to limit memory use.
    while block := stream.read(2 << 20):
        # keep the last row whole.
        block += stream.readline()
        # reject single-line inserts before treating the block as numbers.
        if re.search(rb"(?m)^INSERT .* VALUES[ \t]*\(", block):
            raise ValueError("Expected the dated Wikimedia multiline SQL format")
        # drop non-row lines and leave whitespace between the numbers.
        numbers = re.sub(rb"(?m)^[^(].*$", b"", block)
        numbers = numbers.translate(bytes.maketrans(b"(),;", b"    ")).strip()
        # each link row has a source, a namespace and a target id.
        if numbers:
            yield np.fromstring(numbers, sep=" ", dtype=np.int64).reshape(-1, 3)
