"""Measure the soldiers' ankles in every clip (#861): the source clips on the template mannequin and each soldier's
retargeted copy, frame by frame (foot_rules.py: flex, off-hinge turn, sole height). Read only: changes no asset.

Run headless (absolute paths), under the shared editor lock:
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -script="<worktree>/tools/unreal/soldier_foot_check.py" -unattended
Writes CONTENTION_FOOT_OUT (default <worktree>/Saved/foot_check.json) and "[feet]" summary lines to the log.
"""
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import foot_rules as fr  # noqa: E402
import pose_math as pm  # noqa: E402

MANNY = "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"
SRC_DIR = "/Game/Units/SourceAnims"
SOLDIER_DIR = "/Game/Units/Soldiers"
IDLE = "/Game/Characters/Mannequins/Anims/Rifle/MF_Rifle_Idle_ADS"
APE = unreal.AnimPoseExtensions
AL = unreal.AnimationLibrary
eal = unreal.EditorAssetLibrary
WS = unreal.AnimPoseSpaces.WORLD
OPTS = unreal.AnimPoseEvaluationOptions()
SIDES = ("l", "r")
LEG = ("thigh", "calf", "foot", "ball")


def log(msg):
    unreal.log(f"[feet] {msg}")


def leg_points(pose, side):
    out = {}
    for b in LEG:
        t = APE.get_bone_pose(pose, f"{b}_{side}", WS)
        q = t.rotation
        out[b] = ((t.translation.x, t.translation.y, t.translation.z), (q.x, q.y, q.z, q.w))
    return out


class Reference:
    """One skeleton's reference pose: the calf and foot rotations and the hinge axis per side, the rest heights."""

    def __init__(self, skeleton):
        pose = APE.get_reference_pose(skeleton)
        self.legs = {s: leg_points(pose, s) for s in SIDES}
        self.hinge = {s: pm.hinge_axis(self.legs[s]["calf"][0], self.legs[s]["foot"][0], self.legs[s]["ball"][0])
                      for s in SIDES}
        self.bones = {s: {b: [round(v, 2) for v in self.legs[s][b][0]] for b in LEG} for s in SIDES}


def measure(seq, ref):
    """Per frame, per foot: flex, off-hinge turn, the ankle and ball heights (component space, cm)."""
    frames = []
    for i in range(AL.get_num_frames(seq)):
        pose = APE.get_anim_pose_at_frame(seq, i, OPTS)
        row = {}
        for s in SIDES:
            leg = leg_points(pose, s)
            r = ref.legs[s]
            flex = pm.flex_deg(leg["calf"][0], leg["foot"][0], leg["ball"][0])
            off = fr.off_hinge_deg(leg["calf"][1], leg["foot"][1], r["calf"][1], r["foot"][1], ref.hinge[s])
            row[s] = {"flex": round(flex, 1), "off": round(off, 1), "ankle_z": round(leg["foot"][0][2], 1),
                      "ball_z": round(leg["ball"][0][2], 1), "knee_z": round(leg["calf"][0][2], 1),
                      "faults": fr.judge(flex, off)}
        frames.append(row)
    return frames


def summary(frames):
    out = {"frames": len(frames)}
    for s in SIDES:
        col = [f[s] for f in frames]
        bad = [i for i, f in enumerate(col) if f["faults"]]
        worst = max(range(len(col)), key=lambda i: col[i]["off"])
        out[s] = {"flex_min": min(c["flex"] for c in col), "flex_max": max(c["flex"] for c in col),
                  "off_max": col[worst]["off"], "off_max_frame": worst, "bad_frames": len(bad),
                  "first_bad": bad[0] if bad else None,
                  "ankle_z_min": min(c["ankle_z"] for c in col), "ball_z_min": min(c["ball_z"] for c in col),
                  "knee_z_min": min(c["knee_z"] for c in col)}
    return out


def compare(src, tgt):
    """Largest frame-by-frame change the retarget makes to flex and to the off-hinge turn, per foot."""
    n = min(len(src), len(tgt))
    out = {}
    for s in SIDES:
        out[s] = {"flex": round(max((abs(src[i][s]["flex"] - tgt[i][s]["flex"]) for i in range(n)), default=0.0), 1),
                  "off": round(max((abs(src[i][s]["off"] - tgt[i][s]["off"]) for i in range(n)), default=0.0), 1)}
    return out


def line(name, summ):
    parts = []
    for s in SIDES:
        x = summ[s]
        parts.append(f"{s}: flex {x['flex_min']:.0f}-{x['flex_max']:.0f} off<= {x['off_max']:.0f} (f{x['off_max_frame']}) "
                     f"bad {x['bad_frames']}/{summ['frames']} ankle_z>= {x['ankle_z_min']:.1f} ball_z>= {x['ball_z_min']:.1f} "
                     f"knee_z>= {x['knee_z_min']:.1f}")
    log(f"{name}: " + " | ".join(parts))


def main():
    manny = unreal.load_asset(MANNY)
    if manny is None:
        raise RuntimeError(f"missing {MANNY}")
    src_ref = Reference(manny.get_editor_property("skeleton"))
    result = {"source": {"bones": src_ref.bones, "clips": {}}, "soldiers": {}}
    src_frames = {}
    clips = [("Idle", IDLE)] + sorted((p.rsplit("/", 1)[1].split(".")[0][4:], p.split(".")[0])
                                      for p in eal.list_assets(SRC_DIR, recursive=False) if "/SRC_" in p)
    for key, path in clips:
        seq = unreal.load_asset(path)
        frames = measure(seq, src_ref)
        src_frames[key] = frames
        summ = summary(frames)
        result["source"]["clips"][key] = {"summary": summ, "frames": frames}
        line(f"source {key}", summ)
    tags = sorted({p.rsplit("/", 1)[1].split(".")[0][len("SK_Soldier_"):] for p in eal.list_assets(SOLDIER_DIR, recursive=False)
                   if "/SK_Soldier_" in p and not p.split(".")[0].endswith(("_Skeleton", "_PhysicsAsset"))})
    for tag in tags:
        mesh = unreal.load_asset(f"{SOLDIER_DIR}/SK_Soldier_{tag}")
        ref = Reference(mesh.get_editor_property("skeleton"))
        log(f"{tag} reference legs: {ref.bones}")
        entry = {"bones": ref.bones, "clips": {}}
        for key, _ in clips:
            seq = unreal.load_asset(f"{SOLDIER_DIR}/Anims_{tag}/A_{key}")
            if seq is None:
                continue
            frames = measure(seq, ref)
            summ = summary(frames)
            diff = compare(src_frames[key], frames)
            entry["clips"][key] = {"summary": summ, "retarget_change": diff, "frames": frames}
            line(f"{tag} {key}", summ)
            log(f"{tag} {key} retarget change: {diff}")
        result["soldiers"][tag] = entry
    out = os.environ.get("CONTENTION_FOOT_OUT") or os.path.join(unreal.Paths.project_saved_dir(), "foot_check.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    log(f"wrote {out}")


main()
