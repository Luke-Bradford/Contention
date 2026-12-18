// Presentation only. The caller supplies an armour verdict, its paired contact,
// data-driven look and the existing ricochet chance result. World cm and seconds.
#pragma once

#include "door_flight.h"
#include "steel_surface.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <numbers>

namespace CourtDoor::Steel
{
enum class Verdict { unknown, bounce, penetration };

struct Look
{
    double diameter{}, life{};
    Vec linear; // Linear RGB, before exposure.
};

struct Draw
{
    Vec centre, scale; // UE cm, instance scale of the 100 cm engine cube.
    Frame axes;
    std::array<float,4> data; // Linear emissive RGB and longitudinal bias.
};

inline Vec unit(Vec v) { return v*(1./std::sqrt(v.square())); }

inline Frame basis(Vec x)
{
    const Vec axis = std::abs(x.z)>.95 ? Vec{0,1,0} : Vec{0,0,1};
    const Vec y = unit(axis.cross(x));
    return {x,y,x.cross(y)};
}

// Match the dim tracer's existing length, azimuth and elevation envelope.
// Reflection chooses the side. Reject an impossible escape, including a
// head-on strike that would have to go through the plate to fit that cone.
inline Vec glance(Vec travel, Vec normal)
{
    const Vec mirror = travel-normal*(2.*normal.dot(travel));
    const Vec flat{travel.x,travel.y,0.};
    if (flat.square()<.01) return {};
    const double turn = std::atan2(flat.cross(mirror).z,flat.dot(mirror));
    constexpr double rad = std::numbers::pi/180.;
    const double yaw = std::copysign(std::clamp(std::abs(turn),20.*rad,60.*rad),turn);
    const double pitch = std::clamp(std::asin(std::clamp(mirror.z,-1.,1.)),5.*rad,30.*rad);
    const Vec forward = unit(flat);
    const Vec side{-forward.y,forward.x,0};
    const Vec out = (forward*std::cos(yaw)+side*std::sin(yaw))*std::cos(pitch)+Vec{0,0,std::sin(pitch)};
    const double along = travel.dot(out);
    if (normal.dot(out)<.055 || mirror.dot(out)<.8 || along<.5 || along>std::cos(20.*rad)) return {};
    return out;
}

struct Fragment
{
    Vec velocity;
    double life{}, width{}, heat{};
    Vec travel(double age) const
    {
        // Linear drag on a hot shaving, gravity in world -Z.
        constexpr double drag = 4.2;
        const double t = -std::expm1(-drag*age)/drag;
        return velocity*t+Vec{0,0,(t-age)*(981./drag)};
    }
};

class Burst
{
public:
    static constexpr int capacity = 11; // One contact core and up to ten sparks.
    Vec endpoint{}; // Existing tracer may run from face.point here only when ricochet is true.
    bool ricochet{};

