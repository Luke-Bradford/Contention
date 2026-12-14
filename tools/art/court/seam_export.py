"""Replace intersecting neck cloth and belt pockets on the two signed Sleeve meshes."""
import sys,json
from pathlib import Path
from collections import defaultdict
import bpy,bmesh
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from seam_project import TEAMS,BUILD,UNIFORMS,PACK,read,digest
from seam_cloth import INNER,HIP,GUARD,OLD_COUNTS,cowl,pockets,tuck
from kit_cloth import cloth_uv
from fabric_skin import pose
from sleeve_export import influences,motion
from march_export import character,check_clips,connected
from march_geometry import build
from march_cast import KITS
import export_kit as kit


def nape(body,panel,under,moves,quick):
    """Count poses with a crossing of the outer nape by the old jacket pieces."""
    names,rot,offset,err,clips=moves
    uses,inv=np.unique(np.concatenate([panel,under]),return_inverse=True)
    front,liner=np.split(inv.reshape(-1,3),[len(panel)])
    pts=np.array([tuple(body.data.vertices[k].co) for k in uses])*100@rot+offset
    weights=influences(body,uses,names)
    idx=np.argsort(-weights,axis=1)[:,:4]
    w=np.take_along_axis(weights,idx,axis=1)
    def shell(xyz,f):
        return BVHTree.FromPolygons(xyz,f,all_triangles=True,epsilon=.0005)
    a,b=front.tolist(),liner.tolist()
    results={}
    counts=defaultdict(int)
    for clip,frames in clips.items():
        if quick:
            frames=frames[::15]
        contacts=[]
        for f in frames:
            p=pose(pts,idx,w,f).tolist()
            hits=shell(p,a).overlap(shell(p,b))
            contacts.append(len(hits))
            if quick:
                for i,j in hits:
                    counts[(i,j)]+=1
        results[clip]=dict(frames=len(frames),hits=sum(i>0 for i in contacts),worst=max(contacts))
    if quick:
        for (i,j),count in sorted(counts.items(),key=lambda r:-r[1])[:3]:
            print("strike",count,*[[int(round(x*1000)) for x in body.data.vertices[f[0]].co] for f in (panel[i],under[j])])
    print("Nape",len(a),len(b),[(k,r["hits"],r["worst"]) for k,r in results.items()],flush=True)
    return results


def inspect(body,team,lod,moves,z0,revised,quick):
    mesh=body.data
    roots=kit.union_groups(mesh)
    xyz=np.array([tuple(v.co) for v in mesh.vertices])*1000
    # Find the three original shirt shells by their unchanged vertex counts
    # and extent. Removing separate trim changes their vertex indices.
    groups=defaultdict(list)
    for i,k in roots.items():
        groups[k].append(i)
    if revised:
        cnt,inner=revised
    else:
        cnt=OLD_COUNTS[lod]
        inner=INNER[team][lod]
        if GUARD[team][lod] is not None:
            inner=inner+(GUARD[team][lod],)
    collar,=[k for k,v in groups.items() if len(v)==cnt and xyz[v,2].mean()>z0-60]
    if not revised:
        sizes=[len(groups[k]) for k in inner]
    else:
        sizes=list(inner)
        inner=[]
        for size in sizes:
            found,=[k for k,v in groups.items() if len(v)==size and xyz[v,2].max()>z0-12 and
                    xyz[v,2].min()<z0-120 and xyz[v,1].max()>10]
            inner.append(found)
    band=[]
    shade=[]
    for f in mesh.polygons:
        g=roots[f.vertices[0]]
        if g!=collar and g not in inner:
            continue
        v=list(f.vertices)
        p=xyz[v]
        x,y,z=p.mean(0)
        if g==collar:
            # Only the visible, outward-facing back. Exclude the tucked
            # underside, folded return, shoulder seam and lower transition.
            if abs(x)<67 and y>39 and -27<z-z0<40 and f.normal.y>.12:
                band.append(v)
        elif p[:,2].max()>z0-85 and p[:,1].max()>-10:
            shade.append(v)
    if len(band)<3 or len(shade)<10:
        raise ValueError((len(band),len(shade)))
    return nape(body,band,shade,moves,quick),sizes[:3]


