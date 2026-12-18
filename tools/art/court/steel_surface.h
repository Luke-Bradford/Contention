// Visual location of an already confirmed tank hit. Centimetres, Z up.
// A surface lookup never decides whether anything was struck.
#pragma once

#include "door_flight.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <numbers>
#include <span>
#include <vector>

namespace CourtDoor::Steel
{
struct Face
{
    Vec point, normal; // World cm, normal towards the incoming shot.
    std::uint32_t triangle{UINT32_MAX}; // Source order, before the spatial partition.
};

inline Vec local(const Frame& axes, Vec world)
{
    return {axes.x.dot(world),axes.y.dot(world),axes.z.dot(world)};
}

// One shared acceleration structure per rendered shape, built on asset load.
// Input is the little-endian section exported by steel_extract.py.
class Mesh
{
    struct Vertex
    {
        float x,y,z;
        Vec cm() const { return {x,y,z}; }
    };
    struct Triangle { std::uint32_t a,b,c,ordinal; };
    struct Node
    {
        Vec low, high;
        int begin{}, end{}, left{}, right{};
    };
    std::vector<Vertex> points;
    std::vector<Triangle> faces;
    std::vector<Node> nodes;

    static double component(Vec p, int i) { return i==0 ? p.x : i==1 ? p.y : p.z; }

    int build(int first, int last)
    {
        const int index = int(nodes.size());
        nodes.emplace_back();
        const Vec p = points[faces[first].a].cm();
        Node box{p,p,first,last};
        for (int i=first; i<last; ++i)
        {
            const Triangle& t = faces[i];
            for (auto k : std::array{t.a,t.b,t.c})
            {
                const auto v = points[k].cm();
                box.low = {std::min(box.low.x,v.x),std::min(box.low.y,v.y),std::min(box.low.z,v.z)};
                box.high = {std::max(box.high.x,v.x),std::max(box.high.y,v.y),std::max(box.high.z,v.z)};
            }
        }
        if (last-first>12)
        {
            const Vec d = box.high-box.low;
            const int axis = d.x>d.y ? (d.x>d.z ? 0 : 2) : (d.y>d.z ? 1 : 2);
            const auto key = [&](Triangle t)
            {
                return component(points[t.a].cm()+points[t.b].cm()+points[t.c].cm(),axis);
            };
            const int mid = first+(last-first)/2;
            std::nth_element(faces.begin()+first,faces.begin()+mid,faces.begin()+last,
                             [&](Triangle a, Triangle b) { return key(a)<key(b); });
            box.left = build(first,mid);
            box.right = build(mid,last);
        }
        nodes[index] = box;
        return index;
    }

    bool visit(int index, Vec start, Vec ray, double& limit, Vec& normal, std::uint32_t& ordinal) const
    {
        const Node& box = nodes[index];
        double entry = 0., exit = limit;
        for (int i=0; i<3; ++i)
        {
            const double v = component(ray,i), a = component(box.low,i)-component(start,i);
            const double b = component(box.high,i)-component(start,i);
            if (v==0.)
            {
                if (a>0. || b<0.) return false;
                continue;
            }
            entry = std::max(entry,(v>0. ? a : b)/v);
            exit = std::min(exit,(v>0. ? b : a)/v);
            if (entry>exit) return false;
        }
        if (box.left)
        {
            const bool left = visit(box.left,start,ray,limit,normal,ordinal);
            return visit(box.right,start,ray,limit,normal,ordinal) || left;
        }
        bool found = false;
        for (int i=box.begin; i<box.end; ++i)
        {
            const Triangle& face = faces[i];
            const Vec a = points[face.a].cm(), e = points[face.b].cm()-a, f = points[face.c].cm()-a;
            const Vec p = ray.cross(f);
            const double det = e.dot(p);
            if (std::abs(det)<1.e-9) continue;
            const Vec s = start-a;
            const double u = s.dot(p)/det;
            if (u<0 || u>1) continue;
            const Vec q = s.cross(e);
            const double v = ray.dot(q)/det;
            if (v<0 || u+v>1) continue;
            const double t = f.dot(q)/det;
            if (t<=0. || t>limit) continue;
            const Vec n = e.cross(f);
            if (n.square()<1.e-14) continue;
            normal = n*((det>0. ? 1. : -1.)/std::sqrt(n.square()));
            ordinal = face.ordinal;
            limit = t;
            found = true;
        }
        return found;
    }

public:
    bool load(std::span<const std::uint8_t> bytes)
    {
        static_assert(sizeof(Vertex)==12);
        nodes.clear();
        points.clear();
        faces.clear();
        if (bytes.size()<8) return false;
        std::uint32_t n{}, count{};
        std::memcpy(&n,bytes.data(),4);
        std::memcpy(&count,bytes.data()+4,4);
        if (n<3 || n>2000000 || count<3 || count>3000000 || count%3 ||
            8+n*sizeof(Vertex)+count*4!=bytes.size()) return false;
        points.resize(n);
        faces.resize(count/3);
        std::memcpy(points.data(),bytes.data()+8,n*sizeof(Vertex));

        for (const Vertex v : points) if (!(v.cm().square()<2000.*2000)) return false;
        const auto* indices = bytes.data()+8+n*sizeof(Vertex);
        for (std::uint32_t i=0; i<count/3; ++i)
        {
            std::uint32_t t[3];
            std::memcpy(t,indices+i*sizeof(t),sizeof(t));
            if (t[0]>=n || t[1]>=n || t[2]>=n) return false;
            faces[i] = {t[0],t[1],t[2],i};
        }
        build(0,int(faces.size()));
        return true;
    }

