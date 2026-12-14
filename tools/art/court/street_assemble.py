"""Rehouse the same saved nine facades on unequal lots, with two side entrances."""
import bpy
from mathutils import Vector,Matrix
from pathlib import Path
from dataclasses import asdict,replace
from math import radians
from random import Random
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from street_lots import OUT,SOURCE,THRESHOLD,lots,inputs,read,digest,row,choose
from rose_terrace import make_object
from lane_views import lot as garden
from street_border import fit


def rehouse():
    group=bpy.data.collections["Bank Mixed"]
    items=list(lots())
    before=row()
    transform={}
    for old,p in zip(before,items,strict=True):
        pivot=Vector(old.position)+Vector((0,THRESHOLD,0))
        transform[p.number]=Matrix.Translation((*p.door,0))@Matrix.Rotation(radians(p.angle),4,'Z')@Matrix.Translation(-pivot)
    moved={}
    for obj in group.objects:
        name=obj.name
        if name.startswith("Bank Mixed "):key=int(name.split()[2])
        elif " trim" in name:key=int(name.split()[0])
        elif " fittings" in name:
            owner,=[lot for lot in before if (Vector(lot.position)-obj.location).length<.001]
            key=owner.no
        else:raise ValueError(name)
        obj.matrix_world=transform[key]@obj.matrix_world
        moved[name]=key
    bpy.context.view_layer.update()
    return moved


def patch(source,x0,y0,x1,y1,z):
    # Preserve local texel density using the same road materials as the original strip.
    mesh=bpy.data.objects[source].data.copy()
    v=mesh.vertices
    size=mesh.uv_layers.active.data[1].uv.x-mesh.uv_layers.active.data[0].uv.x
    ratio=(v[1].co.x-v[0].co.x)/size
    for i,(x,y) in enumerate(((x0,y0),(x1,y0),(x1,y1),(x0,y1))):
        v[i].co=(x,y,z)
        mesh.uv_layers.active.data[i].uv=(x/ratio,y/ratio)
    mesh.update()
    make_object("Plot surface",mesh,bpy.context.scene.collection,(0,0,0))


def frontages():
    sc=bpy.context.scene
    edges=bpy.data.collections["Edges"]
    for ob in edges.objects:
        x,y,z=ob.location
        if x>=-10 and x<28 and abs(y)<76:ob.hide_render=True
    for ob in list(sc.collection.objects):
        if ob.name.startswith("study/bank/") or (ob.name.startswith(("Paving.","Earth.")) and
            ob.name not in ("Paving.003","Earth.003")):
            ob.hide_render=True
    mats,scans={},{}
    trees=[bpy.data.meshes["SM_tree_pine_"+str(i)] for i in range(3)]
    bushes=[bpy.data.meshes["SM_hedge_"+str(i)] for i in range(7)]
    grass=[bpy.data.meshes["SM_grass_"+str(i)] for i in range(3)]
    gardens=[]
    for p,old in zip(lots(),row(),strict=True):
        x,y=p.start
        lo,hi=p.limits
        rng=Random("Plot "+str(p.number))
        settings=replace(choose(old.house.address),setback=x-p.fence)
        if abs(p.angle)==90:settings=replace(settings,paving="setts",pots=0)
        w=settings.width/2
        if settings.paving=="setts":
            patch("Paving.004",-9.485,y-w,x+(.12 if y==p.door[1] else w),y+w,.217)
            if y!=p.door[1]:
                a,b=sorted((y,p.door[1]))
                patch("Paving.004",x-w,a-.085,x+w,b+.085,.218)
        gardens.append(garden(sc,mats,scans,settings,x,y,(lo+.135,hi-.135)))
        def add(models,u,v,s,angle):
            ob=make_object("Verge",rng.choice(models),edges,(u,v,.204))
            ob.scale=(s,s,s)
            ob.rotation_euler.z=angle
        a=p.fence+.32
        while a<26:
            scale=rng.uniform(.28,.44)
            add(bushes,a,lo+rng.uniform(-.05,.05),scale,rng.uniform(-.11,.11))
            a+=2.623*scale
        ax,bx=p.bounds()
        if p.number in (31,34,35,36,39):
            add(trees,p.fence-1.091,lo+.55 if y-lo>hi-y else hi-.55,rng.uniform(.36,.62),rng.random()*6.)
        for _ in range(480):
            u,v=rng.uniform(-9.51,ax[0]-.29),rng.uniform(lo,hi)
            if abs(v-y)<w+.077:continue
            add(grass,u,v,rng.uniform(.17,.69),rng.random()*6)
        for _ in range(90):
            add(grass,rng.uniform(-11.56,-11.44),rng.uniform(lo,hi),rng.uniform(.18,.53),rng.random()*6)
        fit(p,settings,mats,scans)
        for _ in range(0 if p.number in (31,33,35,36,37,39) else 8):
            u,v=rng.uniform(p.fence+.44,ax[0]-.8),rng.uniform(lo+.77,hi-.77)
            if abs(v-y)<w+1.1:continue
            add(bushes,u,v,rng.uniform(.28,.62),rng.uniform(-.42,.42))
        if bx[0]<21:
            for i in range(16):
                add(bushes,rng.uniform(bx[0]+1.96,27.),rng.uniform(lo+1.36,hi-1.36),
                    rng.uniform(.51,1.03),rng.random()*6.)
            for _ in range(7):
                add(trees,rng.uniform(bx[0]+2.87,27.5),rng.uniform(lo+2.,hi-2.),rng.uniform(.39,.995),rng.random()*6.)
    return gardens,scans

