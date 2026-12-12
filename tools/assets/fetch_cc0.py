#!/usr/bin/env python3
"""Fetch the CC0 photoscanned material set for Contention's look-dev and UE slice (#39).

Source: ambientCG (https://ambientcg.com), all assets CC0 1.0. Assets go into the folder given by the required
--out argument, OUTSIDE the repo and never into git (ADR-0009). A manifest.json there records every asset
id, source URL and licence so the provenance is auditable.

Downloads honour HTTPS_PROXY (use the home server's throttle proxy, see STATUS.md):
    set HTTPS_PROXY=http://127.0.0.1:3128
    python -I tools/assets/fetch_cc0.py --out D:/Contention/tools/cc0/ambientcg

The API response and the archives are untrusted input:
- every request, and the final URL after redirects, must be on https://ambientcg.com/;
- API responses and archives are size-capped while reading; 4xx errors are not retried;
- API fields are read defensively (bad entries are skipped, never crash the run);
- extraction streams each member and counts the bytes actually written (zip-bomb guard), refuses absolute
  paths, '..' escapes and links, and goes to a temporary folder renamed into place only on success, so an
  interrupted run never leaves a half-extracted asset that a re-run would treat as done;
- the manifest is written atomically (temp file + replace); a corrupt manifest is reported and rebuilt.

Re-running skips assets whose folder exists and is non-empty (only complete extractions are ever renamed into place).
An asset that fails (bad archive, path collision, network) is skipped and reported; the exit code is then 1.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import pathlib
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

API = "https://ambientcg.com/api/v2/full_json"
ALLOWED_PREFIX = "https://ambientcg.com/"

# (search term, how many) chosen for a modern Eastern-European town in a war: streets, walls, roofs, ground.
SHOPPING_LIST = [
    ("asphalt", 5),
    ("road", 2),
    ("concrete", 5),
    ("plaster", 4),
    ("bricks", 4),
    ("roofing tiles", 3),
    ("metal plates", 2),
    ("paving stones", 3),
    ("ground", 4),
    ("gravel", 2),
    ("mud", 2),
    ("grass", 3),
    ("leaves", 1),
    ("rock", 2),
    ("wood", 2),
    ("rust", 1),
    ("painted metal", 1),
    ("tiles", 1),
]
ATTRIBUTE = "2K-JPG"
MAX_JSON_BYTES = 20 * 1024 * 1024        # an API page is ~100 KB
MAX_ZIP_BYTES = 200 * 1024 * 1024        # a 2K material is ~10-40 MB; refuse anything far larger
MAX_UNPACKED_BYTES = 600 * 1024 * 1024   # zip-bomb guard, counted on bytes actually written
CHUNK = 1024 * 1024


def check_url(url: str) -> None:
    if not url.startswith(ALLOWED_PREFIX):
        raise RuntimeError(f"refusing URL outside {ALLOWED_PREFIX}: {url}")


def fetch(url: str, cap: int) -> bytes:
    """GET with an allowlisted host (also after redirects), a byte cap, and retries for network errors and
    5xx only (a 4xx will not get better by retrying)."""
    check_url(url)
    req = urllib.request.Request(url, headers={"User-Agent": "contention-asset-fetch/1.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                check_url(r.geturl())  # a redirect must not leave the allowlisted host
                data = r.read(cap + 1)
                if len(data) > cap:
                    raise RuntimeError(f"response larger than {cap} bytes: {url}")
                return data
        except urllib.error.HTTPError as e:
            if 400 <= e.code < 500:
                raise RuntimeError(f"HTTP {e.code} for {url}") from e
            err: Exception = e
        except OSError as e:  # flaky line: back off and retry
            err = e
        print(f"  retry {attempt + 1}: {err}", flush=True)
        time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"download failed: {url}")


def get_json(url: str) -> dict:
    """Parse an API response; anything that is not a JSON object counts as an empty result."""
    try:
        doc = json.loads(fetch(url, MAX_JSON_BYTES))
    except (json.JSONDecodeError, UnicodeDecodeError):
        print(f"warning: non-JSON response from {url}", flush=True)
        return {}
    return doc if isinstance(doc, dict) else {}


def get_bytes(url: str) -> bytes:
    return fetch(url, MAX_ZIP_BYTES)


def as_size(v: object) -> int:
    if isinstance(v, bool):  # bool is an int subclass; True is not a size
        return 0
    try:
        return max(0, int(v))  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):  # OverflowError: JSON 1e999 parses as inf
        return 0


def pick(term: str, n: int, taken: set[str]) -> list[dict]:
    q = urllib.parse.urlencode({"type": "Material", "q": term, "limit": 40, "sort": "Popular",
                                "include": "downloadData,tagData"})
    found = get_json(f"{API}?{q}").get("foundAssets", [])
    out = []
    for a in found if isinstance(found, list) else []:
        if not isinstance(a, dict):
            continue
        aid = a.get("assetId")
        if not isinstance(aid, str) or not aid.isalnum() or aid in taken:  # id becomes a folder name
            continue
        node: object = a
        for key in ("downloadFolders", "default", "downloadFiletypeCategories", "zip"):
            node = node.get(key) if isinstance(node, dict) else None
        dls = node.get("downloads") if isinstance(node, dict) else None
        dl = next((d for d in dls if isinstance(d, dict) and d.get("attribute") == ATTRIBUTE), None) \
            if isinstance(dls, list) else None
        url = dl.get("fullDownloadPath") if dl else None
        if isinstance(url, str) and url.startswith(ALLOWED_PREFIX):
            tags = a.get("tags")
            out.append({"id": aid, "term": term, "url": url, "size": as_size(dl.get("size")),
                        "tags": [x for x in tags if isinstance(x, str)] if isinstance(tags, list) else []})
            taken.add(aid)
        if len(out) == n:
            break
    return out


def safe_extract(z: zipfile.ZipFile, dest: pathlib.Path) -> None:
    """Extract an untrusted archive into an empty `dest`: no absolute paths, no '..' escapes, no links, and at
    most MAX_UNPACKED_BYTES actually written (headers can lie about sizes)."""
    root = dest.resolve()
    written = 0
    for m in z.infolist():
        target = (dest / m.filename).resolve()
        if root not in target.parents and target != root:  # zip-slip guard
            raise RuntimeError(f"unsafe path in archive: {m.filename}")
        if (m.external_attr >> 16) & 0o170000 == 0o120000:  # unix symlink entry
            raise RuntimeError(f"link in archive: {m.filename}")
        if m.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with z.open(m) as src, open(target, "wb") as dst:
            while chunk := src.read(CHUNK):
                written += len(chunk)
                if written > MAX_UNPACKED_BYTES:
                    raise RuntimeError("archive expands beyond the size cap")
                dst.write(chunk)


def install(data: bytes, dest: pathlib.Path) -> None:
    """Extract into a temporary sibling folder and rename it into place only when complete."""
    tmp = dest.with_name(dest.name + ".partial")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            safe_extract(z, tmp)
        os.replace(tmp, dest)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


def is_installed(dest: pathlib.Path) -> bool:
    """Only a non-empty folder counts as installed (install() renames complete extractions into place; an empty
    folder made by hand or by another tool does not count)."""
    return dest.is_dir() and any(dest.iterdir())


def load_manifest(path: pathlib.Path) -> dict:
    if not path.exists():
        return {}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        return doc if isinstance(doc, dict) else {}
    except (json.JSONDecodeError, UnicodeDecodeError):
        print(f"warning: {path} is corrupt; rebuilding it", flush=True)
        return {}


def save_manifest(path: pathlib.Path, manifest: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(tmp, path)  # atomic on the same volume


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="folder outside the repo, e.g. D:/Contention/tools/cc0/ambientcg")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    taken: set[str] = set()
    plan: list[dict] = []
    failed: list[str] = []
    for term, n in SHOPPING_LIST:
        try:
            plan += pick(term, n, taken)
        except (OSError, RuntimeError) as e:  # one bad search must not stop the run
            print(f"  search '{term}' skipped: {e}", flush=True)
            failed.append(f"search:{term}")
    total = sum(x["size"] for x in plan)
    print(f"{len(plan)} materials, {total / 1e6:.0f} MB", flush=True)
    if a.dry_run:
        for x in plan:
            print(f"  {x['id']:<16} {x['term']:<14} {x['size'] / 1e6:5.1f} MB")
        return 1 if failed else 0

    manifest_path = out / "manifest.json"
    manifest = load_manifest(manifest_path)
    for i, x in enumerate(plan, 1):
        dest = out / x["id"]
        if is_installed(dest):
            print(f"[{i}/{len(plan)}] {x['id']} already present", flush=True)
        else:
            print(f"[{i}/{len(plan)}] {x['id']} ({x['size'] / 1e6:.0f} MB)", flush=True)
            try:
                if dest.is_dir():
                    dest.rmdir()  # empty (is_installed was false), so this cannot lose data
                install(get_bytes(x["url"]), dest)
            except (OSError, RuntimeError, zipfile.BadZipFile) as e:  # one bad asset must not stop the run
                print(f"  skipped {x['id']}: {e}", flush=True)
                failed.append(x["id"])
                if manifest.pop(x["id"], None) is not None:  # never leave a missing asset recorded as present
                    save_manifest(manifest_path, manifest)
                continue
        manifest[x["id"]] = {"term": x["term"], "source": f"https://ambientcg.com/view?id={x['id']}",
                             "download": x["url"], "licence": "CC0-1.0", "tags": x["tags"]}
        save_manifest(manifest_path, manifest)
    if failed:
        print(f"done; {len(failed)} skipped: {', '.join(failed)}", flush=True)
        return 1
    print("done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
