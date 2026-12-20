"""Source identities for the private Vale ground material. Tile widths are in metres."""

SCANS = {
    ("T_Grass004_Color", 3.8): "Grass",
    ("T_Grass004_Color", 1.63): "GrassB",
    ("T_Ground109_Color", 4.7): "Clay",
    ("T_Ground109_Color", 2.03): "Stones",
    ("T_Ground112_Color", 3.37): "Mud",
}


def inputs(samples):
    """Resolve each required texture by identity AND scale, independent of graph order."""
    selected = {}
    for name, factor, sample in samples:
        for (texture, width), pin in SCANS.items():
            if name == texture and abs(factor - 1.0 / width) < 1e-6:
                if pin in selected:
                    raise ValueError("Ambiguous material input " + pin)
                selected[pin] = sample
    if len(selected) != len(SCANS):
        raise ValueError("Missing ground scan or unexpected UV scale")
    return selected
