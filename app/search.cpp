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

// the offline diameter script needs a distance to every reachable page.
extern "C" void bfs_distances(Links out, Links in, int n, Id start, Id *distance) {
    std::fill(distance, distance + n, -1);
    distance[start] = 0;
    Path layer{start}, next;
    for (Id depth = 0; !layer.empty(); ++depth) {
        next.clear();
        if (layer.size() > static_cast<size_t>(n) / 32) {
            // a wide layer can reach a page through any one of its incoming links.
            for (Id v = 0; v < n; ++v) {
                if (distance[v] >= 0) continue;
                for (auto p = in.begin(v); p != in.end(v); ++p) {
                    if (distance[*p] != depth) continue;
                    distance[v] = depth + 1;
                    next.push_back(v);
                    break;
                }
            }
        } else {
            for (Id u : layer) {
                for (auto p = out.begin(u); p != out.end(u); ++p) {
                    if (distance[*p] >= 0) continue;
                    distance[*p] = depth + 1;
                    next.push_back(*p);
                }
            }
        }
        layer.swap(next);
    }
}

// each layer adds one click.
static Path shortest(Links out, Links in, int n, Id start, Id goal,
                     const uint8_t *blocked, bool baseline, Stats &stats, const Trace &trace) {
    // each side needs its own layer and its own record of discoveries.
    struct Side {
        Path layer, parent;
        Links links;
    };
    // follow outgoing links from the start and incoming links from the goal.
    Side front{{start}, Path(n, -1), out};
    Side back{{goal}, Path(n, -1), in};
    // a root points to itself so tracing parents stops there.
    front.parent[start] = start;
    back.parent[goal] = goal;
    // an empty layer has no more pages to try.
    while (!front.layer.empty() && !back.layer.empty()) {
        // the smaller layer usually needs fewer reads.
        bool reverse = !baseline && back.layer.size() < front.layer.size();
        // ordinary bfs always scans forward. ties also go forward.
        Side &side = reverse ? back : front;
        Side &other = reverse ? front : back;
        // new pages wait here until the current layer is done.
        Path following;
        for (Id u : side.layer) {
            // count the article being scanned before looking at its neighbors.
            trace.expand(u, side.parent[u], stats);
            for (auto p = side.links.begin(u); p != side.links.end(u); ++p) {
                Id v = *p;
                // skip blocked pages and pages this side already knows.
                if (blocked[v] || side.parent[v] >= 0) continue;
                // the first parent gives a shortest way to this page.
                side.parent[v] = u;
                // the other side only needs to have discovered this page.
                if (other.parent[v] >= 0) {
                    // playback marks the shared page when both searches meet.
                    if (!baseline) stats.meeting = v;
                    // join both halves at the shared page.
                    Path route = route_to(front.parent, start, v);
                    // the back parents already point toward the goal.
                    while (route.back() != goal) route.push_back(back.parent[route.back()]);
                    return route;
                }
                // this page is one click beyond the current layer.
                following.push_back(v);
            }
        }
        // only now can the next layer become the current one.
        side.layer.swap(following);
    }
    // an empty route tells the window there is no path.
    return {};
}

extern "C" Stats search_with_steps(Links out, Links in, int n, Id start, Id goal,
                        const uint8_t *blocked, int mode, Id *result, Id *visits,
                        Id *parents, double *times) {
    // start timing here so playback delays never count.
    Trace trace{visits, parents, times};
    Stats stats{};
    // minus one means there is no meeting article to highlight.
    stats.meeting = -1;
    Path route;
    // matching endpoints need zero clicks and zero expansions.
    if (start == goal) route = {start};
    else route = shortest(out, in, n, start, goal, blocked, mode == 1, stats, trace);
    // python owns the space for the finished route.
    std::copy(route.begin(), route.end(), result);
    stats.length = static_cast<int>(route.size());
    // include the time spent joining the two halves.
    stats.milliseconds = trace.elapsed();
    return stats;
}

// callers can ask for visit order alone.
extern "C" Stats search_with_trace(Links out, Links in, int n, Id start, Id goal,
                        const uint8_t *blocked, int mode, Id *result, Id *visits) {
    return search_with_steps(out, in, n, start, goal, blocked, mode, result, visits, nullptr, nullptr);
}

// a plain search needs no playback buffers.
extern "C" Stats search(Links out, Links in, int n, Id start, Id goal,
                        const uint8_t *blocked, int mode, Id *result) {
    return search_with_trace(out, in, n, start, goal, blocked, mode, result, nullptr);
}
