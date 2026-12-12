"""The part every asset kit shares: common arguments, then unwrap, bevel, bake, preview, export, manifest (#491).

A kit builds a MeshBuilder and calls `produce()`. Blender only (imports bpy); the checks it calls live in
handoff.py, which has tests.
"""
from __future__ import annotations

import hashlib
import pathlib
import sys

import bpy
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import assetlib  # noqa: E402
import handoff  # noqa: E402

def add_common_args(ap, default_id: str):
    ap.add_argument("--id", default=default_id)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--place", default="", help="x,y,yaw_deg in sim metres; several, separated by ;")
    ap.add_argument("--mask-size", type=int, default=4096, choices=(1024, 2048, 4096, 8192))
    ap.add_argument("--no-bake", action="store_true", help="geometry and previews only (fast iteration)")
    ap.add_argument("--preview", type=pathlib.Path)
    ap.add_argument("--cc0", type=pathlib.Path, default=pathlib.Path("D:/Contention/tools/cc0/ambientcg"))
    ap.add_argument("--hdri", type=pathlib.Path,
                    default=pathlib.Path("D:/Contention/tools/cc0/polyhaven/hdri/overcast_soil_puresky/overcast_soil_puresky_2k.hdr"))


def bake_textures(obj, folder: pathlib.Path, mask_png: pathlib.Path, size: int):
    """Hand-off textures on the mask UV: bc (albedo with dirt and wear), n (tangent, OpenGL), orm, masks."""
    scene = bpy.context.scene
    scene.cycles.samples = 4
    assetlib.select_only(obj)
    images = {}
    for key in ("bc", "n", "rough"):
        img = bpy.data.images.new(key, size, size, alpha=False)
        if key != "bc":
            img.colorspace_settings.name = "Non-Color"
        for slot in obj.material_slots:
            nt = slot.material.node_tree
            node = nt.nodes.get("bake_target") or nt.nodes.new("ShaderNodeTexImage")
            node.name, node.image = "bake_target", img
            nt.nodes.active = node
        if key == "bc":
            bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, use_clear=True)
        else:
            bpy.ops.object.bake(type="NORMAL" if key == "n" else "ROUGHNESS", use_clear=True)
        images[key] = img
    for slot in obj.material_slots:
        nt = slot.material.node_tree
        nt.nodes.remove(nt.nodes["bake_target"])
    aeg = bpy.data.images.load(str(mask_png))
    aeg.colorspace_settings.name = "Non-Color"
    aeg.scale(size, size)
    m = assetlib._pixels(aeg)
    rough = assetlib._pixels(images["rough"])

    def save(name, rgba, data=True):
        img = bpy.data.images.new(name, size, size, alpha=False)
        if data:
            img.colorspace_settings.name = "Non-Color"
        img.pixels.foreach_set(rgba.astype(np.float32).ravel())
        img.filepath_raw, img.file_format = str(folder / f"{name}.png"), "PNG"
        img.save()
    orm = np.ones_like(m)
    orm[:, :, 0], orm[:, :, 1], orm[:, :, 2] = handoff.ao_floor(m[:, :, 0]), rough[:, :, 0], 0.0
    save("orm", orm)
    masks = np.ones_like(m)   # hand-off convention: R = wear, G = dirt, B = wetness (none yet)
    masks[:, :, 0] = m[:, :, 1]
    masks[:, :, 1] = np.clip((1.0 - m[:, :, 0]) * 1.5 + m[:, :, 2], 0.0, 1.0)
    masks[:, :, 2] = 0.0
    save("masks", masks)
    for key, name in (("bc", "bc"), ("n", "n")):
        images[key].filepath_raw, images[key].file_format = str(folder / f"{name}.png"), "PNG"
        images[key].save()


def export_fbx(obj, path: pathlib.Path):
    assetlib.select_only(obj)
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, axis_forward="-Y", axis_up="Z",
                             apply_unit_scale=True, mesh_smooth_type="FACE", bake_anim=False)


def produce(a, build, layers, ground, cameras, entry_extra: dict, no_bevel=(), ground_z: float = 0.0):
    """Runs one asset end to end. `a` is the parsed arguments (checked by the kit before this is called);
    `build()` returns (MeshBuilder, (x, y, z) size in metres); `cameras` is [(suffix, eye, target, lens_mm)].
    `no_bevel` names layers too thin to bevel (wire); `ground_z` is the preview ground's level."""
    handoff.check_id(a.id)
    places = handoff.parse_places(a.place)
    assetlib.reset_scene()
    clock = assetlib.Timer()
    b, size = build()
    obj = b.finish(a.id)
    folder = a.out / a.id
    folder.mkdir(parents=True, exist_ok=True)
    mask_png = None
    if not a.no_bake:
        assetlib.unwrap_mask_uv(obj, skip_layers=("interior",))
        clock.lap("unwrap")
    assetlib.bevel(obj, skip_layers=no_bevel)
    clock.lap("build + bevel")
    if not a.no_bake:
        mask_png = assetlib.bake_masks(obj, folder / "masks_aeg.png", size=a.mask_size)
        clock.lap("mask bake")
    for layer in layers:
        assetlib.layer_material(layer, mask_png, a.cc0)
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"[kit] {a.id}: {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f} m, {tris} triangles, "
          f"{len(obj.material_slots)} layers")

    if a.preview:
        assetlib.setup_look(a.hdri, ground, a.cc0, ground_z=ground_z)
        for suffix, eye, target, lens in cameras:
            assetlib.render(a.preview / f"{a.id}_{suffix}.png", eye, target, lens_mm=lens)
        bpy.data.objects.remove(bpy.data.objects["ground"])
        clock.lap("previews")
    if a.no_bake:
        return

    bake_textures(obj, folder, mask_png, a.mask_size)
    clock.lap("texture bake")
    export_fbx(obj, folder / f"{a.id}.fbx")
    assetlib.export(obj, layers, mask_png, folder, extra={"pivot": "base_centre", **entry_extra})
    lod = obj.copy()
    lod.data = obj.data.copy()
    lod.name = f"{a.id}_lod1"
    bpy.context.scene.collection.objects.link(lod)
    dec = lod.modifiers.new("lod", "DECIMATE")
    dec.ratio = 0.25
    assetlib.select_only(lod)
    bpy.ops.object.modifier_apply(modifier=dec.name)
    export_fbx(lod, folder / f"{a.id}_lod1.fbx")

    def rel(n):
        return f"{a.id}/{n}"
    files = [f"{a.id}.fbx", f"{a.id}_lod1.fbx", "bc.png", "n.png", "orm.png", "masks.png"]
    entry = {
        "id": a.id, "mesh": rel(files[0]), "lods": [rel(files[1])], "units": "m", "up": "Z", "forward": "+X",
        "pivot": "base_centre", "size_m": [round(v, 2) for v in size], "long_side": "x",
        "textures": {"base_color": rel("bc.png"), "normal": rel("n.png"), "orm": rel("orm.png"),
                     "masks": rel("masks.png")},
        "layers_manifest": rel(f"{a.id}.json"), "collision": "box", "place": places,
        "sha256": {rel(n): hashlib.sha256((folder / n).read_bytes()).hexdigest() for n in files},
    }
    entry.update(entry_extra)
    handoff.update_manifest(a.out, entry)
    print(f"[kit] wrote {folder} and {a.out / 'manifest.json'}")
