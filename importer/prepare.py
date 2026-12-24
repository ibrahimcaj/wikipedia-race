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


def catalog(db, lang, start, work, source):
    # keep both the wiki ids and the titles for later link lookups.
    pages, by_title, aliases = {}, {}, {}
    with source("page") as stream:
        for raw_id, raw_title, redirect in rows(stream, "page"):
            # convert dump fields into the keys used by the catalog.
            name, local = title(raw_title), int(raw_id)
            # redirects are extra names for a page, so save them for later.
            if redirect == b"1":
                aliases[local] = name
            else:
                # give each real page a unique id across all editions.
                pages[local] = by_title[name] = start + len(pages)
    # an empty page table would leave the whole edition missing.
    if not pages:
        raise ValueError(f"No articles in {lang} page dump")
    # save the original spelling for display and a folded copy for search.
    db.executemany("insert into articles values (?,?,?,?)",
                   ((i, lang, name, name.casefold()) for name, i in by_title.items()))
    # the link pass needs this map after the next edition is loaded.
    np.save(work / f"{lang}-sources", dense(pages))
    redirects = {}
    # match a redirect's local id to the name read from the page table.
    with source("redirect") as stream:
        for local, target in rows(stream, "redirect"):
            name = aliases.get(int(local))
            # only keep redirects that belong to a known alias.
            if name is not None:
                redirects[name] = title(target)
    # free the local id map before walking the redirect chains.
    del aliases
    resolved = []
    for name in redirects:
        # track names visited while following this chain.
        target, trail = name, set()
        # stop if redirects form a loop.
        while target not in by_title and target in redirects and target not in trail:
            trail.add(target)
            target = redirects[target]
        # only a chain ending at a known page gives a usable link.
        if target in by_title:
            for alias in trail:
                # point every alias on the chain straight to the final page.
                by_title[alias] = by_title[target]
                resolved.append((lang, alias, by_title[target]))
    # save resolved titles so users can search by an old name.
    db.executemany("insert into aliases values (?,?,?)", resolved)
    del redirects, resolved
    # link targets use their own ids, separate from page ids.
    with source("linktarget") as stream:
        targets = {int(key): by_title[name] for key, raw in rows(stream, "linktarget")
                   if (name := title(raw)) in by_title}
    # keep the target lookup on disk until this edition's link pass.
    np.save(work / f"{lang}-targets", dense(targets))
    # a shared wikidata id connects editions covering the same topic.
    with source("page_props") as stream:
        db.executemany("insert into topics values (?,?)",
                       ((int(q), pages[i]) for local, q in rows(stream, "page_props")
                        if (i := int(local)) in pages))
    # finish this catalog before assigning ids to the next edition.
    db.commit()
    return start + len(pages)


def write_side(pairs, low, high, offsets, neighbors, base):
    # sorting puts duplicate links together.
    pairs.sort()
    # keep one count per source, including articles with no links.
    counts = np.zeros(high - low, dtype=np.uint32)
    # limit temporary arrays to one chunk of sorted pairs.
    for start in range(0, len(pairs), 1_000_000):
        chunk = pairs[start:start + 1_000_000]
        edges = np.unique(chunk)
        # chunks can share a duplicste link.
        if start and edges[0] == pairs[start - 1]:
            edges = edges[1:]
        # the upper 32 bits identify each source for the neighbor counts.
        sources, frequency = np.unique(edges >> 32, return_counts=True)
        counts[sources.astype(np.int64) - low] += frequency.astype(np.uint32)
        # write the lower 32 bits as its neighbor ids.
        edges.astype("<u4").tofile(neighbors)
    # running totals give the end offset of each page's links.
    ends = base + np.cumsum(counts, dtype=np.uint64)
    # catch overflow before shrinking offsets to four bytes.
    if ends[-1] >= 2**32:
        raise ValueError("Graph exceeds 32-bit edge offsets")
    ends.astype("<u4").tofile(offsets)
    # the next edition starts where this one stopped writing.
    return int(ends[-1])


