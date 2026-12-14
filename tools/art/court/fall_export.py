"""Generate the complete fitted family, then reopen the FBXs and verify room identity."""
import sys,json
from pathlib import Path
import bpy
import bmesh
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fall_project import BUILD,SITES,PLANTS,GABLE,read,digest,SITE,location
from fall_walls import Loss,facade
from fall_roof import roof,floors
from fall_pile import debris
from fall_sheets import weather
from rose_project import SURVEY
from rose_house import LAYERS
from rose_export import edges
from rose_fit import corners
from bloom_export import layout,attachments,fit,precision
import bloom_export
import field_mesh as art
from bevel_export import basis,refine,surface,rebase

art.OUT=bloom_export.BUILD=BUILD


def mapped(mesh,m):
    # Project the physical surface at the same scale as the existing house.
    # Re-centre at each face to preserve narrow bevels in half precision UVs.
    points=np.asarray([v.co[:] for v in mesh.vertices])+[*m.shift,0.]
    coords=[]
    charts=[]
    glass=[]
    colours=[]
    source=mesh.attributes["SourceFace"].data
    for f in mesh.polygons:
        ix=source[f.index].value
        _,slot,c,w,n=m.faces[ix]
        key=m.keys[ix]
        sheet="/cover/" in key
        if slot!=f.material_index:
            raise ValueError("Material drift on bevel")
        span=LAYERS[m.slots[slot]][1]
        a,b=((1,2),(0,2),(0,1))[max(range(3),key=lambda d:abs(f.normal[d]))]
        pos=points[list(f.vertices)]
        u,v=pos[:,[a,b]].mean(axis=0)/span
        if n:
            pane=m.panes[n]
            wall=m.rows[w]
        for p in pos:
            uv=(p[a]/span-round(u),p[b]/span-round(v))
            if n:
                offset=(p[:2]-m.shift-wall["origin"])@wall["axis"]
                uv=(.5+(offset-pane["x"])/pane["width"],(p[2]-pane["sill"])/(pane["head"]-pane["sill"]))
            coords.append(uv)
            tx,ty=m.weather(p,w)
            charts.append((tx,1.-ty))
            glass.append(((n+.5)/256,1.-pane["seed"] if n else 0.))
            tint=weather(key,p,c) if sheet else c
            colours.append((*tint,pane["rough"] if n else 1.))
    mesh.calc_loop_triangles()
    uv=np.asarray(coords,np.float32)
    uv[:,1]=1.-uv[:,1]
    idx=np.array([t.loops[:] for t in mesh.loop_triangles])
    rounded=uv[idx].astype(np.float16).astype(float)
    bad=np.where(abs(np.linalg.det(rounded[:,1:]-rounded[:,:1]))<1.e-10)[0]
    for fid in {mesh.loop_triangles[int(i)].polygon_index for i in bad}:
        f=mesh.polygons[fid]
        sl=slice(f.loop_start,f.loop_start+f.loop_total)
        uv[sl]-=uv[sl].mean(axis=0)
    uv[:,1]=1.-uv[:,1]
    for name,channel in (("Metres",uv),("Ageing",charts),("Opening",glass)):
        mesh.uv_layers.new(name=name,do_init=False).data.foreach_set("uv",np.asarray(channel,np.float32).ravel())
    mesh.uv_layers.active_index=0
    mesh.uv_layers[0].active_render=True
    mesh.color_attributes.new("Finish","FLOAT_COLOR","CORNER").data.foreach_set("color",np.asarray(colours,np.float32).ravel())


