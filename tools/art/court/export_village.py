"""Export checked, original-pivot north wall components. Run with Blender."""
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import build
from village_source import OUT,ID,glb,kit,load
from village_fronts import FRONTS,fixtures
from village_parts import variants
from village_sections import STATES
from model import Mesh
from variation import seed


def combine(*pieces):
    result=Mesh(pieces[0].survey,0)
    for p in pieces:
        result.faces.extend(p.faces)
    return result


def code(f):
    if f.material!=kit.GLASS:
        return 0
    if f.part=="glass/remnant":
        return 33
    tag,wall,opening,_=f.part.split("/")
    assert tag=="opening"
    return int(wall)*16+int(opening)+1


def returns(verts,idx,uv,slot):
    """Fix collapsed UVs on faces edge-on to the original projection."""
    xyz=verts[idx,:3].reshape(-1,3,3).astype(float)
    uv=uv.reshape(-1,3,2)
    edge1=uv[:,1]-uv[:,0]
    edge2=uv[:,2]-uv[:,0]
    det=np.abs(edge1[:,0]*edge2[:,1]-edge1[:,1]*edge2[:,0])
    normal=np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])
    axes=np.argmax(np.abs(normal),axis=1)
    repair=det<np.maximum(1.e-9,.004*np.linalg.norm(normal,axis=1))
    for axis,coords in enumerate(((1,2),(0,2),(0,1))):
        mask=repair & (axes==axis)
        patch=xyz[mask][:,:,coords]/kit.SETS[slot][:2]
        patch[:,:,1]*=-1
        # Keep the same texture phase while protecting small bevels at half precision.
        uv[mask]=patch-np.floor(patch[:,:1])
    return int(repair.sum())


def prepare(key,m,record,colour):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    name="SM_Brodek_"+key
    slots=[]
    vertices=[]
    triangles=[]
    labels=[]
    uv0,uv1,uv2,tint=[],[],[],[]
    ids=set()
    repaired=0
    primitives=list(glb.primitives(m))
    if key=="Breach":
        # UE retains existing slot indices across reimports. Append the new
        # sheet metal hardware after the five original materials.
        primitives.sort(key=lambda group:group[0]==kit.SHEET)
    for slot,verts,idx in primitives:
        labels.extend([len(slots)]*(len(idx)//3))
        slots.append(slot)
        triangles.extend((idx.reshape(-1,3)+len(vertices)).tolist())
        vertices.extend(verts[:,:3].tolist())
        for channel,offset in ((uv0,6),(uv1,8)):
            pairs=verts[idx,offset:offset+2].copy()
            if offset==6:
                repaired+=returns(verts,idx,pairs,slot)
            pairs[:,1]=1-pairs[:,1]
            channel.extend(pairs.ravel().tolist())
        rgba=np.ones((len(idx),4),np.float32)
        rgba[:,:3]=verts[idx,10:13]
        tint.extend(rgba.ravel().tolist())
        for f in m.faces:
            if f.material!=slot:
                continue
            opening=code(f)
            if opening:
                ids.add(opening)
            uv2.extend([((opening+.5)/256 if opening else 0),seed(ID,str(opening))%4096/4096]*3)
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],triangles)
    if mesh.validate():
        raise ValueError("Geometry repair required for "+name)
    for slot in slots:
        mesh.materials.append(bpy.data.materials.new(slot))
    mesh.polygons.foreach_set("material_index",labels)
    for label,values in (("Metres",uv0),("Ageing",uv1),("Opening",uv2)):
        mesh.uv_layers.new(name=label).data.foreach_set("uv",values)
    attr=mesh.color_attributes.new(name="Finish",type="FLOAT_COLOR",domain="CORNER")
    attr.data.foreach_set("color",tint)
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    bpy.context.view_layer.update()
    assert len(mesh.loop_triangles)==len(m.faces)
    assert min(t.area for t in mesh.loop_triangles)>1.e-10
    spec=dict(name=name,units="metres",front="-Y",bounds=[list(obj.bound_box[j]) for j in (0,6)],
              size=list(obj.dimensions),pivot_m=list(obj.location),slots=slots,revision=1,
              building_id=ID,triangles=len(triangles),openings=sorted(ids),opening_uv=2,weather_uv=1,
              vertex_encoding=colour,uv_returns=repaired,source_sha256=record["source_sha256"],
              material_folder="/Game/Environment/Buildings/Materials",material_prefix="MI_B_"+ID+"_")
    if key=="Shell" or key in STATES or key=="Srgb":
        spec["polygon_map_m"]=record["footprint_map_m"]
        spec["centroid_map_m"]=record["centroid_map_m"]
    return obj,spec


def save(key,m,record,colour):
    obj,spec=prepare(key,m,record,colour)
    name=obj.name
    bpy.ops.export_scene.fbx(filepath=str(OUT/(name+".fbx")),use_selection=True,
                mesh_smooth_type="FACE",axis_forward="-Y",axis_up="Z",apply_scale_options="FBX_SCALE_NONE",
                path_mode="STRIP",embed_textures=False,bake_anim=False,colors_type=colour)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+".blend")),compress=True)
    (OUT/(name+".json")).write_text(json.dumps(spec,indent=1))
    print(key,spec["triangles"],"tris",len(spec["openings"]),"openings",spec["size"],flush=True)
    return spec


def garden(centre):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    m=build.Model()
    m.group="Yard"
    m.box("Grass",-145,-120,-.4,145,130,-.021)
    m.box("Earth",-11.4,-4.4,-.087,10.12,5.13,-.013)
    x,y=centre
    def road(t):
        return 510+(t+y-300)/106-x
    m.solid("Road",[(road(t)+dx,t,-.003) for dx,t in ((-3,-125),(3,-125),(3,135),(-3,135))],.072)
    for level in (465,491,561):
        m.box("Paving",498-x,level-y-.926,-.065,road(level-y)-2.99,level-y+.924,-.004)
    for level in (470,497,560):
        m.box("Paving",road(level-y)+2.99,level-y-.97,-.073,526-x,level-y+.97,-.006)
    # Stone pads and a narrow soil margin at the steps on the east gable.
    for j in range(5):
        m.box("Earth",9.941+j*.731,-1.34,-.022,10.654+j*.731,.024,.007)
    m.box("Paving",-17.7,2.34,-.032,-2.74,4.43,-.005)
    slots=["Grass","Earth","Paving","Road"]
    mats={k:bpy.data.materials.new(k) for k in slots}
    name="SM_Brodek_Yard"
    spec=build.write_mesh(name,lambda m:None,mats,OUT,m)
    spec.update(name=name,material_folder="/Game/Bench/Court/Proof",material_prefix="M_Court_")
    (OUT/(name+".json")).write_text(json.dumps(spec,indent=1))
    return spec


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    base,parts,record=variants()
    spec={}
    for name,m in parts.items():
        spec[name]=save(name,m,record,"LINEAR")
    for state,(a,b) in STATES.items():
        m=combine(parts["Shell"],parts[a],parts[b])
        spec[state]=save(state,m,record,"LINEAR")
    spec["Srgb"]=save("Srgb",combine(parts["Shell"],parts["Pier"],parts["Casement"]),record,"SRGB")
    building,_,_=load()
    for key,plan in FRONTS.items():
        m=fixtures(base,building.ranges[0].walls[2],plan)
        spec[key]=save(key,m,record,"LINEAR")
    spec["Yard"]=garden(record["centroid_map_m"])
    (OUT/"parts.json").write_text(json.dumps(dict(source=record,components=spec,variants=STATES,fronts=FRONTS),indent=1))


if __name__=="__main__":
    main()
