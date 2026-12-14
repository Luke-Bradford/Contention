"""Independently check the interchange meshes, panel IDs and surface charts."""
from pathlib import Path
import bpy,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from front_project import BUILD,digest,read,SCRIPTS
from works import WALL,GLASS


def check(name,row):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(BUILD/(name+".fbx")),import_colors="LINEAR")
    ob,=bpy.context.scene.objects
    assert ob.location.length<.0001 and max(abs(a-b) for a,b in zip(ob.dimensions,row["size"]))<.0005
    mesh=ob.data
    assert len(mesh.loop_triangles)==row["triangles"]
    assert [s.name for s in mesh.materials]==row["slots"]
    assert [s.name for s in mesh.uv_layers]==["Metres","Opening","Masonry"]
    sides=front=0
    sites={s["id"]:s for s in row["sites"].values()}
    used=set()
    for f in mesh.polygons:
        mat=mesh.materials[f.material_index].name
        if mat in GLASS:
            vals={(int(256*mesh.uv_layers[1].data[j].uv.x),int(128*mesh.uv_layers[1].data[j].uv.y))
                  for j in f.loop_indices}
            (i,shade),=vals
            assert sites[i]["shade"]==shade
            used.add(i)
        if mat in WALL:
            for j in f.loop_indices:
                u,v=mesh.uv_layers[2].data[j].uv
                if u<1.5:
                    assert int(2*u)+2*int(2*v)==row["cell"]
                    front+=1
                else:
                    assert 2<=u<=3
                    sides+=1
    assert sorted(used)==row["glazed"] and min(front,sides)>150
    print("PASS",name,len(used),"glazed openings",len(mesh.loop_triangles),"triangles",front,sides)
    if row["sheets"]:
        n=row["plot"]["id"]
        panels=row["sheets"]["ids"]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.wm.fbx_import(filepath=str(BUILD/f"SM_Display{n}.fbx"),import_colors="LINEAR")
        obj,=bpy.context.scene.objects
        assert obj.location.length<.0001 and len(panels)=={21:6,23:4}[n]
        assert len(set(map(tuple,panels)))==len(panels) and len(obj.data.loop_triangles)==len(panels)*2
        assert all(f.normal.y<-.99 and f.area>.5 for f in obj.data.polygons)
        print("PASS",n,len(panels),"independent sheets")


inputs=read(BUILD/"bake.json")["inputs"]
for file,sha in inputs.items():
    if digest(Path(file))!=sha:
        raise ValueError(file)
for key,row in read(BUILD/"fronts.json")["assets"].items():
    check(key,row)
for p in (BUILD/"bake.json",SCRIPTS/"front_readback.py"):
    inputs[str(p)]=digest(p)
(BUILD/"verified.json").write_text(json.dumps(inputs,indent=1))
