"""Run with Blender in background mode. Generates editable source plus two FBXs in Saved/Court."""
import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import block  # noqa: E402

OUT = HERE.parents[2] / "Saved" / "Court"
CC0 = Path(os.getenv("CONTENTION_CC0", r"D:\Contention\tools\cc0\ambientcg"))


def make_material(name):
    source, _, tint, rough, metallic = block.SURFACES[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Base Color"].default_value = (*tint, 1)
    mat.diffuse_color = (*tint, 1)
    if not source:
        return mat

    def texture(suffix, y):
        img = nt.nodes.new("ShaderNodeTexImage")
        img.image = bpy.data.images.load(str(CC0 / source / f"{source}_2K-JPG_{suffix}.jpg"), check_existing=True)
        if suffix != "Color":
            img.image.colorspace_settings.name = "Non-Color"
        img.location = -840, y
        return img.outputs["Color"]

    mul = nt.nodes.new("ShaderNodeMixRGB")
    mul.blend_type = "MULTIPLY"
    mul.location = -475, 400
    mul.inputs[0].default_value = 1
    mul.inputs[2].default_value = (*tint, 1)
    nt.links.new(texture("Color", 430), mul.inputs[1])
    nt.links.new(mul.outputs[0], bsdf.inputs["Base Color"])
    scale = nt.nodes.new("ShaderNodeMath")
    scale.operation = "MULTIPLY"
    scale.location = -490, 90
    nt.links.new(texture("Roughness", 80), scale.inputs[0])
    scale.inputs[1].default_value = rough
    nt.links.new(scale.outputs[0], bsdf.inputs["Roughness"])
    normal = nt.nodes.new("ShaderNodeNormalMap")
    normal.location = -490, -140
    nt.links.new(texture("NormalGL", -240), normal.inputs["Color"])
    nt.links.new(normal.outputs[0], bsdf.inputs["Normal"])
    return mat


class Model:
    def __init__(self):
        self.group = ""
        self.parts = defaultdict(lambda: ([], [], []))
        self.frame(0)

    def frame(self, side, offset=0):
        self.side = side
        self.offset = offset

    def transform(self, p):
        x, y, z = p
        y -= self.offset
        return ((x, y, z), (-y, x, z), (-x, -y, z), (y, -x, z))[self.side]

    def prism(self, mat, lower, upper, bevel=0):
        vertices, faces, labels = self.parts[self.group, bevel]
        first, count = len(vertices), len(lower)
        vertices.extend(self.transform(p) for p in lower + upper)
        base = list(range(first, first+count))
        faces.extend([base[::-1], [v+count for v in base]])
        for i, v in enumerate(base):
            u = base[i-1]
            faces.append([u, v, v+count, u+count])
        labels.extend([mat]*(count+2))

    def solid(self, mat, top, thickness, bevel=0):
        self.prism(mat, [(x, y, z-thickness) for x, y, z in top], top, bevel)

    def box(self, mat, x0, y0, z0, x1, y1, z1, bevel=0):
        if not (x1 > x0 and y1 > y0 and z1 > z0):
            raise ValueError((mat, x0, y0, z0, x1, y1, z1))
        self.solid(mat, [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], z1-z0, bevel)

    def rod(self, mat, start, end, radius, sides=8):
        a, b = Vector(start), Vector(end)
        axis = (b-a).normalized()
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        ring = [radius*(u*math.cos(i*math.tau/sides) + v*math.sin(i*math.tau/sides)) for i in range(sides)]
        self.prism(mat, [a+p for p in ring], [b+p for p in ring])

    def objects(self, materials):
        for (label, bevel), (vertices, faces, names) in self.parts.items():
            mesh = bpy.data.meshes.new(label)
            mesh.from_pydata(vertices, [], faces)
            if mesh.validate():
                raise RuntimeError(f"{label} required mesh repair")
            slots = list(dict.fromkeys(names))
            for slot in slots:
                mesh.materials.append(materials[slot])
            obj = bpy.data.objects.new(label, mesh)
            bpy.context.collection.objects.link(obj)
            for p, name in zip(mesh.polygons, names):
                p.material_index = slots.index(name)
            # Apply bevels before unwrapping so the chamfers have their own UVs.
            if bevel:
                mod = obj.modifiers.new("Edge", "BEVEL")
                mod.width, mod.segments = bevel, 2
                bpy.context.view_layer.objects.active = obj
                bpy.ops.object.modifier_apply(modifier=mod.name)
            uv = mesh.uv_layers.new(name="Metres")
            for p in mesh.polygons:
                scale = block.SURFACES[slots[p.material_index]][1]
                n = p.normal
                vertical = abs(n.z) < max(abs(n.x), abs(n.y))
                for i in p.loop_indices:
                    x, y, z = mesh.vertices[mesh.loops[i].vertex_index].co
                    if vertical:
                        u, v = (x if abs(n.y) > abs(n.x) else y), z
                    else:
                        u, v = x, y
                    uv.data[i].uv = (u/scale, v/scale)
            yield obj


def write_mesh(name, build, materials, folder=OUT, model=None):
    model = model or Model()
    build(model)
    objects = list(model.objects(materials))
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    # Retain floor and roof groups in the editable file. Combine only a copy.
    bpy.ops.object.duplicate()
    bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = name
    mesh = obj.data
    mesh.calc_loop_triangles()
    if any(t.area < 1e-10 for t in mesh.loop_triangles):
        raise RuntimeError(f"{name} has degenerate triangles")
    info = {"triangles": len(mesh.loop_triangles), "size": list(obj.dimensions),
            "bounds": [list(obj.bound_box[i]) for i in (0, 6)],
            "pivot_m": list(obj.location), "units": "metres", "front": "-Y",
            "slots": [m.name for m in mesh.materials]}
    print(name, info, flush=True)
    bpy.ops.export_scene.fbx(filepath=str(folder / (name+".fbx")), use_selection=True, mesh_smooth_type="FACE",
                             axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_NONE",
                             path_mode="STRIP", embed_textures=False, bake_anim=False)
    bpy.ops.object.delete()
    return info


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    materials = {name: make_material(name) for name in block.SURFACES}
    info = {name: write_mesh(name, fn, materials)
            for name, fn in (("SM_Court12", block.building), ("SM_CourtStreet", block.street))}
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "Court12.blend"))
    (OUT / "meshes.json").write_text(json.dumps(info, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
