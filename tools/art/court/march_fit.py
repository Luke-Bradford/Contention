"""Six posed uniforms in a private Battle level. One static accessory per loaded character."""
import sys,json,shutil
from pathlib import Path
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/"unreal")]
import import_court as c
from march_project import (WORK,BUILD,BASE,SOURCE,CLEAN,LEVEL,MESH,DEST,MODES,TEAMS,independent,digest,read)
from march_cast import JOINT,cast
from march_geometry import SWATCH
from fabric_cut import cut

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
home=TRIAL.parent
mode=home.name
if mode not in MODES or TRIAL!=WORK/mode/"Trial":
    raise ValueError("Private outfit studies only")
LIB=c.LIB
MEL=c.MEL
rig=c.rig
LEVELS=u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS=u.get_editor_subsystem(u.EditorActorSubsystem)
TOOLS=u.new_object(u.StaticMeshEditorSubsystem)
c.ROOT="/Game/"+DEST[8:]
c.OUT=BUILD
MAP="/Game/Maps/Battle"
MP=u.MaterialProperty


def load(path):
    obj=u.load_asset(path)
    if not obj:
        raise ValueError(path)
    return obj


def custom(g,code,pins):
    inputs=[]
    for name in pins:
        item=u.CustomInput()
        item.set_editor_property("input_name",name)
        inputs.append(item)
    node=g.n(u.MaterialExpressionCustom,code=code,inputs=inputs,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    for name,source in pins.items():
        g.link(*source,node,name)
    return node,""


def wire(source,field):
    if not MEL.connect_material_property(*source,field):
        raise ValueError(field)


def finish(mat):
    MEL.recompile_material(mat)
    if not LIB.save_loaded_asset(mat,False):
        raise ValueError(mat.get_name())
    return mat


def textile():
    label="M_Travel"
    path=c.ROOT+"/"+label
    if LIB.does_asset_exist(path):
        mat=load(path)
        MEL.delete_all_material_expressions(mat)
    else:
        mat=c.TOOLS.create_asset(label,c.ROOT,u.Material,u.MaterialFactoryNew())
    g=c.G(mat)
    def swatch(hexcode):
        raw=[(b/255.+.055)/1.055 for b in bytes.fromhex(hexcode)]
        return "float3("+",".join(f"{v**2.4:.5f}" for v in raw)+")"
    values="float3 pigment="+swatch(SWATCH["oat"])+";\n"
    for i,v in enumerate(SWATCH.values()):
        values+=f"if (tone=={i}) pigment={swatch(v)};\n"
    uv=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=0),""
    bake=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=1),""
    pos=g.n(u.MaterialExpressionVertexInterpolator)
    g.link(g.n(u.MaterialExpressionPreSkinnedPosition),"",pos,"")
    drill=(HERE/"fabric.ush").read_text().split("float3 p=RestCm;")[0]
    base=custom(g,drill+"int tone=(int)floor(Bake.r*16.);\n"+values+(HERE/"march.ush").read_text(),
                dict(Weave=uv,Bake=bake,LocalCm=(pos,"")))
    wire(base,MP.MP_BASE_COLOR)
    wire(g.add(1.,g.mul(g.mask(bake,"g"),-1.)),MP.MP_AMBIENT_OCCLUSION)
    wire(g.const(.862),MP.MP_ROUGHNESS)
    wire(g.const(.155),MP.MP_SPECULAR)
    return finish(mat)


def uniform(team,original):
    target=c.ROOT+"/M_March_"+team
    mat=load(target) if LIB.does_asset_exist(target) else LIB.duplicate_asset(original,target)
    if not mat:
        raise ValueError(target)
    # Start with the existing dye and garment relief. Preserve identification
    # tape and buckles while staining the cloth in character rest space.
    g=c.G(mat)
    src=MEL.get_material_property_input_node(mat,MP.MP_BASE_COLOR)
    if not src:
        raise ValueError("Missing shirt")
    from sleeve_import import shader
    spec=read(HERE/"sleeve_roles.json")[team]
    base,end=shader(spec,team).rsplit("return lerp(base,Dye",1)
    if not isinstance(src,u.MaterialExpressionCustom):
        raise ValueError("Missing dye")
    if src.get_editor_property("description")!="March finish":
        pin=u.CustomInput()
        pin.set_editor_property("input_name","Climate")
        src.set_editor_property("inputs",[*src.get_editor_property("inputs"),pin])
        g.link(*g.vec("Weather",(.4,.3,1.,1.)),src,"Climate")
        src.set_editor_property("description","March finish")
    src.set_editor_property("code",base+(HERE/"march_wear.ush").read_text()+"\nreturn lerp(base,Dye"+end)
    return finish(mat)


