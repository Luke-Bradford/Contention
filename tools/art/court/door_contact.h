// Visual contact on a confirmed side hit. Never used by gameplay.
// Coordinates are local to the drawn hull, Unreal centimetres (X forward, Y right).
#pragma once

#include "door_flight.h"

#include <array>
#include <cmath>
#include <cstdint>
#include <span>

namespace CourtDoor
{
enum class Skin { whole, broken, bent, missing };
enum class Key { neg_front, neg_rear, pos_front, pos_rear, none };
enum class Surface : std::uint8_t { none, hardware, plate, glass };
enum class End { segment, placeholder180 };

using Panels = std::array<Skin, 4>;

struct Contact
{
    Surface surface{};
    Key key = Key::none; // Only a plate or live pane identifies a removable part.
    Vec point, normal; // Hull space, normal towards the incoming shot.
    Vec local; // Hinge space for the corresponding panel.
    Skin observed{};
};

namespace Side
{
// Generated LOD0 geometry. Share vertices within each mesh, retaining FBX precision.
struct Point
{
    float x, y, z;
    Vec cm() const { return {x, y, z}; }
};

struct Face
{
    std::uint16_t a, b, c;
    Surface surface;
};

struct Group
{
    Point low, high;
    Face faces[16]; // Unused trailing faces have Surface::none.
};

struct Mesh
{
    std::span<const Point> vertices;
    std::span<const Group> groups;
};
struct Door
{
    Vec hinge;
    Mesh shape[3];
};

struct Kit
{
    Frame axes;
    Vec origin;
    Mesh carrier[2];
    Door doors[4];

    Vec cabin(Vec hull) const
    {
        const Vec v = hull-origin;
        return {axes.x.dot(v), axes.y.dot(v), axes.z.dot(v)};
    }
};

struct Ray
{
    Vec start, dir; // At the outer edge of the side strip, unit lateral travel.
    double length;
    Contact nearest{};
    double best{};

    bool overlaps(const Group& group) const
    {
        const Vec lo = group.low.cm(), hi = group.high.cm();
        const Vec a = start + dir*((lo.y-start.y)*dir.y);
        const Vec b = start + dir*((hi.y-start.y)*dir.y);
        return !( (a.x<lo.x && b.x<lo.x) || (a.x>hi.x && b.x>hi.x)
               || (a.z<lo.z && b.z<lo.z) || (a.z>hi.z && b.z>hi.z));
    }

    bool visit(const Mesh& mesh, Key key)
    {
        if (mesh.vertices.empty() || mesh.groups.empty()) return false;
        for (const Group& group : mesh.groups)
        {
            if (!overlaps(group)) continue;
            for (const Face& face : group.faces)
            {
                if (face.surface == Surface::none) break;
                const auto points = mesh.vertices;
                if (face.a>=points.size() || face.b>=points.size() || face.c>=points.size()) return false;
                const Vec a = points[face.a].cm(), e = points[face.b].cm()-a, f = points[face.c].cm()-a;
                const Vec p = dir.cross(f);
                const double det = e.dot(p);
                if (std::abs(det)<1.e-9) continue;
                const Vec s = start-a;
                const double u = s.dot(p)/det;
                if (u<0 || u>1) continue;
                const Vec q = s.cross(e);
                const double v = dir.dot(q)/det;
                if (v<0 || u+v>1) continue;
                const double t = f.dot(q)/det;
                if (t<0 || t>length) continue;
                // Keep the physical end exact. Within a few float ULPs of a shared
                // edge prefer trim so rounding cannot tear the panel behind it.
                constexpr double edgeCm = .00005;
                const double rank = face.surface==Surface::hardware ? t-edgeCm : t;
                if (nearest.surface!=Surface::none && rank>=best) continue;
                best = rank;
                const Vec n = e.cross(f);
                nearest.surface = face.surface;
                nearest.key = face.surface==Surface::hardware ? Key::none : key;
                nearest.point = start+dir*t;
                nearest.normal = n*((det>0 ? 1. : -1.)/std::sqrt(n.square()));
            }
        }
        return true;
    }
};
} // namespace Side

// Pass the event side only for ArmourSide, zero otherwise. +1 is the shooter's
// position to the vehicle's left (negative Unreal Y). Never guess a side from aim.
// Only the old 180 cm placeholder permits following the same line past "to".
inline Contact resolve(const Side::Kit& kit, const Panels& panels, bool hit, int side,
                       Vec from, Vec to, End kind = End::segment)
{
    if (!hit || (side!=1 && side!=-1) || !(from.square()<1.e16 && to.square()<1.e16)) return {};
    if (kind==End::placeholder180)
    {
        if (side*to.y>=0 || std::abs(std::hypot(to.x,to.y)-180.)>.1) return {};
    }
    else if (kind!=End::segment) return {};

    // The baked strip is 90..145 cm out and 90..225 cm high in unleaned
    // cabin space. Reject paths entering from above, below or inside it.
    const Vec a = kit.cabin(from), b = kit.cabin(to);
    const double entry = -side*a.y-145.;
    const double travel = side*(b.y-a.y);
    if (entry<0 || travel<=1.e-6) return {};
    const Vec dir = (b-a)*(1/travel);
    if (std::abs(dir.x)>3 || std::abs(dir.z)>1) return {};
    const Vec start = a+dir*entry;
    const double left = travel-entry;
    if (kind==End::segment && left<=0) return {};
    const double length = kind==End::segment && left<55 ? left : 55;
    const Vec stop = start+dir*length;
    if (start.z<90 || start.z>225 || stop.z<90 || stop.z>225) return {};

    const int bank = side==1 ? 1 : 0;
    Side::Ray ray{start,dir,length};
    if (!ray.visit(kit.carrier[bank], Key::none)) return {};
    for (int i=bank*2; i<bank*2+2; ++i)
    {
        const int state = static_cast<int>(panels[i]);
        if (state<0 || state>static_cast<int>(Skin::missing)) return {};
        if (panels[i]!=Skin::missing && !ray.visit(kit.doors[i].shape[state], static_cast<Key>(i)))
            return {};
    }
    Contact c = ray.nearest;
    if (c.surface==Surface::none) return {};
    if (c.key!=Key::none)
    {
        const int at = static_cast<int>(c.key);
        c.local = c.point-kit.doors[at].hinge;
        c.observed = panels[at];
    }
    c.point = kit.origin+kit.axes.world(c.point);
    c.normal = kit.axes.world(c.normal);
    return c;
}
// The presenter chooses the visible damage for this hit. Consume a contact
// once on the same vehicle. Only a successful change to missing sheds a piece.
constexpr bool change(Panels& panels, const Contact& contact, Skin next)
{
    const int k = static_cast<int>(contact.key);
    if (k<0 || k>=static_cast<int>(panels.size())) return false;
    Skin& current = panels[k];
    if (current!=contact.observed || current==next ||
        (current!=Skin::whole && current!=Skin::broken && current!=Skin::bent)) return false;
    const bool pane = contact.surface==Surface::glass && current==Skin::whole && next==Skin::broken;
    const bool plate = contact.surface==Surface::plate && (next==Skin::bent || next==Skin::missing);
    if (!pane && !plate) return false;
    current = next;
    return true;
}
} // namespace CourtDoor
