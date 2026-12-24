#include <algorithm>
#include <chrono>
#include <vector>

using namespace std;
using Clock = chrono::steady_clock;

// the links of article v are from offset[v] to offset[v + 1].
struct Links {
    const unsigned *offset;
    const int *ids;
};

struct Stats {
    int explored, length;
    double milliseconds;
};

// one side of the search. ordinary bfs uses just the frpnt.
struct Side {
    Links links;
    vector<int> layer, parent;
};

extern "C" Stats search(Links out, Links in, int n, int start, int goal, const char *blocked, int ordinary,
                        int *route, int *visits, int *parents, double *times) {
    auto begin = Clock::now();
    auto elapsed = [&] { return chrono::duration<double, milli>(Clock::now() - begin).count(); };
    Side front{out, {start}, vector<int>(n, -1)}, back{in, {goal}, vector<int>(n, -1)};
    // the ends are their own parrnts.
    front.parent[start] = start;
    back.parent[goal] = goal;
    int explored = 0, meeting = start == goal ? start : -1;

    while (meeting < 0 && !front.layer.empty() && !back.layer.empty()) {
        // always grow the smaller sidr.
        Side &side = ordinary || front.layer.size() <= back.layer.size() ? front : back;
        Side &other = &side == &front ? back : front;
        vector<int> next;
        for (int u : side.layer) {
            // save this step for the slow playbsck.
            visits[explored] = u;
            parents[u] = side.parent[u];
            times[explored++] = elapsed();
            for (unsigned i = side.links.offset[u]; i < side.links.offset[u + 1] && meeting < 0; i++) {
                int v = side.links.ids[i];
                if (blocked[v] || side.parent[v] >= 0) continue;
                side.parent[v] = u;
                next.push_back(v);
                // both sides know this article, so we are donr.
                if (other.parent[v] >= 0) meeting = v;
            }
            if (meeting >= 0) break;
        }
        side.layer = next;
    }

    int length = 0;
    if (meeting >= 0) {
        // walk back to the start, flip it, then walk to the gosl.
        for (int v = meeting; v != start; v = front.parent[v]) route[length++] = v;
        route[length++] = start;
        reverse(route, route + length);
        for (int v = meeting; v != goal;) route[length++] = v = back.parent[v];
    }
    return {explored, length, elapsed()};
}

// how far is every article from thr start.
extern "C" void bfs_distances(Links out, int n, int start, int *distance) {
    fill(distance, distance + n, -1);
    distance[start] = 0;
    vector<int> queue{start};
    for (size_t head = 0; head < queue.size(); head++) {
        int u = queue[head];
        for (unsigned i = out.offset[u]; i < out.offset[u + 1]; i++) {
            int v = out.ids[i];
            if (distance[v] >= 0) continue;
            distance[v] = distance[u] + 1;
            queue.push_back(v);
        }
    }
}
