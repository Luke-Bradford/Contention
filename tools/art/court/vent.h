// One world-space smoke trail behind a marked Run 13 vehicle. UE cm, seconds.
#pragma once

#include "door_contact.h"
#include "door_flight.h"
#include "hit_continuity.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <initializer_list>

namespace CourtDoor::Vent
{
struct Draw
{
    Vec centre, scale; // Scale of a 100 cm cube.
    double yaw{}; // Radians about +Z.
    std::array<float,17> data{};
};

struct Source
{
    Vec point, velocity, outward, wind;
};

inline Source between(Source a, Source b, double t)
{
    auto mix = [t](Vec x, Vec y) { return x+(y-x)*t; };
    return {mix(a.point,b.point),mix(a.velocity,b.velocity),mix(a.outward,b.outward),mix(a.wind,b.wind)};
}

// Track the same spot across the AC fold in the shader. The two triangles
// have opposite winding here, so orient the normal towards the struck side.
inline bool locate(const Damage::Impact& hit, const Damage::Vehicle& car, const Damage::Motion& motion,
                   Vec wind, Source& out)
{
    if (hit.lifetime!=car.lifetime() || hit.surface!=Surface::plate || !hit.painted ||
        !(hit.mark.radius>0 && hit.mark.radius<=14) || car.body()>Damage::Body::damaged ||
        !motion.hull.axes.valid() || !(motion.hull.hinge.square()<1.e16 && wind.square()<=4000.*4000) ||
        wind.z!=0. || !(motion.spin.square()<=400)) return false;
    const auto piece = car.piece(hit.key);
    if (piece.skin==Skin::missing || !piece.paint[3]) return false;
    const double u = hit.mark.u, v = hit.mark.v;
    if (!(u>=-.00001 && u<=1.00001 && v>=-.00001 && v<=1.00001)) return false;
    auto corner = [&](int i) { return Vec{piece.paint[i],piece.paint[i+1],piece.paint[i+2]}; };
    const Vec a = corner(0), diag = corner(8)-a, edge = corner(u>=v ? 4 : 12)-a;
    const Vec local = a+diag*std::min(u,v)+edge*std::abs(u-v);
    const Vec n = diag.cross(edge);
    if (!(n.square()>1.)) return false;
    const double sign = hit.key<Key::pos_front ? 1. : -1.;
    const Vec normal = n*((n.y*sign>0. ? 1. : -1.)/std::sqrt(n.square()));
    const Pose& pin = piece.relative;
    const Vec point = motion.hull.hinge+motion.hull.axes.world(pin.hinge+pin.axes.world(local));
    const Vec speed = motion.velocity(point);
    if (!(speed.square()<=4000.*4000 && point.square()<1.e16)) return false;
    out = {point,speed,motion.hull.axes.world(pin.axes.world(normal)),wind};
    return true;
}

inline Vec drift(const Source& source, double age)
{
    // Integrate loss of hull velocity to the local wind and a short outward
    // jet. Buoyancy persists after the vehicle stops, turns or loses a door.
    const double drag = -std::expm1(-3.4*age)/3.4;
    const double pulse = -std::expm1(-5.*age);
    return source.point+source.wind*age+(source.velocity-source.wind)*drag+
           source.outward*(63.*pulse)+Vec{0,0,142.*age+31.*pulse};
}

class Trail
{
public:
    static constexpr double life = 1.5;

    // Fresh or recycled slot. seconds is the existing penetration.smoke_s.
    bool start(const Damage::Impact& hit, const Damage::Vehicle& car, const Damage::Motion& motion,
               Vec wind, double seconds, std::uint32_t seed)
    {
        *this = Trail{};
        if (!(seconds>0. && seconds<=60.) || !locate(hit,car,motion,wind,head)) return false;
        source = hit;
        duration = seconds;
        history[0] = head;
        phase = (seed*2654435761u >> 8)*(16./16777216.);
        const auto slip = head.velocity-wind;
        yaw = std::hypot(slip.x,slip.y)>100. ? std::atan2(slip.y,slip.x) : 0.;
        emitting = true;
        return true;
    }

