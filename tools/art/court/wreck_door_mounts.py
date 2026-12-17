"""Local panel placement in the Wreck13 basis, before the battle applies the kit yaw."""
import numpy as np

from door_geometry import DOORS, hinge
from wreck_finish import kit


def mounts(transform):
    """Each pose already includes the original suspension lean, pitch and height drop."""
    m = np.asarray(transform)
    if m.shape != (4, 4) or not np.isfinite(m).all():
        raise ValueError('Invalid vehicle transform')
    basis = m[:3, :3]
    if np.linalg.det(basis) < 0 or not np.allclose(basis.T @ basis, np.eye(3), atol=1e-6):
        raise ValueError('Expected a rigid vehicle pose')
    return {key: kit(basis @ hinge(key) + m[:3, 3]) for key in DOORS}


def unpose(points, transform):
    """Kit metres back to the horizontal cabin frame for opening checks."""
    p = np.asarray(points)[..., [1, 0, 2]] * [-1, 1, 1]
    return (p-transform[:3, 3]) @ transform[:3, :3]
