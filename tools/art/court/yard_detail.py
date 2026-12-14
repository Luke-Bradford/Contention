"""Formed panels, wheel centres and materials for the close camera."""
import bpy,math
from math import cos,sin,radians,tau,pi
from mathutils import Vector
from pool_mesh import Panels,multiply
from yard_data import OUT
from patrol_render import surface,texture,light


def field_finish(t,rgb,team):
    # Keep the colours attached to the moving model. Change scale independently
    # of panel UVs so a large patch can run across several pressings.
    add=t.nodes.new
    link=t.links.new
    pt=add('ShaderNodeTexCoord').outputs['Object']
    def grain(scale,detail,roughness):
        n=add('ShaderNodeTexNoise')
        link(pt,n.inputs[0])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=roughness
        return n.outputs[0]
    def palette(source,stops):
        ramp=add('ShaderNodeValToRGB')
        link(source,ramp.inputs[0])
        slots=ramp.color_ramp.elements
        for i,(p,tint) in enumerate(stops):
            e=slots[i] if i<2 else slots.new(p)
            e.position=p
            e.color=(*tint,1)
        return ramp.outputs[0]
    def blend(a,b,ratio,mode):
        mix=add('ShaderNodeMixRGB')
        mix.blend_type=mode
        if isinstance(ratio,float):mix.inputs[0].default_value=ratio
        else:link(ratio,mix.inputs[0])
        link(a,mix.inputs[1])
        if isinstance(b,tuple):mix.inputs[2].default_value=(*b,1.)
        else:link(b,mix.inputs[2])
        return mix.outputs[0]
    sand=(1.16,1.17,1.12) if team=='adc' else (.755,.872,.76)
    shade=(.224,.336,.326) if team=='adc' else (.45,.343,.272)
    paint=palette(grain(.662,2.5,.53),[
        (.411,(.127,.183,.246)),(.427,shade),(.491,shade),(.506,sand),
        (.572,sand),(.592,(.52,.587,.524))])
    colour=blend(rgb,paint,.84,'MULTIPLY')
    speck=grain(69,4,.631)
    dust=palette(speck,[(.389,(.19,.159,.105)),(.601,(1.41,1.31,1.177))])
    colour=blend(colour,dust,.277,'MULTIPLY')
    # Dry dirt in the lower areas, with a broken line above the wheels.
    xyz=add('ShaderNodeSeparateXYZ')
    link(add('ShaderNodeNewGeometry').outputs['Position'],xyz.inputs[0])
    depth=add('ShaderNodeMath')
    depth.operation='SUBTRACT'
    link(xyz.outputs['Z'],depth.inputs[0])
    link(grain(4,6,.61),depth.inputs[1])
    mask=palette(depth.outputs[0],[(.09,(.426,)*3),(.964,(0.,)*3)])
    mud=blend(dust,(.142,.119,.092),1.,'MULTIPLY')
    return blend(colour,mud,mask,'MIX')


def skin(team,num):
    label=team+' industrial '+str(num)
    if label in bpy.data.materials:return bpy.data.materials[label]
    m,t,bs=surface(label,rough=(.62,.89,.756,.506)[num])
    node=texture(t,OUT/'finish.png')
    col=node.outputs[0]
    if num==0:
        tint=(.803,.801,1.097) if team=='adc' else (.479,.626,.821)
    elif num==1:tint=(.792,.842,1.346) if team=='adc' else (.512,.76,1.213)
    elif num==2:tint=(.369,.363,.382)
    else:tint=(.574,.57,.523)
    rgb=multiply(t,col,tint)
    if num==0:
        rgb=field_finish(t,rgb,team)
    t.links.new(rgb,bs.inputs[0])
    bump=t.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.0035 if num!=1 else .032
    bump.inputs['Strength'].default_value=.412 if num!=1 else .698
    t.links.new(col,bump.inputs['Height'])
    t.links.new(bump.outputs[0],bs.inputs['Normal'])
    bs.inputs['Metallic'].default_value=(.27,0.,0.,.548)[num]
    return m


