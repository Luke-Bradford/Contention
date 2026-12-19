"""Screen diameters for Run 13 split driving doors. No Unreal imports."""
import math


def screen_sizes(panel_radius, carrier_radius):
    """Use the damaged carrier's distance thresholds on a smaller piece."""
    if not (math.isfinite(panel_radius) and math.isfinite(carrier_radius)
            and 0. < panel_radius < carrier_radius):
        raise ValueError('Expected the panel radius below the carrier radius')
    ratio = panel_radius/carrier_radius
    return [1., .3*ratio, .12*ratio]
