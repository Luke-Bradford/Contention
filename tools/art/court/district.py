"""Offline Blender city study. Instances for vegetation, cars and the low-rise fringe."""
import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Matrix,Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import architecture
import block
import build
import street
import urban

OUT=build.OUT/"District"
WORK=Path(r"D:\Contention\work")
SKY=Path(r"D:\Contention\tools\cc0\polyhaven\hdri\overcast_soil_puresky\overcast_soil_puresky_2k.hdr")
block.SURFACES.update(architecture.SURFACES)
block.SURFACES.update(street.SURFACES)
block.SURFACES.update({
    "Sand":("PaintedPlaster017",3.77,(.73,.565,.334),.94,0),
    "Silt":("Plaster001",3.26,(.55,.50,.421),.98,0),
    "Cream":("Concrete048",2.58,(.84,.79,.67),.9,0),
    "Mint":("Plaster002",4.15,(.5,.621,.532),.97,0),
    "Limestone":("Concrete048",2.9,(.55,.568,.524),.89,0),
    "Umber":("Bricks105",2.04,(.38,.41,.391),.95,0),
    "Dust":("Concrete042A",3.83,(.37,.388,.387),.95,0),
    "Slate":("Concrete042A",2.75,(.61,.65,.675),.82,.18),
    "Tile":("RoofingTiles013A",1.67,(.43,.424,.407),.98,0),
    "Dark":(None,1,(.016,.018,.025),.26,.07),
    "Pitch":("Concrete042A",4.6,(.458,.47,.51),.86,.05),
    "Road":("Asphalt031",6.2,(.24,.25,.27),.81,0),
    "Grass":("Grass004",5.25,(.46,.39,.52),.99,0),
    "Moss":("ScatteredLeaves009",3.34,(.37,.37,.33),.98,0),
    "Stain":("Asphalt031",4.45,(.15,.16,.17),.83,0),
    "Court":("Asphalt033",6,(.26,.51,.51),.91,0),
    "Sheer":(None,1,(.147,.164,.155),.3,.14),
    "Candle":(None,1,(.66,.354,.125),.39,.15),
    "Paving":("PavingStones151",3,(.62,.615,.64),.99,0)
})
rng=random.Random(1251)


