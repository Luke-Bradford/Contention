"""Sculpt the tyre on a periodic grid, then bake its tangent frame and wear."""
import math,struct
import numpy as np
from rim_form import CASING,TRACK


def smooth(a,b,t):
    f=np.clip((t-a)/(b-a),0,1)
    return f*f*(3.-2*f)


def relief(u,v):
    # Millimetres. Four interleaved rows, displaced shoulder cuts and
    # narrow interrupted sipes on the crown. All phases wrap at u=1.
    x=40*u
    t=(v-.5)/.225
    r=np.abs(t)
    out=t>0
    def gap(q):return np.abs(q-np.rint(q))
    split=x+.5*out
    cut=split+.23*(1-r)+.08*np.sin(r*6.28)
    centre=split+.25+.42*r-.12*np.cos(r*8)
    shoulder=smooth(.076,.154,gap(cut))
    band=smooth(.038,.104,gap(centre))
    join=smooth(.485,.55,r)
    slot=smooth(.037,.085,abs(r-.516+.056*np.cos(split*math.tau)))
    spine=smooth(.02,.072,abs(t+.04*np.sin(x*math.tau)))
    pattern=np.minimum(spine,np.minimum(slot,shoulder*join+band*(1-join)))
    sip=(1-smooth(.012,.045,gap(centre+.52+.07*np.sin(r*21))))*(1-join)
    sip+=(1-smooth(.014,.052,gap(cut-.39+.066*np.sin(r*16))))*smooth(.59,.72,r)
    tread=1-smooth(1.04,1.20,r)
    h=-tread*(11.3*(1-pattern)+2.65*sip*pattern)
    # Moulded bead ridges, shallow serrations and isolated raised ribs.
    for line,depth in ((.035,1.8),(.052,1.35),(.077,1.),(.148,1.6),(.16,.95),(.188,.98)):
        h+=depth*(1-smooth(.0006,.0045,abs(np.minimum(v,1-v)-line)))
    d=np.minimum(v,1-v)
    h+=.67*np.cos(math.tau*(u*284+v*6))*smooth(.074,.091,d)*(1-smooth(.139,.15,d))
    rib=1-smooth(.05,.09,gap(split-.37+d*2.32))
    h+=rib*2.1*smooth(.164,.173,d)*(1-smooth(.216,.236,d))
    h+=.105*np.sin(math.tau*(u*213+v*39))*np.cos(math.tau*(u*349-v*112))
    return h


def norm(a):
    return a/np.maximum(1.e-10,np.linalg.norm(a,axis=-1,keepdims=True))


def sculpt(width,height):
    u=(np.arange(width)[None,:]+.5)/width
    v=(np.arange(height)[:,None]+.5)/height
    h=relief(u,v)
    points=CASING
    y,r=[np.interp(v,points[:,0],p) for p in points.T[1:]]
    alpha=u*math.tau
    c,s=np.cos(alpha),np.sin(alpha)
    q=np.stack([r*c,y+TRACK+np.zeros_like(c),r*s],axis=2)
    def frame(p):
        along=np.roll(p,-1,axis=1)-np.roll(p,1,axis=1)
        across=np.gradient(p,axis=0)
        return norm(along),norm(across),norm(np.cross(along,across))
    a,b,n=frame(q)
    high=q+n*h[...,None]
    real=frame(high)[-1]
    # Blender and Unreal invert the V coordinate on import. Save the
    # normal relative to increasing V in the resulting Unreal chart.
    tangent=norm(np.stack([(p*real).sum(axis=-1) for p in (a,b,n)],axis=2))
    return high,h,tangent


def finish(h):
    # Sample the maximum horizon in eight directions on the unwrapped
    # surface. Keep section boundaries clamped, wrap around the axle.
    rows,cols=h.shape
    ao=np.zeros_like(h)
    curvature=np.zeros_like(h)
    for x,y in ((0,1),(1,1),(1,0),(1,-1),(0,-1),(-1,-1),(-1,0),(-1,1)):
        slope=np.zeros_like(h)
        size=math.hypot(x*3100/cols,y*895/rows)
        for d in (1,2,4,8,16,24):
            offset=np.clip(np.arange(rows)+y*d,0,rows-1)
            rise=np.roll(h[offset],-x*d,axis=1)-h
            if d in (1,2,4):curvature-=rise/(d*size*8.)
            slope=np.maximum(slope,rise/(size*d))
        ao+=slope/(8*np.sqrt(slope*slope+1.))
    return np.stack([np.clip(1.-ao*1.18,.1,1.),np.clip(.5+.68*curvature,0,1),
                     smooth(-10.5,-1.4,h)],axis=2)


def write_map(file,rgb):
    # Export a new uncompressed, top-left origin 24-bit texture.
    h,w,k=rgb.shape
    assert k==3 and np.isfinite(rgb).all() and rgb.min()>=0 and rgb.max()<=1
    header=struct.pack("<BBBHHBHHHHBB",0,0,2,0,0,0,0,0,w,h,24,32)
    file.write_bytes(header+np.rint(rgb[:,:,::-1]*255.).astype('u1').tobytes())


def bake(work):
    import bpy
    w,h=2048,512
    p,height,tangent=sculpt(w,h)
    mask=finish(height)
    write_map(work/"T_Rim_Normal.tga",tangent*.5+.5)
    write_map(work/"T_Rim_Finish.tga",mask)
    # Save the original high resolution relief as an editable Blender mesh.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    m=bpy.data.meshes.new("Tyre relief")
    m.vertices.add(w*h)
    m.vertices.foreach_set("co",(p*.001).astype('f').ravel())
    a=np.arange(w*(h-1)).reshape(h-1,w)
    b=np.roll(a,-1,axis=1)
    faces=np.stack([a,b,b+w,a+w],axis=2).reshape(-1,4).astype('i')
    m.loops.add(faces.size)
    m.loops.foreach_set("vertex_index",faces.ravel())
    m.polygons.add(len(faces))
    m.polygons.foreach_set("loop_start",np.arange(len(faces),dtype='i')*4)
    m.update(calc_edges=True)
    assert not m.validate()
    ob=bpy.data.objects.new("Cross country tread",m)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.preferences.filepaths.file_preview_type="NONE"
    bpy.ops.wm.save_as_mainfile(filepath=str(work/"Sculpt.blend"),compress=True,copy=True)
    print("High source",w*h,"vertices",len(faces),"quads",flush=True)
