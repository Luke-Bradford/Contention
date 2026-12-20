// Cosmetic only. Trace up to an existing steel contact. Never decide a hit or damage.
#pragma once

#include "steel_strike.h"

#include <array>
#include <cmath>
#include <cstdint>

namespace CourtDoor::Pannier
{
class Load
{
    std::uint64_t key{}, last{};
    int damage{};
    Vec tear{};

public:
    void reset(std::uint64_t lifetime)
    {
        *this = {};
        key = lifetime;
    }

    // Pass the physical ring pose (+X forward), without the FBX correction.
    bool record(std::uint64_t lifetime, std::uint64_t sequence, const Steel::Mesh& mesh,
                Pose ring, Steel::Part part, Vec from, Steel::Face contact, Steel::Verdict verdict)
    {
        if (!key || lifetime!=key || sequence<=last || damage==2) return false;
        if (part!=Steel::Part::turret || !mesh.ready() || !ring.axes.valid()
            || !(ring.hinge.square()<1e16 && from.square()<1e16 && contact.point.square()<1e16
                 && std::abs(contact.normal.square()-1.)<1e-5)) return false;
        const bool penetration = verdict==Steel::Verdict::penetration;
        if (!penetration && (damage || verdict!=Steel::Verdict::bounce)) return false;
        const Vec segment = contact.point-from;
        double distance = std::sqrt(segment.square());
        if (distance<.01) return false;
        const Vec ray = segment*(1./distance);
        Vec normal;
        if (!mesh.intersect(ring,from,ray,distance,normal)) return false;
        last = sequence;
        tear = Steel::local(ring.axes,from-ring.hinge+ray*distance);
        damage = penetration ? 2 : 1;
        return true;
    }

    // Matches the existing six Ardent instance channels. Offset carries lateral cm.
    std::array<float,6> pack(float seed, float heat) const
    {
        return {seed,float(damage),float(tear.x),float(tear.z),heat,float(tear.y)};
    }
};
}
