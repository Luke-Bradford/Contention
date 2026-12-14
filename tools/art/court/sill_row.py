"""Apply the three linked plant meshes to the matching openings on Mill Lane."""
from pathlib import Path
import sys,json
from dataclasses import asdict
from math import atan2
import bpy
from mathutils import Vector
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from rose_terrace import LOTS,plot,OUT,OFFSETS,VIEWS,read,digest
from rose_project import WORK
from sill_slots import street

ROOT=WORK/"Sills"


def tint(mat):
    tree=mat.node_tree
    src=next(n for n in tree.nodes if n.type=="VERTEX_COLOR" and n.layer_name=="Tint")
    links=list(src.outputs[0].links)
    mix=tree.nodes.new("ShaderNodeMixRGB")
    mix.blend_type="MULTIPLY"
    mix.inputs[0].default_value=1.
    tree.links.new(src.outputs[0],mix.inputs[1])
    tree.links.new(tree.nodes.new("ShaderNodeObjectInfo").outputs["Color"],mix.inputs[2])
    for link in links:
        tree.links.new(mix.outputs[0],link.to_socket)


def run(views):
    scene=read(OUT/"scene.json")
    registry=read(ROOT/"set.json")
    plants=ROOT/"RoseSills.blend"
    if digest(plants)!=registry["scene"] or digest(OUT/"MillLane.blend")!=scene["scene"]:
        raise ValueError("Check source scenes")
    bpy.ops.wm.open_mainfile(filepath=str(OUT/"MillLane.blend"))
    sc=bpy.context.scene
    mixed=bpy.data.collections["Mixed"]
    if mixed.hide_render or not bpy.data.collections["Repeated"].hide_render:
        raise ValueError("Check active house collection")
    old=[o for o in mixed.objects if o.name.split(".")[0].split()[-1] in ("high","other","box")]
    if len(old)!=5:
        raise ValueError("Check old boxes")
    for ob in old:
        ob.hide_render=ob.hide_viewport=True
    with bpy.data.libraries.load(str(plants),link=False) as (source,target):
        target.meshes=[s for s in source.meshes if s.startswith("Sill_")]
    lib={mesh.name.removeprefix("Sill_"):mesh for mesh in target.meshes}
    for material in {mat for m in lib.values() for mat in m.materials}:
        tint(material)
    anchors={p["code"]:p for p in registry["plots"]}
    manifest=dict(sources={str(k):digest(k) for k in (HERE/"sill_slots.py",HERE/"sill_row.py",HERE/"variation.py",
                   OUT/"scene.json",ROOT/"set.json")},plots={})
    choices=street([plot(no).address for no in LOTS])
    for no,loc in zip(LOTS,OFFSETS,strict=True):
        address=plot(no).address
        decisions=choices[address]
        manifest["plots"][address]=[asdict(s) for s in decisions]
        for s in decisions:
            if s.style=="empty":
                continue
            point=anchors[s.code]
            normal=point["normal"]
            ob=bpy.data.objects.new(f"{no} {s.code} {s.style}",lib[s.style])
            ob.location=Vector(point["anchor"])+Vector(loc)
            ob.rotation_euler.z=atan2(-normal[0],normal[1])
            ob.color=(*s.tint,1.)
            ob["window_code"]=s.code
            ob["address"]=address
            mixed.objects.link(ob)
    manifest["uses"]={name:mesh.users for name,mesh in lib.items()}
    print("LINKED",manifest["uses"],flush=True)
    draft="draft" in views
    if draft:
        sc.render.resolution_percentage=50
        sc.cycles.samples=5
    elif sc.cycles.samples!=20 or sc.cycles.seed!=413:
        raise ValueError("Check row settings")
    else:
        path=ROOT/"SillRow.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
        manifest["scene"]=digest(path)
        (ROOT/"row.json").write_text(json.dumps(manifest,indent=1))
    for view in views:
        if view=="draft":
            continue
        eye,target,focal=VIEWS[view]
        cam=sc.camera
        cam.location=eye
        cam.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
        cam.data.lens=focal
        bpy.context.view_layer.update()
        dest=ROOT/(view+("_draft" if draft else "")+".png")
        sc.render.filepath=str(dest)
        bpy.ops.render.render(write_still=True)
        if not draft:
            data=dict(frame=digest(dest),eye=eye,target=target,focal=focal,samples=sc.cycles.samples,
                      seed=sc.cycles.seed,row=digest(ROOT/"row.json"))
            dest.with_suffix(".json").write_text(json.dumps(data,indent=1))


if __name__=="__main__":
    run(sys.argv[sys.argv.index("--")+1:])
