"""Assemble a linked low cottage from the ground floor and loft of the Bank gable."""
import json,sys
from pathlib import Path
import bmesh,bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from rose_row import indexed,read,digest,SURVEY
from rose_terrace import NAME
from eaves_check import WORK,OUT,DROP,OPENINGS,cottage,sources,row
from bank_readback import tree,joined


def low_mesh(mesh,origin,labels):
    # Clip across two uninterrupted bands of render. No window crosses the cut.
    # Preserve original loop UVs and normals, including the sloping tiled verge.
    bm=bmesh.new()
    bm.from_mesh(mesh)
    ids=bm.faces.layers.int["SourceFace"]
    def wing(tag):
        parts=tag.split("/")
        return parts[2]=="1" if parts[1]=="roof" else int(parts[1])>=4
    bmesh.ops.delete(bm,geom=[p for p in bm.faces if wing(labels[p[ids]])],context="FACES")
    drains={v for p in bm.faces if labels[p[ids]].endswith("/gutter") for v in p.verts}
    # Keep the pipe and its collars. Shorten the long uninterrupted vertical run.
    for v in drains:
        z=v.co.z+origin.z
        if z>4.5:
            v.co.z-=DROP
        elif z>1:
            v.co.z-=1.125 if z<3.5 else 1.806
    sill=3.135
    for height in (sill,sill+DROP):
        geom=[*bm.faces,*bm.edges,*bm.verts]
        # Pipe runs have already been re-fitted. Process only masonry and the
        # discarded upper storey. None of the new roof pieces are below this cut.
        geom=[g for g in geom if not (g in drains if isinstance(g,bmesh.types.BMVert)
                                      else any(v in drains for v in g.verts))]
        bmesh.ops.bisect_plane(bm,geom=geom,plane_co=(0,0,height-origin.z),
                               plane_no=(0,0,1),dist=1e-6)
    remove=[p for p in bm.faces if not any(v in drains for v in p.verts)
            and sill < p.calc_center_median().z+origin.z < sill+DROP]
    bmesh.ops.delete(bm,geom=remove,context="FACES")
    for v in bm.verts:
        if v not in drains and v.co.z+origin.z>sill+DROP-.0001:
            v.co.z-=DROP
    roof=bpy.data.meshes.new("Low cottage")
    for mat in mesh.materials:
        roof.materials.append(mat)
    bm.normal_update()
    bm.to_mesh(roof)
    bm.free()
    roof.update()
    if roof.validate() or len(roof.uv_layers)!=3:
        raise ValueError("Check the cottage cut")
    return roof


def build(labels):
    path=WORK/"Bank.blend"
    if digest(path)!=read(WORK/"scene.json")["inputs"][str(path)]:
        raise ValueError("The street has changed")
    bpy.ops.wm.open_mainfile(filepath=str(path))
    group=bpy.data.collections["Bank Mixed"]
    group.hide_render=group.hide_viewport=False
    bpy.data.collections["Bank Cycle"].hide_render=True
    origin=bpy.data.objects[NAME].location
    mesh=low_mesh(bpy.data.meshes["Bank_Shell"],origin,labels)
    for lot in row():
        if not cottage(lot.no):
            continue
        prefix=f"Bank Mixed {lot.no} "
        if lot.house.trained_vine:
            raise ValueError("Vines need a shorter trellis")
        for ob in list(group.objects):
            if ob.name.startswith(prefix):
                label=ob.name[len(prefix):].split(".")[0]
                if label=="main":
                    mats=[s.material for s in ob.material_slots]
                    ob.data=mesh
                    for s,m in zip(ob.material_slots,mats,strict=True):
                        s.link="OBJECT"
                        s.material=m
                elif label in ("high","other","screen"):
                    # These are the north elevation's two window boxes and
                    # shutters. All three belong to the missing upper storey.
                    group.objects.unlink(ob)
                elif label in ("leaves","box"):
                    if min(v.co.z for v in ob.data.vertices)+ob.location.z>3.:
                        group.objects.unlink(ob)
                elif label in ("hatch","stack"):
                    ob.location.z-=DROP
                elif label!="awning":
                    raise ValueError(ob.name)
            elif ob.name==f"{lot.no} trim":
                ob.location.z-=DROP
    bpy.context.view_layer.update()
    OUT.mkdir(exist_ok=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"Eaves.blend"),compress=True,relative_remap=True)


