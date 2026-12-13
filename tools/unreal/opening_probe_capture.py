"""Reads the per-opening ID of every pane in the proof level from viewport captures (#758).

Needs the editor running on /Game/Maps/ImporterProof with the MCP server (start_mcp_editor.ps1) and placements.json from opening_proof.py.
    python opening_probe_capture.py <placements.json> <out_dir>
For each of the four yaw groups: one camera in front; for each probe value the two probe materials are set to it and the view is
captured. A pane must be white when the probe equals its ID and dark for every other probe (the nine IDs and five values no pane has).
"""
import json
import math
import os
import sys

from PIL import Image

import ue_mcp

APP = "EditorToolset.EditorAppToolset"
MI = "editor_toolset.toolsets.material_instance.MaterialInstanceTools"
PROOF = "/Game/Bench/Proof"
WHITE_MIN, DARK_MAX = 0.85, 0.35      # mean of a 3 x 3 patch, 0..1: a hit pane is emissive white, a miss is black; anything between is not a reading
NO_OVERLAY = {"gridSpacing": 0, "gridExtent": 0, "gridHeight": 0, "maxLabelDistance": 0, "classFilter": {"refPath": "/Script/Engine.Actor"}, "maxLabels": 0}


def call(toolset, tool, args):
    res = ue_mcp.tool("call_tool", {"toolset_name": toolset, "tool_name": tool, "arguments": args})
    text = res["content"][0].get("text", "")
    if res.get("isError"):
        raise RuntimeError(f"{tool}: {text[:300]}")
    return json.loads(text)["returnValue"] if text.strip().startswith("{") else text


def main():
    placements_path, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    with open(placements_path, encoding="utf-8") as f:
        data = json.load(f)
    windows = data["record"]["windows"]
    ids = [w["id"] for w in windows]
    probes = ids + [v for v in (0, 3, 126, 253, 256) if v not in ids]
    ue_mcp.connect()
    rows, failures = [], []
    for yaw in sorted({p["yaw"] for p in data["placements"]}):
        group = [p for p in data["placements"] if p["yaw"] == yaw]
        cx = sum(p["location"][0] for p in group) / len(group)
        cy = sum(p["location"][1] for p in group) / len(group)
        r = math.radians(yaw)
        front = (-math.sin(r), math.cos(r))                 # the mesh's front is its +Y in Unreal (Blender -Y), turned by the yaw
        cam = {"location": {"x": cx + front[0] * 5200.0, "y": cy + front[1] * 5200.0, "z": 1050.0},
               "rotation": {"pitch": 0.0, "yaw": math.degrees(math.atan2(-front[1], -front[0])), "roll": 0.0}, "scale": {"x": 1, "y": 1, "z": 1}}
        call(APP, "SetCameraTransform", {"transform": cam})
        # where each pane centre lands on screen
        targets = []
        for p in group:
            for w in windows:
                lx, ly, lz = w["centre_m"][0] * 100.0, -w["centre_m"][1] * 100.0, w["centre_m"][2] * 100.0
                wx = p["location"][0] + lx * math.cos(r) - ly * math.sin(r)
                wy = p["location"][1] + lx * math.sin(r) + ly * math.cos(r)
                wz = p["location"][2] + lz
                sc = call(APP, "WorldPosToScreenCoords", {"position": {"x": wx, "y": wy, "z": wz}})
                targets.append((p, w, sc))
        for k, probe in enumerate(probes):
            for name in ("MI_OpeningProbeUV", "MI_OpeningProbeVC"):
                call(MI, "set_scalar_parameter", {"instance": {"refPath": f"{PROOF}/{name}.{name}"}, "name": "Probe", "value": float(probe)})
            shot = os.path.join(out, f"yaw{int(yaw)}_probe{probe}.png")
            for _ in range(2 if k else 3):                   # the first view of a group needs an extra frame to settle
                res = ue_mcp.tool("call_tool", {"toolset_name": APP, "tool_name": "CaptureViewport", "arguments": {"captureTransform": cam, "annotations": NO_OVERLAY, "bShowUI": False}})
                ue_mcp.show(res, shot)
            img = Image.open(shot).convert("RGB")
            for p, w, sc in targets:
                x, y = sc.get("x", sc.get("X")), sc.get("y", sc.get("Y"))
                px, py = int(round(x * (img.width - 1))), int(round(y * (img.height - 1)))
                lum = sum(sum(img.getpixel((min(max(px + dx, 0), img.width - 1), min(max(py + dy, 0), img.height - 1)))) for dx in (-1, 0, 1) for dy in (-1, 0, 1)) / (27 * 255.0)
                lit = True if lum >= WHITE_MIN else False if lum <= DARK_MAX else None      # None: neither white nor dark (occluded, off the pane)
                want = probe == w["id"]
                rows.append({"actor": p["label"], "channel": p["channel"], "yaw": yaw, "window": w["id"], "probe": probe, "lum": round(lum, 3), "lit": lit, "want": want})
                if lit is not want:
                    failures.append(rows[-1])
    with open(os.path.join(out, "probe_results.json"), "w", encoding="utf-8") as f:
        json.dump({"rows": rows, "failures": failures}, f, indent=1)
    for ch in ("UV", "VC"):
        n = [r for r in rows if r["channel"] == ch]
        bad = [r for r in failures if r["channel"] == ch]
        hits = sum(1 for r in n if r["want"] and r["lit"] is True)
        print(f"{ch}: {len(n)} pane readings, {hits} of {sum(1 for r in n if r['want'])} expected hits lit, {len(bad)} wrong")
    for r in failures[:12]:
        print("  wrong:", r)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
