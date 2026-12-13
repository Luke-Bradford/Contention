"""Proof that a per-opening ID on a mesh survives import with Nanite on (#758, docs/art/claude-brief.md item 2).

Run with the editor closed and the editor lock held:
  UnrealEditor-Cmd.exe <main checkout>\\Contention.uproject -run=pythonscript -script="<this file>" -unattended
Environment: CONTENTION_PROOF_FBX, CONTENTION_PROOF_JSON (the art side's test mesh and record), CONTENTION_PROOF_OUT (a folder for
placements.json and facts.json).

Makes, under /Game/Bench/Proof only:
  SM_OpeningTest_UV, SM_OpeningTest_VC   the same FBX imported twice (import A, import B, then A again: A must be unchanged)
  M_OpeningProbeUV, M_OpeningProbeVC      unlit: white where the decoded ID equals the scalar parameter Probe, else black.
                                          UV: floor(UV1.x * 256).  VC: round(vertex colour red * 255).
  MI_OpeningProbeUV, MI_OpeningProbeVC    instances bound to the Pane slot
  /Game/Maps/ImporterProof                3 positions x 4 yaws of each mesh; the capture step sets Probe and reads the panes
"""
import json
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asset_import  # noqa: E402
import level_rig  # noqa: E402

DIR = "/Game/Bench/Proof"
MAP = "/Game/Maps/ImporterProof"
assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
MP = unreal.MaterialProperty


