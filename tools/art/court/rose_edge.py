"""Dress the studio lane with the project’s existing winter hedges and pines."""
from math import pi
from random import Random
import bpy
from rose_project import FIELD,digest

ROOT=FIELD/"Build"


def surround(sc,turf):
    rng=Random(219)
    assets={}
    # Blend the light pavers back into the grass along irregular, dirtier edges.
    for obj in list(sc.objects):
        if not obj.name.startswith("Paving"):
            continue
        mat=obj.data.materials[0].copy()
        obj.data.materials[0]=mat
        nt=mat.node_tree
        node=nt.nodes.new
        link=nt.links.new
        uv=node("ShaderNodeTexCoord")
        noise=node("ShaderNodeTexNoise")
        link(uv.outputs["Object"],noise.inputs[0])
        noise.inputs["Scale"].default_value=2.51
        noise.inputs["Detail"].default_value=7
        noise.inputs["Roughness"].default_value=.798
        loc=node("ShaderNodeSeparateXYZ")
        link(uv.outputs["Generated"],loc.inputs[0])
        def op(kind,a,b):
            n=node("ShaderNodeMath")
            n.operation=kind
            for v,k in ((a,0),(b,1)):
                if isinstance(v,float):
                    n.inputs[k].default_value=v
                else:
                    link(v,n.inputs[k])
            return n.outputs[0]
        edge=op("ABSOLUTE",op("SUBTRACT",loc.outputs[1],.5),.0)
        dirt=op("ADD",op("MULTIPLY",edge,1.22),noise.outputs[0])
        fac=op("MULTIPLY",op("SUBTRACT",dirt,.622),2.12)
        top=nt.nodes.get("Principled BSDF").inputs["Base Color"]
        mix=node("ShaderNodeMixRGB")
        mix.blend_type="MULTIPLY"
        link(fac,mix.inputs[0])
        link(top.links[0].from_socket,mix.inputs[1])
        mix.inputs[2].default_value=(.249,.206,.117,1.)
        link(mix.outputs[0],top)
    def plant(pine,i):
        name=("SM_tree_pine_" if pine else "SM_hedge_")+str(i)
        path=ROOT/(name+".blend")
        mask=ROOT/("WinterPine.png" if pine else "WinterSprays.png")
        assets[path.name]=digest(path)
        assets[mask.name]=digest(mask)
        with bpy.data.libraries.load(str(path),link=False) as (_,target):
            target.objects=[name]
        mesh=target.objects[0].data
        for j,mat in enumerate(mesh.materials):
            mat.use_nodes=True
            nt=mat.node_tree
            bsdf=nt.nodes.get("Principled BSDF")
            bsdf.inputs["Roughness"].default_value=.886
            if not j:
                bsdf.inputs["Base Color"].default_value=(.088,.052,.031,1)
                continue
            leaf=nt.nodes.new("ShaderNodeTexImage")
            leaf.image=bpy.data.images.load(str(mask),check_existing=True)
            leaf.image.colorspace_settings.name="Non-Color"
            sep=nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(leaf.outputs[0],sep.inputs[0])
            nt.links.new(sep.outputs[0],bsdf.inputs["Alpha"])
            ramp=nt.nodes.new("ShaderNodeValToRGB")
            a,b=ramp.color_ramp.elements
            a.color=(.042,.03,.018,1)
            b.color=(*((.037,.067,.054) if pine else rng.choice(((.136,.127,.064),(.099,.133,.052),(.162,.089,.043)))),1)
            nt.links.new(sep.outputs[2],ramp.inputs[0])
            nt.links.new(ramp.outputs[0],bsdf.inputs["Base Color"])
        return mesh
    pines=[plant(True,i) for i in range(3)]
    thorns=[plant(False,i) for i in range(7)]
    def place(mesh,x,y,s,rot=0):
        obj=bpy.data.objects.new("Winter verge",mesh)
        obj.location=(x,y,.204)
        obj.scale=(s,s,s)
        obj.rotation_euler.z=rot
        sc.collection.objects.link(obj)
    for j in range(49):
        x,y=(rng.uniform(23,43),rng.uniform(-34,32)) if j<23 else (rng.uniform(-22,28),rng.uniform(-47,-21))
        place(rng.choice(pines),x,y,rng.uniform(.44,1.162),rng.uniform(-pi,pi))
    for i in range(72):
        x,y=(rng.uniform(-28,24),rng.uniform(-32,-25)) if i<38 else (rng.uniform(25,32),rng.uniform(-22,29))
        place(rng.choice(thorns),x,y,rng.uniform(.92,2.384),rng.uniform(-pi,pi))
    for x,y,s in ((5.9,22.63,.846),(-1.54,-15.669,.768),(1.81,-18.255,.68),(11.71,-14.975,.96)):
        place(rng.choice(pines),x,y,s,rng.uniform(-pi,pi))
    for k in range(21):
        place(rng.choice(thorns),rng.uniform(-7,16),rng.uniform(-19,-14.212),rng.uniform(.592,1.09),rng.uniform(-pi,pi))
    for j,(y,start,end) in enumerate(((-13.176,-10.,9.51),(-2.119,-5.784,5.1),(9.437,-4.695,4.),(19.874,-9.88,8.31))):
        x=start
        while x<end:
            scale=rng.uniform(.316,.653)
            place(rng.choice(thorns),x,y+rng.uniform(-.116,.116),scale,rng.uniform(-.09,.09)+rng.choice((0,pi)))
            x+=scale*2.697
    # Broken tufts at the edge of each footpath. Keep the steps and path centres clear.
    for shift in (-12.02,0.,10.77):
        for _ in range(731):
            x=rng.uniform(-14,-1.781)
            side=rng.choice((-1,1))
            y=shift+3.024+side*(.931+2.599*rng.random()**2.7)
            place(rng.choice(turf).data,x,y,rng.uniform(.21,.646),rng.uniform(-pi,pi))
    return assets
