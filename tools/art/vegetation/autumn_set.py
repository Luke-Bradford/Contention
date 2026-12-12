"""Build the autumn tree set (#733) in Blender and export it for Unreal (self-built, rule 6 and ADR-0012: no third-party mesh or atlas).

  blender -b --factory-startup -P tools/art/vegetation/autumn_set.py -- --out D:/Contention/work/733/trees --atlas D:/Contention/work/733/trees/leaf_atlas.png [--preview]

Writes <out>/fbx/<name>.fbx (metres, Z up, pivot at the base; slots "bark" and "leaf"; one UV, a vertex colour carrying the leaf shading)
and <out>/set.json (every mesh: name, kind, shape, state, lod, nominal height, triangles). Geometry comes from tree_gen.py (tested without
Blender); this file only turns it into meshes, materials for the preview and files. `--preview` also renders <out>/preview_*.png (Cycles,
CPU) so the geometry can be looked at before it goes to the engine; the look itself is judged only in engine frames.

Names: tree_s<shape>_<mesh state>[_lo] with mesh state full (green-yellow and gold leaf), thin (orange-rust: leaves falling) or bare (near
bare, the branches show); conifer_c<form>[_lo]; plant_<form>_<full|bare>[_lo]. The leaf colour states are materials in Unreal.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import tree_gen as T  # noqa: E402

DENSITY = {"full": 0.95, "thin": 0.62, "bare": 0.10}
STATE_TINT = {"green": (0.20, 0.26, 0.06), "gold": (0.55, 0.36, 0.05), "rust": (0.42, 0.14, 0.04), "bare": (0.20, 0.14, 0.08)}


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()       # the cached materials went with the file


def make_mesh(name: str, parts: dict, slots: list[str]):
    mesh = bpy.data.meshes.new(name)
    verts, faces, uvs, cols, mats = [], [], [], [], []
    for si, slot in enumerate(slots):
        s = parts[slot]
        base = len(verts)
        verts += s.verts
        faces += [tuple(base + i for i in f) for f in s.faces]
        mats += [si] * len(s.faces)
        uvs += s.uvs
        cols += s.colors
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    uv = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        uv.data[loop.index].uv = uvs[loop.vertex_index]
    ca = mesh.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="POINT")
    for i, c in enumerate(cols):
        ca.data[i].color = (c[0], c[1], c[2], 1.0)
    for slot in slots:          # the slots first: a material index on a mesh with no slots is clamped to 0
        mesh.materials.append(material(slot))
    for poly, mi in zip(mesh.polygons, mats):
        poly.material_index = mi
        poly.use_smooth = slots[mi] == "bark"
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


_mats = {}


def material(slot: str, atlas: str | None = None, tint=(1, 1, 1)):
    key = (slot, tint)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new(slot)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    if slot == "bark":
        b.inputs["Base Color"].default_value = (0.07, 0.055, 0.04, 1)
        b.inputs["Roughness"].default_value = 0.85
    else:
        vc = nt.nodes.new("ShaderNodeAttribute")
        vc.attribute_name = "Col"
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        mix.inputs[7].default_value = (*tint, 1.0)
        if _ATLAS:
            img = nt.nodes.new("ShaderNodeTexImage")
            img.image = bpy.data.images.load(_ATLAS)
            img.interpolation = "Linear"
            nt.links.new(img.outputs["Color"], mix.inputs[6])
            nt.links.new(img.outputs["Alpha"], b.inputs["Alpha"])
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = 0.7
        if hasattr(m, "blend_method"):
            m.blend_method = "HASHED"
    _mats[key] = m
    return m


_ATLAS = None


def export(obj, path: pathlib.Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, axis_forward="-Y", axis_up="Z", apply_unit_scale=True,
                             mesh_smooth_type="FACE", bake_anim=False, colors_type="LINEAR")


def build_all(out: pathlib.Path, seed0: int = 1000):
    entries = []

    def emit(name, parts, kind, shape, state, lod, height, extra=None, box=None):
        slots = ["bark", "leaf"]
        obj = make_mesh(name, parts, slots)
        export(obj, out / "fbx" / f"{name}.fbx")
        tris = parts["bark"].triangles() + parts["leaf"].triangles()
        entries.append({"name": name, "kind": kind, "shape": shape, "state": state, "lod": lod, "height_m": height, "triangles": tris,
                        "bark_tris": parts["bark"].triangles(), "leaf_tris": parts["leaf"].triangles(),
                        "crown_width_m": box[0], "crown_z0": box[1], "crown_z1": box[2], **(extra or {})})
        bpy.data.objects.remove(obj)
        return entries[-1]

    for shape in range(6):
        for state in ("full", "thin", "bare"):
            p = T.broadleaf_params(shape, state == "bare")
            for lod in (0, 1):
                m = T.build_plant(p, seed0 + shape * 11 + (1 if state == "bare" else 0), DENSITY[state], lod)
                emit(f"tree_s{shape}_{state}" + ("_lo" if lod else ""), m, "tree", shape, state, lod, p.height, box=T.crown_box(p))
    for form in (0, 1):
        for lod in (0, 1):
            m = T.conifer(seed0 + 500 + form, form, lod)
            hh = 15.0 if form == 0 else 11.0
            emit(f"conifer_c{form}" + ("_lo" if lod else ""), m, "conifer", form, "full", lod, hh, box=(2 * (2.1 if form == 0 else 3.0) + 0.5, hh * 0.1, hh))
    for f in ("shrub_round", "shrub_tall", "hedge", "scrub"):
        p, h = T.shrub_params(f)
        for state in ("full", "bare"):
            for lod in (0, 1):
                m = T.build_plant(p, seed0 + 700 + len(f), 1.0 if state == "full" else 0.08, lod)
                emit(f"plant_{f}_{state}" + ("_lo" if lod else ""), m, "plant", f, state, lod, h, box=T.crown_box(p))
    (out / "set.json").write_text(json.dumps({"meshes": entries}, indent=1))
    return entries


def preview(out: pathlib.Path, atlas: str):
    """One contact sheet: the six shapes in the four leaf states, side on, lit by one sun, a grey ground (geometry check only)."""
    global _ATLAS
    _ATLAS = atlas
    clear()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 1800, 1000
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.65, 0.8, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    sc.world = w
    states = (("full", "green"), ("full", "gold"), ("thin", "rust"), ("bare", "bare"))
    for si, shape in enumerate(range(6)):
        for ti, (mesh_state, tint) in enumerate(states):
            p = T.broadleaf_params(shape, mesh_state == "bare")
            m = T.build_plant(p, 1000 + shape * 11 + (1 if mesh_state == "bare" else 0), DENSITY[mesh_state])
            obj = make_mesh(f"p{shape}{ti}", m, ["bark", "leaf"])
            obj.data.materials[1] = material("leaf", atlas, STATE_TINT[tint])      # replace in place: clearing the slots resets every material index
            obj.location = (si * 14.0 + ti * 0.0, ti * 14.0, 0)
    bpy.ops.mesh.primitive_plane_add(size=400, location=(30, 20, -0.01))
    gm = bpy.data.materials.new("g")
    gm.diffuse_color = (0.25, 0.22, 0.1, 1)
    bpy.context.object.data.materials.append(gm)
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 4.0
    so = bpy.data.objects.new("sun", sun)
    sc.collection.objects.link(so)
    so.rotation_euler = (0.9, 0.2, 0.6)
    cam = bpy.data.cameras.new("c")
    cam.type = "ORTHO"
    cam.ortho_scale = 90
    co = bpy.data.objects.new("c", cam)
    sc.collection.objects.link(co)
    co.location = (36, -65.6, 57)
    co.rotation_euler = (1.047, 0, 0)
    sc.camera = co
    sc.render.filepath = str(out / "preview_set.png")
    bpy.ops.render.render(write_still=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--atlas", required=True)
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--no-export", action="store_true")
    a = ap.parse_args(argv)
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if not a.no_export:
        clear()
        entries = build_all(out)
        print(f"AUTUMN_SET {len(entries)} meshes, {sum(e['triangles'] for e in entries)} triangles in {out}")
    if a.preview:
        preview(out, a.atlas)


if __name__ == "__main__":
    main()
