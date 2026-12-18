// Per-vehicle cosmetic state for split Run 13 LTVs. World cm and seconds.
// The presenter owns event pairing, visibility, response and debris budgets.
#pragma once

#include "door_contact.h"
#include "door_flight.h"
#include "plate_scars.h"
#include "window_glass.h"

#include <array>
#include <cmath>
#include <cstdint>
#include <limits>

namespace CourtDoor::Damage
{
enum class Body : std::uint8_t { intact, damaged, burnt, disabled, turret_off };

// Static, shared by all LTVs using one faction's geometry.
struct Model
{
    const Side::Kit &intact, &damaged;
    const Paint::Sheets &driving, &burnt, &disabled, &turretOff;
    std::array<const Shape*,4> loose;

    const Paint::Sheets* sheets(Body body) const
    {
        switch (body)
        {
        case Body::intact: case Body::damaged: return &driving;
        case Body::burnt: return &burnt;
        case Body::disabled: return &disabled;
        case Body::turret_off: return &turretOff;
        }
        return nullptr;
    }
};

struct Arrival
{
    // Wide input for range checking. Reserve zero and the 32-bit invalid index.
    static constexpr auto invalidOrder = std::numeric_limits<std::uint32_t>::max();
    std::uint64_t vehicle{}, order{}; // Lifetime token and stable, one-based presentation order.
    double seconds{};
    bool hit{};
    int side{}; // Zero unless paired with ArmourSide.
    Vec from, to;
    End end = End::segment;
};

enum class Plate { keep, bend, shed };
struct Response
{
    bool loseGlass{};
    Plate plate{};
    Paint::Finish finish{};
    double radiusCm{};
};

struct Motion
{
    Pose hull; // hinge here is the world origin of the drawn hull.
    Vec speed, spin; // Velocity at that origin in cm/s and angular velocity in rad/s.
    Vec velocity(Vec point) const { return speed+spin.cross(point-hull.hinge); }
};

struct Piece
{
    Skin skin = Skin::missing;
    Pose relative; // To the hull when driving, to Door_<key> on the wreck.
    Paint::PaintData paint{};
};

struct Detached
{
    Flight flight;
    Key key = Key::none;
    Paint::PaintData paint{}; // Always use the driving bent mesh for this key.
};

// Pass only unoccupied slots. Both are optional even on a confirmed loss.
struct Debris
{
    Glass::Burst* glass{};
    Glass::Plane ground{};
    std::uint32_t seed{};
    Detached* door{};
    Vec kick; // World cm/s out from the struck side.
};

struct Impact
{
    Surface surface{};
    Key key = Key::none;
    Vec point, normal;
    double seconds{};
    bool painted{}, changed{}, scattered{}, detached{};
    Vec landing; // First glass contact, valid only if scattered.
    double landingSeconds{};
    Paint::Slot mark{}; // Newly accepted mark in sheet coordinates, even if this hit bent the plate.
    std::uint64_t lifetime{};
};

class Vehicle
{
public:
    Vehicle(const Model& model, std::uint64_t token) : kit(&model), vehicle(token) {}
    Vehicle(Model&&, std::uint64_t) = delete;

    bool split() const { return separate; }
    std::uint64_t lifetime() const { return vehicle; }
    Body body() const { return current; }

    // Change the underlying mesh without reattaching any lost parts.
    bool swap(Body next)
    {
        if (next>Body::turret_off) return false;
        if (!driving() && (next==Body::intact || next==Body::damaged)) return false;
        current = next;
        return true;
    }

    Piece piece(Key key) const
    {
        if (key<Key::neg_front || key>=Key::none) return {};
        const int i = static_cast<int>(key);
        if (panels[i]==Skin::missing) return {};
        Pose offset{};
        if (const auto* pose = driving())
            offset = {pose->origin+pose->axes.world(pose->doors[i].hinge),pose->axes};
        return {panels[i],offset,history.pack(*kit->sheets(current),key,panels[i])};
    }

