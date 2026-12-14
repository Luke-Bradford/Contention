"""Dress only ADC 0 in the private trial. Keep the original skeleton, face and animation set."""
from pathlib import Path
import json,sys
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/"unreal")]
from kit_project import COPY,WORK,BUILD,ASSET,NAME,DEST,digest,independent
from town_edge_surfaces import G,finish

LIB=u.EditorAssetLibrary
MEL=u.MaterialEditingLibrary
TOOLS=u.AssetToolsHelpers.get_asset_tools()
SKELETAL=u.new_object(u.SkeletalMeshEditorSubsystem)
TARGET="/Game/"+DEST.removeprefix("Content/")
FOLDER="/Game/Units/Soldiers"
MODEL=FOLDER+"/"+NAME


def load(key):
    obj=u.load_asset(key)
    if obj is None:
        raise ValueError(key)
    return obj


def fabric():
    key="M_ADCWornCloth"
    if LIB.does_asset_exist(TARGET+"/"+key):
        mat=load(TARGET+"/"+key)
        MEL.delete_all_material_expressions(mat)
    else:
        mat=TOOLS.create_asset(key,TARGET,u.Material,u.MaterialFactoryNew())
    mat.set_editor_property("used_with_skeletal_mesh",True)
    g=G(mat)
    uv=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=0),""
    wear=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=1),""
    shade=g.mask(wear,"r")
    wet=g.sat(g.mul(g.add(g.mask(wear,"g"),-.5),2.63))
    def texture(name,kind):
        return g.tex(name,kind,load("/Game/Units/Textures/T_SoldierKit_adc_"+name),uv)
    def put(data,prop):
        if not MEL.connect_material_property(*data,prop):
            raise ValueError(prop)
    sampler=u.MaterialSamplerType
    c=texture("BaseColor",sampler.SAMPLERTYPE_COLOR)
    n=texture("Normal",sampler.SAMPLERTYPE_NORMAL)
    orm=texture("ORM",sampler.SAMPLERTYPE_MASKS)
    mp=u.MaterialProperty
    # Keep the existing 2x gain where the wear channel is neutral.
    base=g.mul((c,"RGB"),g.mul(shade,4.))
    mud=g.mul((c,"RGB"),g.vec("Soil",(.791,.626,.49,1)))
    put(g.lerp(base,mud,g.mul(wet,.59)),mp.MP_BASE_COLOR)
    put((n,"RGB"),mp.MP_NORMAL)
    put(g.lerp((orm,"G"),g.const(.52),wet),mp.MP_ROUGHNESS)
    put(g.mul((orm,"R"),g.sat(g.add(.45,g.mul(shade,1.1)))),mp.MP_AMBIENT_OCCLUSION)
    put((orm,"B"),mp.MP_METALLIC)
    finish(mat)
    return mat


def inspect(mesh):
    mats={str(s.get_editor_property("material_slot_name")):s.get_editor_property("material_interface").get_path_name()
          for s in mesh.get_editor_property("materials")}
    return dict(mesh=mesh.get_path_name(),skeleton=mesh.get_editor_property("skeleton").get_path_name(),
          physics=mesh.get_editor_property("physics_asset").get_path_name(),
          lods=SKELETAL.get_lod_count(mesh),slots=mats)


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=COPY:
        raise ValueError("Use the isolated clothing trial")
    independent(COPY/DEST,COPY)
    package=independent(COPY/ASSET,COPY)
    inputs=json.loads((BUILD/"readback.json").read_bytes())["inputs"]
    for path,sha in inputs.items():
        if digest(Path(path))!=sha:
            raise ValueError("Repeat the readback "+path)
    lods=json.loads((BUILD/"kit.json").read_bytes())["lods"]
    before=inspect(load(MODEL))
    if set(before["slots"])!={"Kit","Face"} or before["lods"]!=3:
        raise ValueError(before)
    if not (WORK/"original.json").exists():
        (WORK/"original.json").write_text(json.dumps(before,indent=1))
    original=json.loads((WORK/"original.json").read_bytes())
    wanted={"Face":load(original["slots"]["Face"]),"Kit":fabric()}
    task=u.AssetImportTask()
    task.filename=str(BUILD/lods[0]["fbx"])
    task.destination_path=FOLDER
    task.destination_name=NAME
    task.automated=True
    task.replace_existing=True
    task.save=False
    TOOLS.import_asset_tasks([task])
    if not any(obj.get_path_name()==MODEL+"."+NAME for obj in task.get_objects()):
        raise ValueError("The intended mesh was not reimported")
    mesh=load(MODEL)
    for i in (1,2):
        if SKELETAL.import_lod(mesh,i,str(BUILD/lods[i]["fbx"]))!=i:
            raise ValueError("Failed clothing LOD "+str(i))
    slots=[]
    for s in mesh.get_editor_property("materials"):
        name=s.get_editor_property("material_slot_name")
        slots.append(u.SkeletalMaterial(material_interface=wanted[str(name)],material_slot_name=name))
    mesh.set_editor_property("materials",slots)
    after=inspect(mesh)
    if after!=dict(original,slots={name:mat.get_path_name() for name,mat in wanted.items()}):
        raise ValueError("Character binding changed "+str(after))
    if not LIB.save_loaded_asset(mesh,False):
        raise RuntimeError(NAME)
    report=WORK/"bindings.json"
    report.write_text(json.dumps(after,indent=1))
    for path in [package,report,WORK/"original.json",BUILD/"readback.json",HERE/"import_kit.py",
                 *(COPY/DEST).glob("*.uasset")]:
        inputs[str(path)]=digest(path)
    (WORK/"sources.json").write_text(json.dumps(inputs,indent=1))
    u.log("Imported ADC field kit")


main()
