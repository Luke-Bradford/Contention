"""Portable distance components. Preserve the sill pivot, linear colours and opening keys."""
import bpy
import bmesh
import sys,json
from pathlib import Path
import numpy as np
from mathutils import Vector,Matrix
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from rose_project import WORK,BUILD,NAME,read,digest

ROOT=WORK/"Sills"
OUT=ROOT/"Distance"
MATERIAL="SillTint"


def measurements(data):
    data.calc_loop_triangles()
    if len(data.materials)!=1 or data.materials[0].name!=MATERIAL or len(data.color_attributes)!=1:
        raise ValueError("Invalid tint input")
    tint=data.color_attributes[0].data
    # Compare sorted corner records as the exporter may re-index the vertices.
    rows=[]
    for tri in data.loop_triangles:
        for i in tri.loops:
            pt=data.vertices[data.loops[i].vertex_index].co
            rows.append((*pt,*tint[i].color))
    return np.array(rows)


def order(rows):
    # Rounding is used for order only. Compare the unrounded colours and positions.
    return rows[np.lexsort(np.round(rows,5).T[::-1])]


def export(obj,key):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    obj.matrix_world=Matrix.Identity(4)
    data=obj.data
    # The sculpt faces +Y on the north wall. Turn its front to -Y in the
    # handoff file and keep the pivot fixed on the sill.
    data.transform(Matrix.Diagonal(Vector((-1.,-1.,1.,1.))))
    data.materials[0].name=MATERIAL
    data.materials[0].use_backface_culling=False
    mesh=bmesh.new()
    mesh.from_mesh(data)
    bmesh.ops.triangulate(mesh,faces=list(mesh.faces))
    mesh.to_mesh(data)
    mesh.free()
    data.update()
    if data.validate():
        raise ValueError("Malformed distance mesh")
    # Metric projection on the dominant plane of each triangle. All shading
    # comes from the colour attribute, this UV is for the existing import path.
    layer=data.uv_layers.new(name="Metres")
    for f in data.polygons:
        drop=max(range(3),key=lambda j:abs(f.normal[j]))
        for i in f.loop_indices:
            v=data.vertices[data.loops[i].vertex_index].co
            layer.data[i].uv=tuple(v[j] for j in range(3) if j!=drop)
    obj.name=key
    points=measurements(data)
    bpy.context.view_layer.update()
    target=OUT/(key+".fbx")
    bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,mesh_smooth_type="FACE",
        axis_forward="-Y",axis_up="Z",apply_scale_options="FBX_SCALE_NONE",bake_anim=False,
        embed_textures=False,path_mode="STRIP",colors_type="LINEAR")
    record=dict(file=target.name,sha256=digest(target),triangles=len(points)//3,
        name=key,units="metres",front="-Y",slots=[MATERIAL],
        size=np.ptp(points[:,:3],axis=0).tolist(),
        bounds=[points[:,:3].min(0).tolist(),points[:,:3].max(0).tolist()])
    target.with_suffix(".json").write_text(json.dumps(record,indent=1))
    return points,record


def readback(record,reference):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=OUT/record["file"]
    if digest(path)!=record["sha256"]:
        raise ValueError("Stale component")
    bpy.ops.import_scene.fbx(filepath=str(path),colors_type="LINEAR")
    obj,=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    mesh=obj.data
    if len(mesh.uv_layers)!=1 or mesh.validate():
        raise ValueError("Invalid UV or mesh")
    for face in mesh.polygons:
        a,b,c=[mesh.uv_layers[0].data[i].uv for i in face.loop_indices]
        if abs((b-a).cross(c-a))<1e-11:
            raise ValueError("Collapsed UV")
    rows=measurements(mesh)
    rows[:,:3]=[list(obj.matrix_world@Vector(p)) for p in rows[:,:3]]
    np.testing.assert_allclose(order(rows),order(reference),rtol=0,atol=2e-6)
    if rows[:,1].mean()>=0:
        raise ValueError("Expected -Y front")
    print("PASS",path.name,len(rows)//3,"triangles and all linear tints",flush=True)


def main():
    source=ROOT/"RoseDistance.blend"
    report=read(ROOT/"distance.json")
    stage=read(ROOT/"set.json")
    if digest(source)!=report["file"] or stage["scene"]!=report["scene"]:
        raise ValueError("Reopen checked distance scene")
    OUT.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(source))
    base=bpy.data.objects[NAME].location.copy()
    anchors={}
    models={}
    reference={}
    for p in stage["plots"]:
        n=Vector((*p["normal"],0))
        t=Vector((n.y,-n.x,0))
        anchor=Vector(p["anchor"])
        local=anchor-base
        anchors[p["code"]]=dict(sill_local_m=list(local),axis_x=list(-t),axis_y=list(-n),study=p["kind"])
        if p["kind"]=="empty":
            continue
        obj=bpy.data.objects["Distance_"+p["kind"]]
        np.testing.assert_allclose(list(obj.location),list(anchor),atol=.00001)
        np.testing.assert_allclose(list(obj.matrix_world.to_3x3()@Vector((0,1,0))),list(n),atol=.00001)
        kind=p["kind"]
        reference[kind],models[kind]=export(obj,"SM_Sill_"+kind)
        if models[kind]["triangles"]!=report["plants"][kind]["triangles"]:
            raise ValueError("Triangle count changed")
    for kind,record in models.items():
        readback(record,reference[kind])
    manifest=dict(mesh=NAME,source=digest(source),building=digest(BUILD/(NAME+".json")),
        script=digest(Path(__file__)),units="Blender metres",local_axes=["axis_x","axis_y","up"],
        pivot="sill centre at wall face",components=models,sockets=anchors,material=MATERIAL,
        two_sided=True,linear_vertex_colour="Tint",collision=False)
    (OUT/"components.json").write_text(json.dumps(manifest,indent=1))


if __name__=="__main__":
    main()
