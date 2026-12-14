"""Cycles lighting and material study of the old tram works. Geometry remains editable."""
import math
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import district
import lane
import variation
import works
import build
import block

OUT=build.OUT/"Lane"
block.SURFACES.update({
    "Kiln":("Bricks106A",2.4,(.54,.315,.278),.84,0),
    "OchreWash":("Plaster002",3.3,(.91,.664,.388),.87,0),
    "Shop":("PaintedPlaster017",3,(.407,.46,.363),.93,0),
    "Sill":("Concrete048",2,(.87,.83,.731),.95,0),
    "OldPatch":("Plaster001",2.32,(.64,.592,.488),.91,0),
    "Plinth":("Concrete047A",2.93,(.53,.513,.447),.87,0),
    "Concrete":("Concrete049",2.24,(.71,.689,.601),.89,0),
    "Slab":("PavingStones152",2.65,(.49,.451,.428),.91,0),
    "Reflex":(None,1,(.065,.094,.117),.138,.36),
    "Void":(None,1,(.002,.003,.006),.51,0),
    "Blind":("Plaster007",1.53,(.33,.276,.196),.76,0),
    "Curtain":("Plaster007",1.79,(.227,.249,.23),.53,0),
    "WarmGlass":(None,1,(.155,.134,.103),.19,.2),
    "SootGlass":(None,1,(.02,.025,.033),.164,.34),
    "RainGlass":(None,1,(.127,.126,.119),.184,.39),
    "Lip":("Metal027",1.43,(.51,.49,.46),.71,.63),
    "Seam":("Metal064",2.51,(.52,.57,.52),.82,.46),
    "OldWood":("Wood098",1.85,(.61,.526,.43),.82,0),
    "DirtyWhite":("PaintedPlaster017",1.78,(.78,.764,.68),.72,0),
    "Gravel":("Gravel043",3,(.47,.418,.315),.93,0),
    "WetRoad":("Asphalt033",4.4,(.26,.255,.242),.54,0),
    "Marking":("Concrete034",1,(.655,.608,.53),.74,0),
    "Leaf":("ScatteredLeaves009",.87,(.648,.331,.121),.72,0),
    "Bulb":(None,1,(.67,.574,.319),.44,0),
})