def node(m, cls, y, **props):
    e = mel.create_material_expression(m, cls, -600, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def link(a, out, b, inp):
    if not mel.connect_material_expressions(a, out, b, inp):
        raise RuntimeError(f"cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")


def probe_material(name, channel):
    path = f"{DIR}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    m = assets.create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_nanite", True)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    probe = node(m, unreal.MaterialExpressionScalarParameter, 0, parameter_name="Probe", default_value=-1.0)
    if channel == "uv":
        uv = node(m, unreal.MaterialExpressionTextureCoordinate, 120, coordinate_index=1)
        u = node(m, unreal.MaterialExpressionComponentMask, 240, r=True, g=False, b=False, a=False)
        link(uv, "", u, "")
        scaled = node(m, unreal.MaterialExpressionMultiply, 360, const_b=256.0)
        link(u, "", scaled, "A")
        decoded = node(m, unreal.MaterialExpressionFloor, 480)
        link(scaled, "", decoded, "")
    else:
        vc = node(m, unreal.MaterialExpressionVertexColor, 120)
        scaled = node(m, unreal.MaterialExpressionMultiply, 360, const_b=255.0)
        link(vc, "R", scaled, "A")
        decoded = node(m, unreal.MaterialExpressionRound, 480)
        link(scaled, "", decoded, "")
    diff = node(m, unreal.MaterialExpressionSubtract, 600)
    link(decoded, "", diff, "A")
    link(probe, "", diff, "B")
    ab = node(m, unreal.MaterialExpressionAbs, 720)
    link(diff, "", ab, "")
    half, one, zero = (node(m, unreal.MaterialExpressionConstant, 840 + 60 * i, r=v) for i, v in enumerate((0.5, 1.0, 0.0)))
    hit = node(m, unreal.MaterialExpressionIf, 1080)
    link(ab, "", hit, "A")
    link(half, "", hit, "B")
    link(zero, "", hit, "A > B")
    link(zero, "", hit, "A == B")
    link(one, "", hit, "A < B")
    mel.connect_material_property(hit, "", MP.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def flat_material(name, grey):
    path = f"{DIR}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    m = assets.create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_nanite", True)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    c = node(m, unreal.MaterialExpressionConstant3Vector, 0, constant=unreal.LinearColor(grey, grey * 0.5, grey * 0.2, 1))   # dull orange: never white
    mel.connect_material_property(c, "", MP.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def instance(name, parent):
    path = f"{DIR}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mi = assets.create_asset(name, DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    mel.set_material_instance_scalar_parameter_value(mi, "Probe", -1.0)
    eal.save_loaded_asset(mi)
    return mi


def bind(mesh, by_slot):
    names = [str(s.material_slot_name) for s in mesh.static_materials]
    for slot, mat in by_slot.items():
        mesh.set_material(names.index(slot), mat)
    eal.save_loaded_asset(mesh)


def verify_after_restart(out):
    """In a fresh process: both proof meshes must describe exactly as they did when imported (facts.json)."""
    with open(os.path.join(out, "facts.json"), encoding="utf-8") as f:
        facts = json.load(f)
    now = [asset_import.describe(unreal.load_asset(f"{DIR}/SM_OpeningTest_{tag}")) for tag in ("UV", "VC")]
    then = [facts["imports"][2], facts["imports"][3]]
    result = {"same_after_restart": now == then, "now": now}
    with open(os.path.join(out, "verify.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    if not result["same_after_restart"]:
        raise RuntimeError(f"proof meshes changed across a restart: {now} != {then}")


def main():
    fbx, rec_path, out = (os.environ[k] for k in ("CONTENTION_PROOF_FBX", "CONTENTION_PROOF_JSON", "CONTENTION_PROOF_OUT"))
    os.makedirs(out, exist_ok=True)
    if os.environ.get("CONTENTION_PROOF_VERIFY") == "1":
        verify_after_restart(out)
        return
    rec = asset_import.read_record(rec_path)
    wall = flat_material("M_ProofWall", 0.10)
    probes = {"UV": instance("MI_OpeningProbeUV", probe_material("M_OpeningProbeUV", "uv")), "VC": instance("MI_OpeningProbeVC", probe_material("M_OpeningProbeVC", "vc"))}
    facts = {"record": rec_path, "fbx": fbx, "imports": []}

    def do_import(tag):
        mesh = asset_import.import_mesh(fbx, DIR, dict(rec, name=f"SM_OpeningTest_{tag}"))
        bind(mesh, {s: (probes[tag] if s == "Pane" else wall) for s in rec["slots"]})
        return asset_import.describe(mesh)

    a1 = do_import("UV")
    b1 = do_import("VC")
    a2 = do_import("UV")          # A again: must be the same asset with the same facts, and B must not have changed
    b2 = asset_import.describe(unreal.load_asset(f"{DIR}/SM_OpeningTest_VC"))
    facts["imports"] = [a1, b1, a2, b2]
    facts["a_stable"] = a1 == a2
    facts["b_untouched"] = b1 == b2

    # refusal test: a record with a wrong size and one with a wrong slot list must both raise, naming the asset
    refusals = {}
    for label, bad in (("wrong_size", dict(rec, name="SM_OpeningTest_Bad", size=[rec["size"][0] * 2, rec["size"][1], rec["size"][2]])),
                       ("wrong_slots", dict(rec, name="SM_OpeningTest_Bad", slots=list(reversed(rec["slots"]))))):
        try:
            asset_import.import_mesh(fbx, DIR, bad)
            refusals[label] = "NOT REFUSED"
        except asset_import.HandoffError as e:
            refusals[label] = str(e)
    # a refused REPLACEMENT of an existing asset: the saved asset and the session copy must both stay as they were
    before = asset_import.describe(unreal.load_asset(f"{DIR}/SM_OpeningTest_UV"))
    try:
        asset_import.import_mesh(fbx, DIR, dict(rec, name="SM_OpeningTest_UV", slots=list(reversed(rec["slots"]))))
        refusals["replacement"] = "NOT REFUSED"
    except asset_import.HandoffError as e:
        refusals["replacement"] = str(e)
    after = asset_import.describe(unreal.load_asset(f"{DIR}/SM_OpeningTest_UV"))
    facts["replacement_session_unchanged"] = before == after
    if eal.does_asset_exist(f"{DIR}/SM_OpeningTest_Bad") or eal.does_asset_exist("/Game/Dev/ImportCheck/SM_OpeningTest_Bad"):   # nothing of a refused mesh may remain
        raise RuntimeError("a refused mesh was left in the project: SM_OpeningTest_Bad")
    facts["refusals"] = refusals

    # the proof level: each mesh at 3 positions x 4 yaws; rows by yaw so one camera per yaw sees its six actors from the front
    level_rig.open_empty_level(MAP)          # reuses and empties an existing proof level: a commandlet cannot delete a map asset
    placements = []
    offsets = [(-3137.0, 311.0), (0.0, 0.0), (2903.0, -457.0)]      # odd numbers on purpose: nothing lines up with a round world grid
    for yi, yaw in enumerate((0.0, 90.0, 180.0, 270.0)):
        base = (yi * 40000.0, 0.0)
        for ti, tag in enumerate(("UV", "VC")):
            mesh = unreal.load_asset(f"{DIR}/SM_OpeningTest_{tag}")
            for pi, (ox, oy) in enumerate(offsets):
                # spread sideways in the group's own frame, so from the front no copy hides another at any yaw
                c, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
                loc = unreal.Vector(base[0] + ox * c - oy * s_, base[1] + ox * s_ + oy * c, 100.0 + ti * 1100.0)
                actor = level_rig.spawn(unreal.StaticMeshActor, (loc.x, loc.y, loc.z), (0.0, 0.0, yaw))    # spawn_actor_from_object returns None headless
                if actor is None:
                    raise RuntimeError(f"could not place {tag} at {loc}")
                actor.static_mesh_component.set_static_mesh(mesh)
                actor.set_actor_label(f"Proof_{tag}_y{int(yaw)}_p{pi}")
                placements.append({"label": actor.get_actor_label(), "channel": tag, "yaw": yaw, "location": [loc.x, loc.y, loc.z]})
    if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level():
        raise RuntimeError(f"could not save {MAP}")
    with open(os.path.join(out, "placements.json"), "w", encoding="utf-8") as f:
        json.dump({"record": rec, "placements": placements}, f, indent=1)
    with open(os.path.join(out, "facts.json"), "w", encoding="utf-8") as f:
        json.dump(facts, f, indent=1)
    unreal.log(f"CONTENTION opening proof: {len(placements)} actors, a_stable {facts['a_stable']}, b_untouched {facts['b_untouched']}, refusals {refusals}")


main()
