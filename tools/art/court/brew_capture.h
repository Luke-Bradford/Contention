#pragma once
#include "steel_strike.h"

#include <array>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iterator>
#include <numbers>
#include <ostream>
#include <stdexcept>
#include <vector>

namespace CourtDoor::Capture
{
using namespace CourtDoor;
using namespace CourtDoor::Steel;

inline Mesh readPart(const std::filesystem::path& path)
{
    std::ifstream f(path, std::ios::binary);
    std::vector<std::uint8_t> bytes(std::istreambuf_iterator<char>(f), {});
    Mesh mesh;
    if (!mesh.load(bytes)) throw std::runtime_error("Unreadable tank geometry");
    return mesh;
}

inline void write(std::ostream& f, Vec v)
{
    f << ' ' << v.x << ' ' << v.y << ' ' << v.z;
}

inline Frame turn(double degrees)
{
    const double d = degrees*std::numbers::pi/180.;
    return {{std::cos(d), std::sin(d), 0}, {-std::sin(d), std::cos(d), 0}, {0, 0, 1}};
}

inline bool save(const std::filesystem::path& path, const Tank& tank, Face hit, Vec travel)
{
    const auto clear = [&](Vec a, Vec b)
    {
        Face block;
        return b.z >= 0. && tank.trace(block, a, b) == Part::none;
    };
    constexpr Look penetration{100., .25, {1., .871, .527}};
    Burst burst;
    if (!burst.start(hit, travel, {}, Verdict::penetration, penetration, 878, true, clear)) return false;
    std::ofstream f(path);
    f << std::setprecision(17);
    write(f, hit.point);
    write(f, unit(travel));
    f << '\n';
    for (int i=0; i<8; ++i)
    {
        std::array<Draw,Burst::capacity> out;
        const int n = burst.draw(out, i/30.);
        for (int j=0; j<n; ++j)
        {
            const auto& item = out[j];
            f << i;
            write(f, item.centre);
            write(f, item.scale);
            write(f, item.axes.x);
            write(f, item.axes.y);
            write(f, item.axes.z);
            for (auto x : item.data) f << ' ' << x;
            f << '\n';
        }
    }
    f.close();
    return bool(f);
}
} // namespace CourtDoor::Capture
