"""Attach separately authored plant parts to two intact meshes for the private Battle test."""
import sys,json,hashlib
from pathlib import Path
import bpy,bmesh
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from bloom_project import BUILD,HOUSES,GABLE,HIP,read,digest
from bloom_form import FITS,plant,transform,project_face,FINISH
from rose_project import SURVEY
from rose_row import indexed
from linden_house import Linden,envelope,openings,threshold,casement
import field_mesh as art

art.OUT=BUILD


class Marked(Linden):
    def face(self,*args,**kw):
        self.labels.append(self.tag)
        super().face(*args,**kw)


def layout(path):
    if path==GABLE:
        return indexed(read(SURVEY/"walls.json"))
    obj=Marked(read(HOUSES[path]/"Build/plan.json"))
    obj.labels=[]
    for i,w in enumerate(obj.rows):
        envelope(obj,i)
        for k,o in enumerate(openings(w)):
            if o.kind=="door":
                threshold(obj,i,o)
            else:
                casement(obj,i,k,o)
    return obj


def attachments(model):
    result={}
    for code,style in FITS[model.key].items():
        p=model.panes[code]
        w=model.rows[p["wall"]]
        key,= [k for k,o in enumerate(openings(w)) if abs(o.mid-p["x"])<.0001 and o.sill==p["sill"]]
        model.begin(p["wall"],f"box/{key}")
        x,y,z=model.p(p["x"],p["sill"],0)
        result[code]=dict(code=code,style=style,old=model.tag,normal=w["normal"],
                          centre=(x-model.shift[0],y-model.shift[1],z))
    return result


def strip(obj,model,spots):
    tags={q["old"] for q in spots.values()}
    if tags!={s for s in model.labels if "/box/" in s}:
        raise ValueError("Different windows on "+model.key)
    data=obj.data
    bm=bmesh.new()
    bm.from_mesh(data)
    src=bm.faces.layers.int["SourceFace"]
    old=[f for f in bm.faces if f[src]<len(model.labels) and model.labels[f[src]] in tags]
    if tags!={model.labels[f[src]] for f in old}:
        raise ValueError("Lost planter faces")
    # The old boxes are separate pieces. No vertex on the wall can be deleted.
    gone=set(old)
    if any(other not in gone for f in old for v in f.verts for other in v.link_faces):
        raise ValueError("Planter touches the wall topology")
    count=sum(len(f.verts)-2 for f in old)
    bmesh.ops.delete(bm,geom=old,context="FACES")
    bm.to_mesh(data)
    bm.free()
    data.update()
    return count


def shell(data,count):
    # Assert the join preserves the artist's wall coordinates and paint, including UV2.
    polys=list(data.polygons)[:count]
    if len(polys)!=count:
        raise ValueError("Lost original faces")
    ids=np.array([i for f in polys for i in f.loop_indices])
    positions=np.array([tuple(v.co) for v in data.vertices],np.float32)
    corners=np.array([l.vertex_index for l in data.loops])
    sha=hashlib.sha256()
    sha.update(positions[corners[ids]].tobytes())
    sha.update(bytes(f.material_index for f in polys))
    for layer in data.uv_layers:
        stream=np.empty(len(data.loops)*2,np.float32)
        layer.data.foreach_get("uv",stream)
        sha.update(stream.reshape(-1,2)[ids].tobytes())
    colors=np.empty(len(data.loops)*4,np.float32)
    data.color_attributes["Finish"].data.foreach_get("color",colors)
    sha.update(colors.reshape(-1,4)[ids].tobytes())
    return sha.hexdigest()


def precision(data):
    """Check the UVs at the precision used for the render buffer after the FBX V flip."""
    data.calc_loop_triangles()
    loops=np.array([t.loops[:] for t in data.loop_triangles])
    stream=np.empty(len(data.loops)*2,np.float32)
    data.uv_layers[0].data.foreach_get("uv",stream)
    uv=stream.reshape(-1,2)
    uv[:,1]=1.-uv[:,1]
    for dtype in (np.float32,np.float16):
        corners=uv[loops].astype(dtype).astype(float)
        area=np.abs(np.linalg.det(corners[:,1:]-corners[:,:1]))
        bad=np.flatnonzero(~np.isfinite(area)|(area<1.e-10))
        if len(bad):
            raise ValueError((dtype.__name__,len(bad),data.loop_triangles[int(bad[0])].polygon_index))


