"""Expected values of docs/design/height-sight.md section 8 and tests T-HLOS-1, -2, -7 (#1317).

The relief test of height-sight.md 2.2 on one row of cells, in float32 as the sim computes it (numpy float32,
one rounding per operation, in the order the design writes). Run: python 52-height-sight-examples.py
Prints each case with the first blocking cell (its H and the ray's z there) or "seen".
"""
import numpy as np

f32 = np.float32


def relief_blocked(H, ax, ha, bx, hb):
    """Row walk from cell ax to cell bx (same y): the intermediate cells are those strictly between."""
    if bx < ax:  # 2.2: always from the lexicographically smaller end, with its own height
        ax, bx, ha, hb = bx, ax, hb, ha
    za = f32(H(ax) + f32(ha))
    zb = f32(H(bx) + f32(hb))
    d = bx - ax
    l2 = d * d
    for c in range(ax + 1, bx):
        t = (c - ax) * d
        f = f32(f32(t) / f32(l2))
        z = f32(za + f32(f32(zb - za) * f))
        if H(c) > z:
            return f"blocked at x = {c} (H {float(H(c)):.3f}, z {float(z):.3f})"
    return "seen"


def bank(height, at):
    return lambda x: f32(height) if x == at else f32(0)


def ridge(x):
    """maps.md 2 profile, height 8 m, half width 160 m, crest at 601 m (cell 300), as a function of the column."""
    d = abs((2 * x + 1) - 601)
    w2 = 160 * 160
    return f32(8.0 * (w2 - d * d) / w2) if d * d < w2 else f32(0)


print("8.1 bank 1.3 m at x = 100, O x = 50, T x = 150")
for ho, ht in ((1.1, 1.6), (1.1, 1.1), (1.1, 0.4), (1.6, 1.6), (2.4, 0.4)):
    a = relief_blocked(bank(1.3, 100), 50, ho, 150, ht)
    b = relief_blocked(bank(1.3, 100), 150, ht, 50, ho)
    print(f"  O {ho} T {ht}: {a} (reversed: {b})")

print("8.2 ridge, every man crouched 1.1")
for o, t in ((300, 340), (300, 350), (300, 370), (300, 380), (300, 400), (330, 370), (330, 380), (330, 400)):
    print(f"  O x = {o} (H {float(ridge(o)):.3f}) T x = {t} (H {float(ridge(t)):.3f}): {relief_blocked(ridge, o, 1.1, t, 1.1)}")
print("8.2 reverse slope: tank sights 2.4 at x = 400, standing man 1.6 behind the crest")
for t in (290, 285, 280):
    print(f"  T x = {t}: {relief_blocked(ridge, 400, 2.4, t, 1.6)}")
print(f"  crouched at x = 400 on crouched at the crest: {relief_blocked(ridge, 400, 1.1, 300, 1.1)}")

print("T-HLOS-3 bank 1.3 m at x = 87, O x = 50 crouched, T x = 124")
for name, ht in (("standing", 1.6), ("crouched", 1.1), ("prone", 0.4)):
    print(f"  T {name}: {relief_blocked(bank(1.3, 87), 50, 1.1, 124, ht)}")

print("T-HLOS-7 observer crouched x = 50, aim point x = 150 at 2.0 m, bank at x = 135")
for h in (3.0, 1.3):
    print(f"  bank {h}: {relief_blocked(bank(h, 135), 50, 1.1, 150, 2.0)}")

print("T-HLOS-10 MBT x = 50 (2.4), MBT x = 100: sights 2.4, hull 1.6, bank at x = 75")
for h in (2.1, 1.9):
    print(f"  bank {h}: sights {relief_blocked(bank(h, 75), 50, 2.4, 100, 2.4)}, hull {relief_blocked(bank(h, 75), 50, 2.4, 100, 1.6)}")
