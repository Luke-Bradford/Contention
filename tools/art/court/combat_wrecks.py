"""Cosmetic death states from Motorpool's authored exteriors. Blender background."""
from pathlib import Path
import json
import os
import sys
import zlib
import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from combat_export import array_mesh, export, ROOT, DEST
from court_fbx import save_json
from combat_sockets import publish_sockets, refreshed_record, roof_sites

YARD = Path(os.environ.get('CONTENTION_MOTORPOOL',ROOT.parent/'Field/Motorpool/Yard'))


def exterior(key):
    # X forward in the illustration scenes. Bake transforms before axis conversion.
    scene = 'edp63-scene' if key=='edp_mbt' else key
    bpy.ops.wm.open_mainfile(filepath=str(YARD/(scene+'.blend')),load_ui=False,use_scripts=False)
    bpy.context.view_layer.update()
    parts = []
    for ob in list(bpy.context.scene.objects):
        if ob.type!='MESH' or ob.hide_render or ob.name.startswith(
            ('Crew','Wayside','Verge','Mud','Draped','Cargo cover','Hatch | Raised','Ramp | Open')):
            continue
        evaluated = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = evaluated.to_mesh()
        mesh.calc_loop_triangles()
        points = np.empty(len(mesh.vertices)*3,'f')
        mesh.vertices.foreach_get('co',points)
        matrix = np.array(evaluated.matrix_world)
        p = points.reshape(-1,3)@matrix[:3,:3].T + matrix[:3,3]
        tri = np.empty(len(mesh.loop_triangles)*3,'i')
        mesh.loop_triangles.foreach_get('vertices',tri)
        evaluated.to_mesh_clear()
        if len(tri)==0:
            continue
        parent = ob.parent
        while parent and parent.name!='turret_pivot':
            parent = parent.parent
        parts.append((ob.name,bool(parent),p[:,[1,0,2]]*[1,-1,1],tri.reshape(-1,3)))
    return parts


def cinders(base,seed):
    """Dress the broad blank surface revealed on the seven heavy exteriors."""
    from combat_damage import Batch, tint
    # Sample the actual deformed triangles so the layer follows the sag and tilt.
    surface = []
    for vertices,faces,paint in base:
        x,y,z = vertices.T
        distance = np.hypot(x,y-.08)
        paint *= (1-.89*np.clip((1.49-distance)*3.5,0,1)*np.clip((z-.9)*4,0,1))[:,None]
        near = (distance<1.75)&(z>.78)
        tri = vertices[faces[near[faces].all(axis=1)]]
        if len(tri):
            surface.append(tri)
    a,b,c = np.vstack(surface).transpose(1,0,2)
    ab,ac = b-a,c-a
    det = ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0]
    take = np.abs(det)>1e-6
    a,ab,ac,det = a[take],ab[take],ac[take],det[take]
    ash = Batch(seed)
    r = ash.r.uniform
    for i in range(175):
        angle = r(0,2*np.pi)
        radius = r(.15,1.14) if i%3==0 else r(.76,1.19)
        x,y = radius*np.cos(angle),.08+radius*np.sin(angle)
        dx,dy = x-a[:,0],y-a[:,1]
        u = (dx*ac[:,1]-dy*ac[:,0])/det
        v = (dy*ab[:,0]-dx*ab[:,1])/det
        hit = (u>=0)&(v>=0)&(u+v<=1)
        if not hit.any():
            continue
        z = np.max((a[:,2]+u*ab[:,2]+v*ac[:,2])[hit])
        size = .035+.22*ash.r.random()**3
        colour = (.196,.182,.151) if i%8==0 else (.041,.031,.025)
        ash.chip((x,y,z),(size,.45*size,.51*size),tint(colour,r(.42,1.22)),angle,
                 'panel' if i%9==0 else 'clod')
    if not ash.f:
        raise ValueError('Missing exposed surface')
    return ash.arrays()


