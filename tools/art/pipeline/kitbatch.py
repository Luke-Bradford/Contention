"""Builds a list of kit assets into a staging folder, then publishes the good ones to the shared asset folder.

    python tools/art/pipeline/kitbatch.py tools/art/pipeline/street_props.json --staging D:/Contention/work/541/staging
        [--preview D:/Contention/work/541/v1] [--only barrier_a --only yard_wall_b] [--no-bake] [--jobs 2]
        [--publish D:/Contention/work/462-assets]

The batch file is the record of what stands on the street: each asset's kit, its arguments and its places.

  {"mask_size": 2048,
   "assets": [{"id": "barrier_a",                    lower-case letters, digits and _ (the importer's rule)
               "kit": "street_props_kit.py",         a *_kit.py beside this file
               "args": ["--kind", "barrier"],        passed to the kit; the arguments in OWN_ARGS belong to this tool
               "mask_size": 1024,                    optional: this asset's own mask and texture size
               "place": [[0.6, 33.0, 2.0]]}]}        x, y, yaw_deg in sim metres and degrees; may be empty

Every asset of the file is checked before the first Blender starts. Blender runs on the CPU at below-normal
priority, --jobs at a time. --publish copies the assets built in this run into the shared folder: all of them are
checked first (every file there, every checksum right), and only then is anything replaced (handoff.publish).
This file needs no Blender to import, so its checks have tests.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import math
import os
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import handoff  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
KIT_PATTERN = r"[a-z0-9_]+_kit\.py"
ARG_PATTERN = r"-{0,2}[A-Za-z0-9_.]+(-[A-Za-z0-9_.]+)*"   # a flag, a word or a number: never a path, never --flag=value
OWN_ARGS = ("--id", "--out", "--place", "--preview", "--mask-size", "--no-bake", "--cc0", "--hdri")
MASK_SIZES = (1024, 2048, 4096, 8192)
DEFAULT_BLENDER = "D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe"


class BatchError(Exception):
    pass


def load(path: pathlib.Path, kit_dir: pathlib.Path = HERE) -> dict:
    """The checked batch file: {"mask_size", "assets": [{"id", "kit", "args", "place"}]}. Raises BatchError
    naming the first thing wrong."""
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise BatchError(f"cannot read {path}: {e}") from e
    if not isinstance(data, dict) or not isinstance(data.get("assets"), list) or not data["assets"]:
        raise BatchError(f"{path}: expected an object with a non-empty assets list")
    mask = data.get("mask_size", 2048)
    if isinstance(mask, bool) or mask not in MASK_SIZES:
        raise BatchError(f"{path}: mask_size must be one of {MASK_SIZES}")
    out, seen = [], set()
    for n, raw in enumerate(data["assets"]):
        if not isinstance(raw, dict):
            raise BatchError(f"assets[{n}]: expected an object")
        asset_id = raw.get("id")
        if not isinstance(asset_id, str) or not re.fullmatch(handoff.PUBLISH_ID, asset_id):
            raise BatchError(f"assets[{n}].id: expected lower-case letters, digits and _ (a letter first), "
                             f"got {asset_id!r}")
        if asset_id in seen:
            raise BatchError(f"asset id {asset_id!r} appears twice")
        seen.add(asset_id)
        kit = raw.get("kit")
        if not isinstance(kit, str) or not re.fullmatch(KIT_PATTERN, kit) or not (kit_dir / kit).is_file():
            raise BatchError(f"asset {asset_id}: kit {kit!r} is not a *_kit.py in {kit_dir}")
        args = raw.get("args", [])
        if not isinstance(args, list) or not all(isinstance(v, str) and re.fullmatch(ARG_PATTERN, v) for v in args):
            raise BatchError(f"asset {asset_id}: args must be a list of flags, words and numbers")
        for v in args:
            if re.fullmatch(r"-[A-Za-z].*", v):   # no kit has short options; a number may start with one dash
                raise BatchError(f"asset {asset_id}: {v!r}: short options are not used, write the long flag")
            # argparse would take any unambiguous prefix of a flag: refuse those too
            if v.startswith("--") and any(own.startswith(v) for own in OWN_ARGS):
                raise BatchError(f"asset {asset_id}: {v!r} is (or abbreviates) an argument kitbatch sets itself")
        place = raw.get("place", [])
        if not isinstance(place, list) or len(place) > handoff.MAX_PLACES:
            raise BatchError(f"asset {asset_id}: place must be a list of at most {handoff.MAX_PLACES} places")
        for p in place:
            if (not isinstance(p, list) or len(p) != 3
                    or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
                               for v in p)):
                raise BatchError(f"asset {asset_id}: place {p!r}: want [x, y, yaw_deg], three finite numbers")
        own_mask = raw.get("mask_size", mask)
        if isinstance(own_mask, bool) or own_mask not in MASK_SIZES:
            raise BatchError(f"asset {asset_id}: mask_size must be one of {MASK_SIZES}")
        out.append({"id": asset_id, "kit": kit, "args": list(args), "mask_size": own_mask,
                    "place": [[float(v) for v in p] for p in place]})
    return {"mask_size": mask, "assets": out}


def command(blender: str, asset: dict, staging: pathlib.Path, preview, no_bake: bool,
            kit_dir: pathlib.Path = HERE) -> list:
    """The Blender command line for one asset (a list: nothing goes through a shell)."""
    cmd = [blender, "-b", "--python-exit-code", "1", "-P", str(kit_dir / asset["kit"]), "--", "--id", asset["id"], "--out", str(staging),
           "--mask-size", str(asset["mask_size"]), *asset["args"]]
    if asset["place"]:
        cmd.append("--place=" + ";".join(",".join(repr(v) for v in p) for p in asset["place"]))
    if preview:
        cmd += ["--preview", str(preview)]
    if no_bake:
        cmd.append("--no-bake")
    return cmd


def run_one(cmd: list, log: pathlib.Path) -> int:
    low = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)   # Windows; elsewhere start kitbatch under nice
    with open(log, "w", encoding="utf-8", errors="replace") as out:
        return subprocess.run(cmd, stdout=out, stderr=subprocess.STDOUT, creationflags=low).returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("batch", type=pathlib.Path)
    ap.add_argument("--staging", type=pathlib.Path, required=True)
    ap.add_argument("--preview", type=pathlib.Path)
    ap.add_argument("--only", action="append", default=[], help="build only this id (repeatable)")
    ap.add_argument("--no-bake", action="store_true")
    ap.add_argument("--jobs", type=int, default=2, choices=(1, 2, 3, 4))
    ap.add_argument("--publish", type=pathlib.Path, help="after a good run, copy the built assets here")
    ap.add_argument("--blender", default=os.environ.get("CONTENTION_BLENDER", DEFAULT_BLENDER))
    a = ap.parse_args()
    try:
        batch = load(a.batch)
    except BatchError as e:
        raise SystemExit(f"kitbatch: {e}")
    known = {asset["id"] for asset in batch["assets"]}
    for name in a.only:
        if name not in known:
            raise SystemExit(f"kitbatch: --only {name!r} is not in {a.batch}")
    if a.publish and a.no_bake:
        raise SystemExit("kitbatch: --no-bake builds nothing to publish")
    if not pathlib.Path(a.blender).is_file():
        raise SystemExit(f"kitbatch: no Blender at {a.blender} (set CONTENTION_BLENDER or --blender)")
    todo = [asset for asset in batch["assets"] if not a.only or asset["id"] in a.only]
    a.staging.mkdir(parents=True, exist_ok=True)
    logs = a.staging / "logs"
    logs.mkdir(exist_ok=True)

    def job(asset):
        cmd = command(a.blender, asset, a.staging, a.preview, a.no_bake)
        return asset["id"], run_one(cmd, logs / f"{asset['id']}.log")
    failed = []
    # Each Blender adds its entry to the staging manifest as it ends, under handoff's lock, so two that end
    # together both land.
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for asset_id, code in pool.map(job, todo):
            print(f"{asset_id}: ok" if code == 0 else f"{asset_id}: FAILED ({code}), see {logs / (asset_id + '.log')}",
                  flush=True)
            if code != 0:
                failed.append(asset_id)
    if failed:
        raise SystemExit(f"kitbatch: {len(failed)} failed: {', '.join(failed)}. Nothing was published.")
    if a.publish:
        try:
            done = handoff.publish(a.staging, a.publish, [asset["id"] for asset in todo])
        except handoff.PublishError as e:
            raise SystemExit(f"kitbatch: not published: {e}")
        print(f"published {len(done)} to {a.publish}: {', '.join(done)}")


if __name__ == "__main__":
    main()
