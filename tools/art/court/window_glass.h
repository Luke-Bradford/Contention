// Cosmetic exterior chips from a broken Run 13 side pane. UE world cm, seconds, Z up.
#pragma once

#include "door_contact.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

namespace CourtDoor::Glass
{
struct Plane
{
    Vec point, normal; // A locally planar receiving patch, upward unit normal.
};

struct Draw
{
    Vec centre;
    Frame axes;
    Vec scale; // SM_WindowFlake is 10 x 10 x 1 cm.
};

struct Flake
{
    Vec start, velocity, spin;
    Frame basis;
    Vec half;
    double strike{}, hop{};
    Vec align, slide;

    // Project the oriented bounds onto the receiving plane. At rest the broad
    // face sits on it. During a tumble the sharpest corner can touch first.
    double support(Frame axes, Vec n) const
    {
        return half.x*std::abs(axes.x.dot(n))+half.y*std::abs(axes.y.dot(n))+half.z*std::abs(axes.z.dot(n));
    }

    Vec centre(double t) const { return start+velocity*t-Vec{0,0,490*t*t}; }

    bool land(double height, Vec n, double spring)
    {
        const double radius = std::sqrt(half.square());
        if (!(height>radius && height<340 && n.z>=.85 && std::abs(n.square()-1)<1.e-6
            && spring>0 && spring<=1 && velocity.finite() && spin.finite() && basis.valid())) return false;
        const double vn = velocity.dot(n);
        const double g = 980*n.z;
        // Bracket contact between a bounding sphere and the centre crossing
        // the plane. Speed normal to the floor dominates rotation here.
        const auto root = [&](double travel) {
            return (vn+std::sqrt(vn*vn+2*g*travel))/g;
        };
        double early = root(height-radius);
        double late = root(height);
        if (!(early>0 && late>=early && std::isfinite(late))) return false;
        for (int i=0; i<20; ++i)
        {
            const double t = (early+late)*.5;
            if (height+t*(vn-.5*g*t)>support(basis.turn(spin*t),n)) early = t;
            else late = t;
        }
        strike = early;
        const Frame axes = basis.turn(spin*strike);
        // Let either side come to rest facing up. No flip across the last sample.
        if (!axes.valid()) return false;
        const Vec top = axes.z.dot(n)<0 ? n*(-1) : n;
        const Vec axis = axes.z.cross(top);
        const double s = std::sqrt(axis.square());
        align = {};
        if (s>1.e-10) align = axis*(std::atan2(s,axes.z.dot(top))/s);
        const Vec inbound = velocity-Vec{0,0,980*strike};
        hop = -2*spring*inbound.dot(n)/g;
        slide = (inbound-n*inbound.dot(n)).limit(430)*(.32*hop);
        return strike>0 && hop>0 && std::isfinite(strike+hop) && slide.finite() && align.finite();
    }

    Draw at(double age, Plane floor) const
    {
        const double t = age<strike ? age : strike;
        Draw draw{centre(t),basis.turn(spin*t),{half.x*.2,half.y*.2,half.z*2}};
        if (age<strike) return draw;
        // One smaller rebound with tangential drag. Sample from the impact
        // clock on every draw so culling, seeks and frame rate cannot change it.
        const double u = std::clamp((age-strike)/hop,0.,1.);
        draw.axes = draw.axes.turn(align*(u*(2-u)));
        const Vec n = floor.normal;
        const double lift = 490*n.z*hop*hop*u*(1-u);
        draw.centre = draw.centre+slide*(u*(2-u));
        draw.centre = draw.centre+n*(lift+support(draw.axes,n)-(draw.centre-floor.point).dot(n));
        return draw;
    }
};

// Only the two exposed glass triangles in the approved side-contact strip.
// Gather once on breakage. No queries against the scene or game collision.
struct Triangle
{
    Vec a, b, c;

    bool contains(Vec p, Vec normal) const
    {
        const Vec e = b-a, f = c-a, r = p-a;
        const Vec n = e.cross(f);
        const double area = n.square();
        if (!(std::abs(normal.square()-1)<1.e-5 && area>1. && n.dot(normal)*n.dot(normal)>.999*area && std::abs(n.dot(r))<.01*std::sqrt(area)))
            return false;
        const double u = r.cross(f).dot(n)/area, v = e.cross(r).dot(n)/area;
        return u>=-1.e-6 && v>=-1.e-6 && u+v<=1.000001;
    }
};

inline bool pane(const Side::Mesh& mesh, Triangle (&out)[2])
{
    int count = 0;
    for (const auto& group : mesh.groups)
    for (const auto& face : group.faces)
    {
        if (face.surface!=Surface::glass) continue;
        const auto v = mesh.vertices;
        if (count==2 || face.a>=v.size() || face.b>=v.size() || face.c>=v.size()) return false;
        Triangle tri{v[face.a].cm(),v[face.b].cm(),v[face.c].cm()};
        if (!((tri.b-tri.a).cross(tri.c-tri.a).square()>1.)) return false;
        out[count++] = tri;
    }
    return count==2;
}

struct Burst
{
    static constexpr int count = 32;
    Plane floor;
    std::array<Flake,count> pieces{};
    double first{}, settled{};
    int leading{};

