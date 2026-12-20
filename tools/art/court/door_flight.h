// Cosmetic flight of a torn LTV door. World cm, seconds, Z up. No gameplay collision.
#pragma once

#include <cmath>

namespace CourtDoor
{
struct Vec
{
    double x{}, y{}, z{};
    Vec operator+(Vec b) const { return {x+b.x, y+b.y, z+b.z}; }
    Vec operator-(Vec b) const { return {x-b.x, y-b.y, z-b.z}; }
    Vec operator*(double s) const { return {x*s, y*s, z*s}; }
    double dot(Vec b) const { return x*b.x + y*b.y + z*b.z; }
    Vec cross(Vec b) const { return {y*b.z-z*b.y, z*b.x-x*b.z, x*b.y-y*b.x}; }
    double square() const { return dot(*this); }
    bool finite() const { return std::isfinite(square()); }
    Vec limit(double cap) const { return square() > cap*cap ? *this*(cap/std::sqrt(square())) : *this; }
};

struct Frame
{
    Vec x{1,0,0}, y{0,1,0}, z{0,0,1};
    Vec world(Vec v) const { return x*v.x + y*v.y + z*v.z; }
    Vec scale(Vec v, Vec d) const { return world({x.dot(v)*d.x, y.dot(v)*d.y, z.dot(v)*d.z}); }
    bool valid() const
    {
        return std::abs(x.square()-1)<1e-5 && std::abs(y.square()-1)<1e-5
            && std::abs(x.dot(y))<1e-5 && (x.cross(y)-z).square()<1e-10;
    }

    Frame turn(Vec rotation) const
    {
        const double angle = std::sqrt(rotation.square());
        if (angle < 1e-10) return *this;
        const Vec axis = rotation*(1/angle);
        const double s = std::sin(angle), c = std::cos(angle);
        auto rotate = [&](Vec v) { return v*c + axis.cross(v)*s + axis*(axis.dot(v)*(1-c)); };
        return {rotate(x), rotate(y), rotate(z)};
    }
};

// The generator reads all three LODs. Points are offsets from the centre of mass.
// inverse is the diagonal inverse inertia of the panel at unit mass, in its own axes.
struct Shape
{
    static constexpr int capacity = 64;
    static constexpr double restitution = .19, grip = .58;
    Vec centre, inverse;
    int outwardY{};
    int count{};
    Vec points[capacity]{};
};

struct Pose
{
    Vec hinge;
    Frame axes;
};

struct Ground
{
    double height;
    Vec normal; // Unit vector towards the sky at this point on the drawn surface.
};

// One resolved support per tick. The incoming velocity includes spin.
// A zero impulse means no new strike, including on resting and retired pieces.
struct RoadHit
{
    Vec point{}, normal{}, incoming{};
    double impulse{}; // normal impulse divided by panel mass in cm/s
};

// Shared contact solver. Release limits belong to each kind of debris.
template<class Body, int Hz>
class RigidFlight
{
public:
    static constexpr double step = 1./Hz;
    enum class State { inactive, moving, resting };

    State state() const { return mode; }
    Pose pose() const { return {centre-axes.world(shape.centre), axes}; }