    // Supply monotone visible ages. Never connect across a missing frame
    // history, teleport or change of vehicle. Already emitted gas survives.
    bool update(double age, const Damage::Vehicle& car, const Damage::Motion& motion, Vec wind)
    {
        if (!emitting || !(age>=latest && std::isfinite(age))) return false;
        Source next;
        const double elapsed = age-latest;
        if (elapsed>.25 || !locate(source,car,motion,wind,next)
            || (next.point-head.point).square()>std::pow(50.+4000.*elapsed,2))
        {
            stop();
            return false;
        }
        if (elapsed>0.)
        {
            const double end = std::min(age,duration);
            for (int k = int(latest*rate)+1; k<=int(end*rate); ++k)
                history[k%capacity] = between(head,next,(k/rate-latest)/elapsed);
            head = between(head,next,(end-latest)/elapsed);
            latest = end;
            if (age>=duration) stop();
        }
        return true;
    }

    void stop() { emitting = false; }
    bool done(double age) const { return !duration || age>=latest+life; }

    // Read after update. The six points are independently released parcels
    // sampled over the remaining visible interval, youngest first.
    bool read(double age, double sky, Draw& draw) const
    {
        draw = {};
        if (!(age>=latest && sky>=0. && sky<=1.) || done(age) || latest<=0.) return false;
        const double young = age-latest, old = std::min(life,age);
        const double c = std::cos(yaw), s = std::sin(yaw);
        const Vec x{c,s,0}, y{-s,c,0}, z{0,0,1};
        std::array<Vec,6> path;
        Vec low{}, high{};
        for (int i=0; i<6; ++i)
        {
            const double t = young+(old-young)*i/5.;
            const Vec v = drift(at(std::clamp(age-t,0.,latest)),t)-head.point;
            const Vec q{x.dot(v),y.dot(v),v.z};
            path[i] = q;
            if (i==0) low = high = q;
            low = {std::min(low.x,q.x),std::min(low.y,q.y),std::min(low.z,q.z)};
            high = {std::max(high.x,q.x),std::max(high.y,q.y),std::max(high.z,q.z)};
        }
        // Bound the entire piecewise-linear path, including the oldest
        // radius (.20 + .55 * old metres). Extra clearance exceeds half a bin.
        const double pad = 23.+55.*old;
        const Vec mid = (high+low)*.5;
        const Vec span = (high-low+Vec{2*pad,2*pad,2*pad})*1.001;
        draw = {head.point+x*mid.x+y*mid.y+z*mid.z,span*.01,yaw,{}};
        auto& data = draw.data;
        int slot = 0;
        for (int i=0; i<6; i+=2)
        for (Vec axis : {Vec{1,0,0},Vec{0,1,0},z})
        {
            auto code = [&](Vec point)
            {
                const double unit = (point-mid).dot(axis)/span.dot(axis)+.5;
                return int(2047.*std::clamp(unit,0.,1.)+.5);
            };
            data[slot++] = float(code(path[i])+2048*code(path[i+1]));
        }
        for (double f : {draw.scale.x,draw.scale.y,draw.scale.z,young,old,phase+age,
                         std::min(1.,latest*10.),sky}) data[slot++] = float(f);
        return true;
    }

private:
    static constexpr double rate = 20.;
    static constexpr int capacity = 32;
    static_assert(capacity>=int(rate*life)+2);
    Damage::Impact source{};
    std::array<Source,capacity> history{};
    Source head{};
    double yaw{}, phase{}, duration{}, latest{};
    bool emitting{};

    Source at(double t) const
    {
        const int i = int(t*rate);
        const auto& a = history[i%capacity];
        if (i<int(latest*rate)) return between(a,history[(i+1)%capacity],t*rate-i);
        const double span = latest-i/rate;
        return span>0. ? between(a,head,std::clamp((t-i/rate)/span,0.,1.)) : head;
    }
};
} // namespace CourtDoor::Vent
