"""Tailor both original role-zero uniforms. The input armatures and animation clips stay untouched."""
import json,sys
from pathlib import Path
import bpy,bmesh
import numpy as np
from math import sin,cos,pi,exp
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from sleeve_project import WORK,BUILD,TEAMS,SOURCE,read,digest
from sleeve_skin import tailored,smooth
from fabric_skin import matrix,alignment,pose
from fabric_pack import fitted
from kit_project import BUILD as KIT,NAME
from kit_cloth import CUTS,cloth_uv
import export_kit as kit


def pieces(team,i):
    # ADC already has the fitted trial's replacement panels. EDP has its own cut.
    if team=="adc":
        offsets=sum(b-a for a,b in CUTS[i])
        return tuple(row[i]-offsets for row in ((9507,1619,393),(11189,2248,629),(9271,1535,0)))
    return tuple(row[i] for row in ((9481,1608,428),(11163,2226,665),(9245,1525,391)))


def influences(man,ids,names):
    w=np.zeros((len(ids),len(names)))
    for i,k in enumerate(ids):
        for group in man.data.vertices[k].groups:
            joint=man.vertex_groups[group.group].name
            w[i,names.index(joint)]=group.weight
    return w


def motion(doc,heads):
    names=list(doc["skeleton"])
    sample=matrix(list(doc["skeleton"].values()))
    rot,offset,err=alignment([heads[k] for k in heads],sample[[names.index(k) for k in heads],:3,3])
    inv=np.linalg.inv(sample)
    clips={k:np.asarray([matrix(f)@inv for f in c["frames"]]) for k,c in doc["clips"].items()}
    return names,rot,offset,err,clips


def strain(moves,rest,edges,w,shoulder):
    names,rot,offset,err,clips=moves
    ids=np.flatnonzero((abs(rest[:,0])>.085)&(rest[:,2]>shoulder-.395))
    remap=np.full(len(rest),-1)
    remap[ids]=np.arange(len(ids))
    ab=remap[edges]
    a,b=ab[(ab>=0).all(1)].T
    pts=rest[ids]*100@rot+offset
    table=w[ids]
    idx=np.argsort(-table,axis=1)[:,:4]
    weights=np.take_along_axis(table,idx,axis=1)
    lengths=np.linalg.norm(pts[a]-pts[b],axis=1)
    elbow=np.minimum(abs(rest[ids[a],0]),abs(rest[ids[b],0]))>.26
    stats={}
    for name,frames in clips.items():
        data=[]
        for mat in frames:
            posed=pose(pts,idx,weights,mat)
            data.append((np.linalg.norm(posed[a]-posed[b],axis=1)-lengths)*10)
        values=np.abs(np.minimum(0.,-np.asarray(data)))
        stats[name]=dict(frames=len(frames),max_mm=float(values.max()),p99_mm=float(np.percentile(values,99)),
                         elbow_mm=float(values[:,elbow].max()))
    return stats


