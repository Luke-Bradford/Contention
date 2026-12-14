"""Reopen the linked and distance scenes to verify component registration."""
import bpy,sys
from pathlib import Path
from mathutils import Vector
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from sill_slots import street
from rose_terrace import LOTS,plot,OFFSETS,read
from rose_project import WORK
dest=WORK/"Sills"
bpy.ops.wm.open_mainfile(filepath=str(dest/"SillRow.blend"))
anchors={p['code']:p for p in read(dest/"set.json")['plots']}
plans=street([plot(i).address for i in LOTS])
sc=bpy.context.scene
assert not bpy.data.collections['Mixed'].hide_render
obs=[o for o in bpy.data.collections["Mixed"].objects if 'window_code' in o]
assert len(obs)==6 and len({ob.data for ob in obs})==3
for no,offset in zip(LOTS,OFFSETS):
    for s in plans[plot(no).address]:
        names=[o for o in obs if o['address']==plot(no).address and o['window_code']==s.code]
        assert len(names)==int(s.style!='empty')
        if not names: continue
        ob=names[0]
        assert ob.data.name=='Sill_'+s.style and not ob.hide_render
        assert (Vector(anchors[s.code]['anchor'])+Vector(offset)-ob.location).length<.00001
        assert max(abs(a-b) for a,b in zip(s.tint,ob.color))<.0001
        assert all(any(node.type=='OBJECT_INFO' for node in mat.node_tree.nodes) for mat in ob.data.materials)
assert not [im.name for im in bpy.data.images if im.source=='FILE' and not im.packed_file and im.filepath and not Path(bpy.path.abspath(im.filepath)).exists()]
print("PASS 3 plots and 6 linked objects, 3 meshes, 12 opening choices, scans and tints")
bpy.ops.wm.open_mainfile(filepath=str(dest/"RoseDistance.blend"))
items=bpy.data.collections["Sills at a distance"].objects
assert len(items)==3 and len({o.data.materials[0] for o in items})==1
assert all(bpy.data.objects['Sill_'+k].hide_render for k in ('ivy','grass','cut'))
for o in items:o.data.calc_loop_triangles()
assert sum(len(o.data.loop_triangles) for o in items)==1930
print("PASS one shared distance material, 1930 triangles")