def fit(obj,model,spots):
    pts=[]
    faces=[]
    cols=[]
    ids=[]
    coords=[]
    materials=[]
    slots=["SillTint","Oak","Zinc","Clay"]
    for key,record in spots.items():
        m=plant(model.doc["address"],key)
        record["triangles"]=sum(m.tags.values())
        offset=len(pts)
        pts.extend(transform(record["centre"],record["normal"],p) for p in m.points)
        for loops,slot,col,*_ in m.faces:
            faces.append([offset+i for i in loops])
            surface=FINISH.get(m.slots[slot],"SillTint")
            materials.append(slots.index(surface))
            coords.extend(project_face([m.points[i] for i in loops],surface))
            ids.append(key)
            cols.extend([(*col,1.)]*len(loops))
    data=bpy.data.meshes.new("Plants")
    data.from_pydata(pts,[],faces)
    if data.validate():
        raise ValueError("Check plant geometry")
    data.materials.append(bpy.data.materials.new("SillTint"))
    for name in slots[1:]:
        data.materials.append(obj.data.materials[name])
    data.polygons.foreach_set("material_index",np.asarray(materials,np.int32))
    data.attributes.new("PlantWindow","INT","FACE").data.foreach_set("value",np.asarray(ids,np.int32))
    data.color_attributes.new("Finish","FLOAT_COLOR","CORNER").data.foreach_set("color",np.asarray(cols,np.float32).ravel())
    uv=data.uv_layers.new(name="Metres")
    uv.data.foreach_set("uv",np.asarray(coords,np.float32).ravel())
    for name in ("Ageing","Opening"):
        data.uv_layers.new(name=name,do_init=False)
    if len(data.uv_layers)!=3:
        raise ValueError("Check attachment channels")
    group=bpy.data.objects.new("Plants",data)
    bpy.context.collection.objects.link(group)
    bpy.ops.object.select_all(action="DESELECT")
    for item in (obj,group):
        item.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.join()
    bpy.context.view_layer.update()


def validate(spec):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(BUILD/(spec["name"]+".fbx")),colors_type="LINEAR")
    obj,=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    data=obj.data
    precision(data)
    if (len(data.loop_triangles)!=spec["triangles"] or len(data.uv_layers)!=3
        or [m.name for m in data.materials]!=spec["slots"] or len(data.color_attributes)!=1):
        raise ValueError("Check exported FBX")
    seen={}
    for f in data.polygons:
        slot=spec["slots"][f.material_index]
        keys={int(data.uv_layers[2].data[i].uv.x*256) for i in f.loop_indices}
        k,=keys
        if slot=="Glass":
            seen[str(k)]=seen.get(str(k),0)+1
        elif k:
            raise ValueError("Unexpected room identity")
    if seen!={k:v["lights"] for k,v in spec["openings"].items()}:
        raise ValueError("Mismatched windows")


def export(path):
    source=HOUSES[path]/"Build"
    for item,sha in read(source/"checked.json").items():
        if digest(Path(item))!=sha:
            raise ValueError("Check "+item)
    name=Path(path).stem
    orig=read(source/(name+".json"))
    bpy.ops.wm.open_mainfile(filepath=str(source/(name+".blend")))
    obj=bpy.data.objects[name]
    model=layout(path)
    spots=attachments(model)
    removed=strip(obj,model,spots)
    n=len(obj.data.polygons)
    old=shell(obj.data,n)
    fit(obj,model,spots)
    precision(obj.data)
    if old!=shell(obj.data,n):
        raise ValueError("The attachment affected the shell")
    spec=art.export(obj,name,dict(building_id=model.key,centroid_map_m=orig["centroid_map_m"],
        polygon_map_m=orig["polygon_map_m"],source_sha256=orig["source_sha256"],openings=orig["openings"],
        planting=spots,shell_hash=old,removed_triangles=removed))
    if (spec["slots"]!=orig["slots"]+["SillTint"] or spec["bounds"]!=orig["bounds"] or
        spec["triangles"]!=orig["triangles"]-removed+sum(p["triangles"] for p in spots.values())):
        raise ValueError("Unexpected house dimensions or assembly")
    validate(spec)
    print("Verified",name,"removed",removed,"triangles, fitted",len(spots),"windows",flush=True)
    return [BUILD/(name+"."+ext) for ext in ("blend","fbx","json")]+[source/"checked.json"]


if __name__=="__main__":
    BUILD.mkdir(exist_ok=True,parents=True)
    inputs=[HERE/n for n in ("bloom_form.py","bloom_export.py","sill_form.py","rose_row.py","linden_house.py","field_mesh.py")]
    for path in (GABLE,HIP):
        inputs.extend(export(path))
    (BUILD/"checked.json").write_text(json.dumps({str(f):digest(f) for f in inputs},indent=1))