    bool read(int index, double age, Draw& draw) const
    {
        if (!(settled>0 && age>=0 && std::isfinite(age)) || index<0 || index>=count) return false;
        draw = pieces[index].at(age,floor);
        return true;
    }

    // Prepare only for a successful whole -> broken transition. hull.hinge is
    // the drawn HULL origin here. direction is world shot travel towards it.
    bool prepare(const Side::Kit& kit, const Contact& hit, Pose hull, Vec direction,
                 Vec vehicleSpeed, Plane ground, std::uint32_t seed)
    {
        if (build(kit,hit,hull,direction,vehicleSpeed,ground,seed)) return true;
        // A failed preparation returns the entire pooled slot to its initial state.
        *this = Burst{};
        return false;
    }

private:
    bool build(const Side::Kit& kit, const Contact& hit, Pose hull, Vec direction,
               Vec vehicleSpeed, Plane ground, std::uint32_t seed)
    {
        const int key = static_cast<int>(hit.key);
        if (key<0 || key>=4 || hit.surface!=Surface::glass || hit.observed!=Skin::whole
            || !kit.axes.valid() || !hull.axes.valid() || !(hull.hinge.square()<1.e16)
            || !(ground.point.square()<1.e16 && std::abs(ground.normal.square()-1)<1.e-6 && ground.normal.z>=.85)
            || !(vehicleSpeed.square()<=4000.*4000 && direction.square()>1.e-10 && direction.square()<1.e16)
            || !(std::abs(hit.normal.square()-1)<1.e-6)) return false;

        const Vec raw = hull.axes.world(hit.normal);
        const Vec normal = raw*(1/std::sqrt(raw.square()));
        const Vec n = ground.normal;
        const Vec ray = direction*(1/std::sqrt(direction.square()));
        if (ray.dot(normal)>=0 || std::abs(vehicleSpeed.dot(n))>150.) return false;
        const Vec tangent = ray-normal*ray.dot(normal);
        const auto& door = kit.doors[key];
        // The contact stores the point before cabin rotation. Use it directly
        // so the first splinter stays on the hit even with rounded mesh axes.
        const Vec p = hit.local+door.hinge;
        const Vec outward = kit.axes.world({0,key<2 ? 1. : -1.,0});
        if (!(outward.dot(hit.normal)>.9 && (kit.origin+kit.axes.world(p)-hit.point).square()<1.e-6)) return false;
        const Vec paneNormal{kit.axes.x.dot(hit.normal),kit.axes.y.dot(hit.normal),kit.axes.z.dot(hit.normal)};
        Triangle faces[2];
        if (!pane(door.shape[0],faces)
            || !(faces[0].contains(p,paneNormal)
                 || faces[1].contains(p,paneNormal))) return false;

        // Unsigned mixing from the existing visible event seed. No sim RNG.
        const auto sample = [&]() {
            seed = seed*1664525u+1013904223u;
            return (seed>>8)*(1./16777216.);
        };
        floor = ground;
        const Vec across = normal.cross(hull.axes.world(kit.axes.z));
        const Vec x = across*(1/std::sqrt(across.square()));
        const Frame sheet{x,normal.cross(x),normal};
        double earliest = 10., latest = 0.;
        for (int i=0; i<count; ++i)
        {
            auto& chip = pieces[i];
            chip = {};
            const auto& face = faces[i%2];
            const double u = std::sqrt(sample()), v = sample();
            Vec point = face.a*(1-u)+face.b*(u*(1-v))+face.c*(u*v);
            // A few fine splinters start at the strike, larger flakes come
            // from the pane. The broken mesh already keeps glass on the seal.
            const double bias = i==0 ? 0. : (i<9 ? .03+.22*sample() : 1.);
            point = p+(point-p)*bias;
            const double close = 1./(1.+(point-p).square()/625.);
            chip.start = hull.hinge+hull.axes.world(kit.origin+kit.axes.world(point));
            const double height = (chip.start-ground.point).dot(n);
            if (!(height>65 && height<340)) return false;
            chip.basis = sheet.turn(normal*(6.28318530718*sample()));
            const double length = (2.7+4.3*sample())*(1.-.53*close);
            chip.half = {length,length*(.32+.49*sample()),.17+.14*sample()};
            const double fan = (sample()-.5)*320;
            const double rise = sample()*220-75;
            chip.velocity = vehicleSpeed+normal*(180+190*sample()+225*close)
                +sheet.x*fan+sheet.y*rise+tangent*(185*close);
            const Vec spin{sample()-.5,sample()-.5,sample()-.5};
            chip.spin = chip.basis.world(spin)*(25.+18.*close);
            if (!chip.land(height,n,.095+.12*sample())) return false;
            if (chip.strike<earliest) { earliest = chip.strike; leading = i; }
            if (chip.strike+chip.hop>latest) latest = chip.strike+chip.hop;
        }
        first = earliest;
        settled = latest;
        return true;
    }
};
} // namespace CourtDoor::Glass
