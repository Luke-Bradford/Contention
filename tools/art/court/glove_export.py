"""Refit the two private role-zero helmets. Chart both hands in wrist space."""
from collections import defaultdict,Counter
from pathlib import Path
import sys,json
import bpy,bmesh
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from glove_project import TEAMS,BUILD,PREVIOUS,UNIFORMS,read,digest
from wrist_fit import fit
from sleeve_export import motion
from glove_pattern import OLD,BLUE,MEASUREMENTS,level,lift,chart,frame
from seam_export import repair
import export_kit as kit


def surface(faces):
    vertices={}
    tris=[[vertices.setdefault(v,len(vertices)) for v in f.verts] for f in faces]
    return BVHTree.FromPolygons([v.co*1000 for v in vertices],tris,all_triangles=True)


def faces(verts):
    return {f for v in verts for f in v.link_faces}


def inspect(crown,part):
    shell=surface(faces(crown))
    dist=[shell.find_nearest(v.co*1000)[-1] for v in part]
    return dict(points=len(part),min=min(dist),max=max(dist),median=float(np.median(dist)),
                hits=len(shell.overlap(surface(faces(part)))))


def loops(facets):
    """Two independent, closed borders along the sewn band."""
    edges=Counter(e for f in facets for e in f.edges)
    graph=defaultdict(set)
    for e,n in edges.items():
        if n==1:
            a,b=e.verts
            graph[a].add(b)
            graph[b].add(a)
    if any(len(v)!=2 for v in graph.values()):
        raise ValueError("Gap in band")
    lengths=[]
    while graph:
        q=[next(iter(graph))]
        size=len(graph)
        while q:
            q.extend(graph.pop(q.pop(),()))
        lengths.append(size-len(graph))
    if len(lengths)!=2:
        raise ValueError(lengths)
    return sorted(lengths)


def sew(body,bm,team,lod,groups,info):
    crown=set(groups[0])
    if lod<2:
        old=groups[OLD[team][lod]]
        info["prior"]=inspect(crown,old)
        bmesh.ops.delete(bm,geom=old,context="VERTS")
        height,dy,dx=MEASUREMENTS[team]
        direction=Vector((-dx,-dy,1.)).normalized()
        for offset in ((-10.,-7.4,7.4,10.) if lod==0 else (-10.,0.,10.)):
            edges={e for v in crown for e in v.link_edges}
            cut=bmesh.ops.bisect_plane(bm,geom=list(crown)+list(edges)+list(faces(crown)),
                    plane_co=(0.,-.050,(height+offset)*.001),plane_no=direction,dist=.00005)
            crown.update(v for v in cut["geom_cut"] if isinstance(v,bmesh.types.BMVert))
            bmesh.ops.remove_doubles(bm,verts=list(crown),dist=.00016)
            crown={v for v in crown if v.is_valid}
        bmesh.ops.triangulate(bm,faces=[f for f in faces(crown) if len(f.verts)>3])
        if {v for f in faces(crown) for v in f.verts}!=crown:
            raise ValueError("Incomplete cut")
        level_mm={}
        weights=bm.verts.layers.deform.verify()
        group=body.vertex_groups["head"].index
        for v in crown:
            a=level(team,v.co*1000)
            level_mm[v]=a
            v[weights].clear()
            v[weights][group]=1.
            v.co+=Vector((v.co.x,(v.co.y+.05)*.85,.018)).normalized()*(.001*lift(a))
        wash=bm.loops.layers.uv[1]
        band=[]
        for f in faces(crown):
            if abs(sum(level_mm[v] for v in f.verts)/3)>10.:
                continue
            band.append(f)
            for l in f.loops:
                t=min(1.,max(0.,.5+.05*level_mm[l.vert]))
                l[wash].uv=(.49,.60+.16*t)
        info.update(borders=loops(band),band=len(band))
    else:
        info.update(band=0)
    if team=="adc":
        patch=groups[BLUE[lod]]
        info["loose"]=inspect(crown,patch)
        shell=surface(faces(crown))
        bottom=min(v.co.y for v in patch)
        top=max(v.co.y for v in patch)
        for v in patch:
            x,y,z=v.co*1000
            point=shell.ray_cast((x,220.,z),(0.,-1.,0.))[0]
            v.co.y=.001*(point.y-2.3+6.1*(v.co.y-bottom)/(top-bottom))
        info["attached"]=inspect(crown,patch)
        if not info["attached"]["hits"]:
            raise ValueError(info)
    print("Helmet",team,lod,info,flush=True)


