"""Blender-free parts of the asset hand-off: argument checks and the shared manifest (#479).

Kept apart from the modules that import `bpy` so these rules have unit tests (tools/art/test_pipeline.py).
"""
from __future__ import annotations

import contextlib
import errno
import hashlib
import json
import math
import os
import pathlib
import re
import shutil
import time

try:
    import msvcrt          # Windows
except ImportError:
    msvcrt = None
    import fcntl


AO_FLOOR = 0.35   # deep recesses went fully black under Unreal's lighting on top of the baked occlusion


def ao_floor(ao, floor: float = AO_FLOOR):
    """Hand-off ambient occlusion: 0..1 squeezed into floor..1, so nothing is baked fully dark. Works on a
    number or a numpy array. 1 stays 1 (open surfaces are untouched)."""
    if not 0.0 <= floor < 1.0:
        raise ValueError("floor must be in 0..1")
    return floor + (1.0 - floor) * ao


def check_id(text: str) -> str:
    """An asset id becomes a folder name: ASCII letters, digits and _ only."""
    if not re.fullmatch(r"[A-Za-z0-9_]+", text):
        raise SystemExit(f"--id {text!r}: ASCII letters, digits and _ only (it becomes a folder name)")
    return text


def parse_place(text: str):
    """'x,y,yaw_deg' in sim metres and degrees, or '' for no placement. Call it before anything is built."""
    if not text:
        return None
    parts = text.split(",")
    try:
        values = [float(v) for v in parts]
    except ValueError:
        values = []
    if len(parts) != 3 or len(values) != 3 or not all(math.isfinite(v) for v in values):
        raise SystemExit(f"--place {text!r}: want three finite numbers, x,y,yaw_deg")
    return {"x": values[0], "y": values[1], "yaw_deg": values[2]}


MAX_PLACES = 64   # one asset stood in more places than this is a mistake in the caller


def parse_places(text: str) -> list:
    """'x,y,yaw_deg;x,y,yaw_deg;...' -> a list of places (empty for ''). Each part follows parse_place; an empty
    part (a stray ;) is refused, and so are more than MAX_PLACES."""
    if not text:
        return []
    parts = text.split(";")
    if len(parts) > MAX_PLACES:
        raise SystemExit(f"--place: {len(parts)} places, at most {MAX_PLACES}")
    places = [parse_place(part) for part in parts]
    if any(p is None for p in places):
        raise SystemExit(f"--place {text!r}: an empty place between ;")
    return places


LOCK_WAIT_S = 60.0    # how long update_manifest waits for another writer
LOCK_POLL_S = 0.2
# What the lock call raises when another writer holds the lock: EACCES or EDEADLK from msvcrt.locking, EAGAIN
# (EWOULDBLOCK) or EACCES from fcntl.flock. Anything else is a real error and is not retried.
LOCK_BUSY = (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK, errno.EDEADLK)


@contextlib.contextmanager
def manifest_lock(root: pathlib.Path):
    """Holds <root>/manifest.json.lock for the length of the `with` block. The lock is the operating system's
    lock on the open file, not the file's existence: it goes when its holder ends, however it ends, so there is
    no stale lock to take over and nothing to race for. The file itself stays; it is empty and nothing reads it.
    Raises TimeoutError when another writer holds it for longer than LOCK_WAIT_S.

    Windows: msvcrt.locking locks one byte at offset 0, which Windows allows beyond the end of an empty file;
    LK_NBLCK does not wait. The ManifestLock tests were run on Windows 11 (Python 3.14, 2026-12-09): 4 of 4 pass."""
    with open(root / "manifest.json.lock", "a+b") as f:
        deadline = time.monotonic() + LOCK_WAIT_S
        while True:
            try:
                if msvcrt is not None:
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as e:
                if e.errno not in LOCK_BUSY:   # not "someone else holds it": say what it is, now
                    raise
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"{f.name} is held by another run") from None
                time.sleep(LOCK_POLL_S)
        try:
            yield
        finally:
            if msvcrt is not None:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)


def update_manifest(root: pathlib.Path, entry: dict) -> pathlib.Path:
    """Adds or replaces one asset in <root>/manifest.json. The Unreal importer reads this file, so it is
    written to a temp file and moved into place: a reader never sees it half written. Two kits that end
    together (kitbatch --jobs 2) take turns through manifest_lock, so neither entry is lost."""
    path = root / "manifest.json"
    with manifest_lock(root):
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"version": 1, "assets": []}
        data["assets"] = [a for a in data["assets"] if a.get("id") != entry["id"]] + [entry]
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=1, allow_nan=False), encoding="utf-8")
        os.replace(tmp, path)
    return path


