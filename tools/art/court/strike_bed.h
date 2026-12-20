// Presentation samples on a 64 m square of the unpressed lane. In metres.
#pragma once

#include "ride_contact.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <istream>
#include <limits>
#include <locale>
#include <vector>

namespace CourtStrike {
constexpr int side = 64 * CourtTread::density;

class Surface {
    static constexpr int extent = 64 * 8 + 1;
    std::vector<double> surface;

  public:
    bool read(std::istream& source) {
        if (!source.good()) return false;
        std::istream in(source.rdbuf());
        in.imbue(std::locale::classic());
        std::vector<double> grid(extent * extent);
        for (auto& z : grid)
            if (!(in >> z) || !(std::abs(z) < 1.e4)) return false;
        in >> std::ws;
        if (!in.eof()) return false;
        surface.swap(grid);
        return true;
    }

    double operator()(double x, double y) const {
        const double i = (x - 336) * 8, j = (y - 752) * 8;
        if (!(i >= 0 && i < extent - 1 && j >= 0 && j < extent - 1) || surface.empty())
            return std::numeric_limits<double>::quiet_NaN();
        const double u = i - int(i), v = j - int(j);
        const int k = int(i) + int(j) * extent;
        return surface[k] * (1 - std::max(u, v)) + surface[k + extent + 1] * std::min(u, v)
               + surface[k + (u > v ? 1 : extent)] * std::abs(u - v);
    }
};

class Contact {
    std::vector<std::uint8_t> coverage = std::vector<std::uint8_t>(side * side);
    CourtRide::Travel travel;
    CourtTread::Pose last{};
    bool seen{};

  public:
    bool observe(CourtTread::Pose p, const Surface& height) {
        if (seen && last.x == p.x && last.y == p.y && last.yaw == p.yaw) return true;
        auto next = travel;
        if (seen) next.step(last, p);
        CourtRide::Rig rig;
        if (!CourtRide::solve(p, next, height, rig)) return false;
        CourtRide::contacts(p, rig, height, [&](int u, int v, std::uint8_t pressure) {
            const int x = u - 336 * CourtTread::density, y = v - 752 * CourtTread::density;
            if (x >= 0 && x < side && y >= 0 && y < side) {
                auto& pixel = coverage[x + side * y];
                pixel = std::max(pixel, pressure);
            }
        });
        last = p;
        travel = next;
        seen = true;
        return true;
    }

    bool apply(std::vector<std::uint8_t>& rgba) const {
        if (!seen || rgba.size() != side * side * 4) return false;
        for (int k = 0; k < side * side; ++k) {
            auto scale = [&](int value) { return (value * coverage[k] + 127) / 255; };
            rgba[4*k] = std::uint8_t(255 - scale(255 - rgba[4*k]));
            rgba[4*k+1] = std::uint8_t(scale(rgba[4*k+1]));
            rgba[4*k+2] = std::uint8_t(scale(rgba[4*k+2]));
        }
        return true;
    }
};
} // namespace CourtStrike