def adjacency(db, lang, low, high, work, source, files, bases):
    # map the dump's source and target numbers to shared graph ids.
    src, dst = (np.load(work / f"{lang}-{part}.npy") for part in ("sources", "targets"))
    packed = array("Q")
    # stream the pagelinks table one batch at a time.
    with source("pagelinks") as stream:
        for block in link_batches(stream):
            # these two columns are ids in different lookup tables.
            local, _, target = block.T
            a, b = lookup(src, local), lookup(dst, target)
            # drop missing endpoints and links that go back to the same page.
            keep = (a >= 0) & (b >= 0) & (a != b)
            # put the source in the upper half so sorting groups its links.
            packed.frombytes(((a[keep].astype(np.uint64) << 32) | b[keep].astype(np.uint64)).tobytes())
    # add a switch to matching topics outside this edition's id range.
    packed.extend((a << 32) | b for a, b in db.execute(
        "select a.id,b.id from topics a join topics b using(q) "
        "where a.id>=? and a.id<? and (b.id<? or b.id>=?)", (low, high, low, high)))
    # one number holds both page ids.
    pairs = np.frombuffer(packed, dtype=np.uint64)
    # language switches already go both ways.
    bases[0] = write_side(pairs, low, high, *files[0], bases[0])
    # reuse the same memory to build the incoming links.
    for start in range(0, len(pairs), 1_000_000):
        chunk = pairs[start:start + 1_000_000]
        # only links inside this edition still need their ends swapped.
        target = chunk.astype(np.uint32)
        local = (target >= low) & (target < high)
        chunk[local] = (chunk[local] << 32) | (chunk[local] >> 32)
    # sorting again groups pages by their incoming links.
    bases[1] = write_side(pairs, low, high, *files[1], bases[1])


def write_graph(db, bounds, graph, work, source, date):
    # close all four files together even if an edition fails.
    with ExitStack() as stack:
        bases = [0, 0]
        files = []
        # each direction needs an offset file and a neighbor file.
        for direction in ("out", "in"):
            offsets, links = [stack.enter_context((graph / f"{direction}.{ext}").open("wb"))
                              for ext in ("idx", "ids")]
            # the first article starts at link position zero.
            offsets.write(bytes(4))
            files.append((offsets, links))
        # append editions in id order so their offset ranges line up.
        for lang, low, high in zip(EDITIONS, bounds, bounds[1:]):
            adjacency(db, lang, low, high, work, partial(source, lang), files, bases)
        # the two directions must describe the same number of links.
        if bases[0] != bases[1] or not bases[0]:
            raise ValueError("Inconsistent graph sizes")
        # topic ids were only needed to build language switches.
        db.executescript("drop table topics;")
        # store totals so the app can check the files at startup.
        db.execute("create table snapshot(date text, vertices integer, edges integer)")
        db.execute("insert into snapshot values (?,?,?)", (date, bounds[-1], bases[0]))
        db.commit()
        return bases[0]


def build(output, cache, date):
    # leave an existing snapshot available if the new import fails.
    if output.exists():
        raise SystemExit(f"Choose a new output directory: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    # build beside the destination so the finished folder can be renamed.
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        work = Path(temp)
        # keep final files apart from temporary id maps.
        graph = work / "graph"
        graph.mkdir()
        with closing(sqlite3.connect(graph / "titles.db")) as db:
            # keep titles for display, aliases for lookup and topics for linking.
            db.executescript("""
                create table articles(id integer primary key, lang text, title text, folded text);
                create table aliases(lang text, title text, id integer);
                create table topics(q integer, id integer);
            """)
            # each new edition starts after the last id of the previous one.
            bounds = [0]
            source = partial(dump, cache=cache, date=date)
            # catalog all editions before looking for shared topics.
            for lang in EDITIONS:
                bounds.append(catalog(db, lang, bounds[-1], work, partial(source, lang)))
            # build the indexes after loading the rows in bulk.
            db.executescript("""
                create index by_topic on topics(q);
                create index by_title on articles(lang, folded);
                create index by_alias on aliases(lang, title);
                create index by_target on aliases(id);
            """)
            # write both link directions while the topic table is still open.
            total = write_graph(db, bounds, graph, work, source, date)
        # publish only the finished graph.
        graph.rename(output)
        print(f"Ready: {bounds[-1]:,} articles, {total:,} directed links", flush=True)


if __name__ == "__main__":
    # keep default paths on the same drive as the project.
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    # allow a different destination, cache folder or snapshot date.
    parser.add_argument("--output", type=Path, default=root / "data")
    parser.add_argument("--cache", type=Path, default=root / ".cache")
    parser.add_argument("--date", default=DATE)
    args = parser.parse_args()
    # keep sqlite's temporary files on the chosen output drive.
    os.environ["SQLITE_TMPDIR"] = str(args.output.resolve().parent)
    build(args.output, args.cache, args.date)
