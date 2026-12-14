"""Re-import every component. Compare the complete states with their independent parts."""
from collections import Counter
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from village_source import OUT,ID
from variation import seed
from village_parts import variants,wall_coords
from village_sections import STATES,SITES,PIER,WINDOW


def triangle_area(f):
    a,b,c=f.points
    return (b-a).cross(c-a).length*.5


def read(spec):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=OUT/(spec["name"]+".fbx")
    bpy.ops.wm.fbx_import(filepath=str(path),import_colors=spec.get("vertex_encoding","SRGB"))
    obj,=bpy.context.scene.objects
    assert obj.location.length<1e-6
    mesh=obj.data
    assert len(mesh.loop_triangles)==spec["triangles"]
    np.testing.assert_allclose([obj.bound_box[0],obj.bound_box[6]],spec["bounds"],rtol=0,atol=1e-4)
    assert [m.name for m in mesh.materials]==spec["slots"]
    if "openings" not in spec:
        return
    assert [layer.name for layer in mesh.uv_layers]==["Metres","Ageing","Opening"]
    uv0=np.empty(len(mesh.loops)*2,dtype=np.float32)
    mesh.uv_layers[0].data.foreach_get("uv",uv0)
    uv0=uv0.reshape(-1,3,2).astype(float)
    u=uv0[:,1]-uv0[:,0]
    v=uv0[:,2]-uv0[:,0]
    assert np.all(np.abs(u[:,0]*v[:,1]-u[:,1]*v[:,0])>1e-11),spec["name"]
    attr=mesh.color_attributes["Finish"]
    assert attr.domain in ("POINT","CORNER")
    ids=set()
    result=Counter()
    for face in mesh.polygons:
        slot=mesh.materials[face.material_index].name
        row=[slot]
        for loop in face.loop_indices:
            idx=mesh.loops[loop].vertex_index
            p=mesh.vertices[idx].co
            uv=[layer.data[loop].uv for layer in mesh.uv_layers]
            if slot=="OpaqueGlazing":
                opening=int(uv[2].x*256)
                assert opening and abs(uv[2].x-(opening+.5)/256)<1e-6
                assert abs(uv[2].y-seed(ID,str(opening))%4096/4096)<1e-6
                ids.add(opening)
            else:
                assert uv[2].x==0
            col=attr.data[idx if attr.domain=="POINT" else loop].color
            row.extend(round(x,5) for x in (*p,*uv[0],*uv[1],*uv[2],*col))
        result[tuple(row)]+=1
    assert ids==set(spec["openings"])
    return result


def main():
    base,pieces,_=variants()
    # The reference wall has two skins and a bevelled window reveal.
    wall=lambda f:f.part=="wall/0/2" or f.part.startswith(("opening/2/0/","interior/room/2/0"))
    assert [f for f in base.faces if not wall(f)]==[f for f in pieces["Shell"].faces if not wall(f)]
    for mat in {f.material for f in base.faces}:
        a=sum(triangle_area(f) for f in base.faces if f.material==mat)
        b=sum(triangle_area(f) for key in ("Shell","Pier","Casement") for f in pieces[key].faces if f.material==mat)
        assert abs(a-b)<.0001,(mat,a,b)
    assert not any(f.material=="OpaqueGlazing" for f in pieces["Breach"].faces)
    for key,site in (("Pier",PIER),("Casement",WINDOW),("Spalled",PIER),("Shards",WINDOW),("Breach",WINDOW)):
        for f in pieces[key].faces:
            for p in f.points:
                s=498-base.survey.origin.x-p.x
                if not f.part.startswith("room/"):
                    assert site.section*2-.001<s<(site.section+1)*2+.001,(key,s)
                assert -.001<=p.z<2.931,(key,p.z)
    print("PASS unchanged roof, wing, other openings and interior. Intact surface area matches in every material.")
    manifest=json.loads((OUT/"parts.json").read_text())
    records=manifest["components"]
    compared={}
    for key,spec in records.items():
        print("Read",key,flush=True)
        current=read(spec)
        if key in pieces:
            compared[key]=current
        elif key in STATES:
            a,b=STATES[key]
            assert compared["Shell"]+compared[a]+compared[b]==current,key
    print("PASS all inserts and five assembled states match including geometry, material, colour and all UVs")


if __name__=="__main__":
    main()
