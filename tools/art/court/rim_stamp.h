// Conforming visual rim for an already admitted crater. World cm, +Y south.
// The height callback reads the installed draw surface. Never feed this back to the sim.
#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

namespace CourtRim
{
enum class Bed { soil, asphalt };
enum class Size { small, large };

struct Site
{
    double x, y;
    Bed bed;
    Size size;
    std::uint32_t seed;
    double damp;
};

struct Stamp
{
    static constexpr int stride = 32;
    static constexpr int side = 29;
    static constexpr int capacity = 2048;
    double x{}, y{}, z{}, scale{}; // XYZ cm. Scale XY only, Z scale 1.
    std::array<float,10> data{};
    std::array<std::uint8_t,stride*stride> tile{};
};

inline std::uint32_t variation(std::uint32_t seed)
{
    seed ^= seed>>16;
    seed *= 0x7feb352du;
    seed ^= seed>>15;
    seed *= 0x846ca68bu;
    return seed^(seed>>16);
}

// Re-evaluate after the supporting geometry changes. The event's point,
// surface, size and seed stay with the stamp, independent of slot assignment.
// Supply a non-finite height if any sample is missing or ineligible.
template<class Height>
bool fit(Stamp& out, int slot, const Site& site, const Height& sample)
{
    out = {};
    if (slot<0 || slot>=Stamp::capacity || !(std::abs(site.x)<1.e8 && std::abs(site.y)<1.e8)
        || (site.bed!=Bed::soil && site.bed!=Bed::asphalt)
        || (site.size!=Size::small && site.size!=Size::large)
        || !(site.damp>=0. && site.damp<=1.)) return false;
    const bool big = site.size==Size::large;
    constexpr int n = Stamp::side;
    const double x = 25.*std::round(site.x/25.), y = 25.*std::round(site.y/25.);
    const int step = big ? 1 : 2;
    std::array<double,n*n> h{};
    double low = 1.e8, high = -1.e8;
    for (int j=0; j<n; j+=step)
    for (int i=0; i<n; i+=step)
    {
        const double z = sample(x+(i-n/2)*25./step,y+(j-n/2)*25./step);
        if (!(std::abs(z)<1.e8)) return false;
        h[j*n+i] = z;
        low = std::min(low,z);
        high = std::max(high,z);
    }
    const double range = high-low;
    if (range>400.) return false; // Limit height error and displaced bounds.
    for (int j=0; j<n; ++j)
    for (int i=0; i<n; ++i)
    {
        const int k = j*n+i;
        double z = h[k];
        // Small stamps subdivide the visible 25 cm terrain triangles.
        // The centre falls on the descending diagonal in UE world XY.
        if (!big && ((i|j)&1))
        {
            const int edge = (i&1)-(j&1)*n;
            z = (h[k-edge]+h[k+edge])*.5;
        }
        const double q = range>0. ? std::clamp((z-low)/range,0.,1.) : 0.;
        out.tile[j*Stamp::stride+i] = static_cast<std::uint8_t>(255.*q+.5);
    }
    const auto r = variation(site.seed);
    const double yaw = (r & 65535u)*(6.283185307179586/65536.);
    const int cut = (site.bed==Bed::asphalt ? 2 : 0)+int((r>>16)&1u);
    const double stretch = .95+.10*(r>>17)/32767.;
    out.x = x;
    out.y = y;
    out.z = (low+high)*.5;
    out.scale = big ? 1. : .5;
    out.data = {float(slot),big ? 400.f : 180.f,float(site.x-x),float(site.y-y),
                float(std::cos(yaw)),float(std::sin(yaw)),float(cut),float(range),float(site.damp),float(stretch)};
    return true;
}
} // namespace CourtRim