def fit(body,team,lod,z0):
    mesh=body.data
    groups=kit.union_groups(mesh)
    hip=HIP[team][lod]
    old=len(mesh.vertices)-OLD_COUNTS[lod]
    remove={i for i,k in groups.items() if hip[0]<=i<hip[1] or k in (old,GUARD[team][lod])}
    if sum(k==old for k in groups.values())!=OLD_COUNTS[lod]:
        raise ValueError("Missing collar")
    if any((a in remove)!=(b in remove) for e in mesh.edges for a,b in [tuple(e.vertices)]):
        raise ValueError("Not a separate panel")
    for v in mesh.vertices:
        if groups[v.index] in INNER[team][lod]:
            v.co=Vector(tuck(*(v.co*1000),z0))*.001
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm,geom=[bm.verts[i] for i in sorted(remove)],context="VERTS")
    uv=bm.loops.layers.uv[0]
    wash=bm.loops.layers.uv[1]
    deform=bm.verts.layers.deform.verify()
    pocket=pockets(team,lod)
    def vertex(p):
        return bm.verts.new(Vector(p)*.001)
    verts=[vertex(pt) for pt in pocket.points]
    for v in verts:
        v[deform][body.vertex_groups["pelvis"].index]=1.
    for tri,uvs,soft in pocket.faces:
        face=bm.faces.new(tuple(verts[i] for i in tri))
        face.material_index=0
        face.smooth=soft
        for loop,point in zip(face.loops,uvs):
            loop[uv].uv=point
            loop[wash].uv=(.5,.5)
    rings,rows,n=cowl(team,lod,z0)
    panel=[]
    for p,w,dye,j in rings:
        v=vertex(p)
        v[deform][body.vertex_groups["neck_01"].index]=w
        v[deform][body.vertex_groups["spine_03"].index]=1.-w
        panel.append(v)
    for j in range(rows):
        for i in range(n):
            for tri in (((0,0),(1,0),(1,1)),((0,0),(1,1),(0,1))):
                keys=[((j+b)%rows)*n+(i+a)%n for a,b in tri]
                face=bm.faces.new(tuple(panel[p] for p in keys))
                face.material_index=0
                face.smooth=True
                for loop,(a,b),p in zip(face.loops,tri,keys):
                    loop[uv].uv=cloth_uv("carrier",(i+a)/n,(j+b)/rows)
                    loop[wash].uv=(rings[p][2]*.46,.53)
    bm.verts.index_update()
    inserted=[v.index for v in verts+panel]
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    if mesh.validate() or len(mesh.uv_layers)!=2:
        raise ValueError("Check panels")
    # Re-bake contact around the soft folds with all components present.
    new=set(inserted)
    support=np.asarray([f.vertices[:] for f in mesh.polygons if f.vertices[0] not in new])
    if len(support)+len(pocket.faces)+2*len(rings)!=len(mesh.polygons):
        raise ValueError("New panel indexing")
    points=np.array([tuple(v.co) for v in mesh.vertices])
    count,lost=connected(pocket,points,support)
    if lost:
        raise ValueError(("Loose pockets",team,lod,count,lost))
    shadow=BVHTree.FromPolygons([v.co for v in mesh.vertices],[f.vertices[:] for f in mesh.polygons],all_triangles=True)
    gains={}
    for i,index in enumerate(inserted):
        v=mesh.vertices[index]
        p=pocket.points[i] if i<len(verts) else rings[i-len(verts)][0]
        if (v.co*1000-Vector(p)).length>.001:
            raise ValueError("Lost vertex order")
        ao=kit.occlusion(shadow,v.co,v.normal)
        label=pocket.labels[i] if i<len(verts) else "cloth"
        gain={"welt":1.32,"tab":.87,"flap":1.12}.get(label,1.)
        gains[index]=gain*(1.-.63*ao)
    layer=mesh.uv_layers[1]
    for loop in mesh.loops:
        i=loop.vertex_index
        if i in gains:
            value=layer.data[loop.index].uv
            value.x=min(.71,max(.099,value.x*gains[i]))
    return len(rings),len(pocket.faces),len(remove)

def collapsed(uv):
    def tiny(a):
        a=a.astype(np.float16).astype(np.float64)
        return np.abs(np.linalg.det(a[:,1:]-a[:,0:1]))<=1.e-9
    return tiny(uv)|tiny(np.abs(uv-[0.,1.]))


