"""One shared wear atlas for three hand-modelled distances."""
from pathlib import Path
from dataclasses import asdict
import sys,json
import bpy,bmesh
from mathutils import Matrix
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import field_mesh as art
from field_mesh import lib
from bloom_export import precision
from tractor_project import BUILD,NAME,digest
from tractor_kit import ENAMEL,PARTS,SLOTS,AXLES,FARM,finish
from tractor_cab import build


def bake(f):
    b=lib.MeshBuilder()
    for lod in range(3):
        mark=b.mark()
        first=len(b.bm.faces)
        build(b,lod,f)
        if lod:
            b.move(mark,Matrix.Translation((8*lod,0,0)))
            for face in list(b.bm.faces)[first:]:
                face.material_index=b.slot("low/"+b.slots[face.material_index])
    obj=b.finish("All levels")
    layers=[m.name for m in obj.data.materials]
    lib.unwrap_mask_uv(obj,skip_layers=[k for k in layers if k.removeprefix("low/") not in ENAMEL])
    lib.bevel(obj,.0045,skip_layers=[k for k in layers if k not in ENAMEL])
    lib.bake_masks(obj,BUILD/(NAME+".png"),size=1536,samples=10)
    return obj


def separate(obj,lod,look):
    data=obj.data.copy()
    layers=[m.name.removeprefix("low/") for m in data.materials]
    bm=bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if abs(v.co.x-lod*8)>4],context="VERTS")
    for v in bm.verts:
        v.co.x-=lod*8
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bm.to_mesh(data)
    bm.free()
    data.update()
    data.uv_layers[0].name="Metres"
    data.uv_layers.new(name="Wear",do_init=True)
    data.uv_layers.active_index=0
    data.uv_layers[0].active_render=True
    colours=data.color_attributes.new(name="Surface",type="FLOAT_COLOR",domain="CORNER")
    uv=data.uv_layers[0].data
    ids=[]
    for f in data.polygons:

        layer=layers[f.material_index]
        slot=0 if layer in ENAMEL else 1 if layer in PARTS else 2
        if slot==2 and layer!="Glass":
            raise KeyError(layer)
        ids.append(slot)
        normal=max(range(3),key=lambda d:abs(f.normal[d]))
        a,c=((1,2),(0,2),(0,1))[normal]
        for j in f.loop_indices:
            p=data.vertices[data.loops[j].vertex_index].co
            if slot==1:
                col,rough,metal=PARTS[layer]
                rgba=(*col,(rough+metal)*.5)
            elif slot==0:
                soil=max(.026,min(1.,1.18-p.z*.71+.15*look.exposure+.117*abs(f.normal.z)))
                rgba=(*look.pigment(layer),soil)
            else:
                rgba=(.078,.118,.122,.31)
            colours.data[j].color=rgba
            uv[j].uv=(p[a]+.521*p[normal],p[c]+.41*p[normal])
    # Rebase only the smallest bevel UVs at exact whole-tile offsets.
    coords=np.empty(len(data.loops)*2,np.float32)
    data.uv_layers[0].data.foreach_get("uv",coords)
    coords=coords.reshape(-1,3,2)
    coords[:,:,1]=1.-coords[:,:,1]
    half=coords.astype(np.float16).astype(float)
    for n in np.flatnonzero(abs(np.linalg.det(half[:,1:]-half[:,:1]))<1e-9):
        shift=np.round(coords[n,0])
        delta=coords[n]-shift
        test=delta.astype(np.float16).astype(float)
        if abs(np.linalg.det(test[1:]-test[:1]))<1e-9:
            delta=coords[n]-coords[n,0]
        for j,(x,y) in zip(data.polygons[int(n)].loop_indices,delta):
            uv[j].uv=float(x),1.-float(y)
    data.materials.clear()
    for mat in SLOTS:
        data.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat))
    data.polygons.foreach_set("material_index",ids)
    data.update()
    precision(data)



    item=bpy.data.objects.new("Body",data)
    bpy.context.scene.collection.objects.link(item)
    bpy.context.view_layer.update()
    return item


def contacts(mesh):
    return [round(1000*(min(v.co.z for v in mesh.vertices if abs(v.co.x-x)<.23 and
            abs(v.co.y-track*s)<=w+.01)-.04),2) for x,track,r,w in AXLES for s in (-1,1)]


def main():
    art.OUT=BUILD
    BUILD.mkdir(exist_ok=True,parents=True)
    inputs=[HERE/(n+".py") for n in ("tractor_export","tractor_body","tractor_kit","tractor_cab","tractor_project",
                                     "saloon_kit","trailer_kit","variation","bloom_export","field_mesh","field_kit")]
    inputs.extend([Path(lib.__file__).resolve(),BUILD/(NAME+".png")])
    lib.reset_scene(6)
    look=finish(FARM)
    obj=bake(look)
    bpy.context.scene.collection.objects.unlink(obj)
    descriptors={}
    for lod in range(3):
        key=NAME+(f"_Detail{lod}" if lod else "")
        part=separate(obj,lod,look)
        heights=contacts(part.data)
        print("Contact mm",heights,flush=True)
        if not all(-20<k<0 for k in heights):
            raise ValueError(heights)
        spec=art.export(part,key,dict(plot=look.key,finish=asdict(look),mask=NAME+".png",
                                      lod=lod,contacts_mm=heights))
        bpy.data.objects.remove(part,do_unlink=True)
        spec.update(front="+X",bounds_min_m=spec["bounds"][0],bounds_max_m=spec["bounds"][1])
        descriptors[key]=spec
        (BUILD/(key+".json")).write_text(json.dumps(spec,indent=1))
    for key,spec in descriptors.items():
        lib.reset_scene(6)
        bpy.ops.import_scene.fbx(filepath=str(BUILD/(key+".fbx")),colors_type="LINEAR")
        mesh,=[ob.data for ob in bpy.context.scene.objects if ob.type=="MESH"]
        precision(mesh)
        if (len(mesh.loop_triangles)!=spec["triangles"] or len(mesh.uv_layers)!=2
            or len(mesh.color_attributes)!=1 or [m.name for m in mesh.materials]!=list(SLOTS)):
            raise ValueError("Readback "+key)
        inputs.extend(BUILD/(key+suffix) for suffix in (".fbx",".blend",".json"))
    (BUILD/"checked.json").write_text(json.dumps({str(k):digest(k) for k in inputs},indent=1))
    print("PASS tractor FBX levels", [r["triangles"] for r in descriptors.values()])


if __name__=="__main__":
    main()
