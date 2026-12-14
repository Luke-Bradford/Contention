"""Check that the details in the saved variation study touch the main piece."""
import sys,json
from collections import defaultdict
from pathlib import Path
import bpy
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
from kit_project import WORK
from export_kit import union_groups
from pack_choices import choose,KEYS,model


def components(mesh,pattern):
    parts=union_groups(mesh)
    sections=defaultdict(list)
    for f in mesh.polygons:
        sections[parts[f.vertices[0]]].append(f.vertices[:])
    trees={}
    for key,faces in sections.items():
        ids=sorted({idx for f in faces for idx in f})
        local={global_id:i for i,global_id in enumerate(ids)}
        trees[key]=BVHTree.FromPolygons([mesh.vertices[i].co for i in ids],
            [[local[j] for j in f] for f in faces],all_triangles=True,epsilon=.00007)
    root=parts[0]
    assert pattern.labels[0] in ("bag","shroud")
    linked={root}
    while True:
        reach={i for i in trees if i not in linked and any(trees[i].overlap(trees[j]) for j in linked)}
        if not reach:
            break
        linked.update(reach)
    loose=[(i,pattern.labels[i]) for i in trees if i not in linked]
    return len(trees),loose


if __name__=="__main__":
    folder=WORK/"Packs"
    report=json.loads((folder/"choices.json").read_bytes())
    assert report["group"]==choose(KEYS)
    bpy.ops.wm.open_mainfile(filepath=str(folder/"Packs.blend"))
    all_loose=[]
    for key,spec in report["group"].items():
        pattern=model(spec["load"])
        mesh=bpy.data.objects[key].data
        assert len(mesh.polygons)==len(pattern.faces) and len(mesh.vertices)==len(pattern.points)
        count,loose=components(mesh,pattern)
        print(spec["load"],count,"islands. Loose details",loose)
        all_loose.extend(loose)
    assert not all_loose
