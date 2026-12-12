#!/usr/bin/env python3
"""Fetch CC0 street props (glTF) and overcast HDR skies from Poly Haven for Contention's look-dev and UE slice.

Source: Poly Haven (https://polyhaven.com), all assets CC0 1.0. Files go into the folder given by the required
--out argument, OUTSIDE the repo and never into git (ADR-0009). manifest.json there records every asset's id,
type, source page, licence and files, so the provenance is auditable.

Downloads honour HTTPS_PROXY (use the home server's throttle proxy, see STATUS.md):
    set HTTPS_PROXY=http://127.0.0.1:3128
    python tools/assets/fetch_polyhaven.py --out D:/Contention/tools/cc0/polyhaven [--hdris 8] [--dry-run]

The API response and the downloads are untrusted input, handled like tools/assets/fetch_cc0.py:
- every request, and the final URL after redirects, must be on api.polyhaven.com or dl.polyhaven.org;
- responses are size-capped while reading; 4xx errors are not retried; non-JSON API answers count as empty;
- each file's MD5 must match the API's checksum;
- glTF include paths are checked: relative, no '..', no drive letters or backslashes;
- an asset is written to <id>.partial and renamed into place only when every file has been verified, so an
  interrupted run never leaves a half-installed asset;
- one failing asset or search is skipped and reported (exit code 1 at the end), never aborting the run; its manifest
  entry is dropped unless a complete copy is already on disk;
- asset ids (hard-coded or from the API) must match [A-Za-z0-9_]{1,80} before use in a URL or path.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import PurePosixPath

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # sibling helpers, also under python -I
from fetch_cc0 import as_size, load_manifest, save_manifest  # noqa: E402

API = "https://api.polyhaven.com"
ALLOWED_PREFIXES = ("https://api.polyhaven.com/", "https://dl.polyhaven.org/")
RES = "2k"
MAX_JSON_BYTES = 20 * 1024 * 1024
MAX_FILE_BYTES = 150 * 1024 * 1024
MAX_ASSET_BYTES = 400 * 1024 * 1024

# Street kit for a modern Eastern-European town at war. Ids that no longer exist are reported and skipped.
MODELS = [
    "concrete_road_barrier", "concrete_road_barrier_02", "covered_car", "modular_urban_apartments_facade",
    "modular_electricity_poles", "modular_electric_cables", "street_lamp_01", "street_lamp_02",
    "water_manhole_cover", "old_tyre", "rusted_wheel_rim_01", "rusted_wheel_rim_02", "metal_trash_can",
    "modular_chainlink_fence", "modular_fire_escape", "modular_metal_gutter", "utility_box_01", "utility_box_02",
    "power_box_01", "exterior_aircon_unit", "Barrel_01", "Barrel_02", "barrel_03", "cardboard_box_01",
    "plastic_crate_03", "rollershutter_door", "rollershutter_window_01", "modular_street_seating",
    "fire_hydrant", "security_light", "propane_tank", "ammo_box", "old_gas_mask", "portable_generator",
]


def check_url(url: str) -> None:
    if not url.startswith(ALLOWED_PREFIXES):
        raise RuntimeError(f"refusing URL outside {ALLOWED_PREFIXES}: {url}")


def fetch(url: str, cap: int) -> bytes:
    """GET with an allowlisted host (also after redirects), a byte cap, and retries for network errors and
    5xx only."""
    check_url(url)
    req = urllib.request.Request(url, headers={"User-Agent": "contention-asset-fetch/1.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                check_url(r.geturl())
                data = r.read(cap + 1)
                if len(data) > cap:
                    raise RuntimeError(f"response larger than {cap} bytes: {url}")
                return data
        except urllib.error.HTTPError as e:
            if 400 <= e.code < 500:
                raise RuntimeError(f"HTTP {e.code} for {url}") from e
            err: Exception = e
        except OSError as e:
            err = e
        print(f"  retry {attempt + 1}: {err}", flush=True)
        time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"download failed: {url}")


def get_json(url: str) -> dict:
    try:
        doc = json.loads(fetch(url, MAX_JSON_BYTES))
    except (json.JSONDecodeError, UnicodeDecodeError):
        print(f"warning: non-JSON response from {url}", flush=True)
        return {}
    return doc if isinstance(doc, dict) else {}


def safe_rel(path: object) -> str:
    """A file path from the API, accepted only if it is a plain relative POSIX path inside the asset folder."""
    if not isinstance(path, str) or not path or "\\" in path or ":" in path or "\x00" in path:
        raise RuntimeError(f"unsafe file path from API: {path!r}")
    # check the raw segments: PurePosixPath would silently normalise "a//b" and "./a"
    if path.startswith("/") or any(part in ("", ".", "..") for part in path.split("/")):
        raise RuntimeError(f"unsafe file path from API: {path!r}")
    return path


def entry(rel: object, node: object) -> dict:
    """One file to download: {rel, url, md5, size}. Raises RuntimeError on anything malformed."""
    if not isinstance(node, dict):
        raise RuntimeError("malformed file entry")
    url, md5 = node.get("url"), node.get("md5")
    if not isinstance(url, str) or not isinstance(md5, str) or len(md5) != 32:
        raise RuntimeError("file entry without url or md5")
    check_url(url)
    return {"rel": safe_rel(rel), "url": url, "md5": md5.lower(), "size": as_size(node.get("size"))}


def dig(doc: object, *keys: str) -> object:
    for k in keys:
        doc = doc.get(k) if isinstance(doc, dict) else None
    return doc


def plan_model(aid: str, files: dict) -> list[dict]:
    main = dig(files, "gltf", RES, "gltf")
    if not isinstance(main, dict):
        raise RuntimeError(f"{aid}: no {RES} glTF")
    out = [entry(f"{aid}.gltf", main)]
    include = main.get("include") or {}
    if not isinstance(include, dict):
        raise RuntimeError(f"{aid}: malformed include list")
    out += [entry(rel, node) for rel, node in include.items()]
    return out


def plan_hdri(aid: str, files: dict) -> list[dict]:
    node = dig(files, "hdri", RES, "hdr")
    if not isinstance(node, dict):
        raise RuntimeError(f"{aid}: no {RES} HDR")
    return [entry(f"{aid}_{RES}.hdr", node)]


def install(entries: list[dict], dest: pathlib.Path, get=None) -> None:
    """Download every file into <dest>.partial, verify each MD5, then rename into place."""
    get = get or (lambda url: fetch(url, MAX_FILE_BYTES))
    tmp = dest.with_name(dest.name + ".partial")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    try:
        total = 0
        for e in entries:
            data = get(e["url"])
            total += len(data)
            if total > MAX_ASSET_BYTES:
                raise RuntimeError("asset larger than the size cap")
            if hashlib.md5(data, usedforsecurity=False).hexdigest() != e["md5"]:
                raise RuntimeError(f"checksum mismatch: {e['rel']}")
            target = tmp.joinpath(*PurePosixPath(e["rel"]).parts)
            if tmp.resolve() not in target.resolve().parents:  # belt and braces after safe_rel
                raise RuntimeError(f"unsafe path: {e['rel']}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        os.replace(tmp, dest)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


ID_RE = re.compile(r"[A-Za-z0-9_]{1,80}")


def valid_id(aid: object) -> bool:
    """Asset ids become URL path segments and folder names: letters, digits and underscores only."""
    return isinstance(aid, str) and ID_RE.fullmatch(aid) is not None


def installed(dest: pathlib.Path) -> bool:
    """Only a folder holding at least one file counts (install() renames only complete, verified sets)."""
    return dest.is_dir() and any(p.is_file() for p in dest.rglob("*"))


def asset_dir(out: pathlib.Path, kind: str, aid: str) -> pathlib.Path:
    return out / ("hdri" if kind == "hdri" else "models") / aid


def pick_hdris(n: int) -> list[str]:
    """The n most-downloaded overcast skies (dull, diffuse light suits the war-torn town)."""
    found = get_json(f"{API}/assets?t=hdris&c=overcast")
    ranked = sorted(((as_size(v.get("download_count")), k) for k, v in found.items()
                     if isinstance(v, dict) and valid_id(k)), reverse=True)
    return [k for _, k in ranked[:n]]


def non_negative(v: str) -> int:
    n = int(v)
    if n < 0:
        raise argparse.ArgumentTypeError("must be 0 or more")
    return n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="folder outside the repo, e.g. D:/Contention/tools/cc0/polyhaven")
    ap.add_argument("--hdris", type=non_negative, default=8)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "manifest.json"
    manifest = load_manifest(manifest_path)

    def drop(aid: str, kind: str) -> None:
        """Forget a failed asset unless a complete copy is already on disk (its provenance is still true)."""
        if a.dry_run or installed(asset_dir(out, kind, aid)):
            return
        if manifest.pop(aid, None) is not None:
            save_manifest(manifest_path, manifest)

    failed: list[str] = []
    wanted: list[tuple[str, str]] = [("model", m) for m in MODELS]
    try:
        wanted += [("hdri", h) for h in pick_hdris(a.hdris)]
    except (OSError, RuntimeError) as e:
        print(f"  HDRI search skipped: {e}", flush=True)
        failed.append("search:hdris")

    plan: list[tuple[str, str, list[dict]]] = []
    for kind, aid in wanted:
        if not valid_id(aid):
            print(f"  invalid asset id skipped: {aid!r}", flush=True)
            failed.append(repr(aid))
            continue
        try:
            files = get_json(f"{API}/files/{aid}")
            plan.append((kind, aid, plan_model(aid, files) if kind == "model" else plan_hdri(aid, files)))
        except (OSError, RuntimeError) as e:
            print(f"  {aid} skipped: {e}", flush=True)
            failed.append(aid)
            drop(aid, kind)
    total = sum(e["size"] for _, _, es in plan for e in es)
    print(f"{len(plan)} assets, {total / 1e6:.0f} MB", flush=True)
    if a.dry_run:
        for kind, aid, es in plan:
            print(f"  {kind:<5} {aid:<34} {sum(e['size'] for e in es) / 1e6:6.1f} MB")
        return 1 if failed else 0

    for i, (kind, aid, es) in enumerate(plan, 1):
        dest = asset_dir(out, kind, aid)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if installed(dest):
            print(f"[{i}/{len(plan)}] {aid} already present", flush=True)
        else:
            print(f"[{i}/{len(plan)}] {aid} ({sum(e['size'] for e in es) / 1e6:.0f} MB)", flush=True)
            try:
                if dest.is_symlink() or (dest.exists() and not dest.is_dir()):
                    raise RuntimeError(f"{dest} is a link or file, not an asset folder; remove it by hand")
                if dest.is_dir():
                    shutil.rmtree(dest)  # holds no files (installed() was false), so nothing is lost
                install(es, dest)
            except (OSError, RuntimeError) as e:
                print(f"  skipped {aid}: {e}", flush=True)
                failed.append(aid)
                drop(aid, kind)
                continue
        manifest[aid] = {"type": kind, "source": f"https://polyhaven.com/a/{aid}", "licence": "CC0-1.0",
                         "files": [e["rel"] for e in es]}
        save_manifest(manifest_path, manifest)
    if failed:
        print(f"done; {len(failed)} skipped: {', '.join(failed)}", flush=True)
        return 1
    print("done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