def cut(man,team,lod,heads,moves):
    mesh=man.data
    groups=kit.union_groups(mesh)
    jacket,trouser,collar=pieces(team,lod)
    cloth=[i for i,v in groups.items() if v==jacket]
    if not len(cloth) in ((1659,),(521,495),(180,181))[lod]:
        raise ValueError(("Jacket",jacket,len(cloth)))
    back={i:j for j,i in enumerate(cloth)}
    edges=np.asarray([(back[a],back[b]) for e in mesh.edges for a,b in (tuple(e.vertices),) if a in back])
    names=moves[0]
    rest=np.asarray([tuple(mesh.vertices[k].co) for k in cloth],float)
    shoulder=heads["upperarm_l"][2]*.01
    original=influences(man,cloth,names)
    w=tailored(rest,edges,original,names,shoulder)
    before=strain(moves,rest,edges,original,shoulder)
    for k,old,new in zip(cloth,original,w):
        if np.max(abs(new-old))<1.e-6:
            continue
        for n in np.flatnonzero((old>0)|(new>0)):
            g=man.vertex_groups[names[n]]
            if new[n]>0:
                g.add([k],float(new[n]),"REPLACE")
            else:
                g.remove([k])
    # Adjust shoulder volume, release the elbow seam and give the trouser
    # cloth weight above the boot. Keep cuff and hand edges on their old bones.
    if team=="adc":
        pack=fitted(lod,3.5)
        count=read(KIT/"kit.json")["lods"][lod]["base_vertices"]
        assert len(mesh.vertices)==count+len(pack.points)
        for i,pt in enumerate(pack.points):
            mesh.vertices[i+count].co=tuple(v*.001 for v in pt)
    normals=[v.normal.copy() for v in mesh.vertices]
    if team=="edp":
        kit.finish(mesh,[("jacket" if groups.get(i)==jacket else "trousers" if groups.get(i)==trouser
                         else "boot" if v.co.z<.139 else None) for i,v in enumerate(mesh.vertices)])
    for i,v in enumerate(mesh.vertices):
        g=groups.get(i)
        x,y,z=v.co
        a=abs(x)
        if g==jacket:
            if team=="edp" and not lod:
                v.co=kit.wrinkle(v.co,normals[i],True,False)
            outside=exp(-((a-.347)/.079)**2-((z-shoulder+.18)/.105)**2)
            drape=exp(-((a-.231)/.084)**2-((z-shoulder)/.088)**2)
            keep=1. if not lod else float(1-smooth((a-.20)/.06))
            v.co+=normals[i]*(.012*outside+.008*drape)*keep
            v.co.z-=.012*drape*keep
        elif g==trouser:
            if team=="edp" and not lod:
                v.co=kit.wrinkle(v.co,normals[i],False,True)
            rolls=sin(z*117+18*y+4*sin(11*x)) if not lod else 0.
            v.co+=normals[i]*((.009+.004*rolls)*exp(-((z-.193)/.067)**2)+.006*exp(-((z-.51)/.114)**2))
        elif g==collar and lod<2 and z>shoulder+.064:
            v.co.z+=.009*(1+sin(27*x))*(1 if y>-.038 else .28)
    mesh.update()
    result=influences(man,cloth,names)
    np.testing.assert_allclose(result,w,rtol=0,atol=1.e-6)
    after=strain(moves,np.asarray([tuple(mesh.vertices[k].co) for k in cloth]),edges,result,shoulder)
    print(team,lod,"max and elbow mm",*[tuple(round(max(f[v] for f in s.values()),1) for v in ("max_mm","elbow_mm"))
           for s in (before,after)],flush=True)
    return dict(before=before,after=after,changed=int((np.abs(w-original).max(1)>1.e-6).sum()))


def pads(man,lod):
    # The rigid oval at each elbow sticks out through a bent sleeve.
    # Use sewn reinforcement on the garment instead. Roll the sides of
    # the rectangular knee pieces against the leg and round their ends.
    mesh=man.data
    parts=kit.union_groups(mesh)
    groups={}
    for i,k in parts.items():
        groups.setdefault(k,[]).append(i)
    points=np.asarray([tuple(v.co) for v in mesh.vertices])
    remove=[]
    knees=0
    for ids in groups.values():
        lo,hi=points[ids].min(0),points[ids].max(0)
        x,y,z=(lo+hi)*.5
        if .363<abs(x)<.405 and abs(y)<.02 and 1.125<z<1.2 and hi[2]-lo[2]<.06:
            remove.append(ids)
        if .135<abs(x)<.167 and y<-.09 and .45<z<.505 and hi[1]-lo[1]<.039:
            knees+=1
            for i in ids:
                p=mesh.vertices[i].co
                dx=p.x-x
                dz=p.z-(.485 if z<.486 else .49)
                p.y+=.019*(dx/.055)**2+.007*(dz/.06)**2
                p.x-=.18*dx*(dz/.06)**2
    if len(remove)!=(2 if lod<2 else 0) or not 4<=knees<=6:
        raise ValueError(("Inspect trim",lod,len(remove),knees))
    if remove:
        bm=bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm,geom=[bm.verts[i] for ids in remove for i in ids],context="VERTS")
        bm.to_mesh(mesh)
        bm.free()
    mesh.update()