def repair(mesh):
    # Tiny UV edges can round onto the same half-precision coordinate.
    # Share every correction across matching corners at this vertex.
    data=mesh.uv_layers[0].data
    uv=np.asarray([tuple(v.uv) for v in data],float).reshape(-1,3,2)
    old=uv.copy()
    groups=defaultdict(list)
    for loop in mesh.loops:
        groups[loop.vertex_index].append(divmod(loop.index,3))
    bad=collapsed(uv)
    count=int(bad.sum())
    options=[(x,y) for x in range(-6,7) for y in range(-6,7)]
    options.sort(key=lambda v:v[0]**2+v[1]**2)
    for i in np.flatnonzero(bad):
        if not collapsed(uv[i:i+1])[0]:
            continue
        done=False
        for dx,dy in options[1:]:
            for j in range(3):
                q=uv[i,j]+np.array([dx,dy])/8192.
                if not np.array_equal(np.floor(q*4),np.floor(old[i,j]*4)):
                    continue
                corners=[(f,k) for f,k in groups[mesh.loops[i*3+j].vertex_index] if np.array_equal(old[f,k],old[i,j])]
                idx,loop=map(list,zip(*corners))
                was=uv[idx,loop].copy()
                uv[idx,loop]=q
                tris=uv[idx]
                signs=np.linalg.det(tris[:,1:]-tris[:,0:1])*np.linalg.det(old[idx,1:]-old[idx,0:1])
                if np.all(signs>=0.) and not collapsed(tris).any():
                    done=True
                    break
                uv[idx,loop]=was
            if done:
                break
    if collapsed(uv).any() or np.max(np.abs(uv-old))>.001:
        raise ValueError(("UV",count,int(collapsed(uv).sum())))
    data.foreach_set("uv",uv.astype(np.float32).ravel())
    print("Restored UV area",count,flush=True)
    return count


def run():
    quick="--quick" in sys.argv
    BUILD.mkdir(exist_ok=True,parents=True)
    manifest=[]
    doc={}
    for name in ("seam_export.py","seam_cloth.py","seam_project.py","march_export.py","march_cast.py",
                 "march_geometry.py","sleeve_export.py","sleeve_skin.py","fabric_skin.py","kit_cloth.py","export_kit.py"):
        manifest.append(HERE/name)
    manifest.extend([PACK/"outfits.json",UNIFORMS/"Build/readback.json"])
    for source in (read(PACK/"outfits.json")["files"],read(UNIFORMS/"Build/readback.json")):
        for p,sha in source.items():
            if digest(Path(p))!=sha:
                raise ValueError(p)
    for team in TEAMS:
        path=UNIFORMS/"Build"/(team+".blend")
        samples=UNIFORMS/(team+"_poses.json")
        manifest.extend([path,samples])
        clips=read(samples)
        bpy.ops.wm.open_mainfile(filepath=str(path))
        kit.RIG="Rig_"+team+"_0"
        rig=bpy.data.objects[kit.RIG]
        before=kit.skeleton(rig)
        results=[]
        for lod in range(3):
            body=bpy.data.objects[f"soldier_{team}_0_lod{lod}"]
            mesh=body.data
            M=body.matrix_world.inverted()@rig.matrix_world
            heads={b.name:tuple(100*(M@b.head_local)) for b in rig.data.bones}
            z0=heads["neck_01"][2]*10
            print(team,lod,"height",z0,flush=True)
            info=dict(original=len(mesh.polygons))
            if lod<2:
                moves=motion(clips,heads)
                prior,sizes=inspect(body,team,lod,moves,z0,None,quick)
                collar,hip,count=fit(body,team,lod,z0)
                current,_=inspect(body,team,lod,moves,z0,(collar,sizes),quick)
                info.update(before=prior,after=current,collar=collar,hip=hip,removed=count)
            if quick:
                continue
            data=character(team,lod,clips)
            loads={k:build(k,lod) for k in KITS[team][1:]}
            for key,m in loads.items():
                parts,lost=connected(m,*data[1:3])
                if lost:
                    raise ValueError(("Floating luggage",key,lost))
            info["clearance"]=check_clips(data,loads)
            for key,result in info["clearance"].items():
                print(key,[(k,r["contact"],r["joints"]) for k,r in result.items() if r["contact"]],flush=True)
            info["repaired"]=repair(mesh)
            target=BUILD/(body.name+".fbx")
            kit.export(rig,body,target)
            if before!=kit.skeleton(rig):
                raise ValueError("Rig changed")
            info.update(triangles=len(mesh.polygons),vertices=len(mesh.vertices),fbx=target.name)
            manifest.append(target)
            results.append(info)
        if not quick:
            dest=BUILD/(team+".blend")
            bpy.context.preferences.filepaths.save_version=0
            bpy.context.preferences.filepaths.file_preview_type="NONE"
            bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,relative_remap=False)
            manifest.append(dest)
            doc[team]=dict(lods=results,rig=before)
    if not quick:
        doc["inputs"]={str(p):digest(p) for p in manifest}
        (BUILD/"report.json").write_text(json.dumps(doc,indent=1))


if __name__=="__main__":
    run()
