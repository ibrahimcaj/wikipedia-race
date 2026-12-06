# Wikipedia Race

Search the Bosnian, Croatian, Serbian and Serbo-Croatian Wikipedia editions offline. Choose a language and click either title field for up to five suggestions. Type any part of the title to filter them, or enter the full title directly. **search** displays every article in click order, the number of expanded articles and the search time.

## Run

The black canvas shows the entire graph. Each cloud is labeled at its center with its edition code (bs, hr, sr, or sh). The articles with the most links sit near the center of their edition. Brighter pixels contain more articles. A bright white line follows the exact search route from the circled start to the arrow. Click a point to see its outgoing links on the map. Race mode hides the search route.

Turn on **slow playback** before pressing **search** to watch articles light up in the order the algorithm expanded them. The map ring and the highlighted list row mark the same article. At each frame the list shows the current branch in link order, and the status shows its clicks, the number explored so far, and the C++ time at that expansion. The list always starts at the chosen source. When bidirectional BFS works backward, the list also shows the articles reached from the target. A solid line follows the current branch from the start. A dashed line follows the current branch backward from the target. A blank row separates the branches until they join. The finished list highlights the shared article and the map circles it. Large searches show several expansions per frame. Turn the option off to skip to the result. The displayed time measures the C++ search and excludes playback.

On this Mac, the project, graph, downloads and build files live in `/Volumes/Development/wikipedia-race`. Connect the Development volume and double-click **Wikipedia Race.command** or run `make run` in this folder. The window starts with Bosnian **Sarajevo** and Croatian **Zagreb**. Exclude a language, or choose **race** and follow the outgoing links yourself.
