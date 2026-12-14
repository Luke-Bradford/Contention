"""Build and render nine instances on fixed lots using the surveyed house and winter plants."""
import sys,json
from pathlib import Path
from random import Random
from dataclasses import asdict
import bpy
import numpy as np
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from bank_plots import WORK,OUT,plot,row,seed
from rose_row import SURVEY,indexed,read,digest
from rose_terrace import kit,detail,make_object,ground,NAME
from bank_set import separate,shift_stack,backdrop
from lane_views import lot as garden,surface
from bank_roof import addition
from lane_garden import choose

VIEWS={
    "Row":((-73.,31.,46.),(2.,8.4,2.55),25),
    "Approach":((-22.,47.8,5.85),(-1.,25.1,4.),35),
    "Gate":((-10.506,34.06,1.863),(1.544,29.73,4.486),26.5)
}
CUTS=("Mixed","Cycle")


def materials(lot):
    p=lot.house
    old=plot(lot.weather)
    obj=next(o for o in bpy.data.collections["Mixed"].objects if o.name.startswith(f"{lot.weather} {old.name} main"))
    numbers={"Lime":(old.paint,p.paint),"Clay":(old.tile,p.tile),"Enamel":(old.wood,p.wood)}
    result=[]
    for slot in obj.material_slots:
        mat=slot.material
        kind=mat.name.split(" ")[-1]
        if kind in numbers or kind=="Glass":
            mat=mat.copy()
            mat.name=f"Bank {lot.no} {kind}"
            nodes=mat.node_tree.nodes
            if kind=="Glass":
                change,=[n for n in nodes if n.type=="MATH" and n.operation=="ADD" and
                         not n.inputs[1].is_linked and abs(n.inputs[1].default_value-old.room_offset)<.0001]
                change.inputs[1].default_value=p.room_offset
            else:
                before,tint=numbers[kind]
                change,=[n for n in nodes if n.type=="MIX_RGB" and n.blend_type=="MULTIPLY"
                         and not n.inputs[2].is_linked and np.allclose(n.inputs[2].default_value[:3],before)]
                change.inputs[2].default_value=(*tint,1)
                if kind=="Lime":
                    fade,=[n for n in nodes if n.type=="MIX_RGB" and n.blend_type=="MULTIPLY"
                           and abs(n.inputs[0].default_value-.343)<.001]
                    fade.inputs[0].default_value=.343*p.age
        result.append(mat)
    return result


def surroundings(sc):
    # Retain light, ground and the shared material library. Replace the short
    # study's footpaths and screening with a longer layout for these plots.
    for ob in list(sc.collection.objects):
        if ob.name.startswith(("Winter","Paving","Earth")):
            ob.hide_render=ob.hide_viewport=True
    ground("Road",-18.8,-171,-12.4,164,.214)
    ground("Earth",-19.604,-173,-11.562,166,.212)
    ground("Paving",-11.434,-120,-9.473,147,.222)
    mats,scans={},{}
    yards=[]
    coll=bpy.data.collections.new("Edges")
    sc.collection.children.link(coll)
    trees=[bpy.data.meshes["SM_tree_pine_"+str(i)] for i in range(3)]
    bushes=[bpy.data.meshes["SM_hedge_"+str(i)] for i in range(7)]
    grass=[bpy.data.meshes["SM_grass_"+str(i)] for i in range(3)]
    for lot in row():
        x,y,z=lot.position
        rng=Random(seed(lot.house.address,"border"))
        start=y+3.024
        def plant(mesh,a,b,s,angle):
            ob=make_object("Winter planting",mesh,coll,(a,b,.204))
            ob.scale=(s,s,s)
            ob.rotation_euler.z=angle
        # A small yard with a short path leading to each door.
        settings=choose(lot.house.address)
        w=settings.width*.5
        ground("Paving",-9.485,start-w,x+.078,start+w,.217)
        ground("Earth",x-.334,y-.327,x+20.34,y+8.35,.203)
        edge=(lot.no-35)*12.5-2.223
        yards.append(garden(sc,mats,scans,settings,x,start,(edge+.09,edge+12.41)))
        end=x-settings.setback+.349
        a=end
        while a<rng.uniform(12.,20.):
            scale=rng.uniform(.268,.56)
            plant(rng.choice(bushes),a,edge+rng.uniform(-.094,.094),scale,rng.uniform(-.08,.08))
            a+=2.658*scale
        if lot.no%4!=2:
            plant(rng.choice(trees),end-1.021,edge+.542,rng.uniform(.368,.707),rng.random()*6)
        for _ in range(13):
            plant(rng.choice(trees),rng.uniform(25,49),rng.uniform(edge-1,edge+13),
                  rng.uniform(.54,1.24),rng.random()*6)
        # Winter growth gathers beside the paths. Keep the steps clear.
        for _ in range(326):
            a=rng.uniform(-9.62,x-2.14)
            delta=rng.choice((-1,1))*(w+.102+rng.random()**2*3.62)
            plant(rng.choice(grass),a,start+delta,rng.uniform(.226,.743),rng.random()*6)
        for _ in range(83):
            plant(rng.choice(grass),rng.uniform(-11.58,-11.47),rng.uniform(edge,edge+12.5),
                  rng.uniform(.174,.431),rng.random()*6)
        for sign in (-1,1):
            a=rng.uniform(-9.064,end-1.012)
            b=start+sign*(w+rng.uniform(.562,1.552))
            if rng.random()<.55:
                plant(rng.choice(bushes),a,b,rng.uniform(.326,.627),rng.random()*6)
    for i in range(98):
        plant(rng.choice(trees),rng.uniform(-9.85,47.),rng.choice((-1,1))*rng.uniform(62.,102.),
              rng.uniform(.426,1.128),rng.random()*6.28)
    # A closer bank of trees beyond the road frames the lower part of the overview.
    for i in range(92):
        plant(rng.choice(trees),rng.uniform(-44.,-23.),rng.uniform(-72.,67.),
              rng.uniform(.245,.69),rng.random()*6.28)
    for i in range(238):
        plant(rng.choice(trees),rng.uniform(49.,95.),rng.uniform(-116.,104.),
              rng.uniform(.46,1.274),rng.random()*6.28)
    backdrop(sc)
    return dict(yards=yards,scans=scans)


