"""Check the matched ten-second clips and their residual road marks."""

import json
from pathlib import Path
import sys
import numpy as np

import deck_review as review
from deck_fire import HEIGHTS
from runoff import verify
from runoff_stage import COUNT, SECONDS, VARIANTS

FILES = {f"{take}{h}.mp4" for h in HEIGHTS for take in VARIANTS} | {review.COVER}


def compare(h, dry, spill):
    # These crops are only for the two fixed Vale views at 640 by 360.
    y, x, r = {40: (217, 316, 14), 150: (191, 319, 5)}[h]
    road = np.s_[:, y - r : y + r, x - r : x + r]
    delta = abs(dry[road] - spill[road])
    still = abs(dry[:, :, :142] - spill[:, :, :142]).mean()
    lead, hot, cold = [part.mean() for part in (delta[:10], delta[56:108], delta[-8:])]
    if not (still < 1 and lead < 1 and hot > 12 and 4 < cold < hot):
        raise ValueError(f"Unmatched spill {h}: {still} {lead} {hot} {cold}")
    for frames in dry, spill:
        body = frames[:, 180 - 2 * r : 180, 320 - r : 320 + r]
        if (
            body[:80].mean() - body[-8:].mean() < 30
            or abs(np.diff(body[:98], axis=0)).mean() < 1
            or abs(np.diff(frames[road][-8:], axis=0)).mean() > 1
        ):
            raise ValueError(f"Check fire motion and cooling at {h}")
    print(
        h,
        "road difference at start, fire, end",
        *[round(float(n), 2) for n in (lead, hot, cold)],
    )


def evidence(root, ff):
    verify(root)
    pins = review.read_media(root / "light", FILES)
    for h in HEIGHTS:
        compare(
            h,
            *(
                review.inspect(root, take + str(h), ff, COUNT, SECONDS)
                for take in VARIANTS
            ),
        )
    review.check_cover(root)
    return pins


if __name__ == "__main__":
    if sys.argv[1:2] == ["read-media"]:
        (folder,) = sys.argv[2:]
        print(json.dumps(review.read_media(Path(folder), FILES)))
        sys.exit(0)
    command, folder, ff = sys.argv[1:]
    root = Path(folder).resolve(strict=True)
    if command == "cover":
        review.cover(root, ff, "spill40.mp4", "2.77")
    elif command in ("verify", "publish"):
        review.release(
            root,
            ff,
            command == "publish",
            evidence_fn=evidence,
            files=FILES,
            collection="Runoff",
            module="runoff_review",
            link="runoff.html",
        )
    else:
        raise ValueError(command)
