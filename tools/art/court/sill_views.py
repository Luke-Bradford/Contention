"""Replace just the tagged planter faces on the checked Rose house for the studio test."""
import sys,json
from math import atan2
from pathlib import Path
import bpy,bmesh
import numpy as np
from mathutils import Vector
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from rose_row import indexed
from rose_project import BUILD,NAME,SURVEY,WORK,read,digest
from rose_render import scene_setup,SHOTS,SKY
from sill_form import PLACES,build
from lane_views import surface,SCANS

OUT=WORK/"Sills"
VIEWS={k:SHOTS[k] for k in ("Lane","Sills","Door")}
VIEWS.update(Ivy=((5.414,10.039,4.486),(4.491,8.161,3.871),42),
             Grass=((.913,9.803,4.498),(1.691,8.128,4.103),45),
             Pots=((-1.718,7.524,1.649),(-.073,6.689,1.11),48))


def plant(sc,record,matlib,hashes,code):
    w=record.panes[code]
    record.begin(w["wall"],"placement")
    loc=record.p(w["x"],w["sill"],0)
    n=record.rows[w["wall"]]["normal"]
    m=build(record.doc["address"],code)
    data=dict(code=code,kind=PLACES[code],anchor=loc,normal=n,triangles=sum(m.tags.values()))
    if not m.faces:
        return data
    mesh=bpy.data.meshes.new("Sill_"+PLACES[code])
    mesh.from_pydata(m.points,[],[f[0] for f in m.faces])
    SCANS.update(Pottery="Concrete034",Glaze="Concrete042A",Timber="Wood099",Metal="Metal064")
    colours=[]
    for name in m.slots:
        if name not in matlib:
            mat=surface(name,hashes)
            bsdf=mat.node_tree.nodes.get("Principled BSDF")
            if name in ("Foliage","Blade"):
                bsdf.inputs["Roughness"].default_value=.686
                tree=mat.node_tree
                thin=tree.nodes.new("ShaderNodeBsdfTranslucent")
                tree.links.new(bsdf.inputs["Base Color"].links[0].from_socket,thin.inputs["Color"])
                mix=tree.nodes.new("ShaderNodeMixShader")
                mix.inputs[0].default_value=.179
                tree.links.new(bsdf.outputs[0],mix.inputs[1])
                tree.links.new(thin.outputs[0],mix.inputs[2])
                tree.links.new(mix.outputs[0],tree.nodes.get("Material Output").inputs["Surface"])
            elif name=="Glaze":
                bsdf.inputs["Roughness"].default_value=.245
            elif name=="Metal":
                # Predominantly oxidised surfaces at this distance.
                bsdf.inputs["Roughness"].default_value=.719
            matlib[name]=mat
        mesh.materials.append(matlib[name])
    for f,source in zip(mesh.polygons,m.faces,strict=True):
        f.material_index=source[1]
        f.use_smooth=m.slots[source[1]] in ("Pottery","Glaze")
        colours.extend([(*source[2],1.)]*f.loop_total)
    mesh.color_attributes.new("Tint","FLOAT_COLOR","CORNER").data.foreach_set("color",np.array(colours,np.float32).ravel())
    mesh.update()
    if any(k in m.slots for k in ("Blade","Glaze","Pottery")):
        bm=bmesh.new()
        bm.from_mesh(mesh)
        smooth={m.slots.index(k) for k in ("Blade","Glaze","Pottery") if k in m.slots}
        verts=[v for v in bm.verts if v.link_faces and all(f.material_index in smooth for f in v.link_faces)]
        bmesh.ops.remove_doubles(bm,verts=verts,dist=.000001)
        for f in bm.faces:
            if f.material_index in smooth:
                f.smooth=True
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
    if mesh.validate():
        raise ValueError("Check the planted mesh")
    obj=bpy.data.objects.new(mesh.name,mesh)
    obj.location=loc
    obj.rotation_euler.z=atan2(-n[0],n[1])
    sc.collection.objects.link(obj)
    return data


def set_up():
    for path,sha in read(BUILD/"checked.json").items():
        if digest(Path(path))!=sha:
            raise ValueError("Changed Rose input "+path)
    sc=scene_setup()
    obj=bpy.data.objects[NAME]
    record=indexed(read(SURVEY/"walls.json"))
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    source=bm.faces.layers.int["SourceFace"]
    old=[f for f in bm.faces if "/box/" in record.labels[f[source]]]
    labels={record.labels[f[source]] for f in old}
    if labels!={"N/2/box/6","N/2/box/7","W/3/box/1","W/3/box/2"}:
        raise ValueError("Check the four pot locations")
    bmesh.ops.delete(bm,geom=old,context="FACES")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    if obj.data.validate() or len(obj.data.uv_layers)!=3:
        raise ValueError("Check the fixed house")
    mats={}
    sources={str(HERE/p):digest(HERE/p) for p in ("sill_views.py","sill_form.py","lane_views.py","rose_render.py","rose_row.py","home_mesh.py")}
    choices=[plant(sc,record,mats,sources,k) for k in PLACES]
    return sc,dict(plots=choices,sources=sources,sky=digest(SKY),model=digest(BUILD/"checked.json"))


def main(args):
    OUT.mkdir(parents=True,exist_ok=True)
    sc,report=set_up()
    draft="draft" in args
    if draft:
        sc.render.resolution_percentage=50
        sc.cycles.samples=5
    sc.render.use_persistent_data=True
    if not draft:
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"RoseSills.blend"),compress=True)
        report["scene"]=digest(OUT/"RoseSills.blend")
        (OUT/"set.json").write_text(json.dumps(report,indent=1))
    for k in args:
        if k=="draft":
            continue
        eye,centre,lens=VIEWS[k]
        sc.camera.location=eye
        sc.camera.rotation_euler=(Vector(centre)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
        sc.camera.data.lens=lens
        bpy.context.view_layer.update()
        dest=OUT/(k+("_draft" if draft else "")+".png")
        sc.render.filepath=str(dest)
        bpy.ops.render.render(write_still=True)
        if not draft:
            meta=dict(eye=eye,centre=centre,lens=lens,frame=digest(dest),stage=digest(OUT/"set.json"),
                      samples=sc.cycles.samples)
            dest.with_suffix(".json").write_text(json.dumps(meta,indent=1))
        print("SAVED",k,flush=True)


if __name__=="__main__":
    main(sys.argv[sys.argv.index("--")+1:])