def build():
    OUT.mkdir(exist_ok=True)
    src=SOURCE/"Eaves.blend"
    if digest(src)!=read(SOURCE/"checks.json")["scene"]:raise ValueError("Recheck cottages")
    bpy.ops.wm.open_mainfile(filepath=str(src))
    moved=rehouse()
    gardens,scans=frontages()
    target=OUT/"Plots.blend"
    bpy.context.preferences.filepaths.file_preview_type="NONE"
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target))
    parcels={p.number:p for p in lots()}
    clear={}
    for name,key in moved.items():
        ob=bpy.data.objects[name]
        if ob.hide_render:continue
        p=parcels[key]
        lo,hi=p.limits
        ys=[(ob.matrix_world@Vector(v)).y for v in ob.bound_box]
        clearance=min(min(ys)-lo,hi-max(ys))
        if clearance<.20:raise ValueError((name,clearance))
        clear[key]=min(clearance,clear.get(key,99))
    if set(clear)!=set(parcels):raise ValueError("Incomplete street")
    info=dict(scene=digest(target),inputs=inputs(),scans=scans,gardens=gardens,
              parcels=[asdict(p) for p in lots()],moved=moved,clear=clear)
    (OUT/"plots.json").write_text(json.dumps(info,indent=1))
    print("Checked all houses",clear,flush=True)


def render(poses,draft):
    scene=OUT/"Plots.blend"
    if digest(scene)!=read(OUT/"plots.json")["scene"]:raise ValueError("Check source")
    bpy.ops.wm.open_mainfile(filepath=str(scene))
    sc=bpy.context.scene
    sc.cycles.device="CPU"
    sc.render.use_persistent_data=True
    sc.render.resolution_percentage=50 if draft else 100
    for pose in poses:
        ref=read(SOURCE/(pose+".json"))
        cam=sc.camera
        cam.location=ref["eye"]
        cam.rotation_euler=(Vector(ref["target"])-Vector(ref["eye"])).to_track_quat("-Z","Y").to_euler()
        cam.data.lens=ref["lens"]
        sc.cycles.samples=3 if draft else ref["samples"]
        sc.cycles.seed=ref["seed"]
        path=OUT/(pose+("_draft" if draft else "")+".png")
        sc.render.filepath=str(path)
        bpy.context.view_layer.update()
        bpy.ops.render.render(write_still=True)
        if not draft:
            rec=dict(eye=list(cam.location),target=ref["target"],lens=cam.data.lens,
                     samples=sc.cycles.samples,seed=sc.cycles.seed,frame=digest(path),
                     checks=digest(OUT/"plots.json"))
            path.with_suffix(".json").write_text(json.dumps(rec,indent=1))


if __name__=="__main__":
    args=sys.argv[sys.argv.index("--")+1:]
    if "resume" not in args:build()
    render([k for k in ("Row","Approach","Gate") if k in args],"draft" in args)
