"""Reopen the six private character meshes. Compare their actual bone transforms with the original FBX files."""
import json,sys
from pathlib import Path
import numpy as np
import bmesh
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from sleeve_project import SOURCE
from bend_project import TEAMS,BUILD,read,digest
from kit_readback import read as fbx
from glove_export import loops
from drape_cloth import TAGS
from collections import Counter
from mathutils.bvhtree import BVHTree
import export_kit as kit


def cloth(ob,uv,lod):
    mesh=ob.data
    mask=(uv[:,1]>.532)&(uv[:,1]<.592)
    assert np.all(mask.reshape(-1,3)==mask.reshape(-1,3)[:,0:1])
    assert np.sum(mask)==3*sum(lod["labels"].values())
    groups=kit.union_groups(mesh)
    chosen=set()
    counts=Counter()
    for f in mesh.polygons:
        if not mask[f.loop_start]:
            continue
        root=groups[f.vertices[0]]
        tag,=[k for k,val in TAGS.items() if abs(uv[f.loop_start,1]-val)<.003]
        counts[tag]+=1
        assert f.material_index==0
        chosen.add(root)
    assert counts==lod["labels"] and len(chosen)==lod["parts"]
    fixed=ob.vertex_groups["spine_03"].index
    for i,k in groups.items():
        if k in chosen:
            assert any(w.group==fixed and w.weight>.9999 for w in mesh.vertices[i].groups)
    # Recheck that each closed piece actually touches the body or a piece
    # which is itself attached, after FBX triangulation and axis conversion.
    points=[v.co[:] for v in mesh.vertices]
    facets={k:[] for k in chosen}
    facets[None]=[]
    for f in mesh.polygons:
        root=groups[f.vertices[0]]
        facets[root if root in chosen else None].append(f.vertices[:])
    trees={k:BVHTree.FromPolygons(points,v,all_triangles=True) for k,v in facets.items()}
    reached={None}
    while chosen:
        keep={k for k in chosen if any(trees[k].overlap(trees[r]) for r in reached)}
        assert keep,chosen
        reached.update(keep)
        chosen-=keep



def packs(body,uv,team,lod,row):
    from carry_shapes import build,TAGS as material
    from march_export import connected,tree
    from march_geometry import build as luggage
    m=body.data
    points=np.array([(body.matrix_world@v.co)[:] for v in m.vertices])
    source=build(team,lod)
    added_ids=np.array(row["joined_indices"])
    lookup=np.full(len(points),-1)
    lookup[added_ids]=np.arange(len(added_ids))
    np.testing.assert_allclose(points[added_ids]*1000.,source.points,atol=.001)
    assert len(source.points)==row["fixed_vertices"]
    counts=Counter()
    support=[]
    seen=[]
    spine=body.vertex_groups["spine_03"].index
    rigid=np.array([any(w.group==spine and w.weight>.9999 for w in v.groups) for v in m.vertices])
    for f in m.polygons:
        tags=uv[f.loop_start:f.loop_start+3,1]
        ids=np.array(f.vertices)
        if tags.min()<.166:
            assert np.ptp(tags)<.001 and f.material_index==0 and rigid[ids].all()
            key,=[k for k,v in material.items() if abs(v-tags[0])<.001]
            counts[key]+=1
        if (lookup[ids]>=0).any():
            assert (lookup[ids]>=0).all() and tags.max()<.166
            assert all(source.labels[i]==key for i in lookup[ids])
            seen.append(tuple(lookup[ids]))
        elif rigid[ids].all() and (points[ids,1]>.105).all() and (points[ids,2]>.935).all():
            support.append(tuple(ids))
    assert counts==row["tones"] and Counter(seen)==Counter(f for f,_,_ in source.faces)
    source.points=points[added_ids]*1000.
    shells,lost=connected(source,points,np.array(support))
    assert not lost,lost
    print("Fixed pieces",shells)
    added=tree(points[added_ids],np.array(seen))
    roots=kit.union_groups(m)
    for a,b in added.overlap(added):
        if roots[added_ids[seen[a][0]]]==roots[added_ids[seen[b][0]]]:
            assert not set(seen[a]).isdisjoint(seen[b]),(team,lod,a,b)
    for label in (("drybag","bedroll") if team=="adc" else ("wrap","pannier")):
        extra=luggage(label,lod)
        assert not added.overlap(tree(np.asarray(extra.points)*.001,np.array([t for t,_,_ in extra.faces]))),label
        _,lost=connected(extra,points,np.array(support))
        assert not lost,lost


