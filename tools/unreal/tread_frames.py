"""Summarise the CSV profiles of run_tread_shots.ps1 -Set profile (#1279).

Usage: python tools/unreal/tread_frames.py <baseline.csv> <other.csv> ...

For each file: the frame count, mean, p95 and worst FrameTime, and the thread and GPU means, then the same split into the frames
that observed a sim tick (ContentionTread/Observed), the rest, and the slowest 5 %. For every file after the first: the columns
whose mean rose most against the first file, over all frames and over each file's own slowest 5 %. The profiler writes one row
per frame; text columns (EVENTS) count as 0, and a short frame row is padded with 0 so every column has one value per frame. The
frames end at the header row the profiler repeats after them (or at its [HasHeaderRowAtEnd] metadata row).
"""
import csv
import statistics
import sys

THREADS = ("GameThreadTime", "RenderThreadTime", "RHIThreadTime", "GPUTime", "ContentionTread/GameThread/Update")


def number(text):
    try:
        return float(text)
    except ValueError:
        return 0.0


def load(path):
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        rows = list(csv.reader(f))
    head = rows[0]
    frames = []
    for row in rows[1:]:
        if row == head or (row and row[0].startswith("[")):
            break  # the profiler repeats the header after the last frame, then writes its [metadata] row
        if not row:
            continue
        # Every frame gets every column (a short row is padded with 0, a long one cut), so all columns stay frame-aligned.
        values = [number(x) for x in row[:len(head)]]
        frames.append(values + [0.0] * (len(head) - len(values)))
    return {name: [r[i] for r in frames] for i, name in enumerate(head)}


def p95(values):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))] if ordered else 0.0


def mean_of(values, index):
    return statistics.mean(values[i] for i in index)


def summary(name, cols):
    frame = cols["FrameTime"]
    observed = cols.get("ContentionTread/Observed", [0.0] * len(frame))
    upload = cols.get("ContentionTread/UploadKB", [0.0] * len(frame))
    slow = p95(frame)
    keys = [k for k in THREADS if k in cols]
    print(f"{name}: {len(frame)} frames, mean {statistics.mean(frame):.2f} ms, p95 {slow:.2f}, worst {max(frame):.2f}; "
          + ", ".join(f"{k} {statistics.mean(cols[k]):.2f}" for k in keys))
    groups = (("tick", [o > 0 for o in observed]), ("no tick", [o == 0 for o in observed]), ("slow 5%", [f >= slow for f in frame]))
    for label, chosen in groups:
        index = [i for i, c in enumerate(chosen) if c]
        if index:
            print(f"   {label:8s} n={len(index):4d} frame {mean_of(frame, index):6.2f} "
                  + " ".join(f"{k.split('/')[-1]} {mean_of(cols[k], index):6.2f}" for k in keys)
                  + f" uploadKB {mean_of(upload, index):6.1f} ticks {100 * mean_of([1.0 if o else 0.0 for o in observed], index):3.0f}%")


def rise(base, other, slow_only, top=15):
    def pick(cols, name):
        values = cols[name]
        if not slow_only:
            return values
        limit = p95(cols["FrameTime"])
        return [v for v, f in zip(values, cols["FrameTime"]) if f >= limit]

    out = []
    for name in other:
        if name in base and name != "EVENTS":
            a, b = pick(base, name), pick(other, name)
            if a and b:
                out.append((statistics.mean(b) - statistics.mean(a), name, statistics.mean(a), statistics.mean(b)))
    out.sort(reverse=True)
    for delta, name, a, b in out[:top]:
        print(f"   {delta:+10.3f}  {name}  ({a:.3f} -> {b:.3f})")


def main(paths):
    if not paths:
        print(__doc__)
        return 1
    loaded = [(p, load(p)) for p in paths]
    for path, cols in loaded:
        summary(path, cols)
    base_path, base = loaded[0]
    for path, cols in loaded[1:]:
        print(f"== mean rise, {path} against {base_path}")
        rise(base, cols, slow_only=False)
        print(f"== slowest 5 % rise, {path} against {base_path}")
        rise(base, cols, slow_only=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