def export(i):
    art.lib.reset_scene()
    bpy.context.preferences.filepaths.save_version=0
    doc=read(SURVEY/"walls.json")
    m=Loss(doc,i)
    facade(m)
    roof(m)
    floors(m)
    debris(m)
    name=SITES[i]
    # Unreal preserves previous slot order on reimport. Resolve by material
    # name first so a lost opening never shifts a different surface's finish.
    order=read(PLANTS/"packages.json")["bindings"][GABLE]["slots"]
    slots=[s for s in order if s in m.slots]
    mapping=[slots.index(s) for s in m.slots]
    m.faces=[(ids,mapping[j],colour,w,n) for ids,j,colour,w,n in m.faces]
    m.slots=slots
    print("Preparing",name,len(m.faces),flush=True)
    assert location()==m.feature
    used=sorted({v for f in m.faces for v in f[0]})
    idx={v:k for k,v in enumerate(used)}
    points=[tuple(m.points[v][d]-(m.shift[d] if d<2 else 0.) for d in range(3)) for v in used]
    data=bpy.data.meshes.new(name)
    data.from_pydata(points,[],[[idx[j] for j in f[0]] for f in m.faces])
    if data.validate():
        raise ValueError("Topology "+name)
    obj=bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(obj)
    for k in m.slots:
        data.materials.append(bpy.data.materials.new(k))
    # The small shards already have chipped outlines. Do not put three
    # extra rings around every loose brick or each fold of the roofing.
    skip=len(m.slots)
    data.materials.append(bpy.data.materials.new("Cut edge"))
    def fine(k):
        return ("/cover/" in k or ("/fall/" in k and not k.endswith("/beams"))
                or k.endswith(("/fracture","/broken bond","/inside","/floor","/radiator")) or "/battens/" in k)
    data.polygons.foreach_set("material_index",[skip if fine(k) else f[1] for k,f in zip(m.keys,m.faces,strict=True)])
    data.attributes.new("SourceFace","INT","FACE").data.foreach_set("value",np.arange(len(m.faces),dtype=np.int32))
    edges(obj)
    src=obj.data.attributes["SourceFace"].data
    for f in obj.data.polygons:
        if f.material_index==skip:
            f.material_index=m.faces[src[f.index].value][1]
    obj.data.materials.pop(index=skip)
    obj.data.update()
    mapped(obj.data,m)
    model=layout(GABLE)
    for num,entry in m.panes.items():
        if model.panes[num]!=entry:
            raise ValueError(("Changed pane",num,entry,model.panes[num]))
    sites={k:v for k,v in attachments(model).items() if k in m.panes}
    if any(v["style"]!="empty" for v in sites.values()):
        fit(obj,m,sites)
    bpy.context.view_layer.update()
    # Break long narrow bevels into shorter spans before triangulation.
    mesh=obj.data
    before=surface(mesh)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    refine(bm,mesh)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    np.testing.assert_allclose(before,surface(mesh),rtol=2.e-6,atol=1.e-5)
    rebase(mesh)
    precision(obj.data)
    if bad:=basis(mesh):
        raise ValueError(("Tangent",bad))
    record=art.export(obj,name,dict(building_id=SITE,state=i,centroid_map_m=doc["centroid"],
        polygon_map_m=m.feature["polygon"],source_sha256=doc["source"],construction=m.feature["construction"],
        walls_cm=corners(m.feature["polygon"],doc["centroid"]),openings=m.panes,loss=m.loss,
        planting=sites,render_area_m2=m.areas,roof_area_m2=m.cover,raw_parts=dict(m.tags),
        fracture_m2=m.exposed))
    bloom_export.validate(read(BUILD/(name+".json")))
    loaded,=[o.data for o in bpy.context.scene.objects if o.type=="MESH"]
    if bad:=basis(loaded):
        raise ValueError(("Reopened FBX",bad))
    print("Reopened",name,len(record["openings"]),"glass IDs",flush=True)


def main():
    BUILD.mkdir(exist_ok=True,parents=True)
    opts=sys.argv[sys.argv.index("--")+1:]
    for i in (list(map(int,opts)) if opts else range(5)):
        export(i)
    if opts:
        return
    files=[SURVEY/"walls.json",PLANTS/"packages.json"]
    files.extend(HERE/k for k in ("fall_walls.py","fall_roof.py","fall_pile.py","fall_sheets.py","fall_export.py",
        "fall_rooms.py","fall_render.py","bevel_export.py","rose_export.py","rose_house.py","rose_roof.py","bloom_export.py","bloom_form.py","home_mesh.py","field_mesh.py"))
    files.extend(BUILD/(key+"."+suffix) for key in SITES for suffix in ("blend","fbx","json"))
    (BUILD/"checked.json").write_text(json.dumps({str(p):digest(p) for p in files},indent=1))


if __name__=="__main__":
    main()
