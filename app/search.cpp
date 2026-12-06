#include <algorithm>
#include <chrono>
#include <cstdint>
#include <vector>

// use the same 32-bit article ids as the dump files.
using Id = int32_t;
using Path = std::vector<Id>;

struct Links {
    // each offset points into one shared list of neighbors.
    const uint32_t *offset;
    const Id *ids;
    // the next offset marks where this article's links stop.
    const Id *begin(Id v) const { return ids + offset[v]; }
    const Id *end(Id v) const { return ids + offset[v + 1]; }
};

// python reads these fields in this order after each search.
struct Stats {
    int32_t explored, length, meeting;
    double milliseconds;
};

struct Trace {
    // the player needs the visit order and the way each article was reached.
    Id *visits, *parents;
    double *times;
    // a steady clock measures search time even if the system clock changes.
    std::chrono::steady_clock::time_point start = std::chrono::steady_clock::now();

    double elapsed() const {
        return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();
    }

    void expand(Id article, Id parent, Stats &stats) const {
        // save each visit in order when playback asks for it.
        if (visits) visits[stats.explored] = article;
        if (parents) {
            // the parent rebuilds this branch and the time dates this step.
            parents[article] = parent;
            times[stats.explored] = elapsed();
        }
        // count a page once scanning its links begins.
        ++stats.explored;
    }
};

static Path route_to(const Path &parent, Id start, Id end) {
    Path path{end};
    // parent links point back to the start.
    while (path.back() != start) path.push_back(parent[path.back()]);
    // the clicks must be shown from start to end.
    std::reverse(path.begin(), path.end());
    return path;
}
