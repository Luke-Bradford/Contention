"""Replace the film geometry with the actual FBXs at frame-matched Vale cameras."""

import re
import sys
from pathlib import Path
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canopy_record import names, STATES, SLOT, verify
from canopy_bake import ROT, inspect
from cooling_stage import render, deps, LOADER


def shader(sc):
    mat = sc.objects["Cargo cover"].data.materials[3].copy()
    tree = mat.node_tree
    p = tree.nodes["Principled BSDF"]
    base = p.inputs["Base Color"]
    mix = tree.nodes.new("ShaderNodeMixRGB")
    colour = tree.nodes.new("ShaderNodeVertexColor")
    colour.layer_name = "Finish"
    tree.links.new(base.links[0].from_socket, mix.inputs[1])
    tree.links.new(colour.outputs["Alpha"], mix.inputs[0])
    tree.links.new(colour.outputs["Color"], mix.inputs[2])
    tree.links.new(mix.outputs[0], base)
    return mat


def load(root, h):
    selected = verify(root)
    keys = {v: k + ("_far" if h == 150 else "") for k, v in STATES.items()}
    imported = []

    def replace(sc, step):
        for obj in imported:
            obj.hide_render = True
        key = keys[step]
        file = root / (names()[key] + ".fbx")
        sc.objects["Cargo cover"].hide_render = True
        sc.objects["Bare hoops"].hide_render = True
        bpy.ops.object.select_all(action="DESELECT")
        bpy.ops.wm.fbx_import(
            filepath=str(file), import_colors="LINEAR", use_anim=False
        )
        (obj,) = bpy.context.selected_objects
        inspect(obj)
        # Blender appends a numeric suffix to subsequent imports of one slot.
        name = obj.data.materials[0].name
        if len(obj.data.vertices) != selected["meshes"][key][
            "vertices"
        ] or not re.fullmatch(re.escape(SLOT) + r"(?:\.[0-9]{3,})?", name):
            raise ValueError("Changed cover or slot")
        obj.data.materials[0] = shader(sc)
        obj.matrix_world = LOADER @ ROT.inverted()
        imported.append(obj)

    return replace


if __name__ == "__main__":
    court, v, s, b, kit, out, h = sys.argv[sys.argv.index("--") + 1 :]
    sys.path.append(str(Path(b).resolve(strict=True)))
    deps(Path(v).resolve(strict=True), Path(s).resolve(strict=True))
    render(
        Path(court).resolve(strict=True),
        Path(out).resolve(),
        int(h),
        tuple(STATES.values()),
        replacement=load(Path(kit), int(h)),
    )
