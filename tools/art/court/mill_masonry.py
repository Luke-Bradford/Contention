"""Replacement limewashed boundary and dormant borders for the churchyard study."""
from math import ceil, cos, sin, pi
from random import Random
import bmesh
import numpy as np

from mill_grove import instance, surface, triangles
from mill_parish import runs, wall_line
from mill_site import LO, HI, elevations
from vale_geometry import Batch


def plaster():
    mat = surface('Worn limewash', (.41, .35, .27))
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    p = nodes.new('ShaderNodeNewGeometry').outputs['Position']
    marks = nodes.new('ShaderNodeTexNoise')
    link(p, marks.inputs[0])
    marks.inputs['Scale'].default_value = 2.1
    marks.inputs['Detail'].default_value = 7
    ramp = nodes.new('ShaderNodeValToRGB')
    link(marks.outputs[0], ramp.inputs[0])
    a, b = ramp.color_ramp.elements
    a.position, a.color = .28, (.163, .135, .091, 1)
    b.position, b.color = .62, (.341, .309, .248, 1)
    bs = nodes['Principled BSDF']
    link(ramp.outputs[0], bs.inputs[0])
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value = .039
    link(marks.outputs[0], bump.inputs['Height'])
    link(bump.outputs[0], bs.inputs['Normal'])
    return mat


def boundary(scene, h, world):
    # The mixed mesh also holds garden fences. Only the three masonry slots
    # inside the parish bounds belong to this wall in the pinned source scene.
    obj = scene.objects['Churchyard and gardens']
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        old = []
        for f in bm.faces:
            x, y, _ = obj.matrix_world @ f.calc_center_median()
            if 427<x<507 and 506<y<558 and obj.data.materials[f.material_index].name in ('Brick','Rose','Footings'):
                old.append(f)
        if len(old)!=3069:
            raise ValueError('Check the original boundary before replacing it')
        bmesh.ops.delete(bm, geom=old, context='FACES')
        bm.to_mesh(obj.data)
        obj.data.update()
    finally:
        bm.free()

    colours = [(.099,.087,.065), (.147,.094,.063), (.122,.076,.049), (.11,.089,.071),
               (.17,.096,.064), (.097,.101,.056), (.167,.121,.093), (.12,.096,.079)]
    mats = [plaster()]+[surface('Damp plinth' if not i else 'Salvaged tile', c) for i,c in enumerate(colours)]
    b = Batch(mats)
    rng = Random(8319)
    line = wall_line(world)
    for run in runs(line):
        levels = [elevations(h, *p)+rng.uniform(.976, 1.058) for p in run]
        for i, (p,q) in enumerate(zip(run, run[1:])):
            delta = q-p
            d = np.linalg.norm(delta)
            normal = np.array([-delta[1], delta[0]])/d
            def point(t, side, dz):
                x, y = p+t*delta+normal*side
                return x,y,levels[i]*(1-t)+levels[i+1]*t+dz
            def strip(t,u,w,z0,z1,slot):
                a = [point(t,-w,z0),point(u,-w,z0),point(u,w,z0),point(t,w,z0)]
                b.prism(a,(0,0,z1-z0),slot)
            strip(0,1,.188,-.92,0,0)
            strip(0,1,.212,-1.51,rng.uniform(-.89,-.73),1)
            strip(0,1,.193,-.039,.031,8)
            # Each tile sheds rain away from the ridge. Moss collects on one slope.
            n = ceil(d/.277)
            moss = rng.uniform(.02,.48)
            for j in range(n):
                t, u = (j+.015)/n, (j+.981)/n
                rise = .153+rng.uniform(-.019,.013)
                for sign in (-1,1):
                    lip = rng.uniform(.242,.277)*sign
                    offset = rng.uniform(-.017,.018)
                    tile = [point(t,0,rise),point(u,0,rise),point(u,lip,offset),point(t,lip,offset)]
                    slot = 6 if sign==1 and rng.random()<moss else rng.choice([2,3,4,4,5,7,8])
                    b.prism(tile if sign>0 else tile[::-1], (0,0,.036),slot)
            if i==0 or (i%2==1 and rng.random()<.82):
                x,y,z = point(0,0,0)
                b.box(x,y,z-.461,.491,.491,1.21,0)
                b.box(x,y,z+.166,.562,.562,.102,8)
        x,y = run[-1]
        b.box(x,y,levels[-1]-.494,.456,.456,1.25,0)
        b.box(x,y,levels[-1]+.151,.513,.513,.089,4)
    b.make('Limewashed parish boundary')['MapID'] = 'wall_churchyard'


def borders(h, beds):
    """Planted islands, exposed earth and a few retained seed heads. No summer lawn flowers."""
    rng = np.random.default_rng(807)
    i,j = np.nonzero(beds > .38)
    keep = rng.random(len(i)) < .33*beds[i,j]
    x = LO+(j[keep]+.5)*(HI-LO)/len(beds)
    y = LO+(i[keep]+.5)*(HI-LO)/len(beds)
    if not len(x):
        raise ValueError('Expected some planted beds')
    z = elevations(h,x,y)
    plants = np.column_stack([x,y,z-.009])
    sizes = rng.uniform(.092,.304,len(x))*(.82+.24*np.cos(x*1.37+y*3.18))
    colours = [(.052,.084,.034),(.104,.12,.051),(.145,.111,.048),(.158,.066,.039),
               (.272,.17,.079),(.259,.183,.129),(.382,.283,.182)]
    mats = [surface('Autumn border',rgb,through=.09) for rgb in colours]
    c = np.repeat(plants,12,axis=0)
    length = np.repeat(sizes,12)[:,None]*rng.uniform(.54,1.28,(len(c),1))
    angle = rng.uniform(0,2*pi,len(c))
    d = np.column_stack((np.cos(angle),np.sin(angle),np.zeros(len(c))))
    w = length*.162*np.column_stack((-np.sin(angle),np.cos(angle),np.zeros(len(c))))
    mid = c+length*(.44*d+[0,0,.68])
    tip = c+length*(.81*d+[0,0,.51])
    leaves = np.stack((c,mid-w,tip,tip,mid+w,c),axis=1)
    groups = np.repeat(rng.choice([0,0,1,1,2,3],len(x)),12)+rng.integers(0,2,len(c))
    instance(triangles('Bed leaves',leaves,mats,np.repeat(groups,2)))
    b = Batch(mats)
    for p,size in zip(plants[::4],sizes[::4]):
        a = rng.uniform(0,2*pi)
        end = p+size*np.array([.31*cos(a),.31*sin(a),1.68])
        b.rod(p,end,.006,3,sides=4)
        b.rod(end,end+[.008,.014,.045],.034, int(rng.choice([3,4,4,5,6])),.019,5)
    b.make('Dry seed heads')
