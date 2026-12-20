// Intact Run 13 Ardent, presentation only. Map metres, radians, +Y left.
// Solve at a visible, interpolated pose. Supply the triangles actually drawn.
#pragma once

#include "tread_contact.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <initializer_list>

namespace CourtRide {
using CourtTread::Pose;
constexpr int links = 77, wheels = 7, stride = links + wheels + 2, intervals = 36;
constexpr double pi = 3.141592653589793;
constexpr double rear = -3.055, front = 2.865, dx = (front - rear) / intervals;
constexpr double axle = .735, radius = .335, pad = .048;
constexpr double hub(int j) { return -2.335 + j * (4.48 / 6); }
constexpr double gauge(int side) { return side ? CourtTread::halfGauge : -CourtTread::halfGauge; }
struct Bone {
    double x{}, z{}, c{1}, s{}; // target centre and rotated local +X
};
struct Rig {
    double height{}, pitch{}, roll{};
    std::array<Bone, stride * 2> bones{};
};

// Signed travel is different on the two sides through a turn or pivot.
// Keep travel with the vehicle. Start afresh after visibility cuts or seeks.
struct Travel {
    double side[2]{};
    void step(Pose a, Pose b) {
        const double yaw = std::remainder(b.yaw - a.yaw, 2 * pi);
        const double t = a.yaw + yaw * .5;
        const double d = (b.x - a.x) * std::cos(t) + (b.y - a.y) * std::sin(t);
        for (int k = 0; k < 2; ++k) side[k] += d - gauge(k) * yaw;
    }
};

namespace Detail {
using Row = std::array<double, intervals + 1>;
constexpr double xAt(int i) { return rear + dx * i; }
constexpr double wheel = .355, running = wheel + .0475;
constexpr double low = .217, high = .552; // travel stops, measured from the hull pivot
inline Bone turn(double x, double z, double radians) {
    return {x, z, std::cos(radians), std::sin(radians)};
}

inline void belt(Row ground, double travel, Bone* parts) {
    // Lift each tyre just enough to clear the highest rock within its circular footprint.
    // A wheel on its extension stop can hang above the bottom run.
    Row ceiling;
    ceiling.fill(2.);
    for (int j = 0; j < wheels; ++j) {
        const double x = hub(j);
        double z = low;
        const int near = int((x - rear) / dx + .5);
        double arc[7]{};
        for (int k = 0; k < 7; ++k) {
            const int i = near + k - 3;
            const double u = xAt(i) - x;
            if (std::abs(u) >= running) continue;
            arc[k] = std::sqrt(running * running - u * u);
            z = std::max(z, ground[i] + pad + arc[k]);
        }
        z = std::min(z, high);
        parts[links + j] = turn(x, z, -travel / wheel);
        for (int k = 0; k < 7; ++k)
            if (arc[k]) {
                const int i = near + k - 3;
                ceiling[i] = std::min(ceiling[i], z - arc[k]);
            }
    }
    parts[links + wheels] = turn(rear, axle, -travel / radius);
    parts[links + wheels + 1] = turn(front, axle, -travel / radius);

    // A tensioned chain spans a hollow, passing under the wheels and above the
    // ground. Relax free points onto the chord between their neighbours.
    Row z{}, distance{};
    for (int i = 0; i <= intervals; ++i) {
        ground[i] += pad;
        ceiling[i] = std::max(ground[i], ceiling[i]);
        z[i] = ground[i];
    }
    z.front() = z.back() = axle - radius;
    for (int pass = 0; pass < 32; ++pass) {
        double delta = 0;
        for (int j = 1; j < intervals; ++j) {
            const int i = pass % 2 ? intervals - j : j;
            const double next = std::clamp(.5 * (z[i - 1] + z[i + 1]), ground[i], ceiling[i]);
            delta = std::max(delta, std::abs(z[i] - next));
            z[i] = next;
        }
        if (delta < .0001) break;
    }
    for (int i = 1; i <= intervals; ++i)
        distance[i] = distance[i - 1] + std::hypot(dx, z[i] - z[i - 1]);
    constexpr double arc = pi * radius, span = front - rear;
    const double length = distance.back() + 2 * arc + span;
    // Clock each shoe along the closed polygon. Use a fixed drive pitch to
    // avoid jumps in phase when the contact length changes after a long run.
    const double phase = std::remainder(travel, 14.16) / 14.16;
    for (int n = 0; n < links; ++n) {
        const double fraction = double(n) / links - phase;
        const double t = (fraction - std::floor(fraction)) * length;
        if (t < arc) {
            const double a = t / radius;
            parts[n] = {front + radius * std::sin(a), axle - radius * std::cos(a), std::cos(a), std::sin(a)};
        } else if (t < arc + span) {
            parts[n] = {front - (t - arc), axle + radius, -1, 0};
        } else if (t < 2 * arc + span) {
            const double a = (t - arc - span) / radius;
            parts[n] = {rear - radius * std::sin(a), axle + radius * std::cos(a), -std::cos(a), -std::sin(a)};
        } else {
            const double d = t - 2 * arc - span;
            int i = std::min(intervals, 1 + int(d / dx));
            while (i > 1 && distance[i - 1] > d) --i;
            const double scale = 1 / (distance[i] - distance[i - 1]);
            const double a = (d - distance[i - 1]) * scale;
            const double dz = z[i] - z[i - 1];
            parts[n] = {xAt(i - 1) + a * dx, z[i - 1] + a * dz, dx * scale, dz * scale};
        }
    }
}
} // namespace Detail

// Ground returns metres, or NaN for a missing sample. Publish only a complete pose.
template <class Ground>
bool solve(Pose pose, Travel travel, const Ground& ground, Rig& output) {
    using namespace Detail;
    if (!(std::abs(pose.x) < 1.e6 && std::abs(pose.y) < 1.e6 && std::abs(pose.yaw) < 1.e5 &&
          std::abs(travel.side[0]) < 1.e9 && std::abs(travel.side[1]) < 1.e9)) return false;
    const double c = std::cos(pose.yaw), s = std::sin(pose.yaw);
    auto at = [&](double x, double y) { return ground(pose.x + c * x - s * y, pose.y + s * x + c * y); };
    double sum = 0, xx = 0, xz = 0, yz = 0;
    constexpr double centre = (hub(0) + hub(wheels - 1)) * .5;
    for (int k = 0; k < 2; ++k)
        for (int j = 0; j < wheels; ++j) {
            const double d = hub(j) - centre;
            const double z = at(hub(j), gauge(k));
            if (!(std::abs(z) < 1.e5)) return false;
            sum += z;
            xx += d * d;
            xz += d * z;
            yz += gauge(k) * z;
        }
    Rig rig;
    rig.height = sum / (2 * wheels) - centre * xz / xx;
    rig.pitch = std::atan(xz / xx);
    const double sp = std::sin(rig.pitch), cp = std::cos(rig.pitch);
    rig.roll = std::atan(yz * cp / (2 * wheels * gauge(1) * gauge(1)));
    const double sr = std::sin(rig.roll), cr = std::cos(rig.roll);
    if (cp * cr < .7) return false;
    Row rail[2]{};
    // Intersect along the actual rotated local vertical. Sampling at the
    // untilted footprint would shift the ends of a pad on a side slope.
    for (int pass = 0; pass < 3; ++pass) {
        double raise = 0;
        for (int k = 0; k < 2; ++k)
            for (int i = 0; i <= intervals; ++i) {
                const double x = xAt(i);
                double top = -1.e5;
                for (double offset : {-.282, 0., .282}) {
                    const double y = gauge(k) + offset;
                    double z = 0;
                    for (int step = 0; step < 3; ++step) {
                        const double up = y * sr + z * cr;
                        const double h = at(x * cp - up * sp, y * cr - z * sr);
                        if (!(std::abs(h) < 1.e5)) return false;
                        z += (h - rig.height - x * sp - up * cp) * cr * cp;
                    }
                    top = std::max(top, z);
                }
                rail[k][i] = top;
                raise = std::max(raise, top - (high - running - pad));
            }
        if (raise < .001) break;
        if (pass == 2) return false;
        rig.height += raise / (cp * cr) + .006;
    }
    for (int k = 0; k < 2; ++k) belt(rail[k], travel.side[k], rig.bones.data() + k * stride);
    output = rig;
    return true;
}
} // namespace CourtRide
