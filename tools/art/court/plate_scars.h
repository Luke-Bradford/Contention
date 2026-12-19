// Optional paint on split Run 13 LTV doors. Contact, incoming vector and
// the visible state must all describe the same vehicle at shot arrival.
#pragma once

#include "door_contact.h"

#include <array>
#include <cmath>
#include <cstddef>
#include <initializer_list>

namespace CourtDoor::Paint
{
// Matched by plate_shader.PLANE_CM and checked at the strict boundary.
inline constexpr double planeToleranceCm = .10;

struct Quad
{
    Vec a, b, c, d;

    bool valid() const
    {
        const Vec e = c-a;
        const Vec first = e.cross(b-a), second = e.cross(d-a);
        return first.finite() && second.finite() && first.square()>1. && second.square()>1.;
    }
};

struct Sheets
{
    Quad panel[4][3];

    const Quad* get(Key key, Skin skin) const
    {
        if (key<Key::neg_front || key>=Key::none || skin<Skin::whole || skin>=Skin::missing)
            return nullptr;
        return &panel[static_cast<int>(key)][static_cast<int>(skin)];
    }
};

constexpr float width(Key key)
{
    return key==Key::neg_front || key==Key::pos_front ? 160.f : 138.f;
}

enum class Finish { none, scrape, penetration };
struct Slot
{
    float u{}, v{}, angle{}, radius{};
    bool operator==(const Slot&) const = default;
};

using PaintData = std::array<float,32>;

// Matches the vertex mapping in plate_import. Express the incident
// tangent in undeformed sheet centimetres, even across the fold.
inline Slot project(const Quad& sheet, Key key, Vec point, Vec incoming, Finish kind, double radiusCm)
{
    if (!point.finite() || !incoming.finite() || incoming.square()<1.e-14 ||
        !(radiusCm>=.25 && radiusCm<=14.) ||
        (kind!=Finish::scrape && kind!=Finish::penetration)) return {};
    const auto& [a,b,c,d] = sheet;
    const Vec e = c-a, v = point-a;
    const bool lower = e.cross(v).dot(e.cross(b-a))>=0;
    const Vec f = (lower ? b : d)-a, n = e.cross(f);
    const double area = n.square();
    if (!(area>1. && std::abs(n.dot(v))<planeToleranceCm*std::sqrt(area))) return {};
    const Vec diag = f.cross(n)*(1./area), edge = n.cross(e)*(1./area);
    const Vec du = lower ? diag+edge : diag, dv = lower ? diag : diag+edge;
    const double u = du.dot(v), h = dv.dot(v);
    if (!(u>=-.00001 && u<=1.00001 && h>=-.00001 && h<=1.00001)) return {};
    const double x = du.dot(incoming)*width(key), y = dv.dot(incoming)*52.;
    const bool normal = x*x+y*y<1.e-8*incoming.square();
    if (normal && kind==Finish::scrape) return {}; // No travel direction along the metal.
    return {float(u),float(h),normal ? 0.f : float(std::atan2(y,x)),
            float(kind==Finish::scrape ? -radiusCm : radiusCm)};
}

struct Marks
{
    std::array<Slot,4> slots{};

    bool add(Slot mark)
    {
        if (!mark.radius) return false;
        int vacancy = -1, oldestScrape = -1;
        for (int i=0; i<4; ++i)
        {
            if (slots[i]==mark) return false;
            if (vacancy<0 && slots[i].radius==0) vacancy = i;
            if (oldestScrape<0 && slots[i].radius<0) oldestScrape = i;
        }
        // Recycle a scrape before a puncture. Never heal four punctures for a scuff.
        if (vacancy<0 && oldestScrape<0 && mark.radius<0) return false;
        if (vacancy>=0) slots[vacancy] = mark;
        else
        {
            const int start = oldestScrape>=0 ? oldestScrape : 0;
            for (int i=start; i<3; ++i) slots[i] = slots[i+1];
            slots[3] = mark;
        }
        return true;
    }
};

// Retain one per vehicle, independent of pooled components and visibility.
struct History
{
    Marks doors[4];

    // #1147 already picked the face. Supply the observed contact and
    // travel in door-local cm, before applying any shape transition.
    bool recordLocal(const Sheets& driving, Skin current, const Contact& contact, Vec incoming,
                     Finish kind, double radiusCm, Slot* accepted = nullptr)
    {
        if (accepted) *accepted = {};
        const Quad* q = driving.get(contact.key,contact.observed);
        if (!q || contact.surface!=Surface::plate || current!=contact.observed || !q->valid()) return false;
        const Slot mark = project(*q,contact.key,contact.local,incoming,kind,radiusCm);
        if (!doors[static_cast<int>(contact.key)].add(mark)) return false;
        if (accepted) *accepted = mark;
        return true;
    }

    // A bounce can require a split even when all four skins are still whole.
    bool any() const
    {
        for (const auto& door : doors)
            for (Slot s : door.slots)
                if (s.radius!=0) return true;
        return false;
    }

    // Call before change(). Pass the existing verdict, never infer it from angle.
    bool record(const Side::Kit& pose, const Sheets& driving, const Panels& panels, const Contact& contact,
                Vec incomingHull, Finish kind, double radiusCm, Slot* accepted = nullptr)
    {
        const auto& axes = pose.axes;
        const Vec incoming{axes.x.dot(incomingHull),axes.y.dot(incomingHull),axes.z.dot(incomingHull)};
        const auto i = static_cast<std::size_t>(contact.key);
        const Skin current = i<panels.size() ? panels[i] : Skin::missing;
        return recordLocal(driving,current,contact,incoming,kind,radiusCm,accepted);
    }

    // Bind to the piece that actually exists. For debris the shape is
    // the loose mesh's shape, independent of the now empty hull slot.
    PaintData pack(const Sheets& drawn, Key key, Skin shape) const
    {
        const Quad* q = drawn.get(key,shape);
        if (!q || !q->valid()) return {};
        const auto& slots = doors[static_cast<int>(key)].slots;
        bool marked = false;
        for (Slot s : slots) marked |= s.radius!=0;
        if (!marked) return {};
        PaintData values{};
        int i = 0;
        for (Vec p : {q->a,q->b,q->c,q->d})
        {
            for (double v : {p.x,p.y,p.z}) values[i++] = float(v);
            ++i;
        }
        values[3] = width(key);
        for (Slot s : slots)
            for (float v : {s.u,s.v,s.angle,s.radius}) values[i++] = v;
        return values;
    }
};
} // namespace CourtDoor::Paint
