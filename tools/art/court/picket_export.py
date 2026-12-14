"""Chamfer stock, bake edge and contact masks, then re-open the two FBXs per variant."""
import json,sys
from pathlib import Path
from math import sqrt,sin,cos
import bmesh,bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from picket_project import HERE,WORK,BUILD,NAMES,SOURCE,CORE,digest,read,independent
from picket_form import STYLES,panel,select

CHARTS=("Grain","Board","Warp","Wear")


def mill(p,far):
    bm=bmesh.new()
    a,b=[[bm.verts.new((x,p.y+sign*p.depth/2,z)) for x,z in p.poly] for sign in (-1,1)]
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    for i in range(len(a)):
        bm.faces.new((a[i],a[i-1],b[i-1],b[i]))
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:])
    if not far and p.kind!="nail":
        edges=[e for e in bm.edges if e.calc_face_angle()>0.37 and
               not (p.kind in ("post","cap") and all(abs(v.co.x)>.9999 for v in e.verts))]
        bmesh.ops.bevel(bm,geom=edges,offset=p.radius,segments=1,affect="EDGES",clamp_overlap=True)
        if p.kind=="rail":
            # Both original ends are buried inside posts. Sample exposed stock
            # as well, or the end contact interpolates across the entire rail.
            for cut in (-.89,.89):
                bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],
                    plane_co=Vector((cut,0,0)),plane_no=Vector((1,0,0)),dist=.00001)
    bm.normal_update()
    bm.verts.index_update()
    vertices=[v.co.copy() for v in bm.verts]
    faces=[tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return vertices,faces


def ao(tree,point,n):
    # Short cosine-weighted hemisphere at the actual meeting of rails and boards.
    x=n.orthogonal().normalized()
    y=n.cross(x)
    total=0.0
    for i in range(24):
        s=(i+.5)/24
        a=i*2.39996323
        d=n*sqrt(1-s)+(x*cos(a)+y*sin(a))*sqrt(s)
        hit=tree.ray_cast(point+n*.001,d,.154)[3]
        total+=max(0,1-hit/.154) if hit else 0
    return 1-total/24


def make(idx,far,mat):
    verts,faces,parts=[],[],[]
    for p in panel(idx,far):
        vertices,group=mill(p,far)
        faces.extend(tuple(k+len(verts) for k in f) for f in group)
        parts.extend([p]*len(group))
        verts.extend(vertices)
    me=bpy.data.meshes.new(NAMES[idx])
    me.from_pydata(verts,[],faces)
    me.update()
    assert len(me.polygons)==len(parts)
    tree=BVHTree.FromPolygons(verts,faces)
    for name in CHARTS:
        me.uv_layers.new(name=name)
    for face,p in zip(me.polygons,parts):
        n=face.normal
        nx,ny,nz=map(abs,n)
        rail=p.kind=="rail"
        top=p.kind in ("post","cap")
        paint={"post":.76,"cap":.32,"rail":.65,"pale":1.,"nail":0.}[p.kind]
        # UV0 follows the long axis of the grain on stock, across it on end grain.
        for j in face.loop_indices:
            v=verts[me.loops[j].vertex_index]
            x,y,z=v
            across=x if ny>=nx else y
            if rail:
                u,t=(x,z if ny>nz else y) if nx<.95 else (y,z)
            else:
                u,t=(z,across) if nz<.95 else (y,x)
            width=0 if rail else (x-p.centre)*(1 if top else .62)
            move=max(0,min(1,(z-.94)/.108)) if p.kind=="pale" else 0.
            # Damp accumulates low down. Tangent breaks expose narrow strips of timber.
            edge=min(1,(1-max(nx,ny,nz))*3.6)
            occlusion=ao(tree,v.lerp(face.center,.05),n) if not far else .97
            # Nanite keeps four UV sets. A convex lip uses the range above
            # one on the ambient occlusion channel. Metal has its own paint codes.
            attrs=((u*1.11+.59*p.seed,t*2.15+1.45*p.seed),
                   (p.seed,idx+paint*.5),(width,move),(z,occlusion+.92*edge))
            for layer,uv in zip(me.uv_layers,attrs):
                layer.data[j].uv=uv
    ob=bpy.data.objects.new(me.name,me)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(mat)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active=ob
    bpy.context.view_layer.update()
    dest=BUILD/f"{NAMES[idx]}_{int(far)}.fbx"
    bpy.ops.export_scene.fbx(filepath=str(dest),use_selection=True,apply_scale_options="FBX_SCALE_UNITS",
                            bake_anim=False,use_triangles=True,mesh_smooth_type="FACE")
    row=dict(file=dest.name,tris=len(me.loop_triangles),size=list(ob.dimensions),sha=digest(dest))
    ob.location=(0,idx*1.66,-2 if far else 0)
    return row


def check(row):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(BUILD/row["file"]))
    ob,=bpy.context.scene.objects
    me=ob.data
    assert len(me.polygons)==row["tris"]
    assert [l.name for l in me.uv_layers]==list(CHARTS)
    for a,b in zip(ob.dimensions,(2.,.123,1.305)):
        assert abs(a-b)<.001,(row,ob.dimensions)
    assert all(abs(v)<.001 for v in ob.location)
    assert not any(face.area<1.e-9 for face in me.polygons)
    assert min(c.uv.y for c in me.uv_layers[3].data)>.0
    back=[sum(me.uv_layers[3].data[j].uv.y for j in p.loop_indices)/3 for p in me.polygons
          if p.normal.y<-.99 and p.center.y<-.039 and p.area>.055]
    assert back and min(back)>.7,back
    assert max(c.uv.y for c in me.uv_layers[2].data)>.99


def main():
    independent(BUILD,WORK).mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat=bpy.data.materials.new("fence_wood")
    rows=[[make(i,far,mat) for far in (False,True)] for i in range(4)]
    scene=BUILD/"Pickets.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(scene),compress=True)
    for pair in rows:
        for row in pair:
            print(row)
            check(row)
    seed=read(SOURCE/CORE[5])["seed"]
    groups={f["id"]:select(f["id"],seed) for f in read(SOURCE/CORE[4])["features"] if f["type"]=="fence"}
    files={str(f):digest(f) for f in (HERE/"picket_form.py",HERE/"picket_export.py",scene)}
    (BUILD/"models.json").write_text(json.dumps(dict(rows=rows,names=NAMES,groups=groups,files=files),indent=1))
    print("Checked timber exports")


main()
