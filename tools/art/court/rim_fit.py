"""Import the display mesh in isolation. Preserve poses, cab finishes and luggage."""
from pathlib import Path
import sys,json
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/"unreal")]
from rim_project import WORK,base,CAB,PAINT,BUILD,MODES,OUT,LEVEL,read,digest,independent

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
home=TRIAL.parent
mode=home.name
if mode not in ("Control","Tyre","Stock") or TRIAL!=WORK/mode/"Trial":
    raise ValueError("Expected private parked vehicles")
LIB=u.EditorAssetLibrary
TOOLS=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
PATH="/Game/"+CAB[8:-7]


def inspect(body):
    if body.get_num_lods()!=3:
        raise ValueError("Distance levels")
    return dict(materials=[p.material_interface.get_path_name() for p in body.static_materials],
                slots=[str(p.material_slot_name) for p in body.static_materials],
                levels=[dict(tris=body.get_num_triangles(i),uv=TOOLS.get_num_uv_channels(body,i),
                             sections=body.get_num_sections(i),
                             order=[TOOLS.get_lod_material_slot(body,i,j) for j in range(3)]) for i in range(3)])


def main():
    files=[HERE/"rim_fit.py",base(mode).parent/"model.json",TRIAL/LEVEL,home/"runtime.json"]
    def record(state):
        outputs=[independent(TRIAL/CAB,TRIAL),independent(TRIAL/PAINT,TRIAL),*(TRIAL/OUT).rglob("*.uasset")]
        data=dict(mode=mode,state=state,model=info,
                  inputs={str(p):digest(p) for p in files},
                  files={p.relative_to(TRIAL).as_posix():digest(p) for p in outputs})
        independent(home/"model.json",home).write_text(json.dumps(data,indent=1))
    body=u.load_asset(PATH)
    master=read(WORK/mode/"copy.json")
    if digest(TRIAL/LEVEL)!=master[LEVEL][0]:
        raise ValueError("Scene changed")
    info=inspect(body)
    slots=["ltv_vehicle","Interior","Glazing"]
    if info["slots"]!=slots:
        raise ValueError(info)
    counts=[40492,18004,4744] if mode=="Stock" else [47144,19712,5224]
    if mode=="Tyre":
        from rim_material import surface
        files.extend([HERE/p for p in ("rim_material.py","rim.ush","import_court.py")])
        files.append(BUILD/"wheels.json")
        plan=read(files[-1])
        for p,sha in plan["files"].items():
            if digest(Path(p))!=sha:
                raise ValueError(p)
            files.append(Path(p))
        counts=[e["triangles"] for e in plan["models"]]
        original=[body.get_material(i) for i in range(3)]
        surface()
        try:
            for i,r in enumerate(plan["models"]):
                if TOOLS.import_lod(body,i,str(BUILD/r["fbx"]))!=i:
                    raise ValueError("Level "+str(i))
                settings=TOOLS.get_lod_build_settings(body,i)
                settings.set_editor_property("generate_lightmap_u_vs",False)
                settings.set_editor_property("use_full_precision_u_vs",True)
                TOOLS.set_lod_build_settings(body,i,settings)
            for i,m in enumerate(original):
                body.set_material(i,m)
            if not LIB.save_loaded_asset(body,False):
                raise ValueError(PATH)
            info=inspect(body)
            if info["materials"]!=[m.get_path_name() for m in original]:
                raise ValueError("Changed slots")
        except Exception:
            record("incomplete")
            raise
    if info["slots"]!=slots or info["levels"]!=[dict(tris=n,uv=5,sections=3,order=[0,1,2]) for n in counts]:
        record("incomplete")
        raise ValueError(info)
    record("saved")
    u.log("Verified private Rim "+mode)


main()