def wreck(key, refresh=None):
    parts = exterior(key)
    fixed = np.vstack([p for _,moving,p,f in parts if not moving])
    lo,hi = fixed.min(0),fixed.max(0)
    w,length,height = hi-lo
    if not (1<w<8 and 2<length<18 and 1<height<8):
        raise ValueError((key,lo,hi,[o[0] for o in parts]))
    phase = (zlib.crc32(key.encode())%117)/23
    base, top = [], []
    lids = []
    for label,moving,p,tri in parts:
        x,y,z = p.T
        # Settle onto the collapsed suspension. One corner is lower. Leave the ground datum fixed.
        z -= lo[2]
        z *= .88-.058*np.clip(x/w+.38*np.sin(phase),-.6,.6)
        z -= np.minimum(z*.16,.175)*np.exp(-((y/length+.24)*5)**2)
        skin = np.maximum(0,z-.48*height)
        x += skin*(.029*np.sin(phase+4*y)+.017*np.sin(9*y+z))
        y += skin*(.042*np.cos(x*2+phase))
        heat = .5+.25*np.sin(2.5*y+phase+z)+.25*np.cos(3*x-2*z)
        pits = .5+.25*np.cos(14*y+11*x+z)+.25*np.sin(26*z-14*x)
        iron = np.array([.082,.038,.018]) + pits[:,None]*[.055,.027,.011]
        scale = np.clip(heat*1.35+pits*.42-.33,0,1)[:,None]
        c = iron*(1-scale)+np.array([.017,.014,.013])*scale
        c += np.maximum(0,pits+heat-1.55)[:,None]*[.33,.31,.277]
        if label.startswith(('Axle','Recessed','Linked')):
            c *= .57
        if label.startswith('Hatch | Shut'):
            lids.append((moving, (p[:, :2].min(0)+p[:, :2].max(0))*.5))
        (top if moving else base).append((p,tri,c))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # Use a real exterior vertex near the middle of the upper surface.
    def anchors(group, whole):
        p = np.vstack([v for v,_,_ in group])
        x,y,z = p.T
        def site(d):
            i = np.argmax(z-1.3*np.hypot(x,y-d))
            return p[i].round(4).tolist()
        return dict(fire=site(-.14*length),smoke=site(.12*length),
                    hatches=roof_sites(group, length, [xy for moving,xy in lids if whole or not moving]))
    def emit(suffix, group, **kwargs):
        name = 'SM_'+key+'_'+suffix
        if refresh is not None:
            if suffix != 'detached':
                path = refresh[0]/'Vehicles'/(name+'.json')
                refresh[1][path] = refreshed_record(path, key, suffix, kwargs['attach_m'])
            return name
        ob = array_mesh(name,group,'BurntSteel')
        record = export(ob,'Vehicles',state=suffix,unit=key,**kwargs)
        return record['name']
    entry = dict(burnt=emit('burnt',base+top,attach_m=anchors(base+top, True)))
    if top:
        xyz = np.vstack([v for v,_,_ in top])
        origin = (xyz.min(0)+xyz.max(0))*.5
        if key.endswith('_mbt'):
            base.append(cinders(base,zlib.crc32(key.encode())))
        entry['turret_off'] = emit('turret_off',base,attach_m=anchors(base, False),separation_m=origin.tolist())
        entry['detached'] = emit('detached',[(v-origin,f,c) for v,f,c in top],mount_m=origin.tolist())
    return entry


if __name__=='__main__':
    selected = sys.argv[sys.argv.index('--')+1:]
    refresh = None
    if selected[:1] == ['--sockets-only']:
        if len(selected) != 2:
            raise SystemExit('Expected --sockets-only PATH_TO_IMPORT (full roster only)')
        refresh = (Path(selected[1]).resolve(), {})
        selected = []
    keys = selected or sorted(f.stem for f in YARD.glob('*.blend') if '_' in f.stem)
    if not selected and len(keys)!=52:
        raise ValueError(keys)
    entries = {}
    for key in keys:
        entries[key] = wreck(key, refresh)
        print('Wreck',key,entries[key],flush=True)
    if refresh is not None:
        root, records = refresh
        if entries != json.loads((root/'vehicles.json').read_bytes()):
            raise ValueError('Vehicle index mismatch')
        expected = {v for states in entries.values() for k,v in states.items() if k != 'detached'}
        print('Previous vehicles', publish_sockets(root, records, expected))
        print('Updated socket records', len(refresh[1]))
    elif not selected:
        save_json(DEST/'vehicles.json',entries)
