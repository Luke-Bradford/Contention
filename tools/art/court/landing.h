// Presentation only. World centimetres, +Y south. One grade patch per admitted blast.
#pragma once

#include "rim_stamp.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

namespace CourtLanding
{
struct Patch
{
    static constexpr int side = 69;
    static constexpr int stride = 80;
    static constexpr int columns = 32;
    static constexpr int width = stride*columns;
    static constexpr int height = stride*(CourtRim::Stamp::capacity/columns);
    CourtRim::Stamp rim{};
    double z{}; // Both instances share rim.x and rim.y, but have different Z.
    std::array<float,17> data{};
    std::array<std::uint8_t,stride*stride> tile{};
};

// Use the same event and bearing as the airborne burst. launchZ is the
// point of impact before excavation. sample() reads the installed draw
// surface after excavation, including ground lift but excluding the art lip.
template<class Height>
bool fit(Patch& out, int slot, const CourtRim::Site& site, double launchZ,
         double yaw, double seed, bool withRim, const Height& sample)
{
    out = {};
    if (!(std::abs(launchZ)<1.e8 && std::isfinite(yaw) && seed>=0. && seed<1.)
        || !CourtRim::fit(out.rim,slot,site,sample)) return false;
    constexpr int n = Patch::side;
    constexpr int pitch = Patch::stride;
    constexpr int face = CourtRim::Stamp::side;
    constexpr int rimStart = n*pitch;
    static_assert(n<=pitch && face<=CourtRim::Stamp::stride);
    static_assert(rimStart+face*face <= pitch*pitch-1); // Leave the final byte for readiness.
    std::array<double,n*n> h{};
    double low = 1.e8, high = -1.e8;
    for (int j=0; j<n; ++j)
    for (int i=0; i<n; ++i)
    {
        const double z = sample(out.rim.x+(i-n/2)*25.,out.rim.y+(j-n/2)*25.);
        if (!(std::abs(z)<1.e8))
        {
            out = {};
            return false;
        }
        h[j*n+i] = z;
        low = std::min(low,z);
        high = std::max(high,z);
    }
    const double range = high-low;
    out.z = (low+high)*.5;
    if (range>400. || std::abs(launchZ-out.z)>250.)
    {
        out = {};
        return false;
    }
    for (int j=0; j<n; ++j)
    for (int i=0; i<n; ++i)
    {
        const double d = h[j*n+i]-low;
        const double q = range>0. ? std::clamp(d/range,0.,1.) : 0.;
        out.tile[j*pitch+i] = static_cast<std::uint8_t>(q*255.+.5);
    }
    // Keep exactly the rim's quantisation and its small-mesh subdivision.
    if (withRim)
    {
        for (int j=0; j<face; ++j)
        for (int i=0; i<face; ++i)
            out.tile[rimStart+j*face+i] = out.rim.tile[j*CourtRim::Stamp::stride+i];
    }
    out.tile.back() = 255; // The default black texture must never show a batch.
    // Float 0 stays parked until the texture upload completes.
    out.data[1] = std::min(static_cast<float>(seed),std::nextafter(1.f,0.f));
    out.data[2] = static_cast<float>(std::cos(yaw));
    out.data[3] = static_cast<float>(std::sin(yaw));
    out.data[4] = static_cast<float>(range);
    out.data[5] = static_cast<float>(launchZ-out.z);
    out.data[6] = static_cast<float>(out.rim.z-out.z);
    std::copy(out.rim.data.begin(),out.rim.data.end(),out.data.begin()+7);
    if (!withRim) out.data[8] = 0.f;
    return true;
}
} // namespace CourtLanding
