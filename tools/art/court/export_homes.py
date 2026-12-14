"""Export complete buildings as map-aligned FBX. Run with background Blender."""
import json
from pathlib import Path
import sys
import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from field_mesh import OUT,export,lib
from home_plan import BASIS,KEYS
from home_mesh import SURFACES,dot
from home_roofs import assemble
from field_readback import check
from field_snapshot import digest


def build(key):
    lib.reset_scene()
    m=assemble(key)
    name="SM_"+key
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(m.points,[],[row[0] for row in m.faces])
    if mesh.validate():
        raise ValueError("Invalid topology "+name)
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    for tag in m.slots:
        mesh.materials.append(bpy.data.materials.new(tag))
    mesh.polygons.foreach_set("material_index",[f[1] for f in m.faces])
    uv=[]
    charts=[]
    windows=[]
    colors=[]
    for face,(idx,slot,col,side,number) in zip(mesh.polygons,m.faces):
        material=m.slots[slot]
        repeat=SURFACES[material][1]
        # Per-face axial projection avoids flattened boards, end grain and edge strips.
        major=max(range(3),key=lambda d:abs(face.normal[d]))
        i,j=((1,2),(0,2),(0,1))[major]
        period=1./repeat
        s,t=m.points[idx[0]][i],m.points[idx[0]][j]
        shift=(round(s*period),round(t*period))
        glass=material=="Glass"
        if glass:
            wall,o,r=m.instances[number]
        for k in idx:
            point=m.points[k]
            u=point[i]*period-shift[0]
            v=point[j]*period-shift[1]
            if glass and major==(0 if wall in "EW" else 1):
                u=.5+(dot(point[:2],BASIS[wall])-o.mid)/o.width
                v=(point[2]-o.sill)/(o.head-o.sill)
            uv.extend((u,v))
            x,y=m.uv_chart(point,side)
            charts.extend((x,1-y))
            windows.extend(((number+.5)/256,1-r if glass else 0.))
            colors.extend((*col,1.))
    for title,buffer in (("Metres",uv),("Ageing",charts),("Opening",windows)):
        mesh.uv_layers.new(name=title,do_init=False).data.foreach_set("uv",np.asarray(buffer,np.float32))
    mesh.uv_layers.active_index=0
    mesh.uv_layers[0].active_render=True
    mesh.color_attributes.new(name="Finish",type="FLOAT_COLOR",domain="CORNER").data.foreach_set(
            "color",np.asarray(colors,np.float32))
    mesh.update()
    bpy.context.view_layer.update()
    spec=export(obj,name,dict(building_id=key,centroid_map_m=m.plan.centre,polygon_map_m=m.plan.polygon,
              parts=dict(m.tags),openings=sorted(m.instances),plan=m.plan.describe()))
    assert sum(m.tags.values())==spec["triangles"]
    return spec


def review(key,spec):
    faults=check(key,spec)
    if faults!=[{},{}]:
        raise ValueError("Texture coordinates "+str(faults))
    mesh=bpy.data.objects[key].data
    assert [str(layer.name) for layer in mesh.uv_layers]==["Metres","Ageing","Opening"]
    glass=spec["slots"].index("Glass")
    uv=np.empty(len(mesh.loops)*2,np.float32)
    mesh.uv_layers[2].data.foreach_get("uv",uv)
    numbers=np.floor(uv[0::2]*256).astype(int)
    codes=set()
    for face in mesh.polygons:
        ids=set(numbers[face.loop_start:face.loop_start+face.loop_total])
        assert len(ids)==1
        number=ids.pop()
        if face.material_index==glass:
            codes.add(int(number))
        elif number:
            raise AssertionError("Opening code on wall")
    assert sorted(codes)==spec["openings"]
    return dict(fbx=digest(OUT/(key+".fbx")),source=digest(OUT/(key+".blend")),readback=faults,
                ids=sorted(codes),record=digest(OUT/(key+".json")))


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    records={"SM_"+k:build(k) for k in KEYS}
    checked={k:review(k,json.loads((OUT/(k+".json")).read_bytes())) for k in records}
    (OUT/"homes.json").write_text(json.dumps(checked,indent=1))
    print("PASS two elevations and",sum(len(v["ids"]) for v in checked.values()),"glazing IDs")


if __name__=="__main__":
    main()
