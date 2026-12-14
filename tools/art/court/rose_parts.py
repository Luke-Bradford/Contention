"""Blender export for a single fixed house and interchangeable glass sheets."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import bpy
import bmesh
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from rose_project import SURVEY,WORK,BUILD,NAME,read,digest
import field_mesh as art
from rose_roof import assemble
from rose_panel import batch,layout,STATES

OUT=WORK/"Lights"
art.OUT=OUT
FIXED="SM_Rose_Fixed"


def protected(mesh):
    """Hash all corners on non-glass surfaces independently of polygon order."""
    mesh.calc_loop_triangles()
    tris=np.array([t.loops[:] for t in mesh.loop_triangles if mesh.materials[t.material_index].name!="Glass"])
    material=np.asarray([mesh.materials[t.material_index].name.encode() for t in mesh.loop_triangles
                         if mesh.materials[t.material_index].name!="Glass"],dtype="S12")
    idx=np.empty(len(mesh.loops),np.int32)
    mesh.loops.foreach_get("vertex_index",idx)
    pt=np.empty(len(mesh.vertices)*3,np.float32)
    mesh.vertices.foreach_get("co",pt)
    columns=[pt.reshape(-1,3)[idx]]
    for layer in mesh.uv_layers:
        uv=np.empty(len(mesh.loops)*2,np.float32)
        layer.data.foreach_get("uv",uv)
        columns.append(uv.reshape(-1,2))
    tint=np.empty(len(mesh.loops)*4,np.float32)
    mesh.color_attributes["Finish"].data.foreach_get("color",tint)
    columns.append(tint.reshape(-1,4))
    data=np.concatenate(columns,axis=1)[tris]
    return dict(triangles=len(tris),hash=sha256(b"".join(sorted(m.tobytes()+t.tobytes() for m,t in zip(material,data)))).hexdigest())


def fixed():
    bpy.ops.wm.open_mainfile(filepath=str(BUILD/(NAME+".blend")))
    obj=bpy.data.objects[NAME]
    mesh=obj.data
    expected=protected(mesh)
    idx=mesh.materials.find("Glass")
    if idx<0:
        raise ValueError("Missing pane section")
    bm=bmesh.new()
    bm.from_mesh(mesh)
    panes=[f for f in bm.faces if f.material_index==idx]
    assert len(panes)==75 and all(len(f.verts)==4 for f in panes)
    bmesh.ops.delete(bm,geom=panes,context="FACES")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.pop(index=idx)
    mesh.update()
    bpy.context.view_layer.update()
    if expected!=protected(mesh):
        raise ValueError("Removing glass altered a protected face")
    record=art.export(obj,FIXED,dict(parent=digest(BUILD/(NAME+".fbx")),protected=expected))
    assert record["triangles"]==expected["triangles"]
    bpy.ops.wm.open_mainfile(filepath=str(OUT/(FIXED+".blend")))
    assert protected(bpy.data.objects[FIXED].data)==expected
    return expected


def pads(model,key,state,base):
    art.lib.reset_scene()
    name="SM_Rose_"+key
    mesh=bpy.data.meshes.new(name)
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    chart=batch(model,state)
    vertices=[]
    polygons=[]
    slots=["Glass","Zinc","Enamel"] if state else ["Glass"]
    mats=[]
    protected={}
    missing={}
    spans={}
    for number,(faces,portion) in chart.items():
        if number not in state and base[number]!=(faces,portion):
            raise ValueError("Changed adjacent panel "+number)
        protected[number]=sha256(json.dumps(faces).encode()).hexdigest()
        if portion<1:
            missing[number]=round(1-portion,5)
        first=len(polygons)
        for material,p in faces:
            polygons.append(list(range(len(vertices),len(vertices)+len(p))))
            mats.append(slots.index(material))
            vertices.extend(p)
        spans[number]=[first,len(polygons)]
    if missing.keys()!=state.keys():
        raise ValueError("Lost neighbouring window")
    xyz=np.array(vertices,np.float32)
    mesh.from_pydata(xyz[:,:3].tolist(),[],polygons)
    if mesh.validate():
        raise ValueError("Invalid geometry "+key)
    for slot in slots:
        mesh.materials.append(bpy.data.materials.new(slot))
    mesh.polygons.foreach_set("material_index",mats)
    for i,layer in enumerate(("Metres","Ageing","Opening")):
        data=xyz[:,3+2*i:5+2*i].flatten()
        mesh.uv_layers.new(name=layer,do_init=False).data.foreach_set("uv",data)
    mesh.uv_layers.active_index=0
    mesh.uv_layers[0].active_render=True
    mesh.color_attributes.new(name="Finish",type="FLOAT_COLOR",domain="CORNER").data.foreach_set("color",xyz[:,9:].flatten())
    mesh.update()
    bpy.context.view_layer.update()
    rec=art.export(obj,name,dict(state=state,missing=missing,parts=protected,face_ranges=spans))
    return rec


def recheck(record):
    art.lib.reset_scene()
    path=OUT/(record["name"]+".fbx")
    bpy.ops.import_scene.fbx(filepath=str(path),colors_type="LINEAR")
    obj,=[obj for obj in bpy.context.scene.objects if obj.type=="MESH"]
    m=obj.data
    m.calc_loop_triangles()
    assert len(m.loop_triangles)==record["triangles"]
    assert [s.name for s in m.materials]==record["slots"]
    assert len(m.uv_layers)==3 and len(m.color_attributes)==1
    np.testing.assert_allclose(list(obj.dimensions),record["size"],rtol=0,atol=.001)
    if "parts" in record:
        uv=m.uv_layers[2].data
        for no,(a,b) in record["face_ranges"].items():
            codes={int(uv[j].uv.x*256) for i in range(a,b) for j in m.polygons[i].loop_indices}
            if codes!={int(no.split(".")[0])}:
                raise ValueError("Check FBX indices "+str((no,codes)))
    return digest(path)


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    for path,expected in read(BUILD/"checked.json").items():
        if digest(Path(path))!=expected:
            raise ValueError("Changed master "+path)
    expected=fixed()
    m=assemble(read(SURVEY/"walls.json"))
    base=batch(m,{})
    rows={key:pads(m,key,layout(m,points),base) for key,points in STATES.items()}
    assert expected["triangles"]+rows["Clear"]["triangles"]==read(BUILD/(NAME+".json"))["triangles"]
    rows["Fixed"]=read(OUT/(FIXED+".json"))
    hashes={}
    for k,row in rows.items():
        recheck(row)
        for suffix in (".fbx",".blend",".json"):
            path=OUT/(row["name"]+suffix)
            hashes[path.name]=digest(path)
    files=[HERE/f for f in ("rose_glass.py","rose_panel.py","rose_parts.py")]+[BUILD/"checked.json"]
    data=dict(files=hashes,protected=expected,sources={str(p):digest(p) for p in files})
    (OUT/"parts.json").write_text(json.dumps(data,indent=1))
    print("PASS protected",expected,"panels",[(k,r.get("missing")) for k,r in rows.items()])


if __name__=="__main__":
    main()
