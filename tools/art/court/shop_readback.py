"""Trace the actual front and back of every triangulated pane after saving the Blender source."""
import bpy,sys
from pathlib import Path
from mathutils.bvhtree import BVHTree
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shop_project import BUILD,NAME,digest
from shop_plan import PIVOT,GRADE
from shop_panes import register,check
import json
bpy.ops.wm.open_mainfile(filepath=str(BUILD/(NAME+".blend")))
m=bpy.data.objects[NAME].data
tree=BVHTree.FromPolygons([v.co for v in m.vertices],[f.vertices[:] for f in m.polygons],all_triangles=True)
uv=m.uv_layers["Opening"].data
visible=Counter(); interior=Counter(); behind=Counter(); blocked=Counter()
faces=[]
for f in m.polygons:
    if m.materials[f.material_index].name!="Glass":continue
    c=f.center.copy()
    n=f.normal.copy()
    num=int(uv[f.loop_start].uv.x*256)
    faces.append((num,[(v.x+PIVOT[0],v.y+PIVOT[1],v.z-GRADE) for v in
                      (m.vertices[i].co for i in f.vertices)]))
    front=tree.ray_cast(c+n*1.9,-n,1.96)
    if front[2]!=f.index:
        other=m.materials[m.polygons[front[2]].material_index].name if front[2] is not None else 'none'
        blocked[num,other]+=1
    else:visible[num]+=1
    back=tree.ray_cast(c-n*.005,-n,9)
    slot=m.materials[m.polygons[back[2]].material_index].name if back[2] is not None else 'none'
    behind[slot]+=1
    if back[3] and back[3]>.03:interior[num]+=1
print("Visible",len(visible),sorted(visible.items()))
print("Front occluders",blocked)
print("Depth",len(interior),behind)

expected=set(map(int,json.loads((BUILD/(NAME+".json")).read_bytes())["openings"]))
assert set(visible)==set(interior)==expected
assert all(material in ("Cloth","Metal") for _,material in blocked)
assert not behind["none"] and not behind["Glass"]
print("PASS",sum(visible.values()),"sample rays reached glass across",len(visible),"openings")
record=json.loads((BUILD/(NAME+".json")).read_bytes())
sheets=register(record["openings"],faces)
key=check(sheets)
result=dict(building=record["building_id"],units="Unreal mesh local cm",sheets=sheets,
            light_state=key,source=digest(BUILD/(NAME+".blend")))
(BUILD/"shop_panes.json").write_text(json.dumps(result,indent=1))
print("PASS",len(sheets),"glazing sheets, state changes",key)
