"""Build truck-local, single-material replacements and verify actual FBX imports."""

from math import pi
import sys
from pathlib import Path
import json
import bmesh
import bpy
from mathutils import Matrix
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cooling_stage import cover, supports, LOADER
from canopy_record import digest, names, STATES, LEVELS, SLOT, UNIT, RECORD

ROT = Matrix.Rotation(-pi / 2, 4, "Z")
HOOPS = (0.138, 0.113, 0.089, 1.0)
ASH = {
    "Char": (0.011, 0.009, 0.007, 1.0),
    "Singe": (0.076, 0.04, 0.019, 1.0),
    "Ash": (0.152, 0.123, 0.095, 1.0),
}


def joined(sc, ob, step, paint):
    """Retain source UVs off the burnt edge. Store linear overrides per corner."""
    frame = sc.objects["Bare hoops"]
    deps = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(frame.evaluated_get(deps))
    # Both authored objects share the exact truck pivot at rest.
    if any(
        not np.allclose(o.matrix_world, LOADER, rtol=0, atol=0.0001)
        for o in (frame, ob)
    ):
        raise ValueError("Wrong vehicle transform")
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    if not ob.data.uv_layers:
        raise ValueError("Lost haul UVs")
    layer = bm.loops.layers.float_color.new("Finish")
    for face in bm.faces:
        mat = ob.data.materials[face.material_index].name
        rgba = ASH.get(mat, (0, 0, 0, 0))
        if step == 22 and mat not in ASH:
            rgba = (0.024, 0.018, 0.013, 0.94)
        for loop in face.loops:
            loop[layer] = rgba
        face.material_index = 0
    # Remove isolated scraps left by the edge threshold above the support rail.
    pending = set(bm.faces)
    loose = []
    while pending:
        group = [pending.pop()]
        for face in group:
            for edge in face.edges:
                for other in edge.link_faces:
                    if other in pending:
                        group.append(other)
                        pending.remove(other)
        if min(v.co.z for f in group for v in f.verts) > 2.27 and len(group) < 80:
            loose.extend(group)
    bmesh.ops.delete(bm, geom=loose, context="FACES")
    # BMesh reuses vacated face indices after the torn panels are removed.
    # Select the new faces by identity, never by their numeric range.
    fabric = set(bm.faces)
    bm.from_mesh(mesh)
    tubes = set(bm.faces) - fabric
    if not tubes or len(tubes) != len(mesh.polygons):
        raise ValueError("Hoop selection")
    bpy.data.meshes.remove(mesh)
    layer = bm.loops.layers.float_color["Finish"]
    for f in tubes:
        for loop in f.loops:
            loop[layer] = HOOPS
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bm.transform(ROT)
    combined = bpy.data.meshes.new("Hauler")
    bm.to_mesh(combined)
    bm.free()
    combined.materials.append(paint)
    combined.update()
    return combined


def model(sc, source, name, far):
    ob = bpy.data.objects.new(name, source.copy())
    sc.collection.objects.link(ob)
    if far:
        bpy.context.view_layer.objects.active = ob
        modifier = ob.modifiers.new("Distance", "DECIMATE")
        modifier.ratio = 0.245
        modifier.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    # Collapsed tubes can leave coincident or zero-area triangles.
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.index_update()
    dead = []
    seen = set()
    for face in bm.faces:
        key = tuple(sorted(v.index for v in face.verts))
        if face.calc_area() < 1e-9 or key in seen:
            dead.append(face)
        seen.add(key)
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bmesh.ops.delete(
        bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS"
    )
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.validate(clean_customdata=False)
    ob.data.update()
    return ob


def inspect(ob):
    m = ob.data
    m.calc_loop_triangles()
    if len(m.materials) != 1 or not m.uv_layers or not m.color_attributes:
        raise ValueError("Incomplete channel set")
    rgba = m.color_attributes[0]
    if rgba.domain != "CORNER" or rgba.name != "Finish":
        raise ValueError(rgba.domain)
    colours = np.array([e.color[:] for e in rgba.data])
    uv = np.array([p.uv[:] for p in m.uv_layers[0].data])
    points = np.array([(ob.matrix_world @ p.co)[:] for p in m.vertices])
    if (
        not all(np.isfinite(data).all() for data in (points, uv, colours))
        or np.ptp(uv, axis=0).min() < 0.05
    ):
        raise ValueError("Invalid UV or vertices")
    if (
        np.count_nonzero(colours[:, 3] > 0.9) < 60
        or colours.min() < -0.001
        or colours.max() > 1.001
        or colours[:, :3].max() > 0.16
        or np.count_nonzero(np.isclose(colours, HOOPS, atol=0.0003).all(axis=1)) < 60
    ):
        raise ValueError("Missing wear channel")
    return points, np.column_stack(
        [points[[loop.vertex_index for loop in m.loops]], uv, colours]
    )


def compare(expected, actual):
    for a, b in zip(expected, actual, strict=True):
        if a.shape != b.shape or not np.allclose(a, b, rtol=0, atol=0.0003):
            raise ValueError(f"FBX changed attributes {a.shape} -> {b.shape}")


def bake(court, dest):
    from court_fbx import save_json, write_fbx

    src = court / "Field/Motorpool/Yard/adc_logistics.blend"
    bpy.ops.wm.open_mainfile(filepath=str(src), load_ui=False, use_scripts=False)
    sc = bpy.context.scene
    ob = sc.objects["Cargo cover"]
    ob.matrix_world = LOADER @ ob.matrix_world
    sc.view_layers[0].update()
    bend = supports(sc)
    swap = cover(sc)
    paint = bpy.data.materials.new(SLOT)
    records = {}
    dest.mkdir()
    for state, step in STATES.items():
        bend(step)
        count = swap(step)
        sc.view_layers[0].update()
        for h in (40, 150):
            folder = court / "Organic/Cooling" / f"truck{h}"
            if json.loads((folder / "counts.json").read_bytes())[str(step)] != count:
                raise ValueError("Film topology changed")
        mesh = joined(sc, ob, step, paint)
        for suffix in LEVELS:
            key = state + suffix
            name = names()[key]
            obj = model(sc, mesh, name, bool(suffix))
            before = inspect(obj)
            rec = write_fbx(obj, dest, unit=UNIT, part=key)
            path = dest / (name + ".fbx")
            bpy.data.objects.remove(obj, do_unlink=True)
            bpy.ops.object.select_all(action="DESELECT")
            bpy.ops.wm.fbx_import(
                filepath=str(path), import_colors="LINEAR", use_anim=False
            )
            (test,) = bpy.context.selected_objects
            after = inspect(test)
            print(
                "CHECK",
                key,
                rec["triangles"],
                len(test.data.vertices),
                test.data.color_attributes.keys(),
                flush=True,
            )
            compare(before, after)
            records[key] = dict(
                sha256=digest(path),
                sidecar=digest(path.with_suffix(".json")),
                triangles=rec["triangles"],
                vertices=len(test.data.vertices),
            )
            bpy.data.objects.remove(test, do_unlink=True)
    save_json(
        dest / RECORD,
        dict(presentation_only=True, unit=UNIT, source=digest(src), meshes=records),
    )


if __name__ == "__main__":
    court, other, dest = sys.argv[sys.argv.index("--") + 1 :]
    sys.path.append(str(Path(other).resolve(strict=True)))
    bake(Path(court).resolve(strict=True), Path(dest).resolve())
