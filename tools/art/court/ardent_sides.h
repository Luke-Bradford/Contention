// Cosmetic panel selection and release for the ADC tank, in centimetres.
// The sim has already resolved the hit and its gameplay outcome.
#pragma once

#include "steel_strike.h"
#include "ardent_shape.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <initializer_list>

namespace CourtDoor::Ardent
{
inline constexpr int count = 14;

// The kit's -90 degree render adjustment is applied after this physical pose.
// The left bank turns through 180 degrees so its outer face still points out.
inline Pose mount(Pose hull, int i)
{
    const double side = i<7 ? -1. : 1.;
    const auto a = hull.axes;
    return {hull.hinge+a.world({-300.+97.*(i%7),189.*side,124.}),
            {a.x*side,a.y*side,a.z}};
}

struct Mark
{
    int damage{}; // 0 clean, 1 scrape, 2 penetration
    float x{}, z{};
    bool gone{};
    double bend{}, age{};

    // Same hole as OPENING in ardent_skin.py, in the outer face's XZ plane.
    bool open(Vec p) const
    {
        if (damage!=2) return false;
        const double u = p.x-x, v = p.z-z;
        const double tear = 1.16*std::sin(.8*v-.48*u)+.82*std::cos(.69*u+.3*v);
        return std::hypot(u,.92*v)+tear<5.9;
    }

    std::array<float,6> pack(int i, float heat) const
    {
        return {float((i*37+11)%97)/97.f,float(damage),x,z,heat,-3.f+.97f*(i%7)};
    }
};

struct Contact
{
    int index{-1};
    Steel::Face face;
    bool released{};
};

struct Piece
{
    const Steel::Mesh& surface;
    const Shape& support;
};

// The original delivery uses one shape for both banks.
inline Piece forStation(const Steel::Mesh& mesh, int) { return {mesh,plate}; }

class History
{
    std::uint64_t key{}, last{};
    std::array<Mark,count> marks{};

public:
    void reset(std::uint64_t lifetime)
    {
        key = lifetime;
        last = 0;
        marks = {};
    }

    const auto& panels() const { return marks; }

    // Adjacent plates pivot on the upper pins, then hang at a permanent angle.
    // Advance by unpaused elapsed time, including time away from camera.
    void advance(double seconds)
    {
        if (!(seconds>0. && std::isfinite(seconds))) return;
        for (auto& mark : marks)
            if (mark.bend>0. && mark.age<2.) mark.age = std::min(2.,mark.age+seconds);
    }

    Pose mounted(Pose hull, int i) const
    {
        if (i<0 || i>=count) return hull;
        const Pose seat = mount(hull,i);
        const Mark& mark = marks[i];
        if (mark.bend==0. || mark.age==0.) return seat;
        const double t = mark.age;
        const double angle = mark.bend*(1.-std::exp(-5.*t)*std::cos(24.*t));
        constexpr Vec pin{0,-1.8,37.2};
        const Frame axes = seat.axes.turn(seat.axes.x*angle);
        return {seat.hinge+seat.axes.world(pin)-axes.world(pin),axes};
    }

    // Only a paired, admitted armour hit on this driving hull is eligible.
    // 'wear' is the resolved hull face before any component switch. A shot
    // through a gap keeps that face. The selected face and
    // loose supports always come from the same station.
    // Supply an unused Flight only when loss of this cosmetic part is allowed.
    template<class Plates>
    Contact record(std::uint64_t lifetime, std::uint64_t sequence,
                   const Plates& mesh, Pose hull, Steel::Part struck,
                   Steel::Face wear, Vec from, Steel::Verdict verdict,
                   Flight* spare=nullptr, Vec inherited={}, Vec spin={}, Vec kick={})
    {
        if (!key || lifetime!=key || sequence<=last) return {};
        last = sequence;
        const Vec path = wear.point-from;
        if (struck!=Steel::Part::hull || !mesh.ready() || !hull.axes.valid() ||
            !(hull.hinge.square()<1e16 && wear.point.square()<1e16 && from.square()<1e16 &&
              path.square()>.0001 && std::abs(wear.normal.square()-1.)<1e-5) ||
            (verdict!=Steel::Verdict::bounce && verdict!=Steel::Verdict::penetration)) return {};

        double end = std::sqrt(path.square());
        const Vec dir = path*(1./end);
        Contact result;
        for (int i=0; i<count; ++i)
        {
            if (marks[i].gone) continue;
            Vec normal;
            std::uint32_t face{};
            const Pose seat = mounted(hull,i);
            double limit = end;
            if (!forStation(mesh,i).surface.intersect(seat,from,dir,limit,normal,&face)) continue;
            const Vec point = from+dir*limit;
            if (marks[i].open(Steel::local(seat.axes,point-seat.hinge))) continue;
            end = limit;
            result = {i,{point,normal,face},false};
        }
        if (result.index<0) return result;
        const Pose seat = mounted(hull,result.index);
        const Vec p = Steel::local(seat.axes,result.face.point-seat.hinge);
        auto& mark = marks[result.index];
        const bool penetrated = verdict==Steel::Verdict::penetration;
        // Never paint over an existing hole. Subsequent contacts still feed the hull layer.
        if (mark.damage!=2)
        {
            mark.damage = penetrated ? 2 : 1;
            mark.x = float(p.x);
            mark.z = float(p.z);
        }

        if (penetrated && spare && spare->state()==Flight::State::inactive &&
            spare->release(forStation(mesh,result.index).support,seat,inherited,spin,p,kick))
        {
            mark.gone = true;
            result.released = true;
            for (const int d : {-1,1})
            {
                const int j = result.index+d;
                if (j<0 || j>=count || j/7!=result.index/7 || marks[j].gone || marks[j].bend>0.) continue;
                // The side closer to the contact has the larger residual opening.
                marks[j].bend = p.x*d*(j<7 ? -1. : 1.)>0. ? .31 : .16;
            }
        }
        return result;
    }
};
} // namespace CourtDoor::Ardent
