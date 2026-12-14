"""Read-only FBX diagnostic for the house import's shading warning."""
import sys,json
from pathlib import Path
import bpy
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fall_project import WORK,BUILD,SITES,independent,read,digest
from bevel_export import basis
import bloom_export as fitted

fitted.BUILD=BUILD
data={}
for k in SITES:
    source=BUILD/(k+".fbx")
    sha=digest(source)
    if sha!=read(BUILD/"checked.json")[str(source)]:
        raise ValueError(k)
    fitted.validate(read(BUILD/(k+".json")))
    mesh,=[o.data for o in bpy.context.scene.objects if o.type=="MESH"]
    data[k]=dict(sha256=sha,short_tangents_by_material=basis(mesh))
independent(WORK/"shading.json",WORK).write_text(json.dumps(data,indent=1))
print("FBX tangent check",data)