    // Once per visible paired arrival, before any wreck swap for the same event.
    Impact arrive(const Arrival& shot, const Motion& motion, Response response, Debris slots = {})
    {
        if (shot.vehicle!=vehicle || shot.order==0 || shot.order>=Arrival::invalidOrder || shot.order<=last)
            return {};
        const Side::Kit* pose = driving();
        const Vec origin = motion.hull.hinge;
        const Frame& axes = motion.hull.axes;
        if (!pose || !axes.valid() || !(origin.square()<1.e16) || !motion.speed.finite() || !motion.spin.finite()
            || !(shot.seconds>=0 && std::isfinite(shot.seconds)) || !shot.from.finite() || !shot.to.finite())
            return {};
        last = shot.order;
        auto local = [&](Vec point)
        {
            const Vec delta = point-origin;
            return Vec{axes.x.dot(delta),axes.y.dot(delta),axes.z.dot(delta)};
        };
        const Vec from = local(shot.from), to = local(shot.to);
        const Contact hit = resolve(*pose,panels,shot.hit,shot.side,from,to,shot.end);
        if (hit.surface==Surface::none) return {};

        Impact result{};
        result.surface = hit.surface;
        result.key = hit.key;
        result.point = origin+axes.world(hit.point);
        result.normal = axes.world(hit.normal);
        result.seconds = shot.seconds;
        result.lifetime = vehicle;

        if (hit.surface==Surface::glass && response.loseGlass)
        {
            result.changed = change(panels,hit,Skin::broken);
            if (result.changed && slots.glass && slots.glass->prepare(*pose,hit,motion.hull,
                shot.to-shot.from,motion.velocity(result.point),slots.ground,slots.seed))
            {
                Glass::Draw first{};
                result.scattered = slots.glass->read(slots.glass->leading,slots.glass->first,first);
                result.landing = first.centre;
                result.landingSeconds = shot.seconds+slots.glass->first;
            }
        }
        else if (hit.surface==Surface::plate)
        {
            result.painted = history.record(*pose,kit->driving,panels,hit,to-from,response.finish,
                                             response.radiusCm,&result.mark);
            if (response.plate==Plate::bend) result.changed = change(panels,hit,Skin::bent);
            if (response.plate==Plate::shed)
            {
                const Pose pin = piece(hit.key).relative;
                result.changed = change(panels,hit,Skin::missing);
                if (result.changed && slots.door)
                    result.detached = release(motion,hit,pin,*slots.door,slots.kick);
            }
        }
        separate |= result.painted || result.changed;
        return result;
    }

private:
    const Model* kit;
    std::uint64_t vehicle, last{};
    Body current{};
    bool separate{};
    Panels panels{};
    Paint::History history{};

    const Side::Kit* driving() const
    {
        if (current==Body::intact) return &kit->intact;
        if (current==Body::damaged) return &kit->damaged;
        return nullptr;
    }

    bool release(const Motion& motion, const Contact& hit, Pose pin, Detached& loose, Vec kick) const
    {
        const Frame& axes = motion.hull.axes;
        const Pose mounted{motion.hull.hinge+axes.world(pin.hinge),
                           {axes.world(pin.axes.x),axes.world(pin.axes.y),axes.world(pin.axes.z)}};
        const Shape* shape = kit->loose[static_cast<int>(hit.key)];
        loose.key = Key::none;
        loose.paint = {};
        if (!shape)
        {
            loose.flight = {};
            return false;
        }
        const Vec centre = mounted.hinge+mounted.axes.world(shape->centre);
        if (!loose.flight.release(*shape,mounted,motion.velocity(centre),motion.spin,hit.local,kick)) return false;
        loose.key = hit.key;
        loose.paint = history.pack(kit->driving,hit.key,Skin::bent);
        return true;
    }
};
} // namespace CourtDoor::Damage
