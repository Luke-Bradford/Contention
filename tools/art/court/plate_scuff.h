// Persistent cosmetic damage from a loose sheet. Same world cm as door_flight.h.
#pragma once

#include "door_flight.h"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace CourtDoor::Scuff
{
enum class Receiver { none, soil, paving };

struct Face
{
    Vec a, b, c;       // Counterclockwise viewed from above. Reverse for Unreal.
    Vec colour;        // Linear RGB.
    double roughness;
};

struct Patch
{
    static constexpr int capacity = 96;
    int count{};
    Face faces[capacity];
};

// One trail per newly released sheet. The caller owns the output mesh.
// Append a patch only when record returns true. Discard off-map patches whole.
class Trail
{
public:
    static constexpr int limit = 3;
    template<class Height>
    bool record(int tick, const RoadHit& hit, Receiver surface, double wet,
                std::uint32_t seed, const Height& height, Patch& out)
    {
        out.count = 0;
        if (tick<=0 || (last>0 && tick-last<12) || used>=limit || !(hit.impulse>75 && hit.impulse<1.e5)
            || !(wet>=0 && wet<=1) || !(hit.point.square()<1.e16 && hit.incoming.square()<1.e10)
            || !(hit.normal.z>.65 && std::abs(hit.normal.square()-1)<1.e-4)
            || !(hit.incoming.dot(hit.normal)<0.)
            || (surface!=Receiver::soil && surface!=Receiver::paving))
            return false;

        const Vec tangent = hit.incoming-hit.normal*hit.incoming.dot(hit.normal);
        const double speed = std::hypot(tangent.x,tangent.y);
        // A near-vertical hit has no reliable horizontal heading.
        const double angle = speed>1 ? std::atan2(tangent.y,tangent.x)
                                     : (seed%360u)*(std::acos(-1.)/180.);
        const double c = std::cos(angle), s = std::sin(angle);
        const bool earth = surface==Receiver::soil;
        const double force = std::min(1.,hit.impulse/300.);
        const double run = (9.+std::min(speed,650.)*(.045+.052*force))*(earth ? 1. : .83);
        const double width = (6.+11.*force)*(earth ? 1. : .33);
        seed ^= std::uint32_t(tick)*0x9e3779b9u;
        auto uniform = [&]()
        {
            seed = seed*1664525u+1013904223u;
            return (seed>>8)*(1./16777216.);
        };
        bool valid = true;
        auto point = [&](double along, double across, double lift)
        {
            const double x = hit.point.x+c*along-s*across;
            const double y = hit.point.y+s*along+c*across;
            const double z = height(x,y);
            // Avoid a vertical sliver at an edge or between terrain and a bridge.
            const double plane = hit.point.z-((x-hit.point.x)*hit.normal.x+
                                              (y-hit.point.y)*hit.normal.y)/hit.normal.z;
            if (!(std::abs(z-plane)<9.)) valid = false;
            return Vec{x,y,z+lift};
        };
        auto add = [&](Vec a, Vec b, Vec d, Vec tint, double rough)
        {
            if (out.count>=Patch::capacity) { valid = false; return; }
            out.faces[out.count++] = {a,b,d,tint,rough};
        };

        // Taper both ends of the cut. Narrow rubs expose lighter aggregate on paving.
        const Vec dark = earth ? Vec{.087,.057,.030} : Vec{.037,.035,.033};
        const Vec rim = earth ? Vec{.153,.098,.046} : Vec{.216,.201,.172};
        Vec previous[3]{};
        const double rough = (earth ? .94 : .71)-wet*.31;
        // Offset the flanks along the run. A shared shear preserves triangle winding.
        const double shear = (uniform()-.5)*.84;
        const double grain = .88+.22*uniform();
        for (int i=0; i<=8; ++i)
        {
            const double x = (i*.16-.18+.08*(uniform()-.5))*run;
            auto lip = [&](double side)
            {
                const double y = side*width*(i==0 || i==8 ? .09 : .25+.78*uniform());
                // Let the underlying ground break through a torn edge and both ends.
                const double lift = earth ? -.39+1.08*uniform() : .42;
                return point(x+shear*y,y,lift);
            };
            const double lift = earth ? (i==0 || i==8 ? -.16 : .42+.63*uniform()) : .54;
            const Vec row[]{lip(-1.),point(x,0.,lift),lip(1.)};
            for (int k=0; i && k<2; ++k)
            {
                const Vec tint = dark*(grain*(.84+.21*uniform())*(1.-.4*wet));
                add(previous[k],row[k],row[k+1],tint,rough);
                add(previous[k],row[k+1],previous[k+1],tint*.98,rough);
            }
            for (int k=0; k<3; ++k) previous[k] = row[k];
        }
        // Wet sod rolls into a ragged lip. On paving leave chips and narrow bright scratches.
        for (int j=0; j<12; ++j)
        {
            const double x = run*(1.41*uniform()-.18);
            const double side = j%2 ? 1. : -1.;
            const double y = side*width*(.26+uniform()*1.12);
            const double a = (earth ? 3.+6.*uniform() : 1.+2.*uniform())*(.59+.55*force);
            const double b = a*(.37+.38*uniform());
            const double high = earth ? 1.4+a*(.26+.42*uniform()) : .83;
            const Vec tip = point(x,y,high);
            const Vec base[]{point(x+a,y,-.4),point(x,y+b,-.4),point(x-a,y,-.4),point(x,y-b,-.4)};
            for (int k=0; k<4; ++k)
                add(tip,base[k],base[(k+1)%4],rim*((.54+.64*uniform())*(1.-.35*wet)),rough);
            const double l = 6.+uniform()*16.;
            const double h = earth ? high*.86 : .65;
            const Vec straw = earth ? Vec{.246,.195,.075} : rim;
            add(point(x,y,.53),point(x+l,y+side*2.,h),point(x,y+(earth ? 2.1 : .54),h),
                straw*(.53+.48*uniform()),earth ? .87 : .38);
        }
        if (!valid) { out.count = 0; return false; }
        ++used;
        last = tick;
        return true;
    }

private:
    int used{}, last{};
};
} // namespace CourtDoor::Scuff