    // clear(a,b) tests visual obstructions along the segment with no gameplay
    // side effects. Use this on the admitted, visible hit just once at arrival.
    template<class Clear>
    bool start(Face face, Vec travel, Vec inherited, Verdict verdict, Look look,
               std::uint32_t seed, bool admittedTracer, const Clear& clear)
    {
        *this = {};
        const auto rgb = look.linear;
        if ((verdict!=Verdict::bounce && verdict!=Verdict::penetration)
            || !(face.point.square()<1.e16 && std::abs(face.normal.square()-1.)<1.e-5
                 && travel.square()>1.e-8 && travel.square()<4.e16 && inherited.square()<=4000.*4000
                 && look.diameter>0. && look.diameter<=1200. && look.life>=.05 && look.life<=1.
                 && rgb.x>0. && rgb.x<=1. && rgb.y>=0. && rgb.y<=1. && rgb.z>=0. && rgb.z<=1.))
            return false;
        const Vec n = unit(face.normal), d = unit(travel);
        const double incidence = -n.dot(d);
        if (incidence<.001) return false;
        const Vec slide = d+n*incidence;
        const Vec along = slide.square()>.0001 ? unit(slide) : basis(n).y;
        const Vec across = n.cross(along);
        const bool isBounce = verdict==Verdict::bounce;
        const auto random = [&seed]()
        {
            seed = seed*1664525u+1013904223u;
            return double(seed>>8)/16777216.;
        };
        origin = face.point;
        direction = n;
        style = look;
        glancing = isBounce;
        const Vec exit = glance(d,n);
        const double length = 2000.+4000.*random();
        if (isBounce && admittedTracer && exit.square()>.99)
        {
            const Vec end = origin+exit*length;
            if (clear(origin+exit*.05,end))
            {
                endpoint = end;
                ricochet = true;
            }
        }
        // A grazing hit sweeps material across the face. A perforation
        // gives a brief, wider spray of exterior metal around the entry.
        const double skim = isBounce ? std::sqrt(slide.square()) : .12;
        const Vec pole = unit(n*(1.-.65*skim)+along*(1.3*skim));
        const Vec up = pole.cross(across);
        const double factor = std::clamp(std::sqrt(look.diameter/(isBounce ? 40. : 100.)),.65,2.);
        const int count = isBounce ? 8 : 10;
        const double phase = random()*2.*std::numbers::pi;
        for (int i=0; i<count; ++i)
        {
            const double angle = phase+2.39996*i+random()*.55;
            const double spread = (.14+random()*.94)*(1.-.65*skim);
            const Vec ray = pole+(across*std::cos(angle)+up*std::sin(angle))*spread;
            const Vec v = ray+n*std::max(0.,.065-ray.dot(n));
            Fragment shard{};
            shard.velocity = unit(v)*((720.+1270.*random())*factor)+inherited;
            shard.width = (4.8+4.6*random())*factor;
            shard.heat = .7+.6*random();
            shard.life = look.life*(.45+.55*random());
            if (shard.velocity.dot(n)<30.) continue;
            // End on the first obstructed third of the arc. A fragment
            // cannot light up again behind a track guard or below ground.
            Vec a = origin+unit(shard.velocity)*.05;
            for (int k=1; k<=3; ++k)
            {
                const Vec b = origin+shard.travel(shard.life*k/3.);
                if (n.dot(b-origin)<=0. || !clear(a,b))
                {
                    shard.life *= (k-1)/3.;
                    break;
                }
                a = b;
            }
            if (shard.life>0.) sparks[used++] = shard;
        }
        return true;
    }

    // The first flash is short even for a long spark tail. All pieces are
    // in world space from arrival. No attachment to an advancing vehicle.
    int draw(std::array<Draw,capacity>& out, double age) const
    {
        if (!(age>=0. && age<style.life)) return 0;
        int count = 0;
        const double f = age/style.life;
        const auto emit = [&](Vec pos, Vec axis, double size, double width, Vec colour, float bias)
        {
            out[count++] = {pos,{.01*size,.01*width,.01*width},basis(axis),
                            {float(colour.x),float(colour.y),float(colour.z),bias}};
        };
        if (f<.6)
        {
            const double power = std::pow(1.-f/.6,4.);
            const double span = style.diameter*(.53+.36*std::min(1.,f*6.));
            emit(origin,direction,span*.57,span,style.linear*(power*(glancing ? 9. : 18.)),0.f);
        }
        for (int i=0; i<used; ++i)
        {
            const Fragment& s = sparks[i];
            if (age>=s.life || age==0.) continue;
            const double q = age/s.life;
            const Vec head = s.travel(age);
            const Vec tail = s.travel(std::max(0.,age-.016));
            const Vec chord = head-tail;
            if (chord.square()<1.e-8) continue;
            const double glow = (1.-q)*(1.-q)*s.heat;
            const double width = s.width*(1.-.45*q);
            const Vec colour = {1.,.48*(1.-q),.088*(1.-q)};
            emit(origin+(head+tail)*.5,unit(chord),std::sqrt(chord.square())+width,width,colour*(glow*14.),.75f);
        }
        return count;
    }

private:
    Vec origin{}, direction{};
    Look style{};
    bool glancing{};
    int used{};
    std::array<Fragment,capacity-1> sparks{};
};
} // namespace CourtDoor::Steel
