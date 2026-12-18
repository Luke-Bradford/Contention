// One presentation-only solve per stationary wreck, on the drawn road. UE world cm, +Y south.
#pragma once

#include "rim_stamp.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>

namespace CourtSpill
{
struct Site
{
    double x, y; // ground contact below the leak
    double amount; // visual load in [0.05,1]
    std::uint32_t seed;
};

struct Stamp
{
    static constexpr int stride = 128, side = 113, capacity = 64;
    static constexpr double step = 6.25;
    double x{}, y{}, z{}, range{}, phase{};
    int slot{-1};
    std::array<std::uint8_t, stride*stride*4> rgba{};
};

namespace Detail
{
struct Cell
{
    float bed{}, depth{}, next{}, peak{}, retention{}, arrival{-1.f};
    bool open{};
};

inline std::uint8_t unit(float fraction)
{
    return static_cast<std::uint8_t>(255.f*std::clamp(fraction, 0.f, 1.f)+.5f);
}
} // namespace Detail

// The callback must return a nonfinite value for missing, porous or blocked
// surface. Keep the original seed and position when rebuilding the same mark.
template<class Surface>
bool fit(Stamp& out, int slot, const Site& site, const Surface& road)
{
    out = {};
    if (slot<0 || slot>=Stamp::capacity || !(std::abs(site.x)<1.e8 && std::abs(site.y)<1.e8)
        || !(site.amount>=.05 && site.amount<=1.)) return false;
    constexpr int n = Stamp::side, m = CourtRim::Stamp::side;
    static_assert(n==4*(m-1)+1 && m==29);
    const double x = 25.*std::round(site.x/25.), y = 25.*std::round(site.y/25.);
    double low = 1.e8, high = -1.e8;
    std::array<double, m*m> z{};
    for (int j=0; j<m; ++j)
    for (int i=0; i<m; ++i)
    {
        const double h = road(x+25.*(i-m/2),y+25.*(j-m/2));
        if (std::abs(h)<1.e8)
        {
            low = std::min(low,h);
            high = std::max(high,h);
        }
        z[j*m+i] = h;
    }
    if (low>high || high-low>200.) return false;

    std::vector<Detail::Cell> cells(n*n);
    const double sx = n/2+(site.x-x)/Stamp::step, sy = n/2+(site.y-y)/Stamp::step;
    const int centre = int(std::round(sy))*n+int(std::round(sx));
    const auto grain = [seed=site.seed](int k) {
        return float(CourtRim::variation(seed^std::uint32_t(k))&65535u)/65535.f;
    };
    const auto ripple = [&](int i, int j, int span, int base) {
        const int p = base+(j/span)*32+i/span;
        const float dx = float(i%span)/span, dy = float(j%span)/span;
        const float a = grain(p)*(1.f-dx)+grain(p+1)*dx;
        const float b = grain(p+32)*(1.f-dx)+grain(p+33)*dx;
        return a*(1.f-dy)+b*dy;
    };
    for (int j=0; j<n; ++j)
    for (int i=0; i<n; ++i)
    {
        // Match the grid's descending diagonal. A void invalidates the
        // whole quad, including its border for bilinear coverage filtering.
        const int a = std::min(i/4,m-2), b = std::min(j/4,m-2);
        const int p = b*m+a;
        const double u = (i-a*4)*.25, v = (j-b*4)*.25;
        const auto valid = [&](int k) { return std::abs(z[k])<1.e8; };
        const bool quad = valid(p) && valid(p+1) && valid(p+m) && valid(p+m+1);
        double h = low;
        if (quad)
            h = u+v<=1. ? (1.-u-v)*z[p]+u*z[p+1]+v*z[p+m]
                        : (u+v-1.)*z[p+m+1]+(1.-u)*z[p+m]+(1.-v)*z[p+1];
        else if (i%4==0 && j%4==0 && valid(j/4*m+i/4))
            h = z[j/4*m+i/4];
        const double span = high-low;
        out.rgba[(j*Stamp::stride+i)*4+3] = Detail::unit(span>0. ? float((h-low)/span) : 0.f);
        const double r2 = (i-sx)*(i-sx)+(j-sy)*(j-sy);
        // Leave at least one 25 cm border for quad and flow neighbours.
        if (i<4 || j<4 || i>=n-4 || j>=n-4 || !quad || r2>=51.*51.) continue;
        if (i%4==0 && (!valid(p-1) || !valid(p+m-1))) continue;
        if (j%4==0 && (!valid(p-m) || !valid(p+1-m))) continue;
        if (i%4==0 && j%4==0 && !valid(p-m-1)) continue;
        const int k = j*n+i;
        auto& cell = cells[k];
        cell.open = true;
        // Local ruts and aggregate perturb the head, never the mesh.
        const int a1 = (4*i+3*j)/5, b1 = (3*i-4*j+4*n)/5;
        const float rough = grain(k)*.7f+ripple(i,j,7,20000)*6.4f+ripple(a1,b1,13,24000)*12.4f;
        cell.bed = float((h-low)*10.)+rough;
        cell.retention = .14f+.33f*grain(30000+k)+.06f*float(std::max(0.,r2-40.*40.));
    }
    if (!cells[centre].open)
    {
        out = {};
        return false;
    }

    // Limited outflow into lower neighbours, computed simultaneously in mm.
    // Diagonal movement may never bridge a pair of closed kerb cells.
    constexpr int steps = 72, feeding = 30;
    constexpr int dx[] = {1,0,-1,0,1,-1,-1,1}, dy[] = {0,1,0,-1,1,1,-1,-1};
    std::vector<int> active;
    active.reserve(n*n);
    active.push_back(centre);
    cells[centre].arrival = 0.f;
    for (int step=0; step<steps; ++step)
    {
        if (step<feeding)
            cells[centre].depth += float(1800.*site.amount/feeding)*(1.5f-(float(step)+.5f)/feeding);
        const int count = int(active.size());
        for (int id=0; id<count; ++id)
        {
            const int k = active[id];
            auto& donor = cells[k];
            const float mobile = donor.depth-donor.retention;
            if (mobile<=.01f) continue;
            float fall[8]{}, sum = 0.f;
            for (int d=0; d<8; ++d)
            {
                const int ax = dx[d], ay = dy[d]*n;
                const auto& other = cells[k+ax+ay];
                if (!other.open || (d>=4 && (!cells[k+ax].open || !cells[k+ay].open))) continue;
                const float drop = (donor.bed-other.bed)+(donor.depth-other.depth);
                fall[d] = std::max(0.f,drop)*(d<4 ? 1.f : .7071f);
                sum += fall[d];
            }
            if (sum<=.001f) continue;
            const float factor = std::min(.125f,.82f*mobile/sum);
            for (int d=0; d<8; ++d)
            {
                const float q = factor*fall[d];
                if (q<=0.f) continue;
                const int to = k+dx[d]+dy[d]*n;
                auto& sink = cells[to];
                donor.next -= q;
                sink.next += q;
                if (sink.arrival<0.f)
                {
                    active.push_back(to);
                    sink.arrival = float(step+1)/steps;
                }
            }
        }
        for (int k : active)
        {
            auto& c = cells[k];
            c.depth += c.next;
            c.next = 0.f;
            c.peak = std::max(c.peak,c.depth);
        }
    }
    for (int k : active)
    {
        const auto& c = cells[k];
        const int offset = ((k/n)*Stamp::stride+k%n)*4;
        const float edge = std::clamp((c.peak-.115f)*1.76f,0.f,1.f);
        out.rgba[offset] = Detail::unit(edge);
        out.rgba[offset+1] = Detail::unit(edge*c.arrival);
        out.rgba[offset+2] = Detail::unit(edge*std::sqrt(std::max(0.f,c.depth)*.33f));
    }
    out.x = x;
    out.y = y;
    out.z = (low+high)*.5;
    out.range = high-low;
    out.phase = grain(65536);
    out.slot = slot;
    return true;
}

// Data for both batches. Restoring a visible wreck only needs its original
// spill age, current host fire strength and persistent scorch, never frame dt.
struct Draw
{
    std::array<float,9> data{};
    double fireZ{}, height{}; // cm. Both boxes share the stamp's XY centre.
};

inline bool pose(Draw& out, const Stamp& stamp, double age, double heat, double scorch,
                 double leanX, double leanY)
{
    out = {};
    if (stamp.slot<0 || stamp.slot>=Stamp::capacity || !(stamp.range>=0. && stamp.range<=200.)
        || !(stamp.phase>=0. && stamp.phase<=1.)
        || !(std::abs(stamp.z)<1.e8 && age>=0. && std::isfinite(age))
        || !(heat>=0. && heat<=1. && scorch>=0. && scorch<=1.)
        || !(std::isfinite(leanX) && std::isfinite(leanY))) return false;
    const double length = std::hypot(leanX,leanY);
    const double scale = .58/std::max(.58,length);
    const double phase = stamp.phase;
    const double cycle = std::fmod(phase+age*((.91+.18*phase)/2.1),1.);
    out.data = {float(stamp.slot),float(stamp.range),float(std::min(age,6.25)),float(heat),
                float(scorch),float(cycle),float(leanX*scale),float(leanY*scale),float(phase)};
    out.fireZ = stamp.z+74.;
    out.height = 160.+stamp.range;
    return true;
}
} // namespace CourtSpill
