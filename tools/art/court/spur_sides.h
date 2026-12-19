// Static registration of the three new paired contact/flight meshes.
// Inherit the Ardent history, mark, hinge and event interfaces unchanged.
#pragma once

#include "ardent_sides.h"
#include "spur_shape.h"

#include <array>
#include <iterator>

namespace CourtDoor::Spur
{
static_assert(std::size(station)==Ardent::count && std::size(profiles)==3);
static_assert([]{
    for (const auto slot : station)
        if (slot<0 || slot>=int(std::size(profiles))) return false;
    return true;
}());

struct Set
{
    // Deep, Lift, Fold. Share a complete immutable set across vehicles.
    std::array<Steel::Mesh,3> panels;
    bool ready() const
    {
        for (const auto& p : panels)
            if (!p.ready()) return false;
        return true;
    }
};

// Called only with an in-range index from History::record.
inline Ardent::Piece forStation(const Set& set, int index)
{
    const int n = station[index];
    return {set.panels[n],profiles[n]};
}
} // namespace CourtDoor::Spur
