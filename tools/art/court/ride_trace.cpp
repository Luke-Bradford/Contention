// Stream the actual west lane triangles and a contiguous visible Tread recording.
// The output has one hull transform followed by 172 local part transforms per row.
#include "ride_contact.h"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <limits>
#include <locale>
#include <string_view>
#include <vector>

int main(int argc, char** argv) {
    std::cin.imbue(std::locale::classic());
    std::cout.imbue(std::locale::classic());
    const bool print = argc == 2 && std::string_view(argv[1]) == "--contacts";
    if (argc != 1 && !print) return 1;
    constexpr int side = 64 * CourtTread::density;
    std::vector<std::uint8_t> mask(print ? side * side : 0);
    using namespace CourtRide;
    double samples[41][41];
    for (auto& row : samples)
        for (double& z : row)
            if (!(std::cin >> z) || !(std::abs(z) < 1.e4)) return 1;
    auto ground = [&](double east, double north) {
        const double i = (east - 329) / 2, j = (north - 744) / 2;
        if (!(i >= 0 && i < 40 && j >= 0 && j < 40)) return std::numeric_limits<double>::quiet_NaN();
        const int x = int(i), y = int(j);
        const double u = i - x, v = j - y;
        return samples[y][x] * (1 - std::max(u, v)) + samples[y + 1][x + 1] * std::min(u, v) +
               (u > v ? samples[y][x + 1] : samples[y + 1][x]) * std::abs(u - v);
    };
    using Clock = std::chrono::steady_clock;
    Travel travel;
    Rig rig;
    Pose last{};
    double us = 0;
    int solves = 0;
    std::cout << std::setprecision(12);
    for (int t = 100; t <= 600; ++t) {
        int tick, pages;
        Pose p{};
        if (!(std::cin >> tick >> p.x >> p.y >> p.yaw >> pages) || tick != t ||
            !(340 < p.x && p.x < 396 && 756 < p.y && p.y < 812 && std::abs(p.yaw) <= pi) ||
            pages < 0 || pages > 24) return 2;
        if (t == 100 || last.x != p.x || last.y != p.y || last.yaw != p.yaw) {
            const auto start = Clock::now();
            if (t != 100) travel.step(last, p);
            if (!solve(p, travel, ground, rig)) {
                std::cerr << "Missing support at " << tick << '\n';
                return 3;
            }
            if (print) contacts(p, rig, ground, [&](int i, int j, std::uint8_t value) {
                const int x = i - 336 * CourtTread::density, y = j - 752 * CourtTread::density;
                if (x >= 0 && y >= 0 && x < side && y < side) {
                    auto& pixel = mask[y * side + x];
                    pixel = std::max(pixel, value);
                }
            });
            us += std::chrono::duration<double, std::micro>(Clock::now() - start).count();
            ++solves;
        }
        last = p;
        if (print) continue;
        std::cout << tick << ' ' << rig.height << ' ' << rig.pitch << ' ' << rig.roll;
        for (const auto& part : rig.bones)
            std::cout << ' ' << part.x << ' ' << part.z << ' ' << part.c << ' ' << part.s;
        std::cout << '\n';
    }
    std::cerr << solves << " poses in " << us << " us\n";
    if (print) {
        constexpr char digits[] = "0123456789abcdef";
        for (auto value : mask) std::cout << digits[value >> 4] << digits[value & 15];
    }
    std::cin >> std::ws;
    return std::cout.flush() && std::cin.eof() ? 0 : 4;
}
