#!/usr/bin/env python3
"""Fetch the CC0 photoscanned material set for Contention's look-dev and UE slice (#39).

Source: ambientCG (https://ambientcg.com), all assets CC0 1.0. Assets go OUTSIDE the repo
(default D:/Tools/cc0/ambientcg), never into git (ADR-0009). A manifest.json there records every asset id,
source URL and licence so the provenance is auditable.

Downloads honour HTTPS_PROXY (use the home server's throttle proxy, see STATUS.md):
    set HTTPS_PROXY=http://127.0.0.1:3128
    python -I tools/assets/fetch_cc0.py --out D:/Tools/cc0/ambientcg

Re-running skips assets already extracted.
"""
from __future__ import annotations

import argparse
import io
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request
import zipfile

API = "https://ambientcg.com/api/v2/full_json"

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


def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "contention-asset-fetch/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def get_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "contention-asset-fetch/1.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                return r.read()
        except OSError as e:  # flaky line: back off and retry
            print(f"  retry {attempt + 1}: {e}", flush=True)
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"download failed: {url}")


def pick(term: str, n: int, taken: set[str]) -> list[dict]:
    q = urllib.parse.urlencode({"type": "Material", "q": term, "limit": 40, "sort": "Popular",
                                "include": "downloadData,tagData"})
    found = get_json(f"{API}?{q}").get("foundAssets", [])
    out = []
    for a in found:
        if a["assetId"] in taken:
            continue
        dls = a.get("downloadFolders", {}).get("default", {}).get("downloadFiletypeCategories", {}) \
               .get("zip", {}).get("downloads", [])
        dl = next((d for d in dls if d.get("attribute") == ATTRIBUTE), None)
        if dl:
            out.append({"id": a["assetId"], "term": term, "url": dl["fullDownloadPath"], "size": dl.get("size", 0),
                        "tags": a.get("tags", [])})
            taken.add(a["assetId"])
        if len(out) == n:
            break
    return out


def safe_extract(z: zipfile.ZipFile, dest: pathlib.Path) -> None:
    root = dest.resolve()
    for m in z.infolist():
        target = (dest / m.filename).resolve()
        if root not in target.parents and target != root:  # zip-slip guard: archives are untrusted input
            raise RuntimeError(f"unsafe path in archive: {m.filename}")
    z.extractall(dest)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="D:/Tools/cc0/ambientcg")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    taken: set[str] = set()
    plan = [x for term, n in SHOPPING_LIST for x in pick(term, n, taken)]
    total = sum(x["size"] for x in plan)
    print(f"{len(plan)} materials, {total / 1e6:.0f} MB", flush=True)
    if a.dry_run:
        for x in plan:
            print(f"  {x['id']:<16} {x['term']:<14} {x['size'] / 1e6:5.1f} MB")
        return 0

    manifest_path = out / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    for i, x in enumerate(plan, 1):
        dest = out / x["id"]
        if dest.exists() and any(dest.iterdir()):
            print(f"[{i}/{len(plan)}] {x['id']} already present", flush=True)
        else:
            print(f"[{i}/{len(plan)}] {x['id']} ({x['size'] / 1e6:.0f} MB)", flush=True)
            data = get_bytes(x["url"])
            dest.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                safe_extract(z, dest)
        manifest[x["id"]] = {"term": x["term"], "source": f"https://ambientcg.com/view?id={x['id']}",
                             "download": x["url"], "licence": "CC0-1.0", "tags": x["tags"]}
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True))
    print("done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