def feet(ob,uv,team,i,lod):
    from bend_boot import build,TAGS
    from march_export import connected,tree
    m=ob.data
    pts=np.array([(ob.matrix_world@v.co)[:] for v in m.vertices])
    origins=kit.union_groups(m)
    attr=uv[:,1].reshape(-1,3)
    foot=(attr.min(1)>.199)&(attr.max(1)<.212)
    assert int(foot.sum())==2*sum(lod["additions"].values())
    allfaces=np.array([f.vertices[:] for f in m.polygons])
    for side,letter in [(1,"l"),(-1,"r")]:
        model=build(team,side,i)
        ids=np.asarray(lod["boots"][letter])
        xyz=pts[ids]
        np.testing.assert_allclose(xyz*1000.,model.points,atol=.001)
        sel=foot&(pts[allfaces[:,0],0]*side>0)
        idx=np.full(len(pts),-1)
        idx[ids]=np.arange(len(ids))
        tri=idx[allfaces[sel]]
        tags={tuple(f):v for f,v in zip(tri,attr[sel])}
        assert len(tags)==len(model.faces)
        for (f,_,_),tag in zip(model.faces,model.materials,strict=True):
            np.testing.assert_allclose(tags[f],TAGS[tag],atol=.0002)
        for j,w in zip(ids,model.influences):
            real={ob.vertex_groups[g.group].name:g.weight for g in m.vertices[j].groups}
            assert set(real)<={k+"_"+letter for k in ("foot","calf","ball")}
            np.testing.assert_allclose([real.get(k+"_"+letter,0.) for k in ("foot","ball","calf")],w,atol=1.e-5)
        model.points=xyz*1000.
        _,lost=connected(model,pts,allfaces[~foot])
        assert not lost,lost
        bvh=tree(xyz,tri)
        for a,b in bvh.overlap(bvh):
            if origins[ids[tri[a,0]]]==origins[ids[tri[b,0]]]:
                assert set(tri[a])&set(tri[b]),(team,i,letter,tri[a],tri[b])
        print("PASS foot",letter,len(tri),xyz[:,2].min()*1000.,flush=True)


def knees(ob,uv,team,i,lod):
    from bend_pad import build,TAGS
    from march_export import connected,tree
    m=ob.data
    pts=np.array([(ob.matrix_world@v.co)[:] for v in m.vertices])
    origins=kit.union_groups(m)
    attr=uv[:,1].reshape(-1,3)
    panel=(attr.min(1)>.168)&(attr.max(1)<.195)
    assert int(panel.sum())==2*sum(lod["panel"].values())
    allfaces=np.array([f.vertices[:] for f in m.polygons])
    for side,letter in [(1,"l"),(-1,"r")]:
        model=build(team,side,i)
        ids=np.asarray(lod["pads"][letter])
        xyz=pts[ids]
        np.testing.assert_allclose(xyz*1000.,model.points,atol=.001)
        sel=panel&(pts[allfaces[:,0],0]*side>0)
        idx=np.full(len(pts),-1)
        idx[ids]=np.arange(len(ids))
        tri=idx[allfaces[sel]]
        tags={tuple(f):v for f,v in zip(tri,attr[sel])}
        assert len(tags)==len(model.faces)
        for (f,_,_),tag in zip(model.faces,model.materials,strict=True):
            np.testing.assert_allclose(tags[f],TAGS[tag],atol=.0002)
        for j,w in zip(ids,model.influences):
            real={ob.vertex_groups[g.group].name:g.weight for g in m.vertices[j].groups}
            assert set(real)<={k+"_"+letter for k in ("thigh","calf")}
            np.testing.assert_allclose([real.get(k+"_"+letter,0.) for k in ("thigh","calf")],w,atol=1.e-5)
        model.points=xyz*1000.
        _,lost=connected(model,pts,allfaces[~panel])
        assert not lost,lost
        bvh=tree(xyz,tri)
        for a,b in bvh.overlap(bvh):
            if origins[ids[tri[a,0]]]==origins[ids[tri[b,0]]]:
                assert set(tri[a])&set(tri[b]),(team,i,letter,tri[a],tri[b])
        print("PASS knee",letter,len(tri),xyz[:,2].min()*1000.,flush=True)


