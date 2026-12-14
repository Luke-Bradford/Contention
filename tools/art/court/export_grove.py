"""Generate the pine assets in background Blender with continuous bark normals."""
import json
from pathlib import Path
import sys
import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from field_mesh import export,lib
from field_readback import check
from grove_project import BUILD,MODELS,WORK,digest
from pine_growth import Pine


def model(key,i,stock):
    lib.reset_scene()
    p=Pine(i,stock["max_cm"][2]*.01,stock["min_cm"][2]*.01)
    obj=bpy.data.objects.new(key,bpy.data.meshes.new(key))
    bpy.context.collection.objects.link(obj)
    mesh=obj.data
    mesh.from_pydata(p.vertices.tolist(),[],p.faces)
    if mesh.validate():
        raise ValueError(key)
    for name in ("Bole","Needles"):
        mesh.materials.append(bpy.data.materials.new(name))
    mesh.polygons.foreach_set("material_index",p.indices)
    mesh.polygons.foreach_set("use_smooth",np.ones(len(p.faces),np.bool_))
    mesh.normals_split_custom_set(np.asarray(p.normals).tolist())
    mesh.uv_layers.new(name="Growth",do_init=False).data.foreach_set("uv",np.asarray(p.uv,np.float32).ravel())
    rgba=np.column_stack([p.colors,p.bend_weight()]).astype(np.float32)
    mesh.color_attributes.new(name="Finish",type="FLOAT_COLOR",domain="CORNER").data.foreach_set("color",rgba.ravel())
    mesh.update()
    bpy.context.view_layer.update()
    spec=export(obj,key,dict(shape=("broad","upright","forked")[i],stock=stock["sha"],
               parts=p.parts,branches=len(p.boughs),sprays=p.sprays))
    if spec["triangles"]!=sum(p.parts.values()):
        raise RuntimeError("Export counts")
    qa=check(key,spec)
    saved=bpy.data.objects[key].data.color_attributes["Finish"].data
    out=np.empty(4*len(saved),np.float32)
    saved.foreach_get("color",out)
    np.testing.assert_allclose(out.reshape(-1,4)[:,3],p.bend_weight(),atol=.0001,rtol=0)
    if qa!=[{},{}]:
        raise ValueError(qa)
    return dict(fbx=digest(BUILD/(key+".fbx")),record=digest(BUILD/(key+".json")),readback=qa)


def main():
    info=json.loads((WORK/"stock.json").read_bytes())
    records={k:model(k,i,info[k]) for i,k in enumerate(MODELS)}
    (BUILD/"grove.json").write_text(json.dumps(records,indent=1))


if __name__=="__main__":
    main()
