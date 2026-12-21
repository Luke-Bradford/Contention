"""Pure rules for binding Codex's low rolling smoke-screen clip (#1249, Bank916Kit; tools/art/court/BANK.md) - no `unreal` here, so the
tests run without the engine (test_screen_bank.py). setup_screen_bank.py imports the three sheets with these rules.

The kit is Codex's private delivery `Saved/Court/Bank916Kit` in the main checkout: screen.json and Textures/screen_smoke{,_rlt,_bbf}.png.
Before anything is imported, screen.json must equal the pinned tools/art/court/bank_release.json, each sheet must hash to its pin, and
the clip's layout must be the one the C++ plays (the grey clip's: 8 x 8 tiles of 256 px, 64 frames, 5 s, foot pivot v 0.9609375).
"""
import hashlib
import json
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
RELEASE = REPO / "tools" / "art" / "court" / "bank_release.json"
VFX_CPP = REPO / "Source" / "Contention" / "Private" / "ContentionVfxComponent.cpp"
VFX_H = REPO / "Source" / "Contention" / "Public" / "ContentionVfx.h"
KIT = "Bank916Kit"
CLIP = "screen_smoke"
# The three sheets in the order the material takes them: Atlas (sRGB colour), SixWayRLT and SixWayBBF (linear light maps).
SHEETS = (("", "Atlas", False), ("_rlt", "SixWayRLT", True), ("_bbf", "SixWayBBF", True))
# Where they go: never /Game/Fx (the shared effects library) or /Game/Bench (Codex's). The C++ reads these paths
# (ContentionVfx.h, ScreenBankTextures); test_screen_bank.py pins the two together.
FOLDER = "/Game/FxScreen/Textures"
ASSETS = tuple(f"T_FxScreen_smoke{suffix.upper()}" for suffix, _, _ in SHEETS)   # _smoke, _smoke_RLT, _smoke_BBF
# The layout the C++ plays the clip with: the grey clip's (EBook::GreySmoke, 5 s; FlipFootDrop = 0.9609375 - 0.5).
LAYOUT = {"frames": 64, "grid": [8, 8], "tile_px": 256, "duration_s": 5.0, "pivot_uv": [0.5, 0.9609375],
          "alpha": "straight", "order": "row-major top left", "colour": "sRGB"}
SIZE = 2048


def main_checkout(here=HERE):
    """The main checkout's root: a lane worktree's own Saved/ has no Court packs. Falls back to this repo without git."""
    try:
        common = subprocess.run(["git", "-C", str(here), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return REPO
    common = Path(common)
    # A checkout's common dir is <checkout>/.git; anything else (a bare repo, a custom git dir) has no checkout beside it.
    return common.parent if common.name == ".git" else REPO


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_kit(kit, release=RELEASE):
    """The three sheets of the kit, checked: [(path, asset name, linear, sha256)] in SHEETS order. Raises ValueError (and nothing
    has changed) if screen.json is not the pinned release, a sheet is missing or not its pin, or the layout is not the C++'s."""
    kit = Path(kit)
    record = kit / "screen.json"
    if not record.is_file():
        raise ValueError(f"{record} not found (Codex's private kit, in the main checkout's Saved/Court)")
    try:
        meta = json.loads(record.read_bytes())
    except json.JSONDecodeError as e:
        raise ValueError(f"{record}: not JSON ({e})") from e
    pinned = json.loads(Path(release).read_bytes())
    if meta != pinned:
        raise ValueError(f"{record} is not the pinned release {release}")
    rows = [row for row in meta.get("effects", []) if row.get("name") == CLIP]
    if len(rows) != 1:
        raise ValueError(f"{record}: {len(rows)} '{CLIP}' effects, not one")
    row = rows[0]
    bad = [f"{k} {row.get(k)!r} (want {v!r})" for k, v in LAYOUT.items() if row.get(k) != v]
    if bad:
        raise ValueError(f"{record}: the clip's layout is not the one the C++ plays: {'; '.join(bad)}")
    files = [f"{CLIP}{suffix}.png" for suffix, _, _ in SHEETS]
    if [row.get("texture"), *row.get("data_linear", [])] != files:
        raise ValueError(f"{record}: sheets {[row.get('texture'), *row.get('data_linear', [])]}, not {files}")
    out = []
    for file, asset, (_, _, linear) in zip(files, ASSETS, SHEETS):
        path = kit / "Textures" / file
        if not path.is_file():
            raise ValueError(f"{path} not found")
        got, want = sha256(path), (meta.get("sha256") or {}).get(file)
        if want is None:
            raise ValueError(f"{record}: no sha256 pin for {file}")
        if got != want:
            raise ValueError(f"{path}: sha256 {got} is not the pinned {want}")
        out.append((path, asset, linear, got))
    return out


def cpp_paths(text):
    """The texture object paths the C++ loads for the bank clip (ScreenBankTextures in ContentionVfx.h)."""
    block = re.search(r"ScreenBankTextures\[\]\s*=\s*\{(.*?)\};", text, re.S)
    if not block:
        raise ValueError("ScreenBankTextures not found in the C++")
    return re.findall(r'TEXT\("([^"]+)"\)', block.group(1))


def object_path(asset):
    return f"{FOLDER}/{asset}.{asset}"