    // One fixed tick. An unavailable surface retires this cosmetic piece.
    template<class Sample>
    State tick(const Sample& sample, RoadHit* strike = nullptr)
    {
        if (strike) *strike = {};
        if (mode != State::moving) return mode;
        constexpr double gravity = 981;
        centre = centre + speed*step;
        centre.z -= .5*gravity*step*step;
        speed.z -= gravity*step;
        axes = axes.turn(spin*step);
        if (!(centre.square()<1e16) || !axes.valid()) return mode = State::inactive;

        // Keep contacts near the deepest support. Using every point in the contact
        // patch lets the broad face settle even when a latch strikes the road first.
        Contact contacts[Body::capacity];
        int count = 0;
        double lift = 0.;
        for (int i=0; i<shape.count; ++i)
        {
            const Vec arm = axes.world(shape.points[i]);
            const Vec p = centre + arm;
            // Optional conservative rejection before expensive triangle queries.
            if constexpr (requires { sample.above(p); })
                if (sample.above(p)) continue;
            const Ground floor = sample(p.x, p.y);
            if (!std::isfinite(floor.height) || std::abs(floor.height)>1e8
                || !(floor.normal.z>0 && std::abs(floor.normal.square()-1)<1e-4))
                return mode = State::inactive;
            const double depth = floor.height-p.z;
            if (depth < -.15) continue;
            if (depth > lift) lift = depth;
            const double incoming = at(arm).dot(floor.normal);
            contacts[count++] = {arm, floor.normal, depth, incoming < -80 ? -Body::restitution*incoming : 0.};
        }
        centre.z += lift;
        const Vec incomingSpeed = speed, incomingSpin = spin;
        bool grounded = false;
        for (int pass=0; pass<5; ++pass)
            for (int j=0; j<count; ++j)
            {
                Contact& c = contacts[j];
                if (lift-c.depth > .15) continue;
                grounded = true;
                resolve(c);
            }
        if constexpr (requires { Body::rollingDrag; Body::maxRollingLoad; })
        {
            // Ground deformation resists rolling. Apply only on loaded ticks,
            // with a finite impulse budget even on the first rim strike.
            double load = 0.;
            for (int j=0; j<count; ++j) load += contacts[j].load;
            if (load>Body::maxRollingLoad) load = Body::maxRollingLoad;
            spin = spin * (1./(1.+Body::rollingDrag*load));
        }
        // Read the final solver loads only. Do not emit once per support or
        // sum the intermediate impulses of the five constraint iterations.
        if (strike && grounded)
        {
            double best = 0.;
            for (int j=0; j<count; ++j)
            {
                const Contact& c = contacts[j];
                const Vec v = incomingSpeed + incomingSpin.cross(c.arm);
                const double work = -c.load*v.dot(c.normal);
                if (work<=best) continue;
                best = work;
                Vec point = centre+c.arm;
                point.z += c.depth-lift;
                *strike = {point,c.normal,v,c.load};
            }
        }
        // Require a supported pose to hold still for 200 ms. A velocity-only
        // threshold misses alternating impulses from the hinges and bent rim.
        if (!grounded || speed.square()>100 || spin.square()>.04) calm = 0;
        else if (!calm || (centre-anchor).square()>.04 ||
                 (axes.x-facing.x).square()+(axes.y-facing.y).square()>.000009)
        {
            anchor = centre;
            facing = axes;
            calm = 1;
        }
        else if (++calm == Hz/5+1) mode = State::resting;
        return mode;
    }

private:
    struct Contact
    {
        Vec arm, normal;
        double depth, rebound;
        double load{};
        Vec friction{};
    };

protected:
    Body shape{};
    Vec centre, speed, spin, anchor;
    Frame axes, facing;
    State mode = State::inactive;
    int calm = 0;

private:
    Vec at(Vec r) const { return speed + spin.cross(r); }
    double response(Vec r, Vec dir) const
    {
        const Vec turn = r.cross(dir);
        return 1 + turn.dot(axes.scale(turn, shape.inverse));
    }
    void impulse(Vec r, Vec change)
    {
        speed = speed + change;
        spin = spin + axes.scale(r.cross(change), shape.inverse);
    }
    void resolve(Contact& c)
    {
        const Vec r = c.arm, n = c.normal;
        const double delta = (c.rebound-at(r).dot(n))/response(r, n);
        const double load = c.load+delta > 0 ? c.load+delta : 0;
        impulse(r, n*(load-c.load));
        c.load = load;
        const Vec v = at(r), slip = v-n*v.dot(n);
        Vec drag = c.friction;
        if (slip.square()>1e-12)
            drag = drag - slip*(1/response(r, slip*(1/std::sqrt(slip.square()))));
        drag = drag.limit(Body::grip*load);
        impulse(r, drag-c.friction);
        c.friction = drag;
    }
};
class Flight : public RigidFlight<Shape,120>
{
public:
    // Only call after the presenter has resolved the panel and chosen to release it.
    // Copy the mounted pose and velocity at the panel centre. contact is hinge-local.
    // kick is the world change in linear velocity due to the separation impulse.
    bool release(const Shape& panel, Pose start, Vec velocity, Vec omega, Vec contact, Vec kick)
    {
        mode = State::inactive;
        const Vec inv = panel.inverse;
        if (panel.count < 4 || panel.count > Shape::capacity || !inv.finite()
            || !(inv.x>0 && inv.y>0 && inv.z>0) || inv.square()>1 || !start.axes.valid()
            || !(start.hinge.square()<1e16 && panel.centre.square()<40000 && contact.square()<90000)
            || !(velocity.square()<=4000.*4000 && kick.square()<=2000.*2000 && omega.square()<=400))
            return false;
        if (panel.outwardY != 1 && panel.outwardY != -1) return false;
        const double away = kick.dot(start.axes.y)*panel.outwardY;
        if (away <= 0) return false;
        double reach2 = 1;
        for (int i=0; i<panel.count; ++i)
        {
            const double r2 = panel.points[i].square();
            if (!(r2<40000)) return false;
            if (r2>reach2) reach2 = r2;
        }

        shape = panel;
        axes = start.axes;
        centre = start.hinge + axes.world(panel.centre);
        speed = velocity + kick;
        const Vec arm = axes.world(contact-panel.centre);
        // The jamb constrains the initial rotation. Until impact even the
        // fastest corner cannot sweep back into a translating cabin.
        const double clearance = away/std::sqrt(reach2);
        spin = (omega + axes.scale(arm.cross(kick), inv)).limit(clearance<12 ? clearance : 12);
        calm = 0;
        mode = State::moving;
        return true;
    }
};
} // namespace CourtDoor
