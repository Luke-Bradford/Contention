"""Build and reopen the model, preserving local part and opening identity for later states."""
import sys
import json
from pathlib import Path
import numpy as np
import bpy
import bmesh

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import field_mesh as art
import field_readback as proof
from rose_project import NAME,BUILD,SURVEY,digest,read
from rose_roof import assemble
from rose_house import LAYERS,BASE,SITE

art.OUT=proof.OUT=BUILD


def channels():
    info=read(BUILD/"charts.json")
    if info["fields"]!=digest(BUILD/"channels.npz") or info["walls"]!=digest(SURVEY/"walls.json"):
        raise ValueError("Rebuild chart fields")
    with np.load(BUILD/"channels.npz") as f:
        for name in ("Rain","Coat"):
            data=f[name]
            h,w,k=data.shape
            assert (h,w,k)==(2048,4096,3)
            rgba=np.ones((h,w,4),np.float32)
            rgba[:,:,:3]=data[::-1]/255.
            tex=bpy.data.images.new(name,w,h,alpha=False,is_data=True)
            tex.colorspace_settings.name="Non-Color"
            tex.pixels.foreach_set(rgba.ravel())
            tex.filepath_raw=str(BUILD/(name+".png"))
            tex.file_format="PNG"
            tex.save()
            bpy.data.images.remove(tex)


def edges(obj):
    mesh=obj.data
    bm=bmesh.new()
    bm.from_mesh(mesh)
    # Do not bevel coplanar wall splits at opening stations, or the actual
    # glass sheets. The small boxes with visible end grain get eased edges.
    widths={"Enamel":.0045,"Mineral":.006,"Oak":.0035,"Brick":.009}
    values=[]
    for e in bm.edges:
        w=0.
        if len(e.link_faces)==2 and e.calc_face_angle()>.74:
            slot=mesh.materials[e.link_faces[0].material_index].name
            w=widths.get(slot,0.)
            if w:
                clearance=min(a.calc_length() for v in e.verts for a in v.link_edges)
                w=0 if clearance<.014 else min(w,.23*clearance)
        values.append(w/.01)
    bm.free()
    mesh.attributes.new("bevel_weight_edge","FLOAT","EDGE").data.foreach_set("value",values)
    mod=obj.modifiers.new("rounds","BEVEL")
    mod.width=.01
    mod.limit_method="WEIGHT"
    mod.segments=2
    mod.use_clamp_overlap=False
    mod.harden_normals=True
    mod.face_strength_mode="FSTR_AFFECTED"
    art.lib.select_only(obj)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    mod=obj.modifiers.new("normals","WEIGHTED_NORMAL")
    mod.mode="FACE_AREA"
    mod.keep_sharp=True
    mod.use_face_influence=True
    bpy.ops.object.modifier_apply(modifier=mod.name)


def protect_thin_edges(mesh,coords,slots):
    # On a long roof batten even a 3 mm bevel can land inside one FP16
    # texel. Re-centre just the affected narrow strips at the origin.
    mesh.calc_loop_triangles()
    uv=np.asarray(coords,dtype=np.float32).reshape(-1,2)
    uv[:,1]=1-uv[:,1]
    tri=np.array([t.loops[:] for t in mesh.loop_triangles])
    a=uv[tri].astype(np.float16).astype(float)
    bad=np.flatnonzero(np.abs(np.linalg.det(a[:,1:]-a[:,:1]))<1.e-10)
    faces={mesh.loop_triangles[int(i)].polygon_index for i in bad}
    for i in faces:
        face=mesh.polygons[i]
        if slots[face.material_index]!="Oak":
            raise ValueError("Unexpected collapsed mapping")
        sel=slice(face.loop_start,face.loop_start+face.loop_total)
        d=uv[sel]
        axis=np.argmin(np.ptp(d,axis=0))
        d[:,axis]-=np.mean(d[:,axis])
    uv[:,1]=1-uv[:,1]
    print("Adjusted narrow strips",len(faces))
    return uv.ravel()


