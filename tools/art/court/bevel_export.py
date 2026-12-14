"""Shorten the long, thin bevel triangles that lose their tangent direction in float32."""
from collections import Counter
from pathlib import Path
import sys,json
import bpy,bmesh
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from bloom_project import FIELD,HOUSES,BUILD,read,digest
import bloom_export as fitted

OUT=FIELD/"Bevel/Build"


def refine(bm,m):
    from math import ceil
    # Propagate each cut along opposite edges around the profile. Stop at triangular caps.
    original={f for f in bm.faces if len(f.edges)>4}
    rings={}
    for f in bm.faces:
        if len(f.edges)!=4:
            continue
        lengths=[e.calc_length() for e in f.edges]
        if max(lengths)>max(3.,1100*min(lengths)) and m.materials[f.material_index].name in ("Oak","Mineral"):
            e=f.edges[lengths.index(max(lengths))]
            rings[e]=max(rings.get(e,0),ceil(max(lengths)/(970*min(lengths)))-1)
    todo=list(rings)
    while todo:
        e=todo.pop()
        for face in e.link_faces:
            if len(face.edges)==3:
                continue
            if len(face.edges)!=4:
                raise ValueError("Open ring")
            other=face.edges[(list(face.edges).index(e)+2)%4]
            if rings.get(other,0)<rings[e]:
                rings[other]=rings[e]
                todo.append(other)
    counts=dict(Counter(rings.values()))
    for n in sorted(set(rings.values())):
        # A roof panel can carry rings in two directions. Continue the second
        # through the new cross edges created by the first.
        group={e for e,k in rings.items() if k==n}
        todo=list(group)
        while todo:
            e=todo.pop()
            for f in e.link_faces:
                if len(f.edges)==4:
                    other=f.edges[(list(f.edges).index(e)+2)%4]
                    if other not in group:
                        group.add(other)
                        todo.append(other)
        bm.edges.index_update()
        bmesh.ops.subdivide_edges(bm,edges=sorted(group,key=lambda e:e.index),cuts=n,use_grid_fill=True)
    # Join all subdivided edges of triangular caps at a new centre. Letting the
    # FBX reader triangulate the collinear boundary can produce zero-area faces.
    caps=[f for f in bm.faces if len(f.edges)>4 and f not in original]
    if caps:
        print("caps",len(caps))
        bmesh.ops.poke(bm,faces=caps,center_mode="MEAN_WEIGHTED")
    return counts


def basis(m):
    # MikkTSpace takes triangles and quads. Work on a copy so the FBX keeps its normals.
    clone=m.copy()
    bm=bmesh.new()
    bm.from_mesh(clone)
    bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>3])
    bm.to_mesh(clone)
    bm.free()
    clone.update()
    clone.calc_tangents(uvmap=clone.uv_layers[0].name)
    bad=Counter(clone.materials[p.material_index].name for p in clone.polygons
                if any(not clone.loops[i].tangent.length>.0001 for i in p.loop_indices))
    bpy.data.meshes.remove(clone)
    return dict(bad)


def surface(m):
    m.calc_loop_triangles()
    return np.bincount([f.material_index for f in m.loop_triangles],
                       weights=[f.area for f in m.loop_triangles],minlength=len(m.materials))


def rebase(m):
    # An interpolated midpoint can round both sides of a bevel to one half-precision
    # UV. Shift the whole face by integer tile periods. Oak wraps at 1.0.
    m.calc_loop_triangles()
    tri=np.array([t.loops[:] for t in m.loop_triangles])
    uv=m.uv_layers[0].data
    points=np.asarray([tuple(v.uv) for v in uv],np.float32)
    points[:,1]=1.-points[:,1]
    coords=points[tri].astype(np.float16).astype(float)
    bad=np.flatnonzero(abs(np.linalg.det(coords[:,1:]-coords[:,:1]))<1.e-10)
    faces={m.loop_triangles[int(i)].polygon_index for i in bad}
    for i in faces:
        p=m.polygons[i]
        if m.materials[p.material_index].name!="Oak":
            raise ValueError("Check tiling")
        region=points[p.loop_start:p.loop_start+p.loop_total]
        region-=np.rint(region.mean(axis=0))
    points[:,1]=1.-points[:,1]
    uv.foreach_set("uv",points.ravel())
    return len(faces)


def build(name):
    original=read(BUILD/(name+".json"))
    bpy.ops.wm.open_mainfile(filepath=str(BUILD/(name+".blend")))
    obj=bpy.data.objects[name]
    m=obj.data
    before=surface(m)
    bad=basis(m)
    points={tuple(v.co) for v in m.vertices}
    bm=bmesh.new()
    bm.from_mesh(m)
    cuts=refine(bm,m)
    bm.to_mesh(m)
    bm.free()
    m.update()
    if points.difference(tuple(v.co) for v in m.vertices):
        raise ValueError("Original vertex moved")
    np.testing.assert_allclose(before,surface(m),rtol=2.e-6,atol=1.e-5)
    rebased=rebase(m)
    fitted.precision(m)
    if issues:=basis(m):
        raise ValueError(issues)
    spec=fitted.art.export(obj,name,dict(openings=original["openings"],before=bad,cuts=cuts,rebased=rebased,
                                         previous_triangles=original["triangles"]))
    if any(original[k]!=spec[k] for k in ("bounds","slots","pivot_m","size")):
        raise ValueError("Modified extents, slot or pivot")
    fitted.validate(spec)
    mesh,=[o.data for o in bpy.context.scene.objects if o.type=="MESH"]
    if issues:=basis(mesh):
        raise ValueError(("FBX",issues))
    print(name,bad,"to zero",spec["triangles"]-original["triangles"],"extra triangles")
    return [OUT/(name+"."+suffix) for suffix in ("json","fbx","blend")]


if __name__=="__main__":
    OUT.mkdir(parents=True,exist_ok=True)
    for path,sha in read(BUILD/"checked.json").items():
        if digest(Path(path))!=sha:
            raise ValueError(path)
    fitted.art.OUT=OUT
    fitted.BUILD=OUT
    inputs=[Path(__file__).resolve(),BUILD/"checked.json"]
    for key in HOUSES:
        inputs.extend(build(Path(key).stem))
    (OUT/"checked.json").write_text(json.dumps({str(f):digest(f) for f in inputs},indent=1))
