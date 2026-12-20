// Accept a previous Tread texel only where a fitted shoe could have touched it.
// Call on visible, consecutive samples and write into the matching visible window.
#pragma once
#include "ride.h"
#include <cmath>
#include <cstdint>

namespace CourtRide {
// Visit texel centres on the underside of a straight or partly tipped shoe.
// The vertical gap fades out over 45 mm to allow for soil and blade compression.
// Output coordinates are absolute Tread texels, with +Y north.
template <class Ground, class Write>
void contacts(Pose pose, const Rig& rig, const Ground& height, Write&& write) {
    const double c = std::cos(pose.yaw), s = std::sin(pose.yaw);
    const double cp = std::cos(rig.pitch), sp = std::sin(rig.pitch);
    const double cr = std::cos(rig.roll), sr = std::sin(rig.roll);
    constexpr int ppm = CourtTread::density;
    for (int bank = 0; bank < 2; ++bank) {
        for (int n = 0; n < links; ++n) {
            const Bone& shoe = rig.bones[bank * stride + n];
            if (shoe.c < .5) continue;
            const double x = shoe.x + pad * shoe.s, z = shoe.z - pad * shoe.c;
            const double up = gauge(bank) * sr + z * cr;
            const double f = cp * x - sp * up, l = cr * gauge(bank) - sr * z;
            const double h = rig.height + sp * x + cp * up;
            const double wx = pose.x + c * f - s * l, wy = pose.y + s * f + c * l;
            // Axis of the shoe and of its pin, projected onto world XY.
            const double uf = cp * shoe.c - sp * cr * shoe.s;
            const double ul = -sr * shoe.s;
            const double ux = c * uf - s * ul, uy = s * uf + c * ul;
            const double vx = -c * sp * sr - s * cr, vy = -s * sp * sr + c * cr;
            const double det = ux * vy - uy * vx;
            if (!(det > .3 && std::abs(wx) < 2.e6 && std::abs(wy) < 2.e6)) continue;
            constexpr double along = .094, across = .282;
            const double rx = along * std::abs(ux) + across * std::abs(vx);
            const double ry = along * std::abs(uy) + across * std::abs(vy);
            const int x0 = int(std::ceil((wx - rx) * ppm - .5)), x1 = int(std::floor((wx + rx) * ppm - .5));
            const int y0 = int(std::ceil((wy - ry) * ppm - .5)), y1 = int(std::floor((wy + ry) * ppm - .5));
            for (int j = y0; j <= y1; ++j)
                for (int i = x0; i <= x1; ++i) {
                    const double px = (i + .5) / ppm, py = (j + .5) / ppm;
                    const double u = ((px - wx) * vy - (py - wy) * vx) / det;
                    const double v = ((py - wy) * ux - (px - wx) * uy) / det;
                    if (std::abs(u) > along || std::abs(v) > across) continue;
                    const double sole = h + u * (sp * shoe.c + cp * cr * shoe.s) + v * cp * sr;
                    const double gap = sole - height(px, py);
                    if (gap < .045 && gap > -.12)
                        write(i, j, CourtTread::channel((.045 - gap) / .035));
                }
        }
    }
}
} // namespace CourtRide