class Sheet(Panels):
    def poly(self,pts,tile=0,uv=None):
        n={0:0,12:3,7:1,11:3,9:2}.get(tile)
        if n is None:
            super().poly(pts,tile,uv)
            if tile in (1,2,3,6,8,10,13,14):
                if "trim" not in self.kinds:self.kinds.append("trim")
                self.slots[-1]=self.kinds.index("trim")
            return
        # Reuse the mesh builder. Replace UVs and slots for the four large material tiles.
        super().poly(pts,0,uv)
        name=('paint','cloth','dark','metal')[n]
        if name not in self.kinds:self.kinds.append(name)
        self.slots[-1]=self.kinds.index(name)
        pairs=self.uv[-len(pts):]
        self.uv[-len(pts):]=[((n%2+.03+(.94*(4*u-.012)/.976))*.5,
                              ((1-n//2)+.03+.94*(4*v-3.012)/.976)*.5) for u,v in pairs]

    def finish(self,label,bevel=.005):
        obj=super().finish(label,bevel)
        if 'trim' in self.kinds:
            from pool_mesh import material
            obj.data.materials[self.kinds.index('trim')]=material(self.team,'paint')
        for n,name in enumerate(('paint','cloth','dark','metal')):
            if name in self.kinds:obj.data.materials[self.kinds.index(name)]=skin(self.team,n)
        return obj


def aperture(m,x,y,z,w,h,depth,r,edge=0,tile=0,bead=.016):
    # Extruded, radiused pressing in the door plane. A dark return catches the reveal.
    s=1 if y>0 else -1
    def loop(d,inset):
        pts=[]
        for i,(u,v) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            for j in range(6):
                a=(i+j/5)*pi*.5
                pts.append((x+u*(.5*w-r)+(r-inset)*cos(a),y+s*d,z+v*(.5*h-r)+(r-inset)*sin(a)))
        return pts
    prev=loop(0,0)
    for d,b in ((depth*.71,0),(depth,bead)):
        ring=loop(d,b)
        for j in range(len(ring)):m.poly([prev[j-1],prev[j],ring[j],ring[j-1]][::-s],edge)
        prev=ring
    face=prev[::-s]
    m.poly(face,tile,[(.5+(u-x)/w,.5+(v-z)/h) for u,_,v in face])


def pressing(m,back,front,y,belt,floor):
    s=1 if y>0 else -1
    x=(back+front)/2+.046
    l=front-back-.414
    h=belt-floor
    z=(belt+floor)*.5
    aperture(m,x,y+s*.031,z,l+.034,h-.017,.026,.097,9,9)
    aperture(m,x,y+s*.047,z,l,h-.042,.056,.089)
    aperture(m,x-.016,y+s*.098,z-.033,l-.224,h-.298,.012,.069,11,11,.008)
    aperture(m,x-.016,y+s*.107,z-.033,l-.248,h-.321,.014,.057)
    u=x-l*.286
    aperture(m,u,y+s*.097,belt-.137,.311,.11,.021,.041,9,9,.007)
    m.box((u,y+s*.164,belt-.126),(.202,.043,.04),11,edge=11)
    for a in (-.09,.09):m.box((u+a,y+s*.138,belt-.124),(.028,.058,.046),11,edge=11)
    for a in (.184,h-.163):
        u=x+.495*l
        m.box((u,y+s*.101,floor+a),(.157,.039,.078),0)
        m.tube((u,y+s*.131,floor+a-.056),(u,y+s*.131,floor+a+.056),.022,11)
        for dx in (-.057,.057):m.tube((u+dx,y+s*.121,floor+a),(u+dx,y+s*.131,floor+a),.013,11,6)
    for j in range(7):
        u=x+(j/6-.5)*(l-.181)
        m.tube((u,y+s*.102,floor+.093),(u,y+s*.114,floor+.093),.012,11,6)


def lighting(sc):
    sun=sc.objects['Sun']
    sun.data.energy=2.674
    sun.data.angle=.114
    sun.rotation_euler=(Vector((0,0,0))-Vector((-.384,-.824,.827))).to_track_quat('-Z','Y').to_euler()
    sun.data.color=(1,.924,.806)
    sc.world.node_tree.nodes['Background'].inputs[1].default_value=.312
    light((3.,4.,6.),(0,0,1.54),4.24,687,(.86,.926,1))
    light((4.5,-2.,4.),(2.6,0,2.3),3.6,227,(1,.948,.886))
    sc.view_settings.look='AgX - Medium High Contrast'
