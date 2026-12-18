"""Fallen-bay coordinates in metres, prior to the kit's scale and yaw."""
ROOFS = tuple(f'r14_{family}_roof_{kind}' for kind in ('sagged', 'burnt')
              for family in ('render', 'brick', 'stone'))
FUELS = [(-.88, -.26, .116), (-.44, .28, .17), (-.15, -.14, .154),
         (.12, .35, .106), (.37, -.35, .157), (.83, .13, .122)]
PARAMS = ('Cycle', 'Fire', 'MirrorFire', 'RoofTile')


def box(piece):
    """Origin and full dimensions of the proxy in local roof coordinates."""
    if piece not in ROOFS:
        raise ValueError(piece)
    if piece.endswith('sagged'):
        return (-1.04, 0., .45), (1.2, 2.944, 3.3)
    return (1.18, -1.32, .65), (1.536, 1.104, 2.4)


def sources(piece, mirror):
    (cx, cy, _), (dx, dy, _) = box(piece)
    for x, y, _ in FUELS:
        u, v = (-x if mirror else x)/3.2, y/2.4
        if piece.endswith('sagged'):
            u, v = -v, u
        yield cx+u*dx, cy+v*dy