def check_wear(mat,person):
    for key,val in (("Cut",person["cut"]),("Weather",person["weather"])):
        raw=MEL.get_material_instance_vector_parameter_value(mat,key)
        if max(abs(a-b) for a,b in zip([raw.r,raw.g,raw.b],val))>.00002:
            raise ValueError("Readback "+mat.get_name()+" "+key)


def instance(parent,person):
    label="MI_March_"+person["id"].replace("/","_")
    path=c.ROOT+"/"+label
    mat=load(path) if LIB.does_asset_exist(path) else c.TOOLS.create_asset(label,c.ROOT,u.MaterialInstanceConstant,
                                                                        u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mat,parent)
    for key,val in (("Cut",person["cut"]),("Weather",person["weather"])):
        MEL.set_material_instance_vector_parameter_value(mat,key,u.LinearColor(*val,1.))
    MEL.update_material_instance(mat)
    check_wear(mat,person)
    if not LIB.save_loaded_asset(mat,False):
        raise ValueError(label)
    return mat


def check_mesh(mesh,rows,cloth):
    if mesh.get_num_lods()!=3 or len(mesh.static_materials)!=1 or mesh.get_material(0)!=cloth:
        raise ValueError("Check travel slot "+mesh.get_name())
    for i,row in enumerate(rows):
        if (mesh.get_num_triangles(i)!=row["triangles"] or TOOLS.get_num_uv_channels(mesh,i)!=2 or
                mesh.get_num_sections(i)!=1 or TOOLS.get_lod_material_slot(mesh,i,0)!=0):
            raise ValueError(("Triangles",row["name"],i,row["triangles"],mesh.get_num_triangles(i)))
    box=mesh.get_bounding_box()
    for v,k in ((box.min,"low"),(box.max,"high")):
        if max(abs(a-b) for a,b in zip((v.x,v.y,v.z),rows[0][k]))>.025:
            raise ValueError(("Spine space",v,rows[0][k]))


def luggage(rows,cloth):
    name=rows[0]["name"]
    row=rows[0]
    spec=dict(triangles=row["triangles"],slots=["Travel"],
              size=[(a-b)/100 for a,b in zip(row["high"],row["low"])])
    obj=c.mesh(name,spec,{"Travel":cloth})
    for i,r in enumerate(rows):
        if i and TOOLS.import_lod(obj,i,str(BUILD/r["fbx"]))!=i:
            raise ValueError(("LOD",i))
        settings=TOOLS.get_lod_build_settings(obj,i)
        settings.set_editor_property("generate_lightmap_u_vs",False)
        TOOLS.set_lod_build_settings(obj,i,settings)
    obj.set_material(0,cloth)
    if not LIB.save_loaded_asset(obj,False):
        raise ValueError(name)
    check_mesh(obj,rows,cloth)
    return obj

