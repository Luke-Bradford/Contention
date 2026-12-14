"""Re-open the interchange meshes in Blender, including the three UV channels."""
import bpy,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sky_project import BUILD,read,digest,HERE
from skyline import LOTS
from works import WALL,GLASS


def verify(name,row):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(BUILD/(name+".fbx")),import_colors="LINEAR")
    ob,=bpy.context.scene.objects
    assert ob.location.length<.0001 and max(abs(a-b) for a,b in zip(ob.dimensions,row["size"]))<.0005
    mesh=ob.data
    assert len(mesh.loop_triangles)==row["triangles"]
    assert [s.name for s in mesh.materials]==row["slots"]
    assert [s.name for s in mesh.uv_layers]==["Metres","Household","Exposure"]
    sites={s["index"]:s for s in row["sites"].values()}
    assert len(sites)==len(row["sites"])
    sides=[0]*4
    used=set()
    for f in mesh.polygons:
        mat=mesh.materials[f.material_index].name
        if mat in GLASS:
            vals={(int(mesh.uv_layers[1].data[j].uv.x*1024),int(mesh.uv_layers[1].data[j].uv.y*128)) for j in f.loop_indices}
            (key,shade),=vals
            assert sites[key]["shade"]==shade
            used.add(key)
        if mat in WALL:
            idx=set()
            for j in f.loop_indices:
                u,v=mesh.uv_layers[2].data[j].uv
                assert .001<u<.999 and .001<v<.999,(name,mat,u,v)
                idx.add(int(u*2)+2*int(v*2))
            side,=idx
            sides[side]+=1
    assert used==set(sites) and min(sides)>9
    print("PASS",name,row["triangles"],sides,len(used),"openings")


inputs=read(BUILD/"bake.json")["inputs"]
for path,sha in inputs.items():
    if digest(Path(path))!=sha:
        raise ValueError(path)
rows=read(BUILD/"plots.json")["assets"]
for p in LOTS:
    name="SM_Yard"+p.name
    verify(name,rows[name])
paths=read(BUILD/"plots.json")["paths"]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.fbx_import(filepath=str(BUILD/"SM_CourtPaths.fbx"),import_colors="LINEAR")
ob,=bpy.context.scene.objects
assert len(ob.data.loop_triangles)==paths["triangles"]
assert [s.name for s in ob.data.materials]==paths["slots"]
assert max(abs(a-b) for a,b in zip(ob.dimensions,paths["size"]))<.0005
for f in (BUILD/"bake.json",HERE/"sky_readback.py"):
    inputs[str(f)]=digest(f)
(BUILD/"verified.json").write_text(json.dumps(inputs,indent=1))