def verify(labels):
    path=OUT/"Eaves.blend"
    bpy.ops.wm.open_mainfile(filepath=str(path))
    origin=bpy.data.objects[NAME].location
    group=bpy.data.collections["Bank Mixed"]
    low=bpy.data.meshes["Low cottage"]
    retained={labels[i.value] for i in low.attributes["SourceFace"].data}
    panes={int(label.split("/")[-1]) for label in retained if "/glass/" in label}
    if panes!=OPENINGS:
        raise ValueError(panes)
    shell=tree(group.objects[f"Bank Mixed {next(l.no for l in row() if cottage(l.no))} main"],origin)
    short=[]
    for lot in row():
        prefix=f"Bank Mixed {lot.no} "
        m=group.objects[prefix+"main"]
        if (m.data==low)!=cottage(lot.no) or (m.location-origin-Vector(lot.position)).length>.0001:
            raise ValueError(prefix)
        if not cottage(lot.no):
            continue
        short.append(lot.no)
        shift=Vector(lot.position)
        for ob in group.objects:
            if not ob.name.startswith(prefix):
                continue
            label=ob.name[len(prefix):].split(".")[0]
            if label in ("high","other","screen"):
                raise ValueError("Orphaned upper fitting "+ob.name)
            if label in ("leaves","box"):
                if max(v.co.z for v in ob.data.vertices)+ob.location.z>3.:
                    raise ValueError("Check ground fitting "+ob.name)
                if not tree(ob,ob.location-shift).overlap(shell):
                    raise ValueError("Detached fitting "+ob.name)
        stack=group.objects[prefix+"stack"]
        if not tree(stack,stack.location-shift).overlap(shell):
            raise ValueError("Detached chimney")
        if lot.boarded or lot.dormer_x:
            trim=group.objects[f"{lot.no} trim"]
            if (trim.location-shift+Vector((0,0,DROP))).length>.0001:
                raise ValueError(trim.name)
            # Test in local coordinates with the roof returned to its original height.
            joined(tree(m,origin+Vector((0.,0.,DROP))),trim)
    if len(short)!=4 or len({group.objects[f"Bank Mixed {x.no} main"].material_slots[0].material.name for x in row()})!=9:
        raise ValueError("Check count or material reuse")
    checks=dict(inputs=sources(),scene=digest(path),short=short,openings=sorted(panes))
    (OUT/"checks.json").write_text(json.dumps(checks,indent=1))
    print("Reopened cottages",short,sorted(panes),flush=True)


def render(poses,draft):
    sc=bpy.context.scene
    sc.cycles.device="CPU"
    sc.render.use_persistent_data=True
    sc.render.resolution_percentage=50 if draft else 100
    for pose in poses:
        ref=read(WORK/(pose+"_Mixed.json"))
        cam=sc.camera
        cam.location=ref["eye"]
        cam.rotation_euler=(Vector(ref["target"])-Vector(ref["eye"])).to_track_quat("-Z","Y").to_euler()
        cam.data.lens=ref["lens"]
        sc.cycles.samples=3 if draft else ref["samples"]
        sc.cycles.seed=ref["seed"]
        path=OUT/(pose+("_draft" if draft else "")+".png")
        sc.render.filepath=str(path)
        bpy.context.view_layer.update()
        bpy.ops.render.render(write_still=True)
        if not draft:
            rec=dict(eye=list(cam.location),target=ref["target"],lens=cam.data.lens,
                     samples=sc.cycles.samples,seed=sc.cycles.seed,frame=digest(path),
                     checks=digest(OUT/"checks.json"))
            if (Vector(rec["eye"])-Vector(ref["eye"])).length>.00001:
                raise ValueError("Camera moved")
            rec["eye"]=ref["eye"]
            path.with_suffix(".json").write_text(json.dumps(rec,indent=1))


if __name__=="__main__":
    args=sys.argv[sys.argv.index("--")+1:]
    tags=indexed(read(SURVEY/"walls.json")).labels
    if "resume" not in args:
        build(tags)
    verify(tags)
    render([k for k in ("Row","Approach","Gate") if k in args],"draft" in args)