def preserve(mesh):
    # A cut close to an existing edge can merge two or three corners in
    # half precision. Separate coincident points before the usual area check.
    data=mesh.uv_layers[0].data
    adjacent=defaultdict(set)
    charts=defaultdict(list)
    for f in mesh.polygons:
        for j in f.loop_indices:
            key=mesh.loops[j].vertex_index,tuple(data[j].uv)
            charts[key].append(j)
            adjacent[key].update(k for k in f.loop_indices if k!=j)
    shifts=[(x,y) for x in range(-2,3) for y in range(-2,3)]
    shifts.sort(key=lambda p:p[0]**2+p[1]**2)
    def encode(p):
        a=np.array(p)
        return np.array([a,np.abs(a-[0,1])]).astype(np.float16)
    coords=np.array([tuple(v.uv) for v in data])
    half=np.stack((coords,np.abs(coords-[0,1])),axis=1).astype(np.float16)
    tri=half.reshape(-1,3,2,2)
    equal=(tri==np.roll(tri,-1,axis=1)).all(axis=-1).any(axis=-1)
    for i in np.flatnonzero(equal.ravel()):
        key=mesh.loops[i].vertex_index,tuple(coords[i])
        others=half[list(adjacent[key])]
        for x,y in shifts:
            p=coords[i]+np.array([x,y])/2048.
            new=encode(p)
            if not (new==others).all(axis=-1).any():
                half[charts[key]]=new
                for j in charts[key]:
                    data[j].uv=p
                break
    return int(equal.sum())


def round_tips(bm,hand,origin,axes):
    # Split only strongly curved edges on the fingers. The midpoint of a
    # cubic with the endpoint tangents follows the silhouette around a bend.
    candidates=[]
    weights=bm.verts.layers.deform.active
    bm.normal_update()
    for e in sorted({e for v in hand for e in v.link_edges},key=lambda e:e.index):
        if not e.is_manifold:
            continue
        a,b=e.verts
        x,y,z=(np.asarray((a.co+b.co)*500)-origin)@axes
        if y<88. and (x<44. or y<34.):
            continue
        d=b.co-a.co
        curve=(b.normal*d.dot(b.normal)-a.normal*d.dot(a.normal))*.125
        gain=min(1.,.00145/max(1.e-7,curve.length))
        if curve.length>.00025 and d.length>.004:
            candidates.append((curve.length*(1.5 if y>147. or x>65. else 1.),e,curve*gain))
    count=0
    for _,edge,change in sorted(candidates,key=lambda item:-item[0])[:173]:
        a,b=edge.verts
        _,v=bmesh.utils.edge_split(edge,a,.5)
        v.co+=change
        total=Counter(dict(a[weights]))
        total.update(dict(b[weights]))
        active=[(k,w) for k,w in total.most_common(4) if w>.00001]
        v[weights].clear()
        for k,w in active:
            v[weights][k]=w/sum(value for _,value in active)
        hand.append(v)
        count+=1
    bmesh.ops.triangulate(bm,faces=[f for f in faces(hand) if len(f.verts)>3])
    bm.verts.index_update()
    bm.edges.index_update()
    return count


