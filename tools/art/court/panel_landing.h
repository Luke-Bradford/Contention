// Ground response for one cosmetic Flight. World cm and seconds, Z up.
#pragma once

#include "door_flight.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

namespace CourtDoor::Landing
{
enum class Bed { none, pavement, earth };

struct Cue
{
    Bed bed{Bed::none};
    int take{};       // 0..2
    bool rebound{};
    double seconds{}; // since release, before propagation
    Vec point{};
    double gain{}, pitch{};
    Frame basis{};    // X follows the incoming slide, Z is up from the road
    double amount{}, size{}, stretch{}, duration{};
    bool mirror{};
};

class Sequence
{
public:
    // Supply the 1-based completed tick since release, including any ticks
    // without a hit. The caller keeps the same seed for the life of a piece.
    Cue contact(std::uint32_t tick, const RoadHit& hit, Bed bed, double damp, std::uint32_t seed)
    {
        if (tick<=cursor || heard>=2) return {};
        cursor = tick;
        const auto gap = tick-lastTouch;
        if (hit.impulse>0.) lastTouch = tick;
        if (bed!=Bed::pavement && bed!=Bed::earth) return {};
        if (!(damp>=0. && damp<=1. && hit.point.square()<1.01e16
              && hit.impulse>0. && std::isfinite(hit.impulse) && hit.incoming.finite()
              && hit.normal.z>0. && std::abs(hit.normal.square()-1.)<1.e-4)) return {};
        const Vec up = hit.normal*(1./std::sqrt(hit.normal.square()));
        const double down = -up.dot(hit.incoming);
        const double work = down*hit.impulse;
        // Skip settling chatter. A second distinct strike must clear the
        // first transient, even when many physics steps run in one frame.
        if (!(down>80. && std::isfinite(work) && work>75.*75.)) return {};
        if (heard && (tick-first<19 || gap<5 || work<155.*155.)) return {};
        const Vec tangent = hit.incoming+up*down;
        const double slide = std::sqrt(tangent.square());
        if (!std::isfinite(slide)) return {};
        const Vec ref = std::abs(up.x)<.9 ? Vec{1.,0.,0.} : Vec{0.,1.,0.};
        const Vec x = slide>1. ? tangent : ref-up*up.dot(ref);
        if (x.square()<1.e-8) return {};
        const Vec along = x*(1./std::sqrt(x.square()));
        const double force = std::min(1.,std::sqrt(work)/420.);
        const double slip = std::min(1.,slide/600.);
        const bool road = bed==Bed::pavement;
        const double strength = (.24+.76*force)*(road ? 1. : .82);
        const bool second = heard!=0;
        const double gain = second ? std::min(firstGain*.52,strength*.59) : strength;
        const auto take = int((seed%3u+unsigned(second))%3u);
        if (!second)
        {
            first = tick;
            firstGain = gain;
        }
        ++heard;
        const double pitch = .94+.085*((seed>>3)&255u)/255.+(second ? .13 : 0.);
        const double amount = (road ? .50 : 1.)*force*(1.-damp)*(second ? .48 : 1.);
        const double size = (.50+.50*force)*(road ? .75 : 1.);
        return {bed,take,second,tick*Flight::step,hit.point,gain,pitch,
                {along,up.cross(along),up},amount,size,.86+.38*slip,
                (road ? .48 : .79)*(.72+.28*force),bool(((seed>>11)^unsigned(second)) & 1u)};
    }

private:
    std::uint32_t cursor{}, first{}, lastTouch{};
    unsigned heard{};
    double firstGain{};
};

struct Draw
{
    Vec centre{}, scale{}; // centre cm, scale for the engine 100 cm cube
    Frame axes{};
    std::array<float,14> data{};
};

// Age is seconds since the cue. Supply a world breeze in cm/s and the
// direction towards the sun (or zero). A disabled puff never mutes audio.
inline bool pose(Draw& out, const Cue& cue, double age, Vec wind, Vec sun, double light)
{
    out = {};
    if ((cue.bed!=Bed::pavement && cue.bed!=Bed::earth) || !cue.basis.valid()
        || !(cue.point.square()<1.01e16 && cue.amount>0. && cue.amount<=1.
            && cue.size>=.375 && cue.size<=1. && cue.stretch>=.85 && cue.stretch<=1.25
            && age>=0. && age<cue.duration && cue.duration<=1.
            && wind.finite() && sun.square()<=1.00001 && light>=0. && light<1.e6)) return false;
    const bool road = cue.bed==Bed::pavement;
    const auto& b = cue.basis;
    const Vec size{3.*cue.size*cue.stretch,2.*cue.size,cue.size*(road ? .64 : 1.)};
    const Vec drift = wind.limit(500.)*(.0012*age);
    out.centre = cue.point+b.world({size.x*100./6.,0.,size.z*43.75});
    out.axes = b;
    out.scale = size;
    out.data = {float(age/cue.duration),float(cue.amount),float(cue.mirror),
                float(std::clamp(b.x.dot(drift),-.06*size.x,.06*size.x)),
                float(std::clamp(b.y.dot(drift),-.06*size.y,.06*size.y)),
                road ? .17f : .21f,road ? .158f : .145f,road ? .135f : .081f,
                float(b.x.dot(sun)),float(b.y.dot(sun)),float(light),
                float(size.x),float(size.y),float(size.z)};
    return true;
}
} // namespace CourtDoor::Landing