def assemble():
    path=OUT/"MillLane.blend"
    if digest(path)!=read(OUT/"scene.json")["scene"]:
        raise ValueError("Recheck the three-house source")
    bpy.ops.wm.open_mainfile(filepath=str(path))
    sc=bpy.context.scene
    master=bpy.data.objects[NAME]
    survey=indexed(read(SURVEY/"walls.json"))
    for key in ("Mixed","Repeated"):
        coll=bpy.data.collections[key]
        coll.hide_render=coll.hide_viewport=True
    exterior=surroundings(sc)
    shell,stack=separate(survey)
    batches={}
    record={}
    accents={}
    for key in CUTS:
        group=bpy.data.collections.new("Bank "+key)
        sc.collection.children.link(group)
        batches[key]=group
        record[key]=[]
        original={}
        for lot in row(key=="Cycle"):
            pos=Vector(lot.position)
            if lot.house.address not in original:
                original[lot.house.address]=materials(lot)
            mats=original[lot.house.address]
            labels=[]
            for label,shift in [*kit(survey,lot.house),("stack",shift_stack(lot.stack_x))]:
                labels.append(label)
                mesh=shell if label=="main" else stack if label=="stack" else bpy.data.meshes["Shared_"+label]
                ob=make_object(f"Bank {key} {lot.no} {label}",mesh,group,master.location+pos+shift)
                for slot,m in zip(ob.material_slots,mats):
                    slot.link="OBJECT"
                    slot.material=m
            detail(lot.house,group,pos)
            m=addition(lot)
            if m.faces:
                labels.extend(m.tags)
                data=bpy.data.meshes.new(str(lot.no)+" trim")
                data.from_pydata(m.points,[],[f[0] for f in m.faces])
                for name in m.slots:
                    if name not in accents:
                        mat=surface(name,exterior["scans"])
                        bsdf=mat.node_tree.nodes.get("Principled BSDF")
                        if name=="Glass":
                            bsdf.inputs["Roughness"].default_value=.166
                        if name=="Zinc":
                            bsdf.inputs["Roughness"].default_value=.589
                            bsdf.inputs["Metallic"].default_value=.374
                        accents[name]=mat
                    data.materials.append(accents[name])
                colours=[]
                for face,rec in zip(data.polygons,m.faces):
                    face.material_index=rec[1]
                    colours.extend([(*rec[2],1.)]*face.loop_total)
                data.color_attributes.new("Tint","FLOAT_COLOR","CORNER").data.foreach_set("color",np.asarray(colours,np.float32).ravel())
                if data.validate():
                    raise ValueError(lot.no)
                trim=make_object(data.name,data,group,pos)
                mod=trim.modifiers.new("Timber edges","BEVEL")
                mod.width=.003
                mod.segments=2
            record[key].append(dict(parcel=asdict(lot),labels=labels))
        mains=[o for o in group.objects if o.data==shell]
        if len(mains)!=9 or len({o.material_slots[0].material for o in mains})!=(9 if key=="Mixed" else 3):
            raise ValueError("Check material overrides")
    return sc,batches,record,exterior


def main(args):
    WORK.mkdir(parents=True,exist_ok=True)
    sc,batches,record,exterior=assemble()
    draft="draft" in args
    sc.cycles.samples=4 if draft else 12
    sc.cycles.device="CPU"
    sc.cycles.seed=465
    sc.cycles.use_denoising=True
    sc.render.use_persistent_data=True
    sc.render.resolution_percentage=50 if draft else 100
    def show(key):
        for k,c in batches.items():
            c.hide_render=c.hide_viewport=(k!=key)
    show("Mixed")
    if not draft:
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=str(WORK/"Bank.blend"),compress=True,relative_remap=True)
        files=[WORK/"Bank.blend",OUT/"MillLane.blend",SURVEY/"walls.json"]
        files.extend(HERE/p for p in ("bank_plots.py","bank_set.py","bank_roof.py","bank_views.py","rose_row.py",
                                      "rose_terrace.py","variation.py","lane_garden.py","lane_views.py","rose_roof.py"))
        (WORK/"scene.json").write_text(json.dumps(dict(batches=record,exterior=exterior,
            inputs={str(p):digest(p) for p in files}),indent=1))
    for key in CUTS:
        show(key)
        for pose,(eye,target,lens) in VIEWS.items():
            if pose not in args and set(args).intersection(VIEWS):
                continue
            cam=sc.camera
            cam.location=eye
            cam.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
            cam.data.lens=lens
            bpy.context.view_layer.update()
            name=pose+"_"+key+("_draft" if draft else "")
            file=WORK/(name+".png")
            sc.render.filepath=str(file)
            print("RENDER",name,flush=True)
            bpy.ops.render.render(write_still=True)
            if not draft:
                info=dict(eye=eye,target=target,lens=lens,key=key,seed=sc.cycles.seed,samples=sc.cycles.samples,
                          frame=digest(file),scene=digest(WORK/"scene.json"))
                file.with_suffix(".json").write_text(json.dumps(info,indent=1))


if __name__=="__main__":
    main(sys.argv[sys.argv.index("--")+1:])