    bool ready() const { return !nodes.empty(); }

    bool intersect(Pose pose, Vec from, Vec direction, double& limit, Vec& normal,
                   std::uint32_t* triangle = nullptr) const
    {
        Vec n;
        std::uint32_t ordinal{};
        if (!ready() || !visit(0,local(pose.axes,from-pose.hinge),local(pose.axes,direction),limit,n,ordinal))
            return false;
        normal = pose.axes.world(n);
        if (triangle) *triangle = ordinal;
        return true;
    }
};

enum class Part { none, hull, turret, barrel };
enum class EndPoint { exact, placeholder180 };

// Apply the material's pitch around the baked UV1 trunnion before
// rotating the entire turret. The barrel vertices are turret-local.
inline Pose pitched(Pose turret, double pivotX, double pivotZ, double degrees)
{
    if (!(std::abs(pivotX)<1000. && std::abs(pivotZ)<1000. && std::abs(degrees)<=90.))
        return {{},Frame{{},{},{}}};
    const Vec p{pivotX,0,pivotZ};
    const Frame r = Frame{}.turn({0,-degrees*std::numbers::pi/180.,0});
    const Frame& b = turret.axes;
    return {turret.hinge+b.world(p-r.world(p)),{b.world(r.x),b.world(r.y),b.world(r.z)}};
}

struct Tank
{
    const Mesh& hull;
    Pose body;
    const Mesh& turret;
    Pose mount;
    const Mesh& barrel;
    Pose tube{};

    bool ready() const
    {
        return hull.ready() && turret.ready() && body.axes.valid() && mount.axes.valid()
            && body.hinge.square()<1.e16 && (mount.hinge-body.hinge).square()<500.*500.
            && barrel.ready() && tube.axes.valid() && (tube.hinge-mount.hinge).square()<2000.*2000.;
    }

    Part trace(Face& out, Vec from, Vec to, EndPoint kind = EndPoint::exact) const
    {
        out = {};
        if (!ready() || !(from.square()<1.e16 && to.square()<1.e16)) return Part::none;
        const Vec delta = to-from;
        double range = std::sqrt(delta.square());
        if (range<.001) return Part::none;
        const Vec dir = delta*(1./range);
        if (kind==EndPoint::placeholder180)
        {
            // Only the old horizontal 1.8 m aim offset may run on to the centre plane.
            const Vec offset = to-body.hinge;
            const double flat = std::hypot(dir.x,dir.y);
            if (std::abs(std::hypot(offset.x,offset.y)-180.)>.1 || flat<.5) return Part::none;
            const double more = -(dir.x*offset.x+dir.y*offset.y)/(flat*flat);
            if (more<=0.) return Part::none;
            range += more;
        }
        else if (kind!=EndPoint::exact) return Part::none;
        Vec n;
        std::uint32_t ordinal{};
        Part part = Part::none;
        if (hull.intersect(body,from,dir,range,n,&ordinal)) part = Part::hull;
        if (turret.intersect(mount,from,dir,range,n,&ordinal)) part = Part::turret;
        if (barrel.intersect(tube,from,dir,range,n,&ordinal)) part = Part::barrel;
        if (part!=Part::none) out = {from+dir*range,n,ordinal};
        return part;
    }
};
} // namespace CourtDoor::Steel
