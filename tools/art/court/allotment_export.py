"""Export kitchen gardens at their survey pivots. No house or fence edits."""
import sys,json
from pathlib import Path
import bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from allotment_project import WORK,BUILD,NAMES,read,digest,MAP,DRESSING,BASE
from allotment_form import build as garden
from allotment_survey import survey,check_terrain
from allotment_relief import bake
from rose_house import LAYERS
from bloom_export import precision
import field_mesh as art


def export(rec,name):
    m=garden(rec)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    data=bpy.data.meshes.new(name)
    data.from_pydata(m.points,[],[f[0] for f in m.faces])
    if data.validate():
        raise ValueError("Check garden geometry")
    for slot in m.slots:
        data.materials.append(bpy.data.materials.new(slot))
    data.polygons.foreach_set("material_index",np.array([f[1] for f in m.faces],np.int32))
    colors=np.empty((len(data.loops),4),np.float32)
    uv=np.empty((len(data.loops),2),np.float32)
    spans={k:v[1] for k,v in LAYERS.items()}
    spans.update(Dug=1.71,Ballast=2.35,SillTint=.12)
    for poly,(inds,slot,c,*_) in zip(data.polygons,m.faces,strict=True):
        region=slice(poly.loop_start,poly.loop_start+len(inds))
        if inds[0] in m.paint:
            colors[region]=[m.paint[i] for i in inds]
            poly.use_smooth=True
        else:
            colors[region]=(*c,1.)
        if m.slots[slot]=="Savoy":
            uv[region]=[m.charts[v] for v in inds]
            continue
        skip=max(range(3),key=lambda k:abs(poly.normal[k]))
        i,j=[k for k in range(3) if k!=skip]
        period=spans[m.slots[slot]]
        a=m.points[inds[0]]
        x,y=(a[i]/period,a[j]/period)
        if m.slots[slot]!="SillTint":
            x,y=round(x),round(y)
        uv[region]=[(m.points[v][i]/period-x,1.-(m.points[v][j]/period-y)) for v in inds]
    data.color_attributes.new("Finish","FLOAT_COLOR","CORNER").data.foreach_set("color",colors.ravel())
    data.uv_layers.new(name="Metres").data.foreach_set("uv",uv.ravel())
    data.update()
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.update()
    precision(data)
    spec=art.export(obj,name,dict(address=rec["address"],gate=rec["gate"],parts=m.tags,sites=m.sites,plot=rec))
    if spec["triangles"]!=sum(m.tags.values()):
        raise ValueError("Lost faces")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(BUILD/(name+".fbx")),colors_type="LINEAR")
    mesh,=[ob.data for ob in bpy.context.scene.objects if ob.type=="MESH"]
    precision(mesh)
    if (len(mesh.loop_triangles)!=spec["triangles"] or len(mesh.color_attributes)!=1
        or [s.name for s in mesh.materials]!=m.slots):
        raise ValueError("Check FBX readback "+name)
    return [BUILD/(name+"."+ext) for ext in ("json","blend","fbx")]


if __name__=="__main__":
    art.OUT=BUILD
    BUILD.mkdir(exist_ok=True,parents=True)
    inputs=[HERE/n for n in ("allotment_survey.py","allotment_form.py","allotment_crop.py","allotment_export.py",
                               "sill_form.py","home_mesh.py","rose_house.py","field_mesh.py","bloom_export.py","variation.py")]
    inputs.extend((BASE/MAP,BASE/DRESSING))
    inputs.append(HERE/"allotment_relief.py")
    inputs.extend(bake(BUILD))
    check_terrain(WORK/"Control")
    for rec,name in zip(survey(),NAMES,strict=True):
        inputs+=export(rec,name)
    (BUILD/"checked.json").write_text(json.dumps({str(f):digest(f) for f in inputs},indent=1))
