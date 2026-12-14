"""Bevel the skewed house, preserve metre-space charts, and reopen the Blender source and FBX."""
from pathlib import Path
import json
import sys
import bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from rose_project import read,digest
from linden_survey import BUILD,NAME,SITE,SURVEY
from linden_house import LAYERS
from linden_roof import assemble
from home_mesh import dot,sub
import rose_export as finish
import field_mesh as art
import field_readback as proof

art.OUT=proof.OUT=BUILD


def texcoords(m,mesh):
    source=mesh.attributes["SourceFace"].data
    pts=[tuple(v.co) for v in mesh.vertices]
    uv=[[],[],[]]
    tint=[]
    charts=[]
    for p in mesh.polygons:
        _,slot,col,i,no=m.faces[source[p.index].value]
        key=m.slots[slot]
        if slot!=p.material_index:
            raise ValueError("Lost surface")
        span=LAYERS[key][1]
        coords=[]
        if no:
            glass=m.panes[no]
            w=m.rows[i]
        for j in p.vertices:
            pos=pts[j]
            if no:
                u=.5+(dot(sub(pos[:2],w["origin"]),w["axis"])-glass["x"])/glass["width"]
                v=(pos[2]-glass["sill"])/(glass["head"]-glass["sill"])
            elif i is not None and abs(dot(p.normal[:2],m.rows[i]["normal"]))>.84:
                # Brick and render follow the wall, even at the oblique returns.
                u=dot(sub(pos[:2],m.rows[i]["origin"]),m.rows[i]["axis"])/span
                v=pos[2]/span
            else:
                a,b=((1,2),(0,2),(0,1))[max(range(3),key=lambda d:abs(p.normal[d]))]
                u,v=pos[a]/span,pos[b]/span
            coords.append((u,v))
            x,y=m.weather(pos,i)
            uv[1].extend((x,1-y))
            uv[2].extend(((no+.5)/256,1-glass["seed"] if no else 0.))
            tint.extend((*col,glass["rough"] if no else 1.))
        # Integer translations keep the texture continuous while reducing UV rounding.
        tx,ty=(0,0) if no else tuple(round(sum(c)/len(coords)) for c in zip(*coords))
        for x,y in coords:
            uv[0].extend((x-tx,y-ty))
        charts.append(-1 if i is None else i)
    mesh.attributes.new("Elevation","INT","FACE").data.foreach_set("value",np.asarray(charts,np.int32))
    # Slanted roof battens can lose the bevel in both axes under half precision.
    # Align the texture grain to the long axis on those tiny timber faces.
    mesh.calc_loop_triangles()
    tri=np.array([t.loops[:] for t in mesh.loop_triangles])
    local=np.asarray(uv[0],np.float32).reshape(-1,2)
    local[:,1]=1-local[:,1]
    a=local[tri].astype(np.float16).astype(float)
    bad=np.flatnonzero(np.abs(np.linalg.det(a[:,1:]-a[:,:1]))<1.e-10)
    for index in {mesh.loop_triangles[int(i)].polygon_index for i in bad}:
        face=mesh.polygons[index]
        if m.slots[face.material_index]!="Oak":
            raise ValueError("Collapsed surface outside roof timber")
        sel=slice(face.loop_start,face.loop_start+face.loop_total)
        block=local[sel]
        next_pt=np.roll(block,-1,axis=0)
        edge=np.argmax(np.linalg.norm(block-next_pt,axis=1))
        axis=(block[edge]-next_pt[edge]).astype(float)
        x,y=axis/np.linalg.norm(axis)
        block[:]=(block.astype(float)-block.mean(axis=0))@np.array([[x,-y],[y,x]])
    local[:,1]=1-local[:,1]
    uv[0]=local.ravel()
    print("Narrow batten triangles",len(bad))
    for key,data in zip(("Metres","Ageing","Opening"),uv):
        mesh.uv_layers.new(name=key,do_init=False).data.foreach_set("uv",np.asarray(data,np.float32))
    mesh.uv_layers.active_index=0
    mesh.uv_layers[0].active_render=True
    mesh.color_attributes.new(name="Finish",type="FLOAT_COLOR",domain="CORNER").data.foreach_set("color",np.asarray(tint,np.float32))