def spawn(person,model,garment,ref,kit,walk):
    team=person["team"]
    pose=ref["pose"]
    yaw=ref["yaw"]
    actor=rig.spawn(u.SkeletalMeshActor,pose,(0,0,yaw))
    label="March_"+person["id"].replace("/","_")
    actor.set_actor_label(label)
    actor.set_actor_enable_collision(False)
    comp=actor.get_component_by_class(u.SkeletalMeshComponent)
    rig.setp(comp,component_use_fixed_skel_bounds=True,per_bone_motion_blur=False,
             visibility_based_anim_tick_option=u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    comp.set_skeletal_mesh_asset(model)
    # A ground decal projects up through the legs at this spot.
    comp.set_receives_decals(False)
    comp.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
    anim=u.SingleAnimationPlayData()
    when=ref["phase"]*walk.get_play_length()
    rig.setp(anim,anim_to_play=walk,saved_looping=True,saved_playing=True,saved_position=when,saved_play_rate=0.)
    comp.set_editor_property("animation_data",anim)
    slot,=[i for i,s in enumerate(model.get_editor_property("materials")) if str(s.get_editor_property("material_slot_name"))=="Kit"]
    comp.set_material(slot,garment)
    pack=None
    if kit:
        child=rig.spawn(u.StaticMeshActor,pose,(0,0,0))
        child.set_actor_label(label+"_gear")
        child.set_actor_enable_collision(False)
        piece=child.static_mesh_component
        piece.set_mobility(u.ComponentMobility.MOVABLE)
        piece.set_static_mesh(kit)
        piece.set_receives_decals(False)
        piece.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        snap=u.AttachmentRule.SNAP_TO_TARGET
        child.attach_to_component(comp,JOINT,snap,snap,snap,False)
        pack=child.get_name()
    return dict(actor=actor.get_name(),person=person,ref=ref,slot=slot,mesh=model.get_path_name(),gear=pack,
                mat=garment.get_path_name(),clip=walk.get_path_name(),time=when)


def verify_cast(actors,records):
    for r in records:
        body=actors[r["actor"]]
        comp=body.get_component_by_class(u.SkeletalMeshComponent)
        p=body.get_actor_location()
        mat=comp.get_material(r["slot"])
        anim=comp.get_editor_property("animation_data")
        if (max(abs(a-b) for a,b in zip((p.x,p.y,p.z),r["ref"]["pose"]))>.01 or
                abs(body.get_actor_rotation().yaw-r["ref"]["yaw"])>.002 or
                anim.get_editor_property("anim_to_play").get_path_name()!=r["clip"] or
                abs(anim.get_editor_property("saved_position")-r["time"])>.00001 or
                anim.get_editor_property("saved_play_rate")!=0 or
                comp.get_skeletal_mesh_asset().get_path_name()!=r["mesh"] or
                mat.get_path_name()!=r["mat"] or body.get_actor_enable_collision()):
            raise ValueError(r["actor"])
        if comp.get_editor_property("receives_decals"):
            raise ValueError("Decals on clothing")
        check_wear(mat,r["person"])
        if r["gear"]:
            item=actors[r["gear"]]
            part=item.static_mesh_component
            if (part.get_editor_property("receives_decals") or item.get_attach_parent_actor()!=body or str(item.get_attach_parent_socket_name())!=JOINT or
                    part.static_mesh.get_name()!=r["person"]["model"] or item.get_actor_enable_collision() or
                    part.get_editor_property("relative_location").length()>.001 or
                    max(abs(getattr(part.get_editor_property("relative_rotation"),axis)) for axis in ("pitch","yaw","roll"))>.01):
                raise ValueError("Inspect "+r["gear"])


def record(rows,inputs,status):
    files={LEVEL}|{p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}
    paths={p:digest(independent(TRIAL/p,TRIAL)) for p in sorted(files)}
    saved=dict(actors=rows,mode=mode,inputs={str(p):digest(p) for p in inputs},status=status,files=paths)
    independent(home/"cast.json",home).write_text(json.dumps(saved,indent=1))


def main():
    plan=read(BUILD/"outfits.json")
    if cast()!=plan["roster"]:
        raise ValueError("Rebuild IDs")
    for k,sha in plan["files"].items():
        if digest(Path(k))!=sha:
            raise ValueError("Rebuild "+k)
    inputs=[HERE/p for p in ("march_fit.py","sleeve_import.py","fabric.ush","sleeve.ush","march_wear.ush","march.ush","import_court.py","march_stage.json")]
    inputs.extend([BUILD/"outfits.json",SOURCE/"Tailored"/"record.json",CLEAN/LEVEL,HERE.parents[1]/"unreal/town_edge_surfaces.py"])
    stage=read(HERE/"march_stage.json")
    clean=independent(TRIAL/LEVEL,TRIAL)
    models=read(SOURCE/"Tailored"/"record.json")["models"]
    rows=[]
    independent(TRIAL/DEST,TRIAL)
    shutil.copyfile(CLEAN/LEVEL,clean)
    try:
        LIB.make_directory(c.ROOT)
        bags={}
        if mode=="Individual":
            cloth=textile()
            for key,levels in plan["assets"].items():
                bags[key]=luggage(levels,cloth)
        chars={}
        for t in TEAMS:
            mesh=load(models[t]["mesh"])
            mat=uniform(t,models[t]["slots"]["Kit"].split(".")[0])
            walk=load(f"/Game/Units/Soldiers/Anims_{t}_0/A_Walk")
            if mesh.get_editor_property("skeleton")!=walk.get_editor_property("skeleton"):
                raise ValueError(t)
            chars[t]=(mesh,mat,walk)
        if not LEVELS.load_level(MAP):
            raise ValueError("Load private level")
        before={a.get_name() for a in ACTORS.get_all_level_actors()}
        for t in TEAMS:
            mesh,mat,walk=chars[t]
            for i,(key,person) in enumerate(plan["roster"][t].items()):
                if mode=="Control":
                    person=dict(person,kit="plain",cut=list(cut(t+"/0")),weather=[.4,.3,1.],model=None)
                garment=instance(mat,person)
                rows.append(spawn(person,mesh,garment,stage[t][i],bags.get(person["kit"]),walk))
        rig.save_level(MAP)
        if not LEVELS.load_level(MAP):
            raise ValueError("Cannot reopen")
        actors={a.get_name():a for a in ACTORS.get_all_level_actors()}
        expected=before|{r["actor"] for r in rows}|{r["gear"] for r in rows if r["gear"]}
        if set(actors)!=expected:
            raise ValueError("Missing or extra actors")
        verify_cast(actors,rows)
    except Exception:
        record(rows,inputs,"incomplete")
        raise
    record(rows,inputs,"saved")
    u.log("Verified private March "+mode)


if __name__=="__main__":
    main()
