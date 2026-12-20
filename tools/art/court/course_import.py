"""Import and reopen just the four state-3 assets in a physical Reload stage."""

from hashlib import sha256
import json
from pathlib import Path

import unreal as ue

import brew
import building_r20 as r20

ROOT = "/Game/Environment/Buildings"
MESH = ROOT + "/Meshes/"
LIB = ue.EditorAssetLibrary
EXPECTED = {f"SM_{b}_s3_{f}" for b in ("farmhouse", "village_house_1") for f in ("low", "high")}


def load(name):
    obj = ue.load_asset(name)
    if not obj:
        raise ValueError("Missing " + name)
    return obj


def sockets(row):
    for label, location in zip(("Footprint_Min", "Footprint_Max"), row["sockets_cm"], strict=True):
        yield label, location, 0.0, [1.0, 1.0, 1.0]
    for i, (location, yaw, scale) in enumerate(row["windows"]):
        yield f"Window_{i:02d}", location, yaw, scale


def xyz(v):
    return v.x, v.y, v.z


def verify(mesh, row, data):
    if mesh.get_path_name() != MESH + row["asset"] + "." + row["asset"]:
        raise ValueError("Unexpected mesh path")
    if not mesh.get_editor_property("nanite_settings").get_editor_property("enabled"):
        raise ValueError("Nanite disabled")
    box = mesh.get_bounding_box()
    lo, hi = r20.gltf_bounds_cm(*r20.glb_bounds(data))
    if max(abs(a - b) for a, b in zip(xyz(box.min) + xyz(box.max), tuple(lo) + tuple(hi))) > 1.0:
        raise ValueError(f"Axis or pivot mismatch {box} vs {lo}, {hi}")
    for name, location, yaw, scale in sockets(row):
        socket = mesh.find_socket(name)
        if not socket:
            raise ValueError("Missing " + name)
        pos = xyz(socket.get_editor_property("relative_location"))
        size = xyz(socket.get_editor_property("relative_scale"))
        angle = socket.get_editor_property("relative_rotation").yaw
        if (
            abs((angle - yaw + 180.0) % 360.0 - 180.0) > 0.01
            or max(abs(a - b) for a, b in zip(pos + size, location + scale)) > 0.001
        ):
            raise ValueError("Socket changed " + name)
    if mesh.find_socket(f"Window_{len(row['windows']):02d}"):
        raise ValueError("Unexpected garrison window")
    slots = mesh.get_editor_property("static_materials")
    if len(slots) != len(row["slots"]):
        raise ValueError("Material count changed")
    if {str(s.get_editor_property("material_slot_name")) for s in slots} != set(row["slots"]):
        raise ValueError("Duplicate or missing material")
    for i, slot in enumerate(slots):
        key = str(slot.get_editor_property("material_slot_name"))
        if key not in row["slots"] or mesh.get_material(i) != material(row, key):
            raise ValueError("Wrong material on " + key)
    ue.log(f"COURSE verified {row['asset']} {len(row['windows'])} windows {len(slots)} slots")


def material(row, key):
    return load(ROOT + "/Materials/MI_B_" + row["source"] + "_" + key)


def install(file, row):
    name = row["asset"]
    stage = MESH + "_course_" + name
    if LIB.does_directory_exist(stage) or LIB.does_asset_exist(MESH + name):
        raise FileExistsError("Use a fresh private stage")
    task = ue.AssetImportTask()
    for key, val in dict(
        filename=str(file),
        destination_path=stage,
        destination_name=name,
        automated=True,
        replace_existing=False,
        save=False,
    ).items():
        task.set_editor_property(key, val)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    made = [load(str(p).rsplit(".", 1)[0]) for p in task.get_editor_property("imported_object_paths")]
    (mesh,) = [obj for obj in made if isinstance(obj, ue.StaticMesh)]
    for i, slot in enumerate(mesh.get_editor_property("static_materials")):
        key = str(slot.get_editor_property("material_slot_name"))
        if key not in row["slots"]:
            raise ValueError(key)
        mesh.set_material(i, material(row, key))
    for label, location, yaw, scale in sockets(row):
        socket = ue.StaticMeshSocket(outer=mesh)
        socket.set_editor_property("socket_name", label)
        socket.set_editor_property("relative_location", ue.Vector(*location))
        socket.set_editor_property("relative_rotation", ue.Rotator(yaw=yaw))
        socket.set_editor_property("relative_scale", ue.Vector(*scale))
        mesh.add_socket(socket)
    ue.new_object(ue.StaticMeshEditorSubsystem).remove_collisions(mesh)
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", True)
    mesh.set_editor_property("nanite_settings", nanite)
    mesh.modify(True)
    if not LIB.save_loaded_asset(mesh, False):
        raise RuntimeError("Save failed " + name)
    if not LIB.rename_asset(mesh.get_path_name().rsplit(".", 1)[0], MESH + name):
        raise RuntimeError("Rename failed " + name)
    if not LIB.save_loaded_asset(mesh, False):
        raise RuntimeError("Final save failed " + name)


def run(root, folder, *, reopen=False):
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    payload = (folder / "parts.json").read_bytes()
    pins = json.loads(Path(__file__).with_name("course_release.json").read_bytes())
    if sha256(payload).hexdigest() != pins["parts.json"]:
        raise ValueError("Unknown parts record")
    rows = json.loads(payload)
    if len(rows) != 4 or {r["asset"] for r in rows} != EXPECTED:
        raise ValueError("Wrong building states")
    for row in rows:
        path = folder / (row["asset"] + ".glb")
        data = path.read_bytes()
        if sha256(data).hexdigest() != row["sha256"] or row["sha256"] != pins[path.name]:
            raise ValueError(path)
        if not reopen:
            install(path, row)
        verify(load(MESH + row["asset"]), row, data)