def tailor(body,team,lod,h,info):
    mesh=body.data
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    groups=defaultdict(list)
    for i,key in kit.union_groups(mesh).items():
        groups[key].append(bm.verts[i])
    sew(body,bm,team,lod,groups,info)
    bm.verts.index_update()
    hands={}
    for side in ("l","r"):
        joint=body.vertex_groups["index_01_"+side].index
        roots=[part for k,part in groups.items() if k not in (0,OLD[team][lod]) and
               any(joint in v[bm.verts.layers.deform.active] for v in part)]
        root,=[p for p in roots if len(p)>=30 and min(abs(v.co.x) for v in p)>.40]
        o,f=frame(h,side)
        if lod==0:
            info["splits_"+side]=round_tips(bm,root,o,f)
        for v in root:
            local=(np.array(v.co)*1000-o)@f
            if lod==0:
                # Small pads over the metacarpal joints taper off towards the palm.
                x,y,z=local
                span=min(((x-u)/12.)**2+((y-r)/17.)**2 for u,r in ((37,110),(9,110),(-13,106),(-33,97)))
                v.co+=Vector(f[:,2])*(.0028*np.exp(-span)*max(0.,min(1.,(z+6.)/12.)))
            hands[v.index]=(chart(local),f[:,2])
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    if mesh.validate() or len(mesh.uv_layers)!=2:
        raise ValueError("Check mesh")
    shadow=BVHTree.FromPolygons([v.co for v in mesh.vertices],[f.vertices[:] for f in mesh.polygons],all_triangles=True)
    tones={}
    for i,(_,axis) in hands.items():
        v=mesh.vertices[i]
        tones[i]=(.54*(1.-.72*kit.occlusion(shadow,v.co,v.normal)),.92+.052*(np.array(v.normal)@axis))
    uv,wash=mesh.uv_layers
    for loop in mesh.loops:
        i=loop.vertex_index
        if i in hands:
            uv.data[loop.index].uv=hands[i][0]
            wash.data[loop.index].uv=tones[i]
    info["hands"]=len(hands)
    info["merged"]=preserve(mesh)
    info["repaired"]=repair(mesh)


def run():
    BUILD.mkdir(exist_ok=True,parents=True)
    doc={}
    manifest=[HERE/name for name in ("glove_export.py","glove_project.py","glove_pattern.py","wrist_fit.py","wrist_relax.py","seam_export.py","export_kit.py")]
    manifest.extend([PREVIOUS/"report.json",PREVIOUS/"readback.json"])
    for files in (read(PREVIOUS/"report.json")["inputs"],read(PREVIOUS/"readback.json")):
        for k,sha in files.items():
            if digest(Path(k))!=sha:
                raise ValueError(k)
    for team in TEAMS:
        path=PREVIOUS/(team+".blend")
        sample=UNIFORMS/(team+"_poses.json")
        manifest.extend([path,sample])
        bpy.ops.wm.open_mainfile(filepath=str(path))
        kit.RIG="Rig_"+team+"_0"
        rig=bpy.data.objects[kit.RIG]
        before=kit.skeleton(rig)
        results=[]
        for lod in range(3):
            body=bpy.data.objects[f"soldier_{team}_0_lod{lod}"]
            mesh=body.data
            M=body.matrix_world.inverted()@rig.matrix_world
            heads={b.name:tuple(1000*(M@b.head_local)) for b in rig.data.bones}
            info=dict(original=len(mesh.polygons))
            tailor(body,team,lod,heads,info)
            if lod<2:
                moves=motion(read(sample),{k:np.asarray(v)*.1 for k,v in heads.items()})
                info["wrist"]=fit(body,heads,moves)
                if max(v["travel_mm"] for v in info["wrist"].values())>9.:
                    raise ValueError("Hand shape changed too far")
            target=BUILD/(body.name+".fbx")
            kit.export(rig,body,target)
            if before!=kit.skeleton(rig):
                raise ValueError("Rig changed")
            info.update(triangles=len(mesh.polygons),vertices=len(mesh.vertices),fbx=target.name)
            manifest.append(target)
            results.append(info)
        dest=BUILD/(team+".blend")
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.file_preview_type="NONE"
        bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,relative_remap=False)
        manifest.append(dest)
        doc[team]=dict(lods=results,rig=before)
    doc["inputs"]={str(p):digest(p) for p in manifest}
    (BUILD/"report.json").write_text(json.dumps(doc,indent=1))


if __name__=="__main__":
    run()
