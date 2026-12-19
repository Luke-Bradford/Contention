// Presentation only. The battle supplies the detached pose, launch and spin.
#pragma once

#include "door_flight.h"

namespace CourtDoor
{
struct Turret
{
    static constexpr int capacity = 960;
    static constexpr double restitution = .085, grip = .72;
    static constexpr double rollingDrag = .0032; // s/cm of normal impulse per unit mass
    Vec centre{}, inverse{}; // Ring to estimated centre of mass, inverse inertia per unit mass.
    int count{};
    Vec points[capacity]{};  // Centimetres about that centre in the detached mesh axes.
};

class TurretFlight : public RigidFlight<Turret,240>
{
public:
    // Pose.hinge is the ring socket throughout. Velocity in world cm/s and spin in rad/s.
    bool release(const Turret& body, Pose ring, Vec velocity, Vec omega)
    {
        mode = State::inactive;
        const Vec inv = body.inverse;
        if (body.count < 4 || body.count > Turret::capacity || !ring.axes.valid()
            || !(ring.hinge.square()<1e16 && body.centre.square()<40000)
            || !(velocity.square()<=4000.*4000 && omega.square()<=144)
            || !(inv.x>0 && inv.y>0 && inv.z>0 && inv.square()<.001))
            return false;
        for (int i=0; i<body.count; ++i)
            if (!(body.points[i].square()<1000.*1000)) return false;
        shape = body;
        axes = ring.axes;
        centre = ring.hinge + axes.world(body.centre);
        speed = velocity;
        spin = omega;
        calm = 0;
        mode = State::moving;
        return true;
    }
};
} // namespace CourtDoor