def weather(mats):
    """Break up tiled textures at block scale. Position is in world metres."""
    for name in ("Grass","Road","Paving","Asphalt","Base","Slate","Pitch","Silt",
                 "Sand","Limestone","Brick","Cream","Mint","Umber","Zinc","Stone"):
        nt=mats[name].node_tree
        add=nt.nodes.new
        pos=add("ShaderNodeNewGeometry")
        noise=add("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value=.09 if name in ("Grass","Road","Asphalt") else .32
        noise.inputs["Detail"].default_value=6
        noise.inputs["Roughness"].default_value=.73
        nt.links.new(pos.outputs["Position"],noise.inputs["Vector"])
        ramp=add("ShaderNodeValToRGB")
        dark,light=ramp.color_ramp.elements
        dark.position=.365
        light.position=.64
        dark.color=(.19,.224,.199,1) if name=="Grass" else (.33,.365,.405,1)
        light.color=(1.61,1.29,1.23,1) if name=="Grass" else (1.34,1.315,1.29,1)
        nt.links.new(noise.outputs["Fac"],ramp.inputs["Fac"])
        color=nt.nodes.get("Principled BSDF").inputs["Base Color"]
        mult=add("ShaderNodeMixRGB")
        mult.blend_type='MULTIPLY'
        mult.inputs[0].default_value=1
        nt.links.new(color.links[0].from_socket,mult.inputs[1])
        nt.links.new(ramp.outputs[0],mult.inputs[2])
        nt.links.new(mult.outputs[0],color)
    lit=mats["Candle"].node_tree.nodes["Principled BSDF"]
    lit.inputs["Emission Color"].default_value=(1,.495,.177,1)
    lit.inputs["Emission Strength"].default_value=.93


def air(scene):
    """Mix aerial perspective from each pixel's actual depth in the 3D scene."""
    scene.view_layers[0].use_pass_mist=True
    m=scene.world.mist_settings
    m.falloff='LINEAR'
    nt=bpy.data.node_groups.new("Winter haze","CompositorNodeTree")
    scene.compositing_node_group=nt
    nt.interface.new_socket(name='Image',in_out='OUTPUT',socket_type="NodeSocketColor")
    layers=nt.nodes.new("CompositorNodeRLayers")
    mix=nt.nodes.new("ShaderNodeMix")
    mix.data_type='RGBA'
    mix.inputs[7].default_value=(.44,.523,.631,1)
    out=nt.nodes.new("NodeGroupOutput")
    nt.links.new(layers.outputs["Mist"],mix.inputs[0])
    nt.links.new(layers.outputs["Image"],mix.inputs[6])
    nt.links.new(mix.outputs[2],out.inputs[0])


def library(tag,path,axis):
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    objects=set(bpy.data.objects)-before
    bpy.context.view_layer.update()
    meshes=[ob for ob in objects if ob.type=="MESH"]
    box=[ob.matrix_world@Vector(p) for ob in meshes for p in ob.bound_box]
    lo,hi=(Vector(fn(t) for t in zip(*box)) for fn in (min,max))
    dims=hi-lo
    origin=Vector(((lo.x+hi.x)*.5,(lo.y+hi.y)*.5,lo.z))
    collection=bpy.data.collections.new(tag)
    for ob in objects:
        for parent in list(ob.users_collection):
            parent.objects.unlink(ob)
        collection.objects.link(ob)
    collection.instance_offset=origin
    print(tag,tuple(round(t,2) for t in dims),flush=True)
    def place(x,y,z,a,length,uniform=True):
        obj=bpy.data.objects.new(tag,None)
        obj.instance_type="COLLECTION"
        obj.instance_collection=collection
        obj.empty_display_size=.15
        obj.location=(x,y,z)
        obj.rotation_euler.z=a+(math.pi/2 if axis=='car' and dims.y>dims.x else 0)
        scale=length/(dims.z if axis=='tree' else max(dims.x,dims.y))
        obj.scale=(scale,scale,scale if uniform else min(scale,1))
        bpy.context.collection.objects.link(obj)
    return place


def environment(scene):
    scene.world=bpy.data.worlds.new("December")
    world=scene.world
    world.use_nodes=True
    nt=world.node_tree
    hdr=nt.nodes.new('ShaderNodeTexEnvironment')
    hdr.image=bpy.data.images.load(str(SKY))
    nt.links.new(hdr.outputs[0],nt.nodes['Background'].inputs['Color'])
    nt.nodes['Background'].inputs['Strength'].default_value=.68
    sun=bpy.data.lights.new("Cloud break","SUN")
    sun.energy=3.31
    sun.angle=.043
    sun.color=(1,.812,.62)
    ob=bpy.data.objects.new("Cloud break",sun)
    bpy.context.collection.objects.link(ob)
    ob.rotation_euler=(math.radians(59),math.radians(12),math.radians(-48))
    scene.render.engine="CYCLES"
    scene.cycles.device='CPU'
    scene.cycles.use_denoising=True
    scene.cycles.samples=10
    scene.cycles.max_bounces=3
    scene.cycles.diffuse_bounces=1
    scene.cycles.glossy_bounces=1
    scene.render.resolution_x=1600
    scene.render.resolution_y=900
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=.07
    cam=bpy.data.objects.new("Aerial",bpy.data.cameras.new("Aerial"))
    cam.data.clip_end=6000
    bpy.context.collection.objects.link(cam)
    scene.camera=cam
    air(scene)


def street_grid(m):
    b=m.box
    m.group="Streets"
    b("Grass",-2400,-1800,-1,2400,3000,-.24)
    for x in urban.XS:
        w=17 if x==0 else 5.4
        b("Paving",x-w-3,-780,-.35,x+w+3,1300,-.153)
        b("Road",x-w,-780,-.145,x+w,1300,-.109)
        for y in range(-490,941,7):
            if min(abs(y-k) for k in urban.YS)<10:
                continue
            for offset in ((-12,-8,8,12) if not x else (0,)):
                b("Stone",x+offset-.082,y,-.11,x+offset+.082,y+3.43,-.101)
    for y in urban.YS:
        b("Paving",-980,y-8,-.33,980,y+8,-.14)
        b("Asphalt",-980,y-5.25,-.13,980,y+5.25,-.098)
        for x in range(-740,800,7):
            if min(abs(x-k) for k in urban.XS)>19:
                b("Stone",x,y-.077,-.098,x+3.2,y+.077,-.092)
        for s in (-1,1):
            for k in range(-5,6):
                b("Lime",k*2.9-1.08,y+8*s-1.32,-.105,k*2.9-.51,y+8*s+1.32,-.088)
    for a,d in zip(urban.YS,urban.YS[1:]):
        b("Base",-3.68,a+10,-.12,3.68,d-10,.012)
        b("Earth",-3.48,a+10.16,.011,3.48,d-10.16,.035)
    for x in (-2.34,-1.06,1.06,2.34):
        b("Iron",x-.072,-620,.037,x+.072,1024,.113)
    for y in range(-462,820,29):
        if min(abs(y-k) for k in urban.YS)<10:
            continue
        m.rod("Base",(0,y,.022),(0,y,8.5),.133,6)
        m.rod("Iron",(-4,y,7.68),(4,y,7.68),.092,5)
        for x in (-16.41,16.41):
            m.rod("Iron",(x,y,-.14),(x,y,8.91),.096,5)
            m.rod("Iron",(x,y,8.81),(x*.82,y,9.57),.065,5)
            b("Base",x*.82-.36,y-.216,9.51,x*.82+.36,y+.216,9.76)


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    environment(scene)
    mats={k:build.make_material(k) for k in block.SURFACES}
    weather(mats)
    trees=[library(k,WORK/"assets-r5/trees"/k/(k+"_lod2.glb"),'tree')
           for k in ("winter_maple","winter_maple_young","winter_poplar","winter_pollard")]
    def vehicle(k):
        return library(k,WORK/"assets-r12-civ/assets"/k/(k+"_lod1.glb"),'car')
    cars=[vehicle(k) for k in ("estate_parked","estate_parked_silver","mpv_parked_blue","pickup_parked_oxblood",
             "panel_van_parked_slate","minibus_parked","mpv_parked","pickup_parked","panel_van_parked")]
    bus=vehicle("city_bus_parked_ochre")
    houses=[library(k,WORK/"assets-r20-map01-buildings/glb"/(k+"_lod2.glb"),"house")
            for k in ("village_house_1","village_house_2","village_house_3","village_house_4","village_house_5","farmhouse")]
    lots,plots=urban.plan()
    assert not list(urban.conflicts(lots))
    road=build.Model()
    street_grid(road)
    def plant(x,y,h=13,kind=None):
        tree=trees[kind] if kind is not None else rng.choice(trees)
        tree(x,y,-.11,rng.random()*math.tau,rng.uniform(h*.68,h*1.14))
    for idx,l in enumerate(lots):
        if l.family=="villa":
            rng.choice(houses)(l.x,l.y,-.037,l.q*math.pi/2,14.6,False)
            continue
        m=build.Model()
        if l.family=="twelve":
            architecture.Court()(m)
        else:
            urban.residential(m,l,idx*79+5)
        for ob in m.objects(mats):
            ob.location=(l.x,l.y,0)
            ob.rotation_euler.z=l.q*math.pi/2
        if idx%40==0:
            print("building",idx,flush=True)
    print("plots",len(plots),flush=True)
    road.group="Courtyards"
    for a,b,c,d,kind in plots:
        road.box("Grass",a-3.2,c-3.2,-.27,b+3.2,d+3.2,-.061)
        for x in (a-1,b+1):
            road.box("Paving",x-1.06,c-3,-.12,x+1.06,d+3,-.038)
        for y in (c-1,d+1):
            road.box("Paving",a-3,y-1.17,-.122,b+3,y+1.17,-.036)
        u,v=(a+b)/2,(c+d)/2
        local=[l.bounds() for l in lots if a<l.x<b and c<l.y<d]
        paved=[]
        if kind=="park":
            road.box("Paving",u-2,c,-.1,u+2,d,-.031)
            road.box("Paving",a,v-2,-.1,b,v+2,-.028)
            road.box("Court",u+6,v+6,-.1,u+27,v+41,-.035)
            for i in (7,23,40):
                road.box("Lime",u+7,v+i,-.036,u+26,v+i+.22,-.031)
            for i in (7,26):
                road.box("Lime",u+i,v+7,-.036,u+i+.22,v+40,-.03)
            for s in (6,27):
                for k in range(6,43,3):
                    road.rod("Iron",(u+s,v+k,0),(u+s,v+k,3.1),.052,6)
                road.rod("Iron",(u+s,v+6,3.06),(u+s,v+42,3.06),.052,6)
            paved.append((u+6,v+6,u+27,v+41))
        elif kind!="depot":
            path=u+rng.uniform(-.15,.15)*(b-a)
            side=v+rng.uniform(-.14,.14)*(d-c)
            for start,end in urban.open_strips(c-3,d+3,path,4.7,local,True):
                road.box("Asphalt",path-2.35,start,-.156,path+2.35,end,-.023)
                paved.append((path-2.35,start,path+2.35,end))
                for lo,hi in urban.open_strips(start,end,path+5.1,5.5,local,True):
                    if hi-lo<15 or kind=="villas":
                        continue
                    road.box("Road",path+2.34,lo,-.095,path+7.84,hi,-.032)
                    paved.append((path+2.34,lo,path+7.84,hi))
                    for k in range(1,int((hi-lo)/2.78)):
                        y=lo+k*2.78
                        road.box("Stone",path+2.6,y,-.033,path+7.66,y+.094,-.029)
                        if abs(y-side)>5 and rng.random()<.61:
                            rng.choice(cars)(path+5.1,y-1.29,-.027,rng.choice((0,math.pi))+rng.uniform(-.036,.036),rng.uniform(4.05,4.94))
            for start,end in urban.open_strips(a-1,b+1,side,2.1,local):
                road.box("Paving",start,side-1.05,-.102,end,side+1.05,-.021)
                paved.append((start,side-1.05,end,side+1.05))
        else:
            road.box("Asphalt",a,c,-.089,b,d,-.032)
        for y in range(int(c)+3,int(d),10):
            for x in (a+.85,b-.85):
                if rng.random()<.7:
                    plant(x,y,12 if kind=="villas" else 16)
        for _ in range(145 if kind=="park" else 62):
            x,y=rng.uniform(a,b),rng.uniform(c,d)
            if kind=="park" and min(abs(x-u),abs(y-v))<3:
                continue
            if not any(x0-3<x<x1+3 and y0-3<y<y1+3 for x0,y0,x1,y1 in local+paved):
                h=rng.uniform(6,19)
                plant(x,y,h)
                for _ in range(rng.randrange(4)):
                    plant(x+rng.uniform(-2,2),y+rng.uniform(-2,2),rng.uniform(2.5,6),1)
        for y in (c-7.02,d+7.01):
            for x in range(int(a)+5,int(b)-4,6):
                if rng.random()<.31:
                    rng.choice(cars)(x,y,-.09,rng.choice((0,math.pi))+rng.uniform(-.028,.028),rng.uniform(4.31,5.11))
    for s in (-1,1):
        transit=49 if s==1 else 189
        bus(s*14.57,transit,-.105,s*math.pi/2,11.46)
        for y in range(-388,708,7):
            if min(abs(y-k) for k in urban.YS)>15:
                plant(s*21.39,y,12,1 if rng.random()<.53 else 2)
                if rng.random()<.57 and abs(y-transit)>10:
                    rng.choice(cars)(s*rng.choice([6.37,10.4,14.57]),y+rng.uniform(-.9,.9),-.105,s*math.pi/2,rng.uniform(4.21,5.14))
    for _ in range(1500):
        plant(rng.uniform(-1010,1010),rng.uniform(735,1010),17)
    for ob in road.objects(mats):
        pass
    bpy.context.view_layer.update()
    (OUT/"layout.json").write_text(json.dumps(dict(lots=[vars(l) for l in lots],plots=plots),indent=1))
    shot(scene,"Avenue")
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"District.blend"),compress=True)
    render(scene,"Avenue")


VIEWS={
    "Avenue":((-96,-185,95),(24,74,6),39),
    "Estate":((158,-74,93),(-49,75,9),50),
    "Plan":((0,146,1670),(0,146,0),28),
    "Quarter":((164,-128,165),(32,100,0),36),
    "Boulevard":((8,-58,16),(32,44,9),42),
    "Skyline":((-92,-490,136),(10,199,1),32)
}


def shot(scene,name):
    eye,target,lens=VIEWS[name]
    cam=scene.camera
    cam.location=eye
    cam.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
    cam.data.lens=lens
    mist=scene.world.mist_settings
    mist.start=1650 if name=="Plan" else max(6,eye[2]*1.35)
    mist.depth=5900 if name=="Plan" else 1690
    scene.render.filepath=str(OUT/(name+".png"))


def render(scene,name):
    shot(scene,name)
    bpy.ops.render.render(write_still=True)


if __name__=="__main__":
    if "--" not in sys.argv:
        main()
    else:
        for name in sys.argv[sys.argv.index("--")+1:]:
            render(bpy.context.scene,name)