def main():
    for f,sha in read(BUILD/"bake.json").items():
        if digest(Path(f))!=sha:
            raise ValueError("Rebake "+f)
    art.lib.reset_scene()
    meta=dict(fields=digest(BUILD/"channels.npz"),walls=digest(SURVEY/"walls.json"))
    (BUILD/"charts.json").write_text(json.dumps(meta,indent=1))
    old=finish.BUILD,finish.SURVEY
    try:
        finish.BUILD,finish.SURVEY=BUILD,SURVEY
        finish.channels()
    finally:
        finish.BUILD,finish.SURVEY=old
    doc=read(BUILD/"plan.json")
    m=assemble(doc)
    mesh=bpy.data.meshes.new(NAME)
    mesh.from_pydata(m.points,[],[f[0] for f in m.faces])
    if mesh.validate():
        raise ValueError("Bad source topology")
    obj=bpy.data.objects.new(NAME,mesh)
    bpy.context.collection.objects.link(obj)
    for tag in m.slots:
        mesh.materials.append(bpy.data.materials.new(tag))
    mesh.polygons.foreach_set("material_index",[f[1] for f in m.faces])
    mesh.attributes.new("SourceFace","INT","FACE").data.foreach_set("value",np.arange(len(m.faces),dtype=np.int32))
    finish.edges(obj)
    mesh=obj.data
    mesh.update()
    texcoords(m,mesh)
    bpy.context.view_layer.update()
    spec=art.export(obj,NAME,dict(building_id=SITE,centroid_map_m=doc["centroid"],polygon_map_m=m.feature["polygon"],
                     source_sha256=doc["source"],openings=m.panes,raw_parts=dict(m.tags),entrances=doc["entries"]))
    bad=proof.check(NAME,spec)
    if bad!=[{},{}]:
        raise ValueError("UV collapse "+str(bad))
    art.lib.reset_scene()
    bpy.ops.import_scene.fbx(filepath=str(BUILD/(NAME+".fbx")),colors_type="LINEAR")
    obj,=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    data=obj.data
    data.calc_loop_triangles()
    np.testing.assert_allclose(list(obj.dimensions),spec["size"],atol=.001,rtol=0)
    assert len(data.loop_triangles)==spec["triangles"] and len(data.uv_layers)==3 and len(data.color_attributes)==1
    assert [mat.name for mat in data.materials]==spec["slots"]
    ids={}
    uv=data.uv_layers[2].data
    for f in data.polygons:
        if data.materials[f.material_index].name!="Glass":
            continue
        code,={int(uv[q].uv.x*256) for q in f.loop_indices}
        if any(abs(1-uv[q].uv.y-m.panes[code]["seed"])>.001 for q in f.loop_indices):
            raise ValueError("Lost room identity")
        ids[code]=ids.get(code,0)+1
    assert ids=={k:p["lights"] for k,p in m.panes.items()}
    paths=[BUILD/(NAME+"."+ext) for ext in ("blend","fbx","json")]
    paths+=[BUILD/name for name in ("Coat.png","Rain.png","bake.json","charts.json")]
    paths+=[HERE/f for f in ("linden_export.py","linden_roof.py","rose_export.py","home_mesh.py","rose_house.py")]
    (BUILD/"checked.json").write_text(json.dumps({**read(BUILD/"bake.json"),**{str(f):digest(f) for f in paths}},indent=1))
    print("PASS",len(ids),"openings",sum(ids.values()),"panes",spec["triangles"],"triangles")


if __name__=="__main__":
    main()
