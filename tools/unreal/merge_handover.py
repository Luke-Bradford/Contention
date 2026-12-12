"""Merge two art hand-overs into one folder the street importer can read (#628).

Codex run 12-civ delivered the civilian fleet (D:/Contention/work/assets-r12-civ) and run 12-civ-b drop-in replacements with the
same asset ids (D:/Contention/work/assets-r12-civ-b). import_street_assets.py reads one manifest in one folder (every path
inside it, street_manifest.py), so the two are merged first:

  python tools/unreal/merge_handover.py --out D:/Contention/work/628/civ  D:/Contention/work/assets-r12-civ/manifest_fragment.json
         D:/Contention/work/assets-r12-civ-b/manifest_fragment.json

Later manifests win by asset id (a replacement keeps its place in the list); an id that appears twice in one manifest is
an error. The files are hard-linked into --out under their manifest paths (copied when the folders are on different
drives), so a 2.5 GiB hand-over costs no disk. Two assets that keep different files under one relative path are an error,
unless the later one replaced every asset that used it. Nothing is written until every manifest has been read and every
file found; --out is replaced as a whole only when it was made by this tool (it holds MERGED.txt).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys

MARKER = "MERGED.txt"
ID = re.compile(r"[a-z][a-z0-9_]{0,63}")


class MergeError(Exception):
    pass


def _paths(asset):
    """Every relative file path an asset entry names: mesh, lods, textures, layers manifest."""
    out = [asset["mesh"], *asset.get("lods", []), *asset.get("textures", {}).values()]
    if asset.get("layers_manifest"):
        out.append(asset["layers_manifest"])
    return out


def _digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def same_file(a, b):
    """True when two files hold the same bytes (sizes first, so a mismatch costs no read)."""
    if os.path.getsize(a) != os.path.getsize(b):
        return False
    return os.path.samefile(a, b) or _digest(a) == _digest(b)


def plan(manifests):
    """manifests: [(folder, parsed json)] in order. Returns (assets, files): assets the merged list (dicts as given),
    files {relative path: absolute source}. Raises MergeError."""
    order = []   # asset ids in first-seen order
    chosen = {}  # id -> (folder, asset)
    for folder, data in manifests:
        if data.get("version") != 1 or not isinstance(data.get("assets"), list):
            raise MergeError(f"{folder}: expected a version 1 manifest with an assets list")
        seen = set()
        for asset in data["assets"]:
            asset_id = asset.get("id") if isinstance(asset, dict) else None
            if not isinstance(asset_id, str) or not ID.fullmatch(asset_id):
                raise MergeError(f"{folder}: bad asset id {asset_id!r}")
            if asset_id in seen:
                raise MergeError(f"{folder}: asset id {asset_id!r} appears twice")
            seen.add(asset_id)
            if asset_id not in chosen:
                order.append(asset_id)
            chosen[asset_id] = (folder, asset)
    files = {}
    for asset_id in order:
        folder, asset = chosen[asset_id]
        for rel in _paths(asset):
            if not isinstance(rel, str) or "\\" in rel or rel.startswith("/") or ".." in rel.split("/") or ":" in rel:
                raise MergeError(f"asset {asset_id}: bad path {rel!r}")
            source = os.path.join(folder, rel)
            if not os.path.isfile(source):
                raise MergeError(f"asset {asset_id}: {rel} is missing ({source})")
            if rel in files and not same_file(files[rel], source):
                raise MergeError(f"asset {asset_id}: {rel} differs from the file another asset keeps at that path "
                                 f"({files[rel]} and {source})")
            files.setdefault(rel, source)
    return [chosen[i][1] for i in order], files


def write(out, assets, files):
    """Replace folder out with the merged hand-over. The old folder goes only if it has the marker (or is absent)."""
    if os.path.exists(out) and not os.path.isfile(os.path.join(out, MARKER)):
        raise MergeError(f"{out} exists and was not made by this tool (no {MARKER}): not touching it")
    stage = out.rstrip("/\\") + ".new"
    if os.path.exists(stage):
        shutil.rmtree(stage)
    os.makedirs(stage)
    try:
        for rel, source in files.items():
            dest = os.path.join(stage, *rel.split("/"))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            try:
                os.link(source, dest)
            except OSError:
                shutil.copyfile(source, dest)
        with open(os.path.join(stage, "manifest.json"), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "assets": assets}, f, indent=1)
        with open(os.path.join(stage, MARKER), "w", encoding="utf-8") as f:
            f.write("made by tools/unreal/merge_handover.py\n")
        if os.path.exists(out):
            shutil.rmtree(out)
        os.replace(stage, out)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True)
    parser.add_argument("manifests", nargs="+")
    args = parser.parse_args(argv)
    loaded = []
    for path in args.manifests:
        with open(path, encoding="utf-8") as f:
            loaded.append((os.path.dirname(os.path.abspath(path)), json.load(f)))
    try:
        assets, files = plan(loaded)
        write(args.out, assets, files)
    except MergeError as e:
        print(f"merge_handover: {e}", file=sys.stderr)
        return 1
    print(f"merged {len(assets)} assets, {len(files)} files into {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
