#undef NDEBUG
#include "ride_contact.h"
#include <cassert>
#include <cmath>
#include <cstdint>
#include <limits>

using namespace CourtRide;

int main() {
    const auto level = [](double, double) { return 12.; };
    Rig flat;
    assert(solve({}, {}, level, flat));
    assert(flat.height == 12 && std::abs(flat.roll) < 1.e-9 && std::abs(flat.pitch) < 1.e-9);
    for (int k = 0; k < 2; ++k) {
        int count = 0;
        for (int j = 0; j < links; ++j) {
            auto p = flat.bones[k * stride + j];
            assert(p.z >= pad - .0001 && std::abs(p.s * p.s + p.c * p.c - 1) < .00001);
            if (p.z < .05) ++count;
        }
        assert(count >= 23);
        for (int j = 0; j < wheels; ++j) {
            auto p = flat.bones[k * stride + links + j];
            assert(std::abs(p.x - hub(j)) < .0001 && std::abs(p.z - .45) < .012);
        }
    }

    // Right side bridges a missing metre, while the opposite side is on firm ground.
    Rig trench;
    auto ditch = [](double x, double y) {
        return 12. - (y < 0 && std::abs(x) < .55 ? .38 : 0.);
    };
    assert(solve({}, {}, ditch, trench));
    assert(trench.bones[links + 3].z < trench.bones[links + stride + 3].z - .13);
    for (int i = 0; i < links; ++i) {
        auto p = trench.bones[i];
        if (std::abs(p.x) < .5) assert(p.z > -.25);
    }
    int touches = 0;
    contacts({}, trench, ditch, [&](int i, int j, std::uint8_t force) {
        assert(force > 0);
        const double x = (i + .5) / CourtTread::density;
        const double y = (j + .5) / CourtTread::density;
        assert(std::abs(x) >= .55 || y > 0);
        if (std::abs(x) < .55 && y > 0) ++touches;
    });
    assert(touches > 20);
    Rig slope;
    assert(solve({}, {}, [](double x, double y) { return 5. - .05 * x + .1 * y; }, slope));
    assert(std::abs(slope.height - 5.) < .001 && slope.pitch < 0 && slope.roll > 0);
    Travel travel;
    travel.step({0, 0, pi - .03}, {0, 0, -pi + .03});
    assert(std::abs(travel.side[0] - .06 * gauge(1)) < .0001 && travel.side[0] == -travel.side[1]);
    Rig pivot;
    assert(solve({}, travel, level, pivot));
    assert(pivot.bones[links].s < 0 && pivot.bones[stride + links].s > 0);
    const double nan = std::numeric_limits<double>::quiet_NaN();
    assert(!solve({}, {}, [nan](double x, double) { return x > 2.8 ? nan : 0.; }, flat));
    assert(!solve({nan, 0, 0}, {}, level, flat));
    travel.side[1] = nan;
    assert(!solve({}, travel, level, flat));
    assert(flat.height == 12);
}
