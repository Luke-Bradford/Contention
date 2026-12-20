// Replay the study's 501 poses with translated, synchronized neighbours.
// Includes storage and page reuse, excludes the sim, upload and rendering.
#include "tread_field.h"
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <vector>

using namespace CourtTread;

template <int Pages> static void run(const std::vector<Pose>& route, int count) {
    using Clock = std::chrono::steady_clock;
    Field<Pages> field;
    std::vector<Trail> vehicles(count);
    std::vector<double> times;
    std::uint64_t checksum{};
    for (int repeat = 0; repeat < 6; ++repeat) {
        field.clear();
        for (auto& t : vehicles)
            t.reset();
        for (int i = 0; i < int(route.size()); ++i) {
            const auto start = Clock::now();
            for (int j = 0; j < count; ++j) {
                Pose p = route[i];
                p.x += 16 * (j % 8);
                p.y -= 16 * (j / 8);
                vehicles[j].advance(i, p, true, [](double, double) { return Bed{Ground::turf, .22}; }, field);
            }
            const double elapsed = std::chrono::duration<double, std::micro>(Clock::now() - start).count();
            // Measure the moving portion, excluding the first warm-up run.
            if (repeat && i >= 40 && i < 250) times.push_back(elapsed);
        }
        for (int k = 0; k < field.count(); ++k)
            for (const Ink px : field.page(k).pixels)
                checksum += px.pressure + px.straw + px.earth;
    }
    std::sort(times.begin(), times.end());
    std::cout << count << " tanks | " << times.size() << " ticks | p50/p95/max us " << times[times.size() / 2]
              << ' ' << times[times.size() * 95 / 100] << ' ' << times.back() << " | pages " << field.count()
              << '/' << Pages << " | check " << checksum << '\n';
}

int main(int argc, char** argv) {
    if (argc != 2) return 1;
    std::ifstream input(argv[1]);
    std::vector<Pose> route(501);
    for (int i = 0; i < 501; ++i) {
        Pose& p = route[i];
        int tick, pages;
        if (!(input >> tick >> p.x >> p.y >> p.yaw >> pages) || tick != i + 100) return 2;
    }
    for (int n : {1, 8, 32})
        run<24>(route, n);
    run<96>(route, 32);
}
