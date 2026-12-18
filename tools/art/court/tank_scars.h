// Rest-space damage for the two Run 13 MBTs. Centimetres throughout.
#pragma once

#include "steel_strike.h"

namespace CourtDoor::Steel::Scars
{
enum class State : unsigned { intact, damaged, burnt, disabled, separated };
enum class Piece { lower, upper };
struct Run { std::uint32_t end, mask; }; // Exclusive triangle ordinal, surviving geometry bits.
struct Bank
{
    Pose pose[5][3]; // Canonical plate to component, by State and hull/turret/gun.
    std::span<const Run> runs[2][3]; // In driving mesh order, before the BVH build.

    unsigned mask(State state, unsigned part, std::uint32_t triangle) const
    {
        if (unsigned(state)>1 || part>2) return 0;
        const auto spans = runs[unsigned(state)][part];
        const auto it = std::upper_bound(spans.begin(),spans.end(),triangle,
            [](auto id, Run run){ return id<run.end; });
        return it==spans.end() ? 0 : it->mask;
    }
};

using Payload = std::array<float,32>;

class History
{
    struct Scar
    {
        std::uint64_t order{};
        unsigned part{}, mask{};
        Vec point{}, normal{}, along{};
        double radius{};
    };
    std::array<Scar,4> lower{}, upper{};
    std::uint64_t owner{}, latest{};
    const Bank* bank{};
    State current{};

    static unsigned bit(State state)
    {
        if (state==State::separated) return 4;
        return state==State::damaged || state==State::disabled ? 2 : 1;
    }

public:
    // One history per spawned vehicle. The shared generated bank outlives it.
    void reset(std::uint64_t lifetime, const Bank& tables)
    {
        *this = {};
        owner = lifetime;
        bank = &tables;
    }

    void reset(std::uint64_t, const Bank&&) = delete;

    bool advance(State next)
    {
        if (!owner || unsigned(next)>unsigned(State::separated)) return false;
        if (current==next) return true;
        if (next!=State::separated && current!=State::intact &&
            !(current==State::damaged && next==State::disabled)) return false;
        for (auto* marks : {&lower,&upper})
            for (Scar& m : *marks) if (!(bit(next)&m.mask)) m = {};
        current = next;
        return true;
    }

    // Call once in presentation order with the same contact and poses used for
    // the strike, before advancing to the new render state. No second trace.
    bool record(std::uint64_t lifetime, std::uint64_t order, const Tank& tank, Part hit,
                Face face, Vec travel, Verdict verdict, double radiusCm)
    {
        if (!owner || owner!=lifetime || order<=latest || unsigned(current)>1) return false;
        latest = order;
        const unsigned part = unsigned(hit)-1u;
        const unsigned mask = bank->mask(current,part,face.triangle);
        if (!(mask&bit(current)) || !tank.ready() || !(radiusCm>=.25 && radiusCm<=14.) ||
            !(travel.square()>1.e-10 && travel.square()<1.e18) ||
            !(std::abs(face.normal.square()-1.)<1.e-5 && travel.dot(face.normal)<0.) ||
            (verdict!=Verdict::penetration && verdict!=Verdict::bounce)) return false;

        const Pose& component = part==0 ? tank.body : part==1 ? tank.mount : tank.tube;
        const Pose& pose = bank->pose[unsigned(current)][part];
        const Vec rest = local(component.axes,face.point-component.hinge);
        if (!(rest.square()<2000.*2000.)) return false;
        const Vec p = local(pose.axes,rest-pose.hinge);
        const Vec n = unit(local(pose.axes,local(component.axes,face.normal)));
        const Vec d = local(pose.axes,local(component.axes,unit(travel)));
        const Vec tangent = d-n*d.dot(n);
        const Vec along = tangent.square()<1.e-6 ? basis(n).y : unit(tangent);

        auto& marks = part==0 ? lower : upper;
        // Empty, oldest scrape, oldest penetration. A scrape never evicts a hole.
        auto slot = std::min_element(marks.begin(),marks.end(),[](const Scar& a, const Scar& b){
            if ((a.radius>0)!=(b.radius>0)) return a.radius<=0;
            return a.order<b.order;
        });
        if (slot->radius>0 && verdict==Verdict::bounce) return false;
        *slot = {order,part,mask,p,n,along,verdict==Verdict::bounce ? -radiusCm : radiusCm};
        return true;
    }

    Payload pack(Piece piece) const
    {
        Payload out{};
        if (!owner || (piece!=Piece::lower && piece!=Piece::upper)) return out;
        const auto& marks = piece==Piece::lower ? lower : upper;
        int offset = 0;
        for (const Scar& m : marks)
        {
            if (!m.order) continue;
            const Pose& pose = bank->pose[unsigned(current)][m.part];
            const Vec p = pose.hinge+pose.axes.world(m.point);
            const Vec n = unit(pose.axes.world(m.normal));
            const Vec d = pose.axes.world(m.along);
            const Frame b = basis(n);
            const double angle = std::atan2(d.dot(b.z),d.dot(b.y));
            for (double v : {p.x,p.y,p.z,m.radius,n.x,n.y,n.z,angle+(m.part==2 ? 10. : 0.)})
                out[offset++] = float(v);
        }
        return out;
    }
};
} // namespace CourtDoor::Steel::Scars
