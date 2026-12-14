"""Street study. One linked house shell, with a separate flashed chimney assembly."""
import bmesh,bpy
from mathutils import Vector
from math import sin,cos
from rose_roof import level


def separate(source):
    # Use the tag of the original face. This keeps the flashing, caps and pots
    # together and doesn't remove tile faces in the chimney's bounding box.
    master=bpy.data.meshes["Shared_main"]
    result=[]
    for stack,name in enumerate(("Bank_Shell","Bank_Stack")):
        bm=bmesh.new()
        bm.from_mesh(master)
        tag=bm.faces.layers.int["SourceFace"]
        bmesh.ops.delete(bm,geom=[f for f in bm.faces
            if (source.labels[f[tag]]=="None/roof/0/stack")!=bool(stack)],context="FACES")
        mesh=bpy.data.meshes.new(name)
        for mat in master.materials:
            mesh.materials.append(mat)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        if mesh.validate() or not mesh.polygons or len(mesh.uv_layers)!=3:
            raise ValueError(name)
        result.append(mesh)
    if sum(len(m.polygons) for m in result)!=len(master.polygons):
        raise ValueError("Missing faces")
    return result


def shift_stack(x):
    return Vector((x-9.842,0,level(0,x,.81)-level(0,9.842,.81)))


def mottling(mat,scale,colour,amount):
    nt=mat.node_tree
    base=nt.nodes.get("Principled BSDF").inputs["Base Color"]
    link=nt.links.new
    cloud=nt.nodes.new("ShaderNodeTexNoise")
    cloud.inputs["Scale"].default_value=scale
    cloud.inputs["Roughness"].default_value=.78
    cloud.inputs["Detail"].default_value=7.
    link(nt.nodes.new("ShaderNodeNewGeometry").outputs["Position"],cloud.inputs[0])
    ramp=nt.nodes.new("ShaderNodeValToRGB")
    a,b=ramp.color_ramp.elements
    a.position=.309
    a.color=(*colour,1.)
    b.position=.647
    link(cloud.outputs[0],ramp.inputs[0])
    mix=nt.nodes.new("ShaderNodeMixRGB")
    mix.blend_type="MULTIPLY"
    mix.inputs[0].default_value=amount
    link(base.links[0].from_socket,mix.inputs[1])
    link(ramp.outputs[0],mix.inputs[2])
    link(mix.outputs[0],base)


def backdrop(sc):
    # A low wooded ridge well beyond the rear of the study. The grass plane's
    # old square boundary was visible from the higher camera.
    verts=[]
    tris=[]
    for i in range(44):
        x=44+i*5.
        for j in range(171):
            y=(j-85)*5.
            z=(min(1.,i/21.)**2)*(24.+6.*sin(y*.035+x*.019)+3.*cos(y*.049-x*.041))-1.
            if i and j:
                k=len(verts)
                tris.append((k-172,k-1,k,k-171))
            verts.append((x,y,z))
    mesh=bpy.data.meshes.new("Ridge")
    mesh.from_pydata(verts,[],tris)
    mesh.materials.append(bpy.data.materials["Grass"])
    uv=mesh.uv_layers.new()
    for i,l in enumerate(mesh.loops):
        a,b,c=verts[l.vertex_index]
        uv.data[i].uv=(a/3,b/3)
    sc.collection.objects.link(bpy.data.objects.new("Ridge",mesh))
    mottling(mesh.materials[0],.13,(.176,.124,.064),.934)
    mottling(mesh.materials[0],.917,(.335,.371,.334),.701)
    for ob in list(sc.collection.objects):
        if ob.name.startswith(("Paving","Road","Earth")) and not ob.hide_render:
            mottling(ob.data.materials[0],.435,(.147,.116,.079),.857)
    sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value=.531
    sun=bpy.data.objects["Sun"]
    sun.rotation_euler=Vector((-.431,.637,.394)).to_track_quat("Z","Y").to_euler()
    sun.data.energy=3.72
    sun.data.angle=.051
