"""Private Battle art copy only. Place a visual comparison and dress ADC role 0."""
from pathlib import Path
import sys,json
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/"unreal")]
from loads_project import WORK,COPY,ASSET,MAP,DEST,BUILD,NAME,read,digest,independent,MODES
import level_rig as rig
import town_edge_surfaces as surfaces

LIB=u.EditorAssetLibrary
MEL=u.MaterialEditingLibrary
SK=u.new_object(u.SkeletalMeshEditorSubsystem)
TARGET="/Game/"+DEST.removeprefix("Content/")
BASE="/Game/Units/Soldiers/"
MODEL=BASE+NAME


def load(key):
    obj=u.load_asset(key)
    if not obj:
        raise ValueError("Missing "+key)
    return obj


def describe(mesh):
    return dict(mesh=mesh.get_path_name(),lods=SK.get_lod_count(mesh),
        skeleton=mesh.get_editor_property("skeleton").get_path_name(),
        physics=mesh.get_editor_property("physics_asset").get_path_name(),
        slots={str(s.get_editor_property("material_slot_name")):s.get_editor_property("material_interface").get_path_name()
               for s in mesh.get_editor_property("materials")})


def cloth(kind,choice):
    surfaces.TEX=TARGET
    bake=surfaces.import_texture(str(BUILD/(kind+".png")),"T_"+kind+"_Surface","mask")
    # The generic mask importer defaults to uncompressed linear colour.
    # This packed four-channel bake is sampled as Masks in the game material.
    rig.setp(bake,srgb=False,compression_settings=u.TextureCompressionSettings.TC_MASKS,
             compression_no_alpha=False)
    if not LIB.save_loaded_asset(bake,False):
        raise RuntimeError("Could not save the fabric texture")
    key="M_ADC_"+kind
    if LIB.does_asset_exist(TARGET+"/"+key):
        m=load(TARGET+"/"+key)
        MEL.delete_all_material_expressions(m)
    else:
        m=u.AssetToolsHelpers.get_asset_tools().create_asset(key,TARGET,u.Material,u.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh",True)
    g=surfaces.G(m)
    mp=u.MaterialProperty
    sampler=u.MaterialSamplerType
    uv,wear,detail=[(g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=i),"") for i in (0,1,2)]
    shade=g.mask(wear,"r")
    wet=g.sat(g.mul(g.add(g.mask(wear,"g"),-.5),2.63))
    tag=g.mask(detail,"r")
    bag=g.sat(g.mul(tag,56))
    outer=g.sat(g.mul(g.add(tag,-.02),54))
    face=g.sat(g.mul(g.add(tag,-.045),65))
    def texture(name,mode):
        return g.tex(name,mode,load("/Game/Units/Textures/T_SoldierKit_adc_"+name),uv)
    def put(value,prop):
        if not MEL.connect_material_property(*value,prop):
            raise ValueError(prop)
    col=(texture("BaseColor",sampler.SAMPLERTYPE_COLOR),"RGB")
    bump=(texture("Normal",sampler.SAMPLERTYPE_NORMAL),"RGB")
    orm=texture("ORM",sampler.SAMPLERTYPE_MASKS)
    tex=g.tex("Surface",sampler.SAMPLERTYPE_MASKS,bake,detail)
    # UV2 is linear on the unwrapped roll or cover. The smaller pieces
    # occupy fixed tags clear of the shell and retain their normal map.
    detail_normal=g.add(g.mul(g.mask2((tex,"RGB")),2),-1.)
    delta=g.append2(g.mul(detail_normal,g.mul(face,.72)),g.const(0))
    unit=g._unary(u.MaterialExpressionNormalize,g.add(bump,delta))
    occlusion=g.lerp(g.const(1.),(tex,"B"),face)
    rim=g.mul(g.add((tex,"A"),-.5),face)
    tints={"reed":(.46,.66,.60,1),"sand":(1.22,1.1,.98,1),"umber":(.68,.47,.35,1)}
    main=g.vec("Canvas",tints[choice["dye"]])
    top=g.vec("Outer",(.83,.965,1.02,1) if kind=="roll" else (.385,.58,.545,1))
    gain=g.mul(occlusion,g.add(1.,g.mul(rim,.39)))
    colour=g.lerp(col,g.mul(col,g.lerp(main,top,outer)),bag)
    base=g.mul(colour,g.mul(g.mul(shade,4.),gain))
    mud=g.mul(col,g.vec("Soil",(.791,.626,.49,1)))
    put(g.lerp(base,mud,g.mul(wet,.59)),mp.MP_BASE_COLOR)
    put(unit,mp.MP_NORMAL)
    put(g.mul((orm,"R"),g.mul(occlusion,g.sat(g.add(.45,g.mul(shade,1.1))))),mp.MP_AMBIENT_OCCLUSION)
    rough=g.lerp((orm,"G"),g.const(.52),wet)
    put(g.lerp(rough,g.const(.62 if kind=="cover" else .89),g.mul(outer,.63)),mp.MP_ROUGHNESS)
    put((orm,"B"),mp.MP_METALLIC)
    surfaces.finish(m)
    return m


def duplicate(name):
    key=TARGET+"/"+name
    return load(key) if LIB.does_asset_exist(key) else LIB.duplicate_asset(MODEL,key)


