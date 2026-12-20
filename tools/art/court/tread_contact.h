// Cosmetic Ardent belt impressions. XY = map metres, yaw = radians, +X towards +Y.
// No engine headers, actor state, simulation queries or camera-dependent thinning.
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace CourtTread {
constexpr int density = 16; // texels per metre
constexpr double halfGauge = 1.49;
constexpr double width = .564;
constexpr double rear = -2.98, front = 2.79;
// Run 13: two straights plus two half-circles, split into 77 complete shoes.
constexpr double pitch = 2 * (front - rear + 3.141592653589793 * .526) / 77;

enum class Ground { none, turf, soil, paving };
struct Bed {
    Ground kind{};
    double wet{};
};
struct Pose {
    double x, y, yaw;
};
struct Ink {
    std::uint8_t pressure{}, earth{}, straw{};
};

inline double clamp01(double v) {
    return std::clamp(v, 0., 1.);
}

inline std::uint8_t channel(double v) {
    return static_cast<std::uint8_t>(255 * clamp01(v) + .5);
}

// One record per visible tank. Call once per consecutive observed pose. Reset on
// re-use, hide, rewind or a new battle. The caller owns the persistent surface.
class Trail {
    Pose last{}, anchor{};
    bool seen{}, printed{};
    std::int64_t stamp{};
    double distance[2]{};

    static double turn(double a, double b) { return std::remainder(a - b, 6.283185307179586); }

    static double noise(int x, int y) {
        std::uint32_t z = std::uint32_t(x) * 0x53a9b4fbU ^ std::uint32_t(y) * 0x3b19663dU;
        z ^= z >> 15;
        z *= 0x846ca68bU;
        return double(z >> 16) / 65535. - .5;
    }

    // Terrain and visibility are looked up per receiving texel. Never carry a
    // classification from the middle of a vehicle across a verge or waterline.
    static Ink shade(Bed bed, double forward, double side, double skid, double station, int i, int j) {
        if (!(bed.wet >= 0 && bed.wet <= 1) ||
            (bed.kind != Ground::turf && bed.kind != Ground::soil && bed.kind != Ground::paving))
            return {};
        const double stone = noise(i, j);
        const double clod = noise(i / 4, j / 4);
        const double scatter = .054 * stone + .074 * clod;
        const double edge = std::abs(side) - width * .5 + scatter;
        // On a skid the unloaded ends of the run sweep through a much wider
        // arc than the loaded middle. Taper their contribution at each pose.
        // A straight roll reuses the same shoe load along the entire run.
        const double pivot = clamp01((skid - .30) / .65);
        const double end = clamp01((std::abs(station + .095) - .73 + .52 * clod + .28 * stone) / 2.12);
        const double load = 1. - pivot * end * (2. - end);
        const double contact = load * clamp01(.54 - 12. * edge);
        // A steel crossbar with two rubber pads. Sliding smears the fine detail.
        const double cycle = (forward + .022 * stone + .057 * std::abs(side)) / pitch;
        const double bar = clamp01((std::abs(cycle - std::floor(cycle) - .5) - .216) * 6.);
        const double centre = clamp01((.065 - std::abs(side)) * 19.);
        const double pad = (1. - .78 * centre) * (1. - bar);
        const double relief = (1. - skid) * (.30 * bar - .17 * centre);
        if (bed.kind == Ground::paving)
            return {channel(contact * (.09 + .29 * pad + .15 * skid + .14 * stone)), 0, 0};

        const double soft = bed.kind == Ground::soil ? .28 : .0;
        const double wet = bed.wet;
        const double patch = .29 * stone + .39 * clod;
        const double press = contact * (.50 + relief + .19 * wet + .16 * skid + patch);
        const double groove = contact * (.20 + .55 * relief + soft + .32 * wet + .34 * skid + patch);
        // The loose lip is interrupted even on a continuous print.
        const double lip = load * clamp01(1. - 12.5 * std::abs(edge - .049)) *
                           clamp01(.26 + .97 * clod + .88 * stone + .32 * skid);
        return {channel(press), channel(groove + lip * (.24 + soft)), channel(lip * (.91 - wet * .63))};
    }

    template <class Sample, class Write>
    static void belt(Pose pose, int sign, double start, double end, double phase, double skid,
                     const Sample& sample, Write& write) {
        const double c = std::cos(pose.yaw), s = std::sin(pose.yaw);
        const double x = pose.x - sign * halfGauge * s;
        const double y = pose.y + sign * halfGauge * c;
        const double middle = (start + end) * .5, span = (end - start) * .5;
        const double radius = width * .5 + .21;
        const double rx = span * std::abs(c) + radius * std::abs(s);
        const double ry = span * std::abs(s) + radius * std::abs(c);
        const int loX = int(std::floor((x + middle * c - rx) * density));
        const int hiX = int(std::floor((x + middle * c + rx) * density));
        const int loY = int(std::floor((y + middle * s - ry) * density));
        const int hiY = int(std::floor((y + middle * s + ry) * density));
        for (int j = loY; j <= hiY; ++j) {
            const double wy = (j + .5) / density;
            for (int i = loX; i <= hiX; ++i) {
                const double wx = (i + .5) / density;
                const double u = (wx - x) * c + (wy - y) * s;
                const double v = (wy - y) * c - (wx - x) * s;
                if (u < start || u > end || std::abs(v) > radius) continue;
                const Ink ink = shade(sample(wx, wy), u + phase, v, skid, u, i, j);
                if (ink.pressure || ink.earth || ink.straw) write(i, j, ink);
            }
        }
    }

  public:
    void reset() { *this = Trail{}; }

    template <class Sample, class Write>
    void advance(std::int64_t tick, Pose next, bool visible, const Sample& sample, Write&& write) {
        if (!visible || tick < 0 ||
            !(std::abs(next.x) < 1.e6 && std::abs(next.y) < 1.e6 && std::abs(next.yaw) < 1.e5)) {
            reset();
            return;
        }
        if (seen && stamp == tick) return;
        const bool cut = !seen || tick - stamp != 1 || std::hypot(next.x - last.x, next.y - last.y) > 3. ||
                         std::abs(turn(next.yaw, last.yaw)) > .52;
        last = next;
        stamp = tick;
        if (cut) {
            seen = true;
            printed = false;
            anchor = next;
            distance[0] = distance[1] = 0.;
            return;
        }

        const double dx = next.x - anchor.x, dy = next.y - anchor.y, yaw = turn(next.yaw, anchor.yaw);
        const double travel = std::hypot(dx, dy);
        if (travel + 3.4 * std::abs(yaw) < .10) return;
        const double mean = anchor.yaw + .5 * yaw;
        const double along = dx * std::cos(mean) + dy * std::sin(mean);
        const double slide = std::abs(dy * std::cos(mean) - dx * std::sin(mean)) + 3.0 * std::abs(yaw);
        const double skid = clamp01(slide / (travel + halfGauge * std::abs(yaw)));
        // A straight roll only needs the newly exposed leading strip. Sweep
        // the full patch through turns so a stationary pivot still cuts soil.
        const bool rolling = slide < .012;
        const int steps = rolling ? 1 : std::clamp(int(std::ceil(slide / .19)), 1, 32);
        for (int k = 0; k < 2; ++k) {
            const int sign = k ? 1 : -1;
            if (!printed) belt(anchor, sign, rear, front, distance[k], skid, sample, write);
            const double path = along - sign * halfGauge * yaw;
            const double start = rolling && path >= 0 ? std::max(rear, front - path - .04) : rear;
            const double end = rolling && path < 0 ? std::min(front, rear - path + .04) : front;
            for (int step = 1; step <= steps; ++step) {
                const double t = double(step) / steps;
                const Pose pose{anchor.x + t * dx, anchor.y + t * dy, anchor.yaw + t * yaw};
                belt(pose, sign, start, end, distance[k] + path * t, skid, sample, write);
            }
            distance[k] = std::remainder(distance[k] + path, pitch);
        }
        printed = true;
        anchor = next;
    }
};
} // namespace CourtTread