def collar(man,team,lod,heads):
    """Gathered neck cloth, open toward the jaw. Radii and offsets are in mm."""
    spec=read(HERE/"sleeve_roles.json")[team]
    if lod==2:
        return
    n=(32,14)[lod]
    width,lift,crease=spec["collar_mm"]
    z0=heads["neck_01"][2]*10
    bands=[(-38,119),(-15,122),(-7,115),(5,118),(12,106),(24,109),(30,95),(41,98),(50,89),(55,90),(52,76),(30,68),(-30,76)]
    if lod:
        bands=[bands[k] for k in (0,3,5,9,10,12)]
    mesh=man.data
    bm=bmesh.new()
    bm.from_mesh(mesh)
    uv=bm.loops.layers.uv[0]
    wear=bm.loops.layers.uv[1]
    deform=bm.verts.layers.deform.verify()
    rings=[]
    for j,(z,r) in enumerate(bands):
        row=[]
        for i in range(n):
            t=(i+.5)*2*pi/n
            fore=max(0,-sin(t))
            rear=max(0,sin(t))
            f=(z+38)/93.
            sag=fore**2*(44+21*f)
            crumple=sin(3*t+z*.039)+.65*sin(7*t-z*.054)+.21*sin(15*t-.11*z)
            height=z0+z+lift*f+crease*crumple-sag
            radius=r+width+3.6*crumple
            x=radius*cos(t)
            y=radius*(.87-.082*rear)*sin(t)-13-f*13
            v=bm.verts.new((x*.001,y*.001,height*.001))
            d=v[deform]
            w=.28+.59*f
            d[man.vertex_groups["neck_01"].index]=w
            d[man.vertex_groups["spine_03"].index]=1-w
            row.append(v)
        rings.append(row)
    for j in range(len(rings)):
        p,q=rings[j],rings[(j+1)%len(rings)]
        for i in range(n):
            k=(i+1)%n
            quad=(p[i],p[k],q[k],q[i])
            for tri in ((0,1,2),(0,2,3)):
                face=bm.faces.new(tuple(quad[v] for v in tri))
                face.material_index=0
                face.smooth=True
                for loop,m in zip(face.loops,tri):
                    loop[uv].uv=cloth_uv("carrier",(i+int(m in (1,2)))/n,(j+int(m>1))/len(rings))
                    loop[wear].uv=(.39+.08*sin((j+int(m>1))*2.1),.19)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    if mesh.validate() or min(p.area for p in list(mesh.polygons)[-n*len(rings)*2:])<1.e-11:
        raise ValueError("Check collar")

def run():
    BUILD.mkdir(exist_ok=True,parents=True)
    report={}
    paths=[HERE/p for p in ("sleeve_export.py","sleeve_skin.py","sleeve_pose.py","fabric_skin.py",
          "export_kit.py","kit_cloth.py","fabric_pack.py","sleeve_project.py","sleeve_roles.json")]
    paths.extend((KIT/"kit.json",KIT/"readback.json"))
    for team in TEAMS:
        source=KIT/(NAME+".blend") if team=="adc" else SOURCE/"work/edp_0.blend"
        if team=="adc" and digest(source)!=read(KIT/"readback.json")["inputs"][str(source)]:
            raise ValueError("Changed Kit trial")
        samples=WORK/(team+"_poses.json")
        if digest(samples)!=(WORK/(team+"_poses.sha256")).read_text().strip().lower():
            raise ValueError(samples)
        doc=read(samples)
        for k,sha in doc["inputs"].items():
            if digest(Path(k))!=sha:
                raise ValueError(k)
        paths.extend([source,samples])
        bpy.ops.wm.open_mainfile(filepath=str(source))
        kit.RIG="Rig_"+team+"_0"
        rig=bpy.data.objects[kit.RIG]
        before=kit.skeleton(rig)
        assert len(before)==53
        out=[]
        for lod in range(3):
            man=bpy.data.objects[f"soldier_{team}_0_lod{lod}"]
            mat=man.matrix_world.inverted()@rig.matrix_world
            heads={b.name:tuple(100*(mat@b.head_local)) for b in rig.data.bones}
            if not lod:
                moves=motion(doc,heads)
            info=cut(man,team,lod,heads,moves)
            if "--measure" in sys.argv:
                continue
            pads(man,lod)
            collar(man,team,lod,heads)
            path=BUILD/(man.name+".fbx")
            assert [m.name for m in man.data.materials]==["Kit","Face"]
            assert len(man.data.uv_layers)==2
            assert all(0<len(v.groups)<=4 and abs(sum(g.weight for g in v.groups)-1)<.001 for v in man.data.vertices)
            kit.export(rig,man,path)
            assert before==kit.skeleton(rig)
            info.update(fbx=path.name,triangles=len(man.data.polygons),vertices=len(man.data.vertices))
            paths.append(path)
            out.append(info)
        if "--measure" in sys.argv:
            continue
        file=BUILD/(team+".blend")
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=str(file),compress=True,relative_remap=False)
        paths.append(file)
        report[team]=dict(rig=before,lods=out,error_cm=moves[3])
    if "--measure" not in sys.argv:
        report["inputs"]={str(k):digest(k) for k in paths}
        (BUILD/"report.json").write_text(json.dumps(report,indent=1))
        print("Verified both tailored uniforms")


if __name__=="__main__":
    run()