def patina(mat,wall=False,wet=False,wear_factor=1):
    """World-space shed water, chipped coating, embedded dirt and standing water."""
    nt=mat.node_tree
    bsdf=nt.nodes["Principled BSDF"]
    add=nt.nodes.new
    def connect(inp,src):
        if hasattr(src,"node"):
            nt.links.new(src,inp)
        else:
            inp.default_value=src
    def mathop(op,*args):
        nd=add("ShaderNodeMath")
        nd.operation=op
        for i,s in enumerate(args):
            connect(nd.inputs[i],s)
        return nd.outputs[0]
    def levels(val,lo,hi):
        n=add("ShaderNodeMapRange")
        connect(n.inputs[0],val)
        n.inputs[1].default_value=lo
        n.inputs[2].default_value=hi
        return n.outputs[0]
    def mix(t,a,b,mode='MIX'):
        n=add("ShaderNodeMixRGB")
        n.blend_type=mode
        for i,s in enumerate((t,a,b)):
            connect(n.inputs[i],s)
        return n.outputs[0]
    pos=add("ShaderNodeNewGeometry").outputs["Position"]
    def noise(scale,zscale=1):
        s=add("ShaderNodeVectorMath")
        s.operation='MULTIPLY'
        connect(s.inputs[0],pos)
        s.inputs[1].default_value=(1,1,zscale)
        n=add("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value=scale
        n.inputs["Roughness"].default_value=.71
        n.inputs["Detail"].default_value=6
        connect(n.inputs[0],s.outputs[0])
        return n.outputs["Fac"]
    axes=add("ShaderNodeSeparateXYZ")
    connect(axes.inputs[0],pos)
    x,_,z=axes.outputs
    base=bsdf.inputs["Base Color"]
    raw=base.links[0].from_socket
    spots=noise(.854)
    grain=noise(9.5)
    coat=mix(levels(spots,.316,.646),(.38,.351,.316,1),(1.22,1.17,1.11,1))
    color=mix(1,raw,coat,'MULTIPLY')
    if wall:
        streak=levels(noise(8,.074),.366,.627)
        level=mathop("ADD",z,mathop("MULTIPLY",spots,1.89))
        damp=levels(level,2.664,.829)
        phase=mathop("MODULO",mathop("ADD",z,1.871),3.22)
        drip=mathop("MULTIPLY",levels(phase,2.072,3.22),levels(noise(1.2,.05),.403,.59))
        local=add("ShaderNodeSeparateXYZ")
        connect(local.inputs[0],add("ShaderNodeTexCoord").outputs["Object"])
        lx=local.outputs[0]
        drain=mathop("MINIMUM",mathop("ABSOLUTE",mathop("SUBTRACT",mathop("ABSOLUTE",lx),8.38)),
                     mathop("ABSOLUTE",mathop("SUBTRACT",lx,2.735)))
        pipes=levels(drain,.77,.047)
        head=levels(z,12.4,13.89)
        wear=mathop("MAXIMUM",mathop("MAXIMUM",head,pipes),mathop("MAXIMUM",damp,mathop("MULTIPLY",drip,.737)))
        wear=mathop("MULTIPLY",wear,wear_factor)
        streaking=mathop("MULTIPLY",wear,mathop("ADD",.24,mathop("MULTIPLY",.84,streak)))
        color=mix(streaking,color,(.154,.134,.118,1),'MULTIPLY')
        soot=levels(mathop("ADD",grain,mathop("MULTIPLY",noise(1.87,.44),.763)),.956,1.16)
        color=mix(soot,color,(.201,.22,.205,1),'MULTIPLY')
        if mat.name.startswith("OchreWash") or mat.name in ("Shop","Plinth","OldPatch","Sill"):
            # Discontinuous boundary between exposed brick, cement skim and top coat.
            peel=mathop("ADD",mathop("ADD",mathop("MULTIPLY",spots,.67),
                    mathop("MULTIPLY",grain,.33)),mathop("MULTIPLY",wear,.128))
            edge=levels(peel,.603,.626)
            exposed=levels(peel,.665,.678)
            tex=add("ShaderNodeTexImage")
            tex.image=bpy.data.images.load(str(build.CC0/"Bricks105"/"Bricks105_2K-JPG_Color.jpg"),check_existing=True)
            coords=add("ShaderNodeCombineXYZ")
            connect(coords.inputs[0],mathop("MULTIPLY",x,.49))
            connect(coords.inputs[1],mathop("MULTIPLY",z,.49))
            connect(tex.inputs[0],coords.outputs[0])
            brick=mix(1,tex.outputs[0],(.38,.25,.219,1),'MULTIPLY')
            color=mix(edge,color,mix(1,coat,(.102,.098,.085,1),'MULTIPLY'))
            color=mix(exposed,color,brick)
            bump=add("ShaderNodeBump")
            bump.invert=True
            bump.inputs["Distance"].default_value=.021
            bump.inputs["Strength"].default_value=.85
            connect(bump.inputs["Height"],edge)
            normal=bsdf.inputs["Normal"]
            connect(bump.inputs["Normal"],normal.links[0].from_socket)
            connect(normal,bump.outputs[0])
    if wet:
        ripple=noise(.26)
        moisture=levels(mathop("ADD",ripple,mathop("MULTIPLY",spots,.166)),.581,.647)
        coat=bsdf.inputs["Coat Weight"]
        connect(coat,moisture)
        bsdf.inputs["Coat Roughness"].default_value=.103
        color=mix(moisture,color,(.318,.356,.376,1),'MULTIPLY')
    connect(base,color)


def sign(value,x,y,z,size,mat):
    curve=bpy.data.curves.new("Enamel letters","FONT")
    curve.body=value
    curve.size=size
    curve.align_x="CENTER"
    curve.align_y="CENTER"
    curve.extrude=.018
    curve.bevel_depth=.004
    curve.materials.append(mat)
    ob=bpy.data.objects.new(value,curve)
    bpy.context.collection.objects.link(ob)
    ob.rotation_euler[0]=math.pi/2
    ob.location=(x,y,z)


def main(row=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    OUT.mkdir(exist_ok=True,parents=True)
    scene=bpy.context.scene
    district.environment(scene)
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.88
    sun=bpy.data.objects["Cloud break"]
    sun.rotation_euler=(math.radians(62),math.radians(3),math.radians(47))
    sun.data.energy=2.02
    sun.data.angle=.12
    sun.data.color=(1,.829,.677)
    mats={name:build.make_material(name) for name in block.SURFACES}
    bulb=mats["Bulb"].node_tree.nodes["Principled BSDF"]
    bulb.inputs["Emission Color"].default_value=(1,.547,.193,1)
    bulb.inputs["Emission Strength"].default_value=5.3
    for key in ("Reflex","RainGlass","SootGlass","WarmGlass","Pane","Smoke"):
        glass=mats[key].node_tree.nodes["Principled BSDF"]
        glass.inputs["Metallic"].default_value=.045
        glass.inputs["Transmission Weight"].default_value=.71
        glass.inputs["Roughness"].default_value=.093
        glass.inputs["Coat Weight"].default_value=.71
        glass.inputs["Coat Roughness"].default_value=.083
        glass.inputs["Base Color"].default_value=(*[(v**.42) for v in block.SURFACES[key][2]],1)
    for name in ("OchreWash","OldPatch","Plinth","Sill","Shop","Kiln","Concrete","Faded"):
        patina(mats[name],True)
    for name in ("Slab","Paving","WetRoad","Marking","Gravel","Seam","OldWood","Petrol","Lip","Brick","Lime"):
        patina(mats[name],wet=name in ("WetRoad","Paving","Slab","Marking"))
    def assemble(fn,x,y,turn=0,reflection=False,materials=None,mirror=False):
        m=build.Model()
        fn(m)
        for ob in m.objects(materials or mats):
            ob.location=(x,y,0)
            ob.rotation_euler[2]=turn
            if mirror:
                ob.scale.x=-1
            if reflection:
                ob.visible_camera=False
    if row:
        variants(assemble,mats)
    else:
        assemble(lane.tenement,0,0)
        assemble(lane.works,21.66,.573)
        assemble(lane.shops,-17.35,.18)
        assemble(district.architecture.Court(),-34.35,7.51)
        sign("S  E  R  V  I  S",-17.37,-.012,4.227,.981,mats["Sill"])
        sign("27",-.33,-.085,2.346,.284,mats["DirtyWhite"])
        sign("4",18.04,.192,4.875,.51,mats["DirtyWhite"])
    assemble(lambda m:lane.ground(m,row),0,0)
    if not row:
        assemble(district.architecture.Court(False,True),-7.5,-25.92,math.pi,True)
    for i,(x,y,sw,dep,n,style) in enumerate((
            (-27,32,31,12,4,"panel"),(5,39,32,13,3,"brick"),
            (39,34,26,12,2,"shops"),(51,9,23,14,6,"slab"),(-59,10,24,13,6,"slab"),
            (-8,18,19,6,1,"garages"),(39,18,16,6,1,"garages"))):
        lot=district.urban.Lot(x,y,sw,dep,n,style)
        assemble(lambda m:district.urban.residential(m,lot,i*345+3),x,y)
    for name,x,y,h,angle in (("winter_maple",-9.615,-2.748,14.6,.96),
                              ("winter_pollard",9.65,-2.78,11.7,2.23),("winter_poplar",32.73,-2.61,19.31,.06),
                              ("winter_maple_young",2,-12.65,9.53,1.06),("winter_maple",-22.21,-12.33,16.4,.61),
                              ("winter_maple",-26,-2.75,13.32,1.44),("winter_poplar",16.14,-12.63,15.24,1.15),
                              ("winter_maple",10.45,5,13.34,1.215),("winter_maple",-10.91,6,14.24,.18)):
        if row:
            if y>0 or y<-10 or x==-26:
                continue
            x={-9.615:-19.47,9.65:18.98,32.73:38.85}[x]
        obj=district.library(name,district.WORK/"assets-r5/trees"/name/(name+".glb"),'tree')
        obj(x,y,-.076,angle,h)
    for i in range(43):
        x=-60+(i*23.416)%120
        y=24.78+1.81*math.sin(i*5.43)
        if abs(x-26)<6:
            continue
        obj(x,y,-.17,i*2.47,9.64+5*math.sin(i))
    for name,x,y,h,angle in (("estate_parked_silver",-12.352,-4.74,4.633,.047),
                              ("panel_van_parked_slate",-28.735,-4.825,5.133,.02),
                              ("mpv_parked",36.076,-4.873,4.513,math.pi-.047),
                              ("box_lorry_parked_ivory",29.907,-5.044,7.64,math.pi)):
        if row and name.startswith(("box_lorry","mpv")):
            continue
        car=district.library(name,district.WORK/"assets-r12-civ/assets"/name/(name+".glb"),'car')
        car(x,y,-.133,angle,h)
    primary="Row" if row else "Corner"
    camera(scene,primary)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/("Flats.blend" if row else "Tramworks.blend")),compress=True)
    render(scene,primary)
    if row:
        render(scene,"Roofs")
        render(scene,"Windows")


