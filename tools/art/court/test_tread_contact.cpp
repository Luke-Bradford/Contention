// Standalone C++20 regression test. Run with assertions enabled.
#include "tread_field.h"

#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <limits>
#include <numbers>
#include <utility>
#include <vector>

#ifdef NDEBUG
#error Run test_tread_contact with assertions enabled
#endif

using namespace CourtTread;

static Bed turf(double, double) {
    return {Ground::turf, .22};
}

static void storage() {
    Field<2> f;
    f(-1, 0, {1});
    f(f.side, 0, {1});
    f(0, f.side, {1});
    f(1, 0, {});
    assert(!f.count());
    f(255, 255, {100, 90, 40});
    f(256, 255, {8, 9, 10});
    f(255, 255, {50, 100, 10});
    f(255, 255, {100, 90, 40});
    std::array<std::uint8_t, 16> window{};
    assert(!f.pack(255, 255, 1, window));
    assert(!f.pack(-1, 0, 2, window));
    assert(!f.pack(0, f.side - 1, 2, window));
    assert(!f.pack(0, 0, std::numeric_limits<int>::max(), window));
    assert(window.back() == 0);
    assert(f.pack(255, 255, 2, window));
    constexpr std::array<std::uint8_t, 16> expected{155, 100, 40, 255, 247, 9, 10, 255,
                                                    255, 0,   0,  255, 255, 0, 0,  255};
    assert(window == expected);
    f(256, 256, {77});
    assert(f.count() == 2 && f.page(1).x == 256 && f.page(1).y == 256);
    assert(!f.read(256, 255).pressure && f.read(255, 255).pressure == 100);
    assert(!f.read(f.side, 0).pressure && !f.read(0, -1).pressure);
    f.clear();
    assert(!f.count() && !f.read(256, 256).pressure);
    f(2, 2, {11});
    assert(f.count() == 1 && !f.read(255, 255).pressure);
}

static void cuts() {
    Trail t;
    int writes = 0;
    auto put = [&](int, int, Ink) { ++writes; };
    auto go = [&](int tick, double x, double yaw = 0., bool visible = true) {
        t.advance(tick, {x, 80., yaw}, visible, turf, put);
    };
    constexpr double bad = std::numeric_limits<double>::quiet_NaN();
    go(1, 50);
    go(2, 50);
    go(3, 50.06);
    go(3, 50.5);
    go(5, 51);
    go(6, 51.1, 0., false);
    go(7, 52);
    go(4, 53);
    go(5, 57);
    go(6, 58, 2.0);
    go(7, bad);
    go(8, 59);
    go(9, 60, bad);
    go(10, 61);
    go(11, 1.e10);
    go(12, 63);
    t.reset();
    go(13, 64, std::numbers::pi - .003);
    go(14, 64, -std::numbers::pi + .003);
    assert(!writes);
    go(15, 63.8, -std::numbers::pi + .003);
    assert(writes > 0);
    writes = 0;
    for (int i = 16; i < 500; ++i)
        go(i, 63.8, -std::numbers::pi + .003);
    assert(!writes);
}

static void belts() {
    Field<4> f;
    Trail t;
    auto roll = [&](int divisions) {
        t.reset();
        for (int i = 0; i <= divisions; ++i)
            t.advance(i, {40. + 8. * i / divisions, 40., 0.}, true, turf, f);
    };
    roll(8);
    constexpr int n = 16 * density;
    std::vector<std::uint8_t> a(n * n * 4), b(a);
    assert(f.pack(36 * density, 32 * density, n, a));
    for (int i = 38 * density; i < 50 * density; ++i) {
        for (int j = -32; j <= 32; ++j) {
            const double d = std::abs((j + .5) / density);
            const Ink ink = f.read(i, 40 * density + j);
            if (std::abs(d - halfGauge) > .50) assert(!ink.pressure && !ink.earth && !ink.straw);
            if (std::abs(d - halfGauge) < .14) assert(ink.pressure);
        }
    }
    f.clear();
    roll(64);
    assert(f.pack(36 * density, 32 * density, n, b) && a == b);
    for (int i = 1; i <= 6; ++i)
        t.advance(64 + i, {48. - 2. * i, 40., 0.}, true, turf, f);
    assert(f.read(34 * density, 40 * density + 24).pressure);
    for (int i = 1; i <= 8; ++i)
        t.advance(70 + i, {36., 40., std::numbers::pi * i / 16.}, true, turf, f);
    assert(f.read(36 * density + 24, 42 * density).pressure);
    assert(!f.read(36 * density, 40 * density).pressure);
}

static void pivot_load() {
    // During a skid, compare two short strips of the same upper belt.
    // During a straight move, both strips should receive full pressure.
    auto sum = [](double yaw) {
        Trail t;
        Field<4> f;
        t.advance(0, {40, 40, 0}, true, turf, f);
        t.advance(1, {yaw ? 40. : 40.3, 40, yaw}, true, turf, f);
        int tip = 0, middle = 0;
        for (int j = 40 * density + 22; j <= 40 * density + 26; ++j)
            for (int i = 0; i < 6; ++i) {
                middle += f.read(40 * density + i, j).pressure;
                tip += f.read(40 * density + 38 + i, j).pressure;
            }
        return std::pair{middle, tip};
    };
    auto [mid, tip] = sum(.04);
    assert(mid > 0 && tip < mid / 3);
    auto [centre, end] = sum(0.);
    assert(centre > 0 && end > centre / 2);
}

static void surfaces() {
    auto trace = [](Bed bed) {
        Field<4> f;
        auto sample = [=](double x, double y) { return x < 40 && y < 40 ? bed : Bed{}; };
        Trail t;
        for (int i = 0; i <= 4; ++i)
            t.advance(i, {37. + i, 40., 0.}, true, sample, f);
        std::array<int, 3> total{};
        for (int j = 37 * density; j < 43 * density; ++j)
            for (int i = 34 * density; i < 44 * density; ++i) {
                const Ink a = f.read(i, j);
                if (i >= 40 * density || j >= 40 * density) assert(!a.pressure && !a.earth && !a.straw);
                total[0] += a.pressure;
                total[1] += a.earth;
                total[2] += a.straw;
            }
        return total;
    };
    assert(trace({Ground::turf, std::numeric_limits<double>::quiet_NaN()})[0] == 0);
    assert(trace({Ground::soil, -.1})[1] == 0 && trace({Ground::turf, 1.2})[0] == 0);
    const auto grass = trace({Ground::turf, .2});
    const auto dry = trace({Ground::soil, .2});
    const auto wet = trace({Ground::soil, .8});
    const auto hard = trace({Ground::paving, 0.});
    assert(wet[0] > dry[0] && wet[1] > dry[1] && dry[1] > grass[1] && grass[1] > 0);
    assert(grass[2] > wet[2] && wet[2] > 0);
    assert(hard[0] > 0 && hard[0] < grass[0] && !hard[1] && !hard[2]);
}

int main() {
    storage();
    cuts();
    belts();
    pivot_load();
    surfaces();
    std::cout << "Tread contact passed\n";
}