def dress(mesh,kind,original,report):
    mat=cloth(kind,report["choices"][kind])
    fbx=[str(BUILD/r["fbx"]) for r in report["meshes"][kind]]
    path=mesh.get_path_name()
    task=u.AssetImportTask()
    task.filename=fbx[0]
    task.destination_path=path.rsplit("/",1)[0]
    task.destination_name=mesh.get_name()
    task.automated=True
    task.replace_existing=True
    task.save=False
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    if not any(o.get_path_name()==path for o in task.get_objects()):
        raise ValueError("Unexpected import "+path)
    mesh=load(path)
    for i in (1,2):
        if SK.import_lod(mesh,i,fbx[i])!=i:
            raise ValueError("Missing LOD")
    wanted={"Face":load(original["slots"]["Face"]),"Kit":mat}
    slots=[]
    for s in mesh.get_editor_property("materials"):
        name=s.get_editor_property("material_slot_name")
        slots.append(u.SkeletalMaterial(material_interface=wanted[str(name)],material_slot_name=name))
    mesh.set_editor_property("materials",slots)
    if describe(mesh)!=dict(original,mesh=path,slots=dict(original["slots"],Kit=mat.get_path_name())):
        raise ValueError(describe(mesh))
    if not LIB.save_loaded_asset(mesh,False):
        raise RuntimeError(path)
    return mesh


def place(mode,models):
    level=u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not level.load_level("/Game/Maps/Battle"):
        raise RuntimeError("Cannot open Battle")
    records=[]
    clip=load(BASE+"Anims_adc_0/A_Walk")
    length=clip.get_play_length()
    # A frozen walking pose from the same clip at three distinct phases for
    # the matched pair. Play all three in place in the third run.
    for i,(name,east,north,yaw,phase) in enumerate([
            ("roll",519.66,502.16,-95,.08),("cover",520.05,501.10,-77,.41),
            ("plain",519.61,500.02,-97,.79)]):
        key="plain" if mode=="Plain" else name
        position=(east*100,-north*100,10.)
        actor=rig.spawn(u.SkeletalMeshActor,position,(0,0,yaw))
        actor.set_actor_label("PrivateCloth_"+str(i))
        actor.set_actor_enable_collision(False)
        comp=actor.get_component_by_class(u.SkeletalMeshComponent)
        # Match the fixed mesh bounds used by BattleView for model soldiers.
        comp.set_editor_property("component_use_fixed_skel_bounds",True)
        comp.set_editor_property("visibility_based_anim_tick_option",
                                 u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        if mode!="Cover":
            comp.set_editor_property("per_bone_motion_blur",False)
        comp.set_skeletal_mesh_asset(models[key])
        comp.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        anim=u.SingleAnimationPlayData()
        rig.setp(anim,anim_to_play=clip,saved_looping=True,saved_playing=True,
                 saved_position=phase*length,saved_play_rate=1. if mode=="Cover" else 0.)
        comp.set_editor_property("animation_data",anim)
        records.append(dict(id="adc/"+str(i),load=key,origin=position,yaw=yaw,phase=phase,
             motion=mode=="Cover",asset=models[key].get_path_name(),clip=clip.get_path_name()))
    rig.save_level("/Game/Maps/Battle")
    return records


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=COPY:
        raise ValueError("Private Loads project required")
    for p in [MAP,ASSET]:
        if digest(independent(COPY/p,COPY))!=read(WORK/"copy.json")[p][0]:
            raise ValueError(p)
    mode=(WORK/"stage.txt").read_text().strip()
    if mode not in MODES:
        raise ValueError(mode)
    inputs=read(BUILD/"verified.json")
    for p,sha in inputs.items():
        if digest(Path(p))!=sha:
            raise ValueError(p)
    LIB.make_directory(TARGET)
    original=describe(load(MODEL))
    models={"plain":load(MODEL)}
    if mode!="Plain":
        report=read(BUILD/"rigged.json")
        models["plain"]=duplicate("SK_Plain")
        if not LIB.save_loaded_asset(models["plain"],False):
            raise RuntimeError("Plain reference was not persisted")
        other="roll" if mode=="Cover" else "cover"
        models[other]=dress(duplicate("SK_"+other),other,original,report)
        models[mode.lower()]=dress(load(MODEL),mode.lower(),original,report)
    records=place(mode,models)
    files={p.relative_to(COPY).as_posix():digest(p) for p in
           (COPY/MAP,COPY/ASSET,*(COPY/DEST).glob("*.uasset"))}
    for row in records:
        rel="Content/"+row["asset"].split(".")[0].removeprefix("/Game/")+".uasset"
        if rel not in files:
            raise RuntimeError("Missing character package "+rel)
    inputs.update({str(p):digest(p) for p in (HERE/"import_loads.py",BUILD/"verified.json",WORK/"runtime.json")})
    out=dict(mode=mode,files=files,inputs=inputs,actors=records,
             bindings={k:describe(obj) for k,obj in models.items()})
    for dest in (WORK/mode/"report.json",WORK/"active.json"):
        dest.write_text(json.dumps(out,indent=1))
    u.log("Prepared private clothing comparison "+mode)


main()