PUBLISH_ID = r"[a-z][a-z0-9_]{0,63}"   # the importer's rule for an asset id (tools/unreal/street_manifest.py)


class PublishError(Exception):
    pass


def staged_entry(staging: pathlib.Path, asset_id: str) -> dict:
    """The manifest entry of a staged asset, after checking it is fit to publish: the id follows the importer's
    rule, the entry is in the staging manifest, every file its sha256 list names is in the asset's own folder
    and has that checksum, and the mesh, the LODs and every texture are in that list. Raises PublishError."""
    if not re.fullmatch(PUBLISH_ID, asset_id):
        raise PublishError(f"{asset_id!r}: an asset id is lower-case letters, digits and _ (a letter first)")
    path = staging / "manifest.json"
    try:
        assets = json.loads(path.read_text(encoding="utf-8"))["assets"]
        entry = next(a for a in assets if a.get("id") == asset_id)
        sums, named = entry["sha256"], [entry["mesh"], *entry.get("lods", []), *entry["textures"].values()]
    except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration) as e:
        raise PublishError(f"{asset_id}: no usable entry in {path} ({type(e).__name__})") from e
    if not isinstance(sums, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in sums.items()):
        raise PublishError(f"{asset_id}: sha256 is not a list of path -> digest")
    for relative in named:
        if relative not in sums:
            raise PublishError(f"{asset_id}: {relative!r} has no checksum")
    for relative, digest in sums.items():
        if not re.fullmatch(rf"{asset_id}/[A-Za-z0-9_]+\.[A-Za-z0-9]+", relative):
            raise PublishError(f"{asset_id}: {relative!r} is not a file in the asset's own folder")
        file = staging / relative
        if not file.is_file():
            raise PublishError(f"{asset_id}: {relative} is missing")
        if hashlib.sha256(file.read_bytes()).hexdigest() != digest:
            raise PublishError(f"{asset_id}: {relative} does not match its checksum (a half-written bake?)")
    try:   # here, before anything is copied: update_manifest would refuse it only after the folder swap
        json.dumps(entry, allow_nan=False)
    except ValueError as e:
        raise PublishError(f"{asset_id}: the entry cannot be written to a manifest ({e})") from e
    layers = entry.get("layers_manifest")
    if layers is not None and (layers != f"{asset_id}/{asset_id}.json" or not (staging / layers).is_file()):
        raise PublishError(f"{asset_id}: layers_manifest {layers!r} is not {asset_id}/{asset_id}.json, or is missing")
    return entry


def publish(staging: pathlib.Path, out: pathlib.Path, ids: list) -> list:
    """Copies staged assets into the shared folder the Unreal importer reads, and lists them in its manifest.

    Two stages. First every asset is checked (staged_entry); if one fails, nothing is copied or replaced. Then,
    asset by asset, the folder is copied beside its place, swapped in, and its manifest entry replaced. The second
    stage is not one transaction: if it stops part way (a full disk, a folder held open), the assets before the
    stop are published, the rest are not, and the PublishError names both. Returns the ids published."""
    if len(set(ids)) != len(ids):
        raise PublishError("an id is listed twice")
    entries = [staged_entry(staging, asset_id) for asset_id in ids]
    out.mkdir(parents=True, exist_ok=True)
    done = []
    for entry in entries:
        name = entry["id"]
        incoming, old, final = out / f"{name}.incoming", out / f"{name}.old", out / name
        try:
            for leftover in (incoming, old):
                if leftover.exists():
                    shutil.rmtree(leftover)
            shutil.copytree(staging / name, incoming)
            if final.exists():
                os.replace(final, old)
            os.replace(incoming, final)
            if old.exists():
                shutil.rmtree(old)
            update_manifest(out, entry)
        except (OSError, TimeoutError) as e:
            raise PublishError(f"stopped at {name} ({e}); published before it: {', '.join(done) or 'none'}; "
                               f"not published: {', '.join(x['id'] for x in entries[len(done):])}. {name}'s folder "
                               f"may already be the new one while its manifest entry is the old one: publish "
                               f"it again") from e
        done.append(name)
    return done
