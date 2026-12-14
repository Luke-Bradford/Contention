"""Metric UVs plus a unique baked occlusion, wear and dirt chart for each body."""
from pathlib import Path
import sys,json
import bpy,bmesh
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import field_mesh as art
from field_mesh import lib
from bloom_export import precision
from trailer_project import WORK,BUILD,NAMES,PLOTS,digest
from trailer_kit import SHOP,FARM,ENAMEL,BOARDS,PARTS,SLOTS
from trailer_body import build
from dataclasses import asdict


def finish(obj,name):
    data=obj.data
    layers=[m.name for m in data.materials]
    skip=[k for k in layers if k in PARTS]
    lib.unwrap_mask_uv(obj,skip_layers=skip)
    lib.bevel(obj,.0041,skip_layers=skip)
    lib.bake_masks(obj,BUILD/(name+".png"),size=1024,samples=12)
    data=obj.data
    bm=bmesh.new()
    bm.from_mesh(data)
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
        slot=0 if layer in ENAMEL else 1 if layer in BOARDS else 2
        ids.append(slot)
        normal=max(range(3),key=lambda d:abs(f.normal[d]))
        a,c=((1,2),(0,2),(0,1))[normal]
        # Continuous grain along a plank, slightly different grain at the same point on each side.
        stretch=(1.57,.774) if slot==1 else (1.037,1.037)
        for j in f.loop_indices:
            p=data.vertices[data.loops[j].vertex_index].co
            if slot==2:
                col,rough,metal=PARTS[layer]
                rgba=(*col,(rough+metal)*.5)
            else:
                col=(BOARDS if slot else ENAMEL)[layer]
                soil=max(.04,min(1.,1.27-p.z+.19*abs(f.normal.z)))
                rgba=(*col,soil)
            colours.data[j].color=rgba
            uv[j].uv=(p[a]/stretch[0]+.521*p[normal],p[c]/stretch[1]+.41*p[normal])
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
        data.materials.append(bpy.data.materials.new(mat))
    data.polygons.foreach_set("material_index",ids)
    data.update()
    precision(data)


def main():
    art.OUT=BUILD
    BUILD.mkdir(exist_ok=True,parents=True)
    inputs=[HERE/(n+".py") for n in ("trailer_export","trailer_body","trailer_kit","trailer_project",
                                     "saloon_kit","variation","bloom_export","field_mesh","field_kit")]
    inputs.append(Path(lib.__file__).resolve())
    for key,t,plot in zip(NAMES,(SHOP,FARM),PLOTS,strict=True):
        lib.reset_scene(6)
        b=lib.MeshBuilder()
        build(b,t)
        obj=b.finish(key)
        print(key,len(obj.data.polygons),"source faces",flush=True)
        finish(obj,key)
        spec=art.export(obj,key,dict(plot=plot,body=asdict(t),mask=key+".png"))
        spec.update(front="+X",bounds_min_m=spec["bounds"][0],bounds_max_m=spec["bounds"][1])
        (BUILD/(key+".json")).write_text(json.dumps(spec,indent=1))
        lib.reset_scene(6)
        bpy.ops.import_scene.fbx(filepath=str(BUILD/(key+".fbx")),colors_type="LINEAR")
        mesh,=[ob.data for ob in bpy.context.scene.objects if ob.type=="MESH"]
        precision(mesh)
        if (len(mesh.loop_triangles)!=spec["triangles"] or len(mesh.uv_layers)!=2
            or len(mesh.color_attributes)!=1 or [m.name for m in mesh.materials]!=list(SLOTS)):
            raise ValueError("Readback "+key)
        inputs.extend(BUILD/(key+suffix) for suffix in (".fbx",".blend",".json",".png"))
    (BUILD/"checked.json").write_text(json.dumps({str(k):digest(k) for k in inputs},indent=1))
    print("PASS two trailer meshes, colours and wear charts")


if __name__=="__main__":
    main()
