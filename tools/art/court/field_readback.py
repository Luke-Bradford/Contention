"""Read back the actual Blender assets and check their UV precision and material use."""
import bpy
import json
import numpy as np
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from field_mesh import OUT
from roof_kit import SELECTION


def check(key,spec):
    bpy.ops.wm.open_mainfile(filepath=str(OUT/(key+".blend")))
    obj=bpy.data.objects[key]
    mesh=obj.data
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles)==spec["triangles"]
    slots=[m.name for m in mesh.materials]
    assert slots==spec["slots"]
    np.testing.assert_allclose(list(obj.dimensions),spec["size"],atol=.001)
    triangles=np.array([t.loops[:] for t in mesh.loop_triangles])
    mat=np.array([t.material_index for t in mesh.loop_triangles])
    assert sorted(set(mat))==list(range(len(slots)))
    uv=np.empty(len(mesh.loops)*2,dtype=np.float32)
    mesh.uv_layers[0].data.foreach_get("uv",uv)
    uv[1::2]=1-uv[1::2]
    bad=[]
    for dtype in (np.float32,np.float16):
        samples=uv.reshape(-1,2)[triangles].astype(dtype).astype(np.float64)
        area=np.abs(np.linalg.det(samples[:,1:]-samples[:,0:1]))
        bad.append({slots[i]:int(sum(mat[area<1e-10]==i)) for i in set(mat[area<1e-10])})
    if key.split("_s",1)[0] in SELECTION:
        assert len(mesh.uv_layers)==3 and len(mesh.color_attributes)==1
        openings=np.empty(len(mesh.loops)*2,np.float32)
        mesh.uv_layers["Opening"].data.foreach_get("uv",openings)
        ids=np.floor(openings.reshape(-1,2)[:,0]*256).astype(int)
        glass=ids[triangles[mat==slots.index("OpaqueGlazing")]]
        assert sorted(np.unique(glass))==spec["openings"]
        assert (glass==glass[:,0:1]).all()
        rgba=np.empty(len(mesh.loops)*4,dtype=np.float32)
        mesh.color_attributes["Finish"].data.foreach_get("color",rgba)
        colours=rgba.reshape(-1,4)[triangles[mat==slots.index("Pantile"),0]]
        assert len(colours)==spec["tiles"]*16 and len(np.unique(colours[:,0]))>500
    print("READBACK",key,len(mat),bad,flush=True)
    return bad


if __name__=="__main__":
    records=json.loads((OUT/"props.json").read_bytes())
    records.update({key:json.loads((OUT/(key+".json")).read_bytes()) for key in SELECTION})
    if (OUT/"states.json").exists():
        records.update(json.loads((OUT/"states.json").read_bytes())["models"])
    result={k:check(k,r) for k,r in records.items()}
    (OUT/"readback.json").write_text(json.dumps(result,indent=1))
    assert not any(b[0] or b[1] for b in result.values())
