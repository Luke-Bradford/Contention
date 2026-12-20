// Run 13 tank presentation only. Directions in the parent frame, +Y right,
// +Z up. Use the actual Barrel(..., 0) difference, not a hull bearing.
#pragma once

#include <algorithm>
#include <cmath>

namespace CourtGun {
struct Axis {
    double x, y, z;
};
struct Pose {
    double yaw;   // add to interpolated turret bearing (degrees)
    double pitch; // replace the material GunPitch and use for the barrel lookup
    double jam;   // visual travel towards the out-of-action pose, 0..1
    Axis local;   // unit vector after the material rotation, before turret rotation
};

// Use observed time since the loss. +1s on first reveal with an already
// disabled gun skips the transition. A stopped tank can still be armed.
inline bool solve(Axis bore, double elevation, bool disarmed, double seconds, Pose& out) {
    constexpr double degree = .017453292519943295;
    const double plane = std::hypot(bore.x, bore.z);
    const double length = std::hypot(plane, bore.y);
    // muzzle.py LEVEL and DAMAGED for both adc_mbt and edp_mbt.
    // The imported lip is 4.39 m from the pivot on these models only.
    if (!(length > 4.38 && length < 4.40 && bore.x > 4.0 && elevation >= -8 && elevation <= 18) ||
        !std::isfinite(seconds) || seconds < 0)
        return false;
    const double u = disarmed ? std::min(1., seconds / .48) : 0.;
    const double jam = u * u * (3 - 2 * u);
    const double wanted = elevation + (-6.5 - elevation) * jam;
    // The existing material rotates local XZ only. Preserve lateral
    // offset, solve for vertical rise first, then cancel the residual yaw.
    const double z = length * std::sin(wanted * degree);
    const double x = std::sqrt(plane * plane - z * z);
    const double pitch = std::atan2(z, x) - std::atan2(bore.z, bore.x);
    out = {-std::atan2(bore.y, x) / degree, pitch / degree, jam,
           {x / length, bore.y / length, z / length}};
    return true;
}

// Negative age means there is no recent visible shot. Positive result is
// metres back from battery along the posed bore. A loss during recoil
// blends the remaining travel into the held pose.
inline double stroke(double shotAge, double jam) {
    if (!std::isfinite(shotAge) || !(jam >= 0 && jam <= 1)) return 0.;
    double travel = 0.;
    if (shotAge >= 0 && shotAge < .65) {
        const double t = shotAge < .10 ? shotAge / .10 : (.65 - shotAge) / .55;
        travel = .36 * t * t * (3. - 2. * t);
    }
    return travel + (.52 - travel) * jam;
}
} // namespace CourtGun
