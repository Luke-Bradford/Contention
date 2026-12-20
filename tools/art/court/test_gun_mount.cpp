#undef NDEBUG
#include "gun_mount.h"

#include <cassert>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <limits>
#include <locale>

int main() {
    using namespace CourtGun;
    std::cin.imbue(std::locale::classic());
    std::cout.imbue(std::locale::classic());
    Pose p{42, 0, 0, {}};
    const auto nan = std::numeric_limits<double>::quiet_NaN();
    assert(!solve({nan, 0., 0.}, 0., false, 0., p));
    assert(!solve({-4.39, 0., 0.}, 0., false, 0., p));
    assert(!solve({4.39, 0., 0.}, 0., false, -1., p));
    assert(!solve({4.39, 0., 0.}, 0., true, nan, p));
    assert(!solve({4.39, 0., 0.}, 19., false, 0., p));
    assert(p.yaw == 42);
    Axis b{};
    int loss = 0;
    double pitch = 0., age = 0.;
    std::cout << std::setprecision(14);
    while (std::cin >> b.x >> b.y >> b.z >> pitch >> loss >> age) {
        assert(solve(b, pitch, loss != 0, age, p));
        assert(p.jam >= 0. && p.jam <= 1.);
        std::cout << p.yaw << ' ' << p.pitch << ' ' << p.jam << ' ' << p.local.x << ' ' << p.local.y << ' '
                  << p.local.z << '\n';
    }
    return std::cin.eof() ? 0 : 1;
}
