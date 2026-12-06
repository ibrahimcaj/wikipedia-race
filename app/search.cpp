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
