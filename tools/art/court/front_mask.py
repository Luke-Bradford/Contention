"""Select the exposed barrel end in the side-on private muzzle test."""
from math import isfinite


def barrel_pixels(with_turret, without_turret, width):
    """Depth in cm. At zero camera yaw offset the gun points to screen right."""
    if (width <= 0 or not with_turret or len(with_turret) % width
            or len(with_turret) != len(without_turret)):
        raise ValueError('Incomplete depth comparison')
    turret = []
    for i, (near, far) in enumerate(zip(with_turret, without_turret)):
        if not (isfinite(near) and isfinite(far)):
            raise ValueError('Invalid depth')
        # Exclude the hull and edges with small differences at half-float precision.
        if far-near > 32.:
            turret.append(i)
    if not turret:
        raise ValueError('No turret mask')
    left = min(i % width for i in turret)
    right = max(i % width for i in turret)
    if left == 0 or right == width-1 or left == right:
        raise ValueError('Clipped or unresolved turret')
    return [i for i in turret if (right-i % width)*5 <= right-left]