def variants(assemble,mats):
    """Bake finish choices into a record that can be reused for all damage states."""
    records=works.placements()
    for record in records:
        number=record["address"]
        x,y=record["centre"]
        style=variation.address(record["settings"]["key"])
        surf=block.SURFACES["OchreWash"]
        mat_name="OchreWash_"+str(number)
        block.SURFACES[mat_name]=(surf[0],surf[1],style.tint,surf[3],surf[4])
        mat=build.make_material(mat_name)
        patina(mat,True,wear_factor=style.wear)
        assemble(lambda m:lane.tenement(m,style),x,y,materials=dict(mats,OchreWash=mat),mirror=style.mirror)
        sign(str(number),x+(.33 if style.mirror else -.33),y-.085,2.346,.284,mats["DirtyWhite"])
    (OUT/"Flats.json").write_text(json.dumps(records,indent=2),encoding="utf8")


VIEWS={
    "Row":((-.25,-70,12.4),(0,0,8.55),31),
    "Roofs":((-36,-51,40),(-1.13,2.79,6.39),32),
    "Windows":((-13.74,-22,7.02),(1.63,.53,7.99),30),
    "Corner":((-14.86,-19.44,4.73),(2.8,.03,5.611),30),
    "Door":((5.625,-8.47,1.714),(1.146,.155,2.155),41),
    "Street":((12.573,-10.866,2.475),(-1.355,0,3.713),32),
    "Shop":((-10.737,-10.017,2.312),(-16.834,.377,2.527),32),
    "Aerial":((-16.75,-43.45,40),(1.734,.64,4.55),38),
    "Foundry":((8.26,-14.659,4.551),(20.724,1.36,5.537),31),
}


def camera(scene,name):
    eye,look,lens=VIEWS[name]
    cam=scene.camera
    cam.location=eye
    cam.rotation_euler=(Vector(look)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
    cam.data.lens=lens
    scene.world.mist_settings.start=46 if name in ("Aerial","Row","Roofs") else 5
    scene.world.mist_settings.depth=662
    scene.cycles.samples=14
    scene.render.resolution_x=2400 if name=="Row" else 1728
    scene.render.resolution_y=864 if name=="Row" else 972
    scene.render.filepath=str(OUT/(name+".png"))


def render(scene,name):
    camera(scene,name)
    bpy.ops.render.render(write_still=True)


if __name__=="__main__":
    if "--" not in sys.argv:
        main()
    elif sys.argv[-1]=="variants":
        main(row=True)
    else:
        for name in sys.argv[sys.argv.index("--")+1:]:
            render(bpy.context.scene,name)
