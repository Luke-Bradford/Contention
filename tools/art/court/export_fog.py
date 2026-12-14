"""Write the metric study meshes and an editable file for every layer."""
import json
import sys
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import block
import build
import fog

class People:
    def __init__(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"pipeline"))
        import assetlib
        self.kit=assetlib.MeshBuilder()

    def objects(self,materials):
        obj=self.kit.finish("Walkers")
        mesh=obj.data
        uv=mesh.uv_layers.new(name="Metres")
        for i,loop in enumerate(mesh.loops):
            x,y,z=mesh.vertices[loop.vertex_index].co
            uv.data[i].uv=(x+.3*y,z)
        yield obj


blockout="blockout" in sys.argv
folder=fog.OUT
folder.mkdir(exist_ok=True,parents=True)
surfaces={k:(None,1,v,.79,0) for k,v in fog.TONE.items()}
if not blockout:
    import fog_detail
    surfaces.update(fog_detail.SURFACES)
block.SURFACES.update(surfaces)
meshes={}
for key in fog.PARTS:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    m=People() if not blockout and key=='column' else build.Model()
    fog.model(m,key,blockout)
    used=set(m.kit.slots) if isinstance(m,People) else {slot for _,_,slots in m.parts.values() for slot in slots}
    materials={k:build.make_material(k) for k in sorted(used)}
    name=("SM_Mass_" if blockout else "SM_Mist_")+key
    spec=build.write_mesh(name,lambda _:None,materials,folder,m)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/(name+".blend")),compress=True)
    meshes[key]=dict(spec,name=name)
slots=set(k for entry in meshes.values() for k in entry["slots"])
(folder/"study.json").write_text(json.dumps(dict(blockout=blockout,assets=meshes,
                    surfaces={k:surfaces[k] for k in sorted(slots)}),indent=1))
print("Fog street exported",len(meshes),flush=True)
