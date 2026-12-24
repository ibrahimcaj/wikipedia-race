# Wikipedia Race

Search the Bosnian, Croatian, Serbian and Serbo-Croatian Wikipedia editions offline. Choose a language and click either title field for up to five suggestions. Type any part of the title to filter them, or enter the full title directly. **search** displays every article in click order, the number of expanded articles and the search time.

## Run

The black canvas shows the entire graph. Each cloud is labeled at its center with its edition code (bs, hr, sr, or sh). The articles with the most links sit near the center of their edition. Brighter pixels contain more articles. A bright white line follows the exact search route from the circled start to the arrow. Click a point to see its outgoing links on the map. Race mode hides the search route.

Turn on **slow playback** before pressing **search** to watch articles light up in the order the algorithm expanded them. The map ring and the highlighted list row mark the same article. At each frame the list shows the current branch in link order, and the status shows its clicks, the number explored so far, and the C++ time at that expansion. The list always starts at the chosen source. When bidirectional BFS works backward, the list also shows the articles reached from the target. A solid line follows the current branch from the start. A dashed line follows the current branch backward from the target. A blank row separates the branches until they join. The finished list highlights the shared article and the map circles it. Large searches show several expansions per frame. Turn the option off to skip to the result. The displayed time measures the C++ search and excludes playback.

On this Mac, the project, graph, downloads and build files live in `~/Development/wikipedia-race`. Double-click **Wikipedia Race.command** or run `make run` in this folder. The window starts with Bosnian **Sarajevo** and Croatian **Zagreb**. Exclude a language, or choose **race** and follow the outgoing links yourself.

## Run on another laptop

For a defense on your own Mac, open the project folder and double-click **Wikipedia Race.command**. The app can search and run races offline.

For a second Mac or a little-endian Linux laptop, take **wikipedia-race-desktop.tar.gz** on an external drive. It includes the source, launcher, SQLite catalog and both directions of the graph. Allow about 3 GiB of free space for the extracted folder, in addition to the archive.

1. Extract the archive on the external drive. Open a terminal in the extracted `wikipedia-race` folder.
2. Install Python with Tk, a C++17 compiler and Make. On macOS, the Python installer from python.org includes Tk. Apple supplies the compiler and Make through `xcode-select --install`. On Ubuntu, the packages are `python3-venv python3-tk build-essential`. The steps below were tested on macOS with Python 3.12.
3. Run the following once from the extracted folder. The Python environment, package and compiled library stay in that folder. The NumPy install needs internet access.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --no-cache-dir numpy
make run
```

After setup, use `make run` or double-click the Mac launcher. To check the installation, search from Bosnian **Sarajevo** to Croatian **Zagreb**. Both methods should report **2 clicks**. [Python environments](https://docs.python.org/3/library/venv.html) · [Tk setup check](https://docs.python.org/3/library/tkinter.html) · [Apple command-line tools](https://developer.apple.com/documentation/xcode/installing-the-command-line-tools)

### Build a new snapshot

The distribution already contains the prepared graph. To collect a fresh copy of the dated dumps, install curl and run `.venv/bin/python -B -m importer.prepare --output data-new`. Launch it with `.venv/bin/python -B -m app.ui.window data-new`. For a source checkout with no data folder, `make prepare` builds the default snapshot.

## Find the longest shortest route

From the project root, run `make` and then `.venv/bin/python -B longest.py`. The script prints a pair of articles and the shortest route between them with the greatest click count in the snapshot. It considers all four editions, treats links as directed, and skips unreachable pairs. The data folder and hub article ID are fixed at the top of the script.

Two BFS searches measure distances to and from a hub. A route through that hub gives an upper bound for each reachable pair it connects. The script checks pairs that could beat the current best and separately searches the parts the hub cannot connect. It prints the result once the maximum is proven. This is an offline analysis and can take longer than an interactive search.

## How it works

| Folder | Contents |
|---|---|
| `app/ui/window.py` | Starts the app and handles Search and Race. |
| `app/ui/articles.py` | Choose a language and article. |
| `app/map_data.py` and `app/ui/graph_view.py` | Position all articles and draw the interactive map. |
| `app/ui/results.py` | Show a route or follow links in a race. Scroll through long routes. |
| `app/titles.py` | Look up names, languages and redirects in SQLite. |
| `app/graph.py` and `app/search.cpp` | Load the link arrays and run the C++ searches. |
| `importer/` | Wikimedia downloads, parsing and graph construction. |
| `data/` | Article titles in SQLite and the forward and reverse link arrays. |

**Vertices and links.** One vertex represents one non-redirect page in the main article namespace. An internal link is one directed click, including links that Wikimedia records from templates. Duplicate edges and self-loops are dropped. Each edition keeps its own vertex for a topic. Pages in different editions sharing a Wikidata item get a language-switch edge in each direction. Other cross-wiki links are outside this graph.

**Redirects.** A local redirect to another main-namespace article costs zero extra clicks. Redirect titles are searchable aliases and links through a chain go to the final article. A fragment points to its article. Missing targets, redirect cycles, non-article namespaces and interwiki redirects are discarded.

**Storage.** IDs are consecutive integers. For each direction, one flat array holds the neighbor IDs and another holds their starting positions. The neighbors of article `v` occupy positions `offset[v]` through `offset[v+1] - 1`. The app memory-maps both directions read-only. The operating system reads file pages on demand and can reuse recently accessed pages. Each search traverses these arrays afresh. The title database is used for display and selection.

**Search.** Ordinary BFS visits articles in increasing distance from the start. Bidirectional BFS follows outgoing links from the start and incoming links from the goal. Each iteration expands the smaller frontier. The first meeting yields a shortest route because both frontiers advance one full depth at a time. Parent IDs reconstruct the route. The worst case for either method is O(V + E) time and O(V) search memory.

**Extras.** Language exclusions skip all pages in the selected editions. A manual race uses the same outgoing links and exclusions as the optimal route and compares click counts when the player finishes.

**Measurements.** An explored article is one whose neighbors the search starts scanning. An identical start and target needs zero expansions. The window times the C++ call's graph work and path reconstruction.

Python loads `app/search.so`, the compiled copy of `app/search.cpp`. The launcher runs `make` to rebuild it when the C++ source changes.

## Source and reuse

The default snapshot is **2026-12-01**, with **1,496,625 articles** and **268,177,870 directed edges** in about 2.7 GiB. The importer downloads `page`, `redirect`, `linktarget`, `pagelinks` and `page_props` directly from Wikimedia. Source URLs use `https://dumps.wikimedia.org/{edition}wiki/{date}/{edition}wiki-{date}-{table}.sql.gz`. The scratch cache releases each compressed input after use. A completed graph is published locally only after both directions have been written.

Credit goes to the contributors to all four Wikipedias and Wikidata. The app uses titles, link relationships and Wikidata identifiers. Wikimedia documents CC BY-SA 4.0 and, where applicable, GFDL for original Wikipedia text. Wikidata structured data is CC0. [Wikimedia licensing](https://dumps.wikimedia.org/legal.html), [Bosnian dump](https://dumps.wikimedia.org/bswiki/20261201/), [Croatian dump](https://dumps.wikimedia.org/hrwiki/20261201/), [Serbian dump](https://dumps.wikimedia.org/srwiki/20261201/), [Serbo-Croatian dump](https://dumps.wikimedia.org/shwiki/20261201/)
