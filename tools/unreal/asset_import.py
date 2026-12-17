"""Shared importer for art hand-offs (#758): one mesh and its record in, one checked static mesh out.

Editor Python (UnrealEditor-Cmd -run=pythonscript, or imported by another editor script). Nothing runs on import.

A hand-off record is the JSON the art side writes beside each FBX (docs/art/claude-brief.md "Handoff for each asset"):
    name, units ("metres"), front ("-Y"), size [x, y, z] in metres, slots [names in source order],
    optional bounds_min_m / bounds_max_m (Blender axes) so the pivot can be checked too.
Blender (x, y, z) metres become Unreal (x, -y, z) * 100 with the export settings in the brief.

import_mesh() refuses, naming the asset, a mesh whose imported size, slot names or (when the record gives bounds) pivot do not match
its record. It never touches another asset: it writes only <folder>/<name>.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import asset_import_rules as rules
from asset_import_rules import HandoffError, read_record  # noqa: F401  (re-exported for callers)

assets = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
FOOTPRINT_SOCKETS = ("Footprint_Min", "Footprint_Max")   # ContentionBuildingModel::FootprintMinSocket / FootprintMaxSocket
SCRATCH = "/Game/Dev/ImportCheck"     # meshes are imported here first and checked against their record; nothing stays


def check_against_record(mesh, rec):
    b = mesh.get_bounding_box()
    found = rules.problems(rec, (b.min.x, b.min.y, b.min.z), (b.max.x, b.max.y, b.max.z), [str(s.material_slot_name) for s in mesh.static_materials])
    if found:
        raise HandoffError("; ".join(found))


def import_mesh(fbx_path, folder, record=None, name=None, nanite=True, vertex_colours=True):
    """Imports one FBX as one static mesh at <folder>/<name>. No materials or textures are taken from the file. Lightmap UVs are not
    generated (UV1 may carry data). With `record` (a dict or a path) the result is checked and a mismatch raises HandoffError."""
    record = read_record(record) if isinstance(record, str) else (rules.check_record(record) if record else None)
    name = name or (record or {}).get("name") or os.path.splitext(os.path.basename(fbx_path))[0]
    if not os.path.isfile(fbx_path):
        raise HandoffError(f"{name}: mesh file not found: {fbx_path}")
    ui = unreal.FbxImportUI()
    for k, v in dict(import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False, import_animations=False,
                     mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH).items():
        ui.set_editor_property(k, v)
    sm = ui.static_mesh_import_data
    for k, v in dict(combine_meshes=True, generate_lightmap_u_vs=False, auto_generate_collision=True,
                     normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
                     vertex_color_import_option=unreal.VertexColorImportOption.REPLACE if vertex_colours else unreal.VertexColorImportOption.IGNORE).items():
        sm.set_editor_property(k, v)
    if record:
        # checked in a scratch folder first: a refused mesh never replaces the real asset, on disk or in this session
        scratch = _import_once(fbx_path, SCRATCH, name, ui)
        try:
            check_against_record(scratch, record)
        except HandoffError as e:
            raise HandoffError(f"{e}; not imported") from e
        finally:
            # runs on any exception, never raises itself: a failed delete is logged, and the original error (if any) propagates
            try:
                deleted = eal.delete_loaded_asset(scratch)
            except Exception as cleanup:                    # noqa: BLE001 (logged; must not hide the check's result)
                deleted, why = False, cleanup
            else:
                why = "delete returned false"
            if not deleted:
                unreal.log_warning(f"CONTENTION import: could not delete the scratch copy {SCRATCH}/{name}: {why}")
    mesh = _import_once(fbx_path, folder, name, ui)
    if record:
        # the same file again, checked before the save: a mismatch here means the importer is not deterministic; the unsaved copy
        # is in this session only, so the run must stop without saving anything (the caller's commandlet exits non-zero)
        try:
            check_against_record(mesh, record)
        except HandoffError as e:
            raise HandoffError(f"{e}; the second import differed from the checked one: NOT saved, do not save this session") from e
    if record:
        _set_footprint_sockets(mesh, record)
        _set_attach_sockets(mesh, record)
    ns = mesh.get_editor_property("nanite_settings")
    ns.enabled = bool(nanite)
    mesh.set_editor_property("nanite_settings", ns)
    eal.save_loaded_asset(mesh)
    return mesh


def _set_attach_sockets(mesh, rec):
    """Fire, Smoke and Hatch_N sockets from the record's attach_m (#907), where the game starts a wreck's fire and cook-off; none
    when it has none. Any old ones are removed first, as for the footprint: by name, because a mesh's socket list is protected from
    Python ("Property 'Sockets' ... is protected and cannot be read", #968)."""
    for socket_name in rules.ATTACH_SOCKET_NAMES:
        old = mesh.find_socket(socket_name)
        if old:
            mesh.remove_socket(old)
    for socket_name, (x, y, z) in rules.attach_sockets_cm(rec):
        socket = unreal.StaticMeshSocket(outer=mesh)
        socket.set_editor_property("socket_name", socket_name)
        socket.set_editor_property("relative_location", unreal.Vector(x, y, z))
        mesh.add_socket(socket)


def _set_footprint_sockets(mesh, rec):
    """Footprint_Min / Footprint_Max sockets from the record's footprint_m (#760), or none when it has none: the game then tests the mesh
    bounds. A re-import replaces the asset, so no old socket survives; any left over are removed first all the same."""
    for socket_name in FOOTPRINT_SOCKETS:
        old = mesh.find_socket(socket_name)
        if old:
            mesh.remove_socket(old)
    corners = rules.footprint_sockets_cm(rec)
    if not corners:
        return
    for socket_name, (x, y, z) in zip(FOOTPRINT_SOCKETS, corners):
        socket = unreal.StaticMeshSocket(outer=mesh)
        socket.set_editor_property("socket_name", socket_name)
        socket.set_editor_property("relative_location", unreal.Vector(x, y, z))
        mesh.add_socket(socket)


def _import_once(fbx_path, folder, name, ui):
    task = unreal.AssetImportTask()
    for k, v in dict(filename=fbx_path, destination_path=folder, destination_name=name, automated=True, replace_existing=True, save=False, options=ui).items():
        task.set_editor_property(k, v)
    assets.import_asset_tasks([task])
    mesh = unreal.load_asset(f"{folder}/{name}")
    if mesh is None:
        raise HandoffError(f"{name}: import of {fbx_path} into {folder} produced no mesh")
    return mesh


def describe(mesh):
    """Facts for a report: triangles, bounds, slots and their materials, Nanite on or off."""
    b = mesh.get_bounding_box()
    return {"asset": mesh.get_path_name(), "triangles": mesh.get_num_triangles(0),
            "min_cm": [round(b.min.x, 2), round(b.min.y, 2), round(b.min.z, 2)], "max_cm": [round(b.max.x, 2), round(b.max.y, 2), round(b.max.z, 2)],
            "slots": [str(s.material_slot_name) for s in mesh.static_materials],
            "materials": [s.material_interface.get_path_name() if s.material_interface else None for s in mesh.static_materials],
            "nanite": bool(mesh.get_editor_property("nanite_settings").enabled)}
