"""In-memory comparisons of the same lit crop with the gun hidden, stock and worn."""
from math import isfinite, sqrt
from statistics import median

NEAR, FAR = 40, 150
DARK_LIMIT = .001
MAX_DARK_READS = 8


def check_frame(vertices):
    """Probe the deployed local frame in cm before assigning position-dependent wear."""
    for name, check in (
        ('receiver', lambda x, y, z: -13 < x < 15 and abs(y) < 3 and 35.4 < z < 35.6),
        ('lid', lambda x, y, z: -11.4 < x < 20 and -55.1 < y < -53 and 20 < z < 22),
        ('tin', lambda x, y, z: -10.3 < x < 18.7 and -42 < y < -24 and 21.15 < z < 21.25),
        ('belt', lambda x, y, z: 2 < x < 10 and -26 < y < -12 and 22 < z < 32),
    ):
        if not any(check(*v) for v in vertices):
            raise ValueError(f'Check deployed {name} in UE local centimetres')


def measure(width, empty, stock, worn):
    if (width < 2 or not empty or len(empty) % width or len(stock) != len(empty)
            or len(worn) != len(empty)):
        raise ValueError('Incomplete readback')
    if not all(isfinite(v) and v >= 0 for frame in (empty, stock, worn) for v in frame):
        raise ValueError('Invalid luminance')
    # The paired difference uses precisely the same support for both finishes.
    # Include unchanged parts of the gun. Background-only neighbours don't count.
    seen = {i for i, (a, b, c) in enumerate(zip(empty, stock, worn))
            if max(abs(a-b), abs(a-c)) > DARK_LIMIT}
    pairs = [(i, j) for i in seen for j in (i+1, i+width)
             if j in seen and (j == i+width or j % width)]
    changed = sum(abs(stock[i]-worn[i]) > DARK_LIMIT for i in seen)

    def rms(delta, count):
        return sqrt(sum(d*d for d in delta)/count) if count else 0.

    def contrast(frame):
        internal = rms((frame[i]-frame[j] for i, j in pairs), len(pairs))
        ground = rms((frame[i]-empty[i] for i in seen), len(seen))
        return internal, ground

    return len(seen), changed, contrast(stock), contrast(worn)


def summary(rows):
    """Count absolute gains. Only pairs with a nonzero baseline define a ratio."""
    if not rows or any(not seen or not changed for seen, changed, _, _ in rows):
        raise ValueError('Missing or unchanged gun in lit scene')
    stats = []
    for k in (0, 1):
        ratios = [new[k]/old[k] for _, _, old, new in rows if old[k] > 0.]
        wins = sum(new[k] > old[k] for _, _, old, new in rows)
        stats.append((min(ratios, default=None), median(ratios) if ratios else None, wins, len(rows)-len(ratios)))
    return stats


def require_contrast(rows, height):
    """A near view must pass both checks. At distance compare across headings."""
    if height not in (NEAR, FAR):
        raise ValueError(f'Unknown camera height {height}')
    stats = summary(rows)
    for _, middle, wins, _ in stats:
        if height == NEAR and wins != len(rows):
            raise ValueError('Expected both contrasts to improve in every near view')
        if height == FAR and (wins <= len(rows)//2 or (middle is not None and middle <= 1.)):
            raise ValueError('Check median and majority of distant views')
    return stats


def dark_sample(take):
    """Allow stale bright frames after a lighting change, but never accept sustained light."""
    last_bright = 0
    for frame in range(1, MAX_DARK_READS+1):
        pixels = take()
        if not pixels or any(not isfinite(v) or v < 0 for v in pixels):
            raise ValueError('Invalid dark control')
        if max(pixels) > DARK_LIMIT:
            last_bright = frame
        # Always discard the first two reads and require two consecutive dark frames after that.
        if frame-max(2, last_bright) >= 2:
            return pixels, last_bright
    raise ValueError('Residual light in dark control')
