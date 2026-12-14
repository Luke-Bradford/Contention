"""Small set of hard surface tools shared by the new exterior studies."""
from math import radians,cos,sin,pi,tau
import bpy,bmesh
from mathutils import Matrix,Vector
from pool_mesh import Panels,material,badge
from depot_people import member


def finish(m,label,parent=None,width=.006):
    obj=m.finish(label,width)
    if parent:obj.parent=parent
    return obj


def coat(team):
    # Large scale paint variation and fine grit across the same local surface.
    paint=material(team,'paint')
    t=paint.node_tree
    add=t.nodes.new
    link=t.links.new
    bs=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
    rgb=bs.inputs[0].links[0].from_socket
    coord=add('ShaderNodeTexCoord')
    for scale,low,high,amount in [(.72,(.212,.249,.184),(.732,.759,.686),.82),
                                  (15,(.43,.407,.318),(.87,.85,.74),.45)]:
        noise=add('ShaderNodeTexNoise')
        link(coord.outputs['Object'],noise.inputs[0])
        noise.inputs['Scale'].default_value=scale
        noise.inputs['Detail'].default_value=3 if scale<1 else 6
        noise.inputs['Roughness'].default_value=.46
        ramp=add('ShaderNodeValToRGB')
        for e,col,p in zip(ramp.color_ramp.elements,(low,high),(.473,.507)):
            e.position=p
            e.color=(*col,1.)
        link(noise.outputs[0],ramp.inputs[0])
        mix=add('ShaderNodeMixRGB')
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=amount
        link(rgb,mix.inputs[1])
        link(ramp.outputs[0],mix.inputs[2])
        rgb=mix.outputs[0]
    link(rgb,bs.inputs[0])


def loft(m,rings,tile=0):
    # Cross sections are ordered counterclockwise as seen from the far end.
    m.poly(rings[0][::-1],tile)
    for a,b in zip(rings,rings[1:]):
        for j in range(len(a)):
            m.poly([a[j-1],a[j],b[j],b[j-1]],tile)
    m.poly(rings[-1],tile)


def shell(m,sections,tile=0):
    rings=[]
    for x,w,h,top,chin,shoulder in sections:
        rings.append([(x,y,z) for y,z in [
            (-.72*w,h),(.72*w,h),(w,chin),(w,shoulder),(w*.81,top),
            (-w*.81,top),(-w,shoulder),(-w,chin)]])
    loft(m,rings,tile)


def rail(m,points,r=.014,tile=11):
    for a,b in zip(points,points[1:]):m.tube(a,b,r,tile)


def grab(m,x,y,z,length=.259):
    u=length/2
    rail(m,[(x-u,y,z),(x-u,y,z+.06),(x+u,y,z+.06),(x+u,y,z)])


def disk(m,x,y,z,r,thick,tile=0):
    m.tube((x,y,z),(x,y,z+thick),r,11,36,tile)


def rim(m,x,y,z,r,h):
    disk(m,x,y,z,r,h,11)
    for i in range(16):
        a=tau*i/16
        disk(m,x+r*.923*cos(a),y+r*.923*sin(a),z+h,.014,.011,0)


def stencil(m,text,pos,side,size,parent=None):
    data=bpy.data.curves.new('Fleet numeral','FONT')
    data.body=text
    data.size=size
    data.align_x='CENTER'
    data.align_y='CENTER'
    data.extrude=.001
    obj=bpy.data.objects.new('Fleet numeral '+text,data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location=pos
    obj.rotation_euler=(pi/2,0,pi if side>0 else 0)
    from patrol_render import surface
    mat=bpy.data.materials.get('Worn ivory') or surface('Worn ivory',(.406,.369,.275),.75)[0]
    data.materials.append(mat)
    if parent:obj.parent=parent
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.ops.object.convert(target='MESH')


def figure(team,index,pos,turn=0,parent=None,cameo=True,look=0,rider=False):
    # Pose the original Depot rig in a seat, then freeze its evaluated mesh.
    source='adc' if team in ('adc','scu','dsa') else 'edp'
    fig,prop=member(source,index)
    bpy.data.objects.remove(prop,do_unlink=True)
    def rotate(name,x=0,y=0,z=0):
        from mathutils import Euler
        p=fig.pose.bones[name]
        basis=p.bone.matrix_local.to_3x3()
        p.rotation_quaternion=(basis.transposed()@Euler(tuple(map(radians,(x,y,z)))).to_matrix()@basis).to_quaternion()
    rotate('Spine',5)
    rotate('Head',-4,0,look)
    for s,n in ((-1,'.R'),(1,'.L')):
        rotate('Thigh'+n,-83,-s*4)
        rotate('Shin'+n,83 if rider else 65)
        rotate('Boot'+n,0 if rider else 18)
        if rider:
            rotate('Arm'+n,-4-index*3,s*6,-s*5)
            rotate('Forearm'+n,-45-s*7,-s*8,-s*26)
        else:
            rotate('Arm'+n,-13 if cameo else -29,s*6,-s*4)
            rotate('Forearm'+n,-48 if cameo else -60,-s*4,-s*20)
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    result=[]
    for ob in list(fig.children):
        if ob.type!='MESH':continue
        mesh=bpy.data.meshes.new_from_object(ob.evaluated_get(deps),depsgraph=deps)
        mesh.transform(ob.matrix_world)
        if cameo:
            bm=bmesh.new()
            bm.from_mesh(mesh)
            bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                plane_co=(0,0,1.228),plane_no=(0,0,1),clear_inner=True)
            bm.to_mesh(mesh)
            bm.free()
        part=bpy.data.objects.new('Crew | '+('Hatch' if cameo else 'Seated'),mesh)
        bpy.context.scene.collection.objects.link(part)
        part.location=pos
        part.rotation_euler.z=radians(90+turn)
        if parent:part.parent=parent
        result.append(part)
        bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.objects.remove(fig,do_unlink=True)
    return result