def main():
    doc=read(BUILD/"report.json")
    files=[HERE/"march_export.py",HERE/"march_geometry.py",HERE/"kit_readback.py",Path(__file__).resolve(),BUILD/"report.json"]
    for k,v in doc["inputs"].items():
        if digest(Path(k))!=v:
            raise ValueError(k)
    for team in TEAMS:
        for i,lod in enumerate(doc[team]["lods"]):
            source=SOURCE/(f"soldier_{team}_0"+(f"_lod{i}" if i else "")+".fbx")
            original,matrix,_=fbx(source)
            new=BUILD/lod["fbx"]
            bones,world,ob=fbx(new)
            assert len(original)==53 and list(bones)==list(original)
            np.testing.assert_allclose(matrix,world,atol=1.e-6)
            for name,(parent,*rows) in bones.items():
                assert parent==original[name][0]
                np.testing.assert_allclose(rows,original[name][1:],atol=1.e-5)
            mesh=ob.data
            assert len(mesh.polygons)==lod["triangles"] and len(mesh.vertices)==lod["vertices"]
            assert [slot.name for slot in mesh.materials]==["Kit","Face"] and len(mesh.uv_layers)==2
            for v in mesh.vertices:
                used=[g for g in v.groups if g.weight>.000001]
                assert 1<=len(used)<=4 and abs(sum(g.weight for g in used)-1)<.001
                assert all(ob.vertex_groups[g.group].name in bones for g in used)
            uv=np.empty((len(mesh.loops),2),np.float32)
            mesh.uv_layers[1].data.foreach_get("uv",uv.ravel())
            assert np.isfinite(uv).all() and 0<=uv.min() and uv.max()<=1
            packs(ob,uv,team,i,lod)
            feet(ob,uv,team,i,lod)
            knees(ob,uv,team,i,lod)
            hand=uv[:,1]>.83
            band=(uv[:,1]>.595)&(uv[:,1]<.78)
            assert int(band.sum())==3*lod["band"]
            assert np.all(hand.reshape(-1,3)==hand.reshape(-1,3)[:,0:1])
            assert len({l.vertex_index for l in mesh.loops if hand[l.index]})==lod["hands"]
            bm=bmesh.new()
            bm.from_mesh(mesh)
            channel=bm.loops.layers.uv[1]
            join=[f for f in bm.faces if all(.80<l[channel].uv.y<.81 for l in f.loops)]
            assert len(join)==sum(r["faces"] for r in lod["seams"].values())
            assert all(e.is_manifold and e.is_contiguous for f in join for e in f.edges)
            glove={f for f in bm.faces if f.loops[0][channel].uv.y>.83}
            assert all(e.is_manifold and e.is_contiguous for f in glove for e in f.edges)
            for side,sign in (("l",1),("r",-1)):
                cuff=[f for f in join if f.verts[0].co.x*sign>0]
                assert len(cuff)==lod["seams"][side]["faces"]
                assert loops(cuff)==sorted([lod["seams"][side][k] for k in ("shirt","glove")])
                border=[e for f in cuff for e in f.edges if any(g in glove for g in e.link_faces)]
                assert len(border)==lod["seams"][side]["glove"]
            bm.free()
            if i<2:
                bm=bmesh.new()
                bm.from_mesh(mesh)
                channel=bm.loops.layers.uv[1]
                strip=[f for f in bm.faces if all(.595<l[channel].uv.y<.78 for l in f.loops)]
                assert loops(strip)==lod["borders"] and all(len(e.link_faces)==2 for f in strip for e in f.edges)
                bm.free()
                cloth(ob,uv,lod)
            mesh.uv_layers[0].data.foreach_get("uv",uv.ravel())
            for raw in (uv,np.abs(uv-[0.,1.])):
                a=raw.reshape(-1,3,2).astype(np.float16).astype(float)
                assert np.min(np.abs(np.linalg.det(a[:,1:]-a[:,0:1])))>1.e-9
            files.extend([source,new])
            print("PASS",team,i,len(bones),len(mesh.polygons))
    (BUILD/"readback.json").write_text(json.dumps({str(p):digest(p) for p in files},indent=1))


main()
