"""Round-trip the game handoff through the FBX reader before publishing captures."""
import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
import works

OUT=Path(__file__).resolve().parents[3]/"Saved/Court/Works"


def check(key,spec):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(OUT/(key+".fbx")),import_colors="LINEAR")
    ob,=bpy.context.scene.objects
    assert ob.location.length<.0001
    assert max(abs(x-y) for x,y in zip(ob.dimensions,spec["size"]))<.0005
    mesh=ob.data
    assert len(mesh.loop_triangles)==spec["triangles"],key
    assert [m.name for m in mesh.materials]==spec["slots"],key
    assert [layer.name for layer in mesh.uv_layers]==["Metres","Opening","Masonry"],key
    seen=set()
    chart=[]
    for face in mesh.polygons:
        mat=mesh.materials[face.material_index].name
        if mat in works.GLASS and ("appearance" in spec or "opening" in spec):
            codes={int(mesh.uv_layers[1].data[j].uv.x*256) for j in face.loop_indices}
            code,=codes
            assert 1<=code<=88,(key,code)
            seen.add(code)
        if mat=="OchreWash" and "appearance" in spec:
            for j in face.loop_indices:
                u,v=mesh.uv_layers[2].data[j].uv
                if u<1.5:
                    chart.append((int(2*u),int(2*v)))
    if "appearance" in spec:
        idx=[num for num,*_ in works.HOMES].index(spec["address"])
        assert len(chart)>100 and set(chart)=={(idx%2,idx//2)},(key,set(chart))
    assert sorted(seen)==spec["openings"],(key,seen)
    print("PASS",key,len(mesh.loop_triangles),len(seen),"opening IDs")


if __name__=="__main__":
    assets=json.loads((OUT/"works.json").read_text())["assets"]
    assert len(assets)==11+len(works.NEIGHBOURS)
    for name,record in assets.items():
        check(name,record)
    house=assets["SM_Works30"]
    for site in works.SITES:
        a,b=[assets[f"SM_Flat30_{site}_{state}"] for state in ("Whole","Lost")]
        assert a["centre"]==b["centre"]==house["centre"]
        assert a["openings"]==[site] and not b["openings"] and site not in house["openings"]
    print("PASS independent inserts")