def build():
    art.lib.reset_scene()
    channels()
    doc=read(SURVEY/"walls.json")
    m=assemble(doc)
    mesh=bpy.data.meshes.new(NAME)
    mesh.from_pydata([(x-m.shift[0],y-m.shift[1],z) for x,y,z in m.points],[],[f[0] for f in m.faces])
    if mesh.validate():
        raise ValueError("Topology")
    obj=bpy.data.objects.new(NAME,mesh)
    bpy.context.collection.objects.link(obj)
    for key in m.slots:
        mesh.materials.append(bpy.data.materials.new(key))
    mesh.polygons.foreach_set("material_index",[f[1] for f in m.faces])
    # Each original piece retains a reference across bevel application.
    mesh.attributes.new("SourceFace","INT","FACE").data.foreach_set("value",np.arange(len(m.faces),dtype=np.int32))
    edges(obj)
    mesh=obj.data
    mesh.update()
    uv=[[],[],[]]
    tint=[]
    charts=[]
    source=mesh.attributes["SourceFace"].data
    pts=[(v.co.x+m.shift[0],v.co.y+m.shift[1],v.co.z) for v in mesh.vertices]
    for p in mesh.polygons:
        _,s,col,i,no=m.faces[source[p.index].value]
        if s!=p.material_index:
            raise ValueError("Bevel lost material")
        key=m.slots[s]
        span=LAYERS[key][1]
        a,b=((1,2),(0,2),(0,1))[max(range(3),key=lambda d:abs(p.normal[d]))]
        ids=list(p.vertices)
        u0,v0=(round(sum(pts[q][d] for q in ids)/len(ids)/span) for d in (a,b))
        if no:
            record=m.panes[no]
            w=doc["walls"][i]
        for q in ids:
            pos=pts[q]
            u,v=pos[a]/span-u0,pos[b]/span-v0
            if no:
                x=sum((pos[d]-m.shift[d]-w["origin"][d])*w["axis"][d] for d in (0,1))
                u=.5+(x-record["x"])/record["width"]
                v=(pos[2]-record["sill"])/(record["head"]-record["sill"])
            uv[0].extend((u,v))
            x,y=m.weather(pos,i)
            uv[1].extend((x,1-y))
            uv[2].extend(((no+.5)/256,1-record["seed"] if no else 0.))
            tint.extend((*col,record["rough"] if no else 1.))
        charts.append(-1 if i is None else i)
    mesh.attributes.new("Elevation","INT","FACE").data.foreach_set("value",charts)
    uv[0]=protect_thin_edges(mesh,uv[0],m.slots)
    for key,values in zip(("Metres","Ageing","Opening"),uv):
        mesh.uv_layers.new(name=key,do_init=False).data.foreach_set("uv",np.asarray(values,np.float32))
    mesh.uv_layers.active_index=0
    mesh.uv_layers[0].active_render=True
    mesh.color_attributes.new(name="Finish",type="FLOAT_COLOR",domain="CORNER").data.foreach_set("color",np.asarray(tint,np.float32))
    bpy.context.view_layer.update()
    rec=art.export(obj,NAME,dict(building_id=SITE,centroid_map_m=doc["centroid"],polygon_map_m=m.feature["polygon"],
                                 source_sha256=doc["source"],openings=m.panes,raw_parts=dict(m.tags)))
    return rec


def review(spec):
    failures=proof.check(NAME,spec)
    if failures!=[{},{}]:
        raise ValueError("Collapsed UVs "+str(failures))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(BUILD/(NAME+".fbx")),colors_type="LINEAR")
    obj,=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    data=obj.data
    data.calc_loop_triangles()
    assert len(data.loop_triangles)==spec["triangles"]
    assert len(data.uv_layers)==3 and len(data.color_attributes)==1
    assert [x.name for x in data.materials]==spec["slots"]
    np.testing.assert_allclose(list(obj.dimensions),spec["size"],atol=.001)
    numbers={}
    uv=data.uv_layers[2].data
    for p in data.polygons:
        if data.materials[p.material_index].name=="Glass":
            keys={int(uv[l].uv.x*256) for l in p.loop_indices}
            assert len(keys)==1
            k=keys.pop()
            numbers[k]=numbers.get(k,0)+1
            for l in p.loop_indices:
                assert abs(1-uv[l].uv.y-spec["openings"][k]["seed"])<.001
    assert numbers=={k:v["lights"] for k,v in spec["openings"].items()}
    print("PASS",len(numbers),"window IDs",sum(numbers.values()),"glazed lights",spec["triangles"],"triangles")
    paths=[BUILD/(NAME+"."+suffix) for suffix in ("fbx","blend","json")]
    paths+=[BUILD/k for k in ("charts.json","Rain.png","Coat.png")]
    paths+=[SURVEY/k for k in ("walls.json","seams.json")]
    paths+=[HERE/k for k in ("rose_house.py","rose_roof.py","rose_export.py","rose_weather.py","wall_weather.py","home_mesh.py")]
    (BUILD/"checked.json").write_text(json.dumps({str(p):digest(p) for p in paths},indent=1))


if __name__=="__main__":
    review(build())
