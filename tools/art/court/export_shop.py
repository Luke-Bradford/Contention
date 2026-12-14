"""Blender source, FBX, light occlusion, metric UVs and opening identities."""
import json
from pathlib import Path
import sys
import bpy
import bmesh
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from field_mesh import lib,export
from field_readback import check
from shop_plan import PIVOT,KEY,WALLS,weather_uv,GRADE
from shop_roof import assemble
from shop_project import NAME,BUILD,digest

REPEAT=dict(Render=2.66,Brick=1.2,Cement=1.604,Metal=1.724,Felt=2.21,
            Wood=1.526,Paint=1.26,Glass=1.141,Cloth=1.07)
SKIP=("Glass","Cloth","Paint","Wood","Brick","Metal")


def bevel_trim(obj):
    # Keep the planar joins between wall sections flush. Roll over exposed
    # edges on the coping, steps, counter and window frames before the bake.
    mesh=obj.data
    bm=bmesh.new()
    bm.from_mesh(mesh)
    weight=bm.edges.layers.float.new("bevel_weight_edge")
    for edge in bm.edges:
        if len(edge.link_faces)!=2 or edge.calc_face_angle()<.61:
            continue
        name=mesh.materials[edge.link_faces[0].material_index].name
        if name not in ("Cement","Enamel","Wood","Sheet"):
            continue
        if min(e.calc_length() for v in edge.verts for e in v.link_edges)>.037:
            edge[weight]=1.
    bm.to_mesh(mesh)
    bm.free()
    lib.select_only(obj)
    mod=obj.modifiers.new("Joinery","BEVEL")
    mod.limit_method="WEIGHT"
    # 14 m cornices need a wider radius so the long thin triangles still
    # have a measurable corner angle in the tangent generator.
    mod.width=.012
    mod.segments=2
    bpy.ops.object.modifier_apply(modifier=mod.name)


def build():
    lib.reset_scene()
    m=assemble()
    mesh=bpy.data.meshes.new(NAME)
    mesh.from_pydata([(x-PIVOT[0],y-PIVOT[1],z) for x,y,z in m.points],[],[r[0] for r in m.faces])
    if mesh.validate():
        raise ValueError("Invalid shop topology")
    obj=bpy.data.objects.new(NAME,mesh)
    bpy.context.collection.objects.link(obj)
    for tag in m.slots:
        mesh.materials.append(bpy.data.materials.new(tag))
    mesh.polygons.foreach_set("material_index",[r[1] for r in m.faces])
    for title,ids in (("elevation",[list(WALLS).index(r[3])+1 if r[3] else 0 for r in m.faces]),
                      ("pane",[r[4] for r in m.faces])):
        mesh.attributes.new(title,"INT","FACE").data.foreach_set("value",ids)
    mesh.attributes.new("pigment","FLOAT_VECTOR","FACE").data.foreach_set("vector",
                 np.array([r[2] for r in m.faces],np.float32).ravel())
    bpy.context.view_layer.update()
    lib.unwrap_mask_uv(obj,skip_layers=(*SKIP,"Sheet","Letter","Enamel"))
    bevel_trim(obj)
    mesh=obj.data
    print("Prepared shop bake",len(mesh.polygons),flush=True)
    lib.bake_masks(obj,BUILD/"shop_cavity.png",size=2048,samples=9)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    cavity=np.empty(len(mesh.loops)*2,np.float32)
    mesh.uv_layers[0].data.foreach_get("uv",cavity)
    uv=[]
    age=[]
    openings=[]
    colours=[]
    labels=[]
    reduced={"Enamel":"Paint","Letter":"Paint","Sheet":"Metal"}
    for poly in mesh.polygons:
        i=poly.index
        index=mesh.attributes["elevation"].data[i].value
        wall=list(WALLS)[index-1] if index else None
        code=mesh.attributes["pane"].data[i].value
        col=mesh.attributes["pigment"].data[i].vector
        src=mesh.materials[poly.material_index].name
        tag=reduced.get(src,src)
        labels.append(tag)
        major=max(range(3),key=lambda k:abs(poly.normal[k]))
        a,b=((1,2),(0,2),(0,1))[major]
        pts=[mesh.vertices[v].co for v in poly.vertices]
        run=REPEAT[tag]
        dx,dy=round(pts[0][a]/run),round(pts[0][b]/run)
        for p in pts:
            uv.extend((p[a]/run-dx,p[b]/run-dy))
            u,v=weather_uv((p.x+PIVOT[0],p.y+PIVOT[1],p.z),wall)
            age.extend((u,1-v))
            openings.extend(((code+.5)/256,1-(code*.4219%1)))
            colours.extend((*col,{"Letter":.98,"Enamel":.64,"Sheet":.86}.get(src,.21)))
    slots=list(dict.fromkeys(labels))
    mesh.materials.clear()
    for label in slots:
        mesh.materials.append(bpy.data.materials.get(label) or bpy.data.materials.new(label))
    mesh.polygons.foreach_set("material_index",[slots.index(s) for s in labels])
    for tag in ("elevation","pigment","pane"):
        mesh.attributes.remove(mesh.attributes[tag])
    mesh.uv_layers[0].name="Metres"
    mesh.uv_layers[0].data.foreach_set("uv",np.array(uv,np.float32))
    for title,values in (("Weather",age),("Opening",openings),("Cavity",cavity)):
        mesh.uv_layers.new(name=title,do_init=False).data.foreach_set("uv",np.asarray(values,np.float32))
    mesh.uv_layers.active_index=0
    mesh.uv_layers[0].active_render=True
    mesh.color_attributes.new(name="Finish",domain="CORNER",type="FLOAT_COLOR").data.foreach_set(
        "color",np.asarray(colours,np.float32))
    # Apply the placement offset after unwrapping so texture coordinates
    # remain tied to the surveyed surfaces. Leave the footing underground.
    for v in mesh.vertices:
        if v.co.z>-.074:
            v.co.z+=GRADE
    mesh.update()
    bpy.context.view_layer.update()
    return export(obj,NAME,dict(building_id=KEY,ground_m=GRADE,centroid_map_m=m.plan.describe()["pivot"],
           polygon_map_m=m.plan.data["polygon"],openings=m.pane_ids,linen=m.details,
           plan=m.plan.describe(),before_bevel=dict(m.tags)))


def review():
    record=json.loads((BUILD/(NAME+".json")).read_bytes())
    bad=check(NAME,record)
    assert bad==[{},{}],bad
    mesh=bpy.data.objects[NAME].data
    mesh.calc_tangents(uvmap="Metres")
    assert min(l.bitangent.length for l in mesh.loops)>.98
    assert [uv.name for uv in mesh.uv_layers]==["Metres","Weather","Opening","Cavity"]
    assert 38000<record["triangles"]<150000
    ids=set()
    for poly in mesh.polygons:
        codes={int(mesh.uv_layers[2].data[i].uv.x*256) for i in poly.loop_indices}
        assert len(codes)==1
        code=codes.pop()
        assert bool(code)==(mesh.materials[poly.material_index].name=="Glass")
        if code:
            ids.add(str(code))
    assert ids==set(record["openings"])
    files={p:digest(BUILD/p) for p in [NAME+ext for ext in (".fbx",".json",".blend")]+["shop_cavity.png"]}
    (BUILD/"shop.json").write_text(json.dumps(files,indent=1))
    print("PASS shop",len(ids),"openings",record["triangles"],record["slots"])


if __name__=="__main__":
    if "--readback" not in sys.argv:
        build()
    review()
