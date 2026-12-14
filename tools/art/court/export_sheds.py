"""Bake the fixed structure first. The two sets of fittings cast live shadows only."""
import json
from pathlib import Path
import sys
from random import Random
import bpy

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import field_mesh as common
from field_readback import check
import shed_kit as kit
from shed_project import MODELS,BUILD,digest
from field_mesh import lib


def append_fittings(obj,n):
    b=lib.MeshBuilder()
    kit.fittings(b,n)
    part=b.finish("Fittings")
    part.data.uv_layers.new(name="Metres")
    part.data.uv_layers.new(name="Mask")
    lib.select_only(obj)
    part.select_set(True)
    bpy.ops.object.join()


def timber(obj,n):
    # Each cut gets its own patch. The wood scans run along U. Follow the
    # length of a plank instead of projecting one image across the wall.
    mesh=obj.data
    groups=list(range(len(mesh.vertices)))
    def root(j):
        while j!=groups[j]:
            groups[j]=groups[groups[j]]
            j=groups[j]
        return j
    for edge in mesh.edges:
        a,b=edge.vertices
        groups[root(a)]=root(b)
    islands={}
    for v in mesh.vertices:
        islands.setdefault(root(v.index),[]).append(v.co)
    cut={}
    rng=Random(300+n)
    for i,verts in islands.items():
        dims=[max(c)-min(c) for c in zip(*verts)]
        cut[i]=max(range(3),key=dims.__getitem__),rng.uniform(-.48,.48),rng.uniform(-.46,.46),rng.uniform(.53,.98)
    uv=mesh.uv_layers[0].data
    grain=mesh.color_attributes.new(name="Cut",type="FLOAT_COLOR",domain="CORNER").data
    for face in mesh.polygons:
        mat=mesh.materials[face.material_index].name
        length,u,v,age=cut[root(face.vertices[0])]
        major=max(range(3),key=lambda k:abs(face.normal[k]))
        a,b=((1,2),(0,2),(0,1))[major]
        wood=mat in ("Rack","Stack","Sash","Board","Fir")
        if wood and b==length:
            a,b=b,a
        span=common.FINISH[mat][1]
        for j in face.loop_indices:
            p=mesh.vertices[mesh.loops[j].vertex_index].co
            if wood:
                uv[j].uv=(p[a]/span+u,p[b]/span+v)
            grain[j].color=(age,max(0,min(1,1.16-p.z*1.72)),(p.z/3)**2,1)
    return len(islands)


def main():
    common.FINISH.update(kit.FINISH)
    records={}
    for n,key in enumerate(MODELS):
        lib.reset_scene()
        b=lib.MeshBuilder()
        kit.build(b,n)
        obj=common.pack(b,key,1024,shift=(.14*n,0,0))
        if n in (0,2):
            append_fittings(obj,n)
        parts=timber(obj,n)
        assert max(obj.dimensions[:2])<2.60
        spec=common.export(obj,key,dict(asset="garden_shed",variant=n,parts=parts,mask=key+".png"))
        result=check(key,spec)
        records[key]=dict(fbx=digest(BUILD/(key+".fbx")),record=digest(BUILD/(key+".json")),
                          mask=digest(BUILD/(key+".png")),readback=result)
    (BUILD/"sheds.json").write_text(json.dumps(records,indent=1))
    assert all(e["readback"]==[{},{}] for e in records.values())
    print("PASS four shed slots")


main()
