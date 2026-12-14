"""Reuse both kit atlases. Derive cloth pigments and print style from faction art."""
from pathlib import Path
import unreal as u
import level_rig as rig
import town_edge_surfaces as surfaces
from sleeve_project import HERE,BUILD,BASE,read,digest
from fabric_cut import cut

TOOLS=u.AssetToolsHelpers.get_asset_tools()
LIB=u.EditorAssetLibrary
MEL=u.MaterialEditingLibrary
ST=u.MaterialSamplerType
MP=u.MaterialProperty
SKELETAL=u.new_object(u.SkeletalMeshEditorSubsystem)


def shader(spec,team):
    faction,=[r["art"] for r in read(BASE/"data/factions.json")["factions"] if r["id"]==team]
    ink=faction["palette"]
    def linear(byte):
        srgb=byte/255.
        return srgb/12.92 if srgb<=.04045 else ((srgb+.055)/1.055)**2.4
    pigments=""
    for i in range(5):
        value=bytes.fromhex(ink[i if i<len(ink) else 2][1:])
        pigments+=f"float3 Ink{i}=float3("+",".join(f"{linear(b):.6f}" for b in value)+");\n"
    original=(HERE/"fabric.ush").read_text(encoding="utf8")
    field=original[:original.index("float3 earth=")]
    finish=original[original.index("// Compressed folds"):]
    phase="q*=%.6f;\n"%spec["print_scale"]
    if faction["pattern"]=="digital":
        phase+="q=lerp(q,floor(q/1.43)*1.43,1.-smoothstep(.7,2.1,max(length(ddx(p)),length(ddy(p)))));\n"
    elif faction["pattern"]!="organic":
        raise ValueError(faction["pattern"])
    field=field.replace("float macro=",phase+"float macro=")
    finish=finish.replace("float rough=lerp(Fibre.g,.786+.113*(fine-.45),textile);",
                          "float rough=lerp(Fibre.g,.90+.077*(fine-.45),textile);")
    finish=finish.replace("step(.50,Fibre.b)","step(.50,Fibre.b)*(1.-saturate(textile))")
    finish=finish.replace("return lerp(base,Dye,tape);","return lerp(base,Dye*lerp(1.,1.43,dyedTape),tape);")
    return field+pigments+(HERE/"sleeve.ush").read_text(encoding="utf8")+finish


def cloth(team,target):
    spec=read(HERE/"sleeve_roles.json")[team]
    default_cut=cut(team+"/"+str(spec["role"]))
    label="M_Cloth_"+team
    path=target+"/"+label
    mat=u.load_asset(path) if LIB.does_asset_exist(path) else TOOLS.create_asset(label,target,u.Material,u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    g=surfaces.G(mat)
    uv=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=0),""
    wear=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=1),""
    xyz=g.n(u.MaterialExpressionPreSkinnedPosition)
    interp=g.n(u.MaterialExpressionVertexInterpolator)
    g.link(xyz,"",interp,"")
    def tex(name,sampler):
        obj=u.load_asset("/Game/Units/Textures/"+spec["material"]+"_"+name)
        if not obj:
            raise ValueError(name)
        return g.tex(name,sampler,obj,uv),"RGB"
    pins=dict(RestCm=(interp,""),Layout=uv,Wash=wear,CutInfo=g.vec("Cut",(*default_cut,1.)),
              Dye=tex("BaseColor",ST.SAMPLERTYPE_COLOR),Tooth=tex("Normal",ST.SAMPLERTYPE_NORMAL),
              Fibre=tex("ORM",ST.SAMPLERTYPE_MASKS))
    inputs=[]
    for name in pins:
        field=u.CustomInput()
        field.set_editor_property("input_name",name)
        inputs.append(field)
    channels=dict(Warp=MP.MP_NORMAL,FinishORM=None)
    dtype=u.CustomMaterialOutputType.CMOT_FLOAT3
    aux=[]
    for name in channels:
        out=u.CustomOutput()
        rig.setp(out,output_name=name,output_type=dtype)
        aux.append(out)
    expr=g.n(u.MaterialExpressionCustom,inputs=inputs,additional_outputs=aux,
             output_type=dtype,description="Dry drill and wet cuffs",code=shader(spec,team))
    for name,pin in pins.items():
        g.link(*pin,expr,name)
    def bind(value,property):
        if not MEL.connect_material_property(*value,property):
            raise ValueError("Unconnected "+str(property))
    bind((expr,""),MP.MP_BASE_COLOR)
    bind((expr,"Warp"),MP.MP_NORMAL)
    bind(g.const(.147),MP.MP_SPECULAR)
    for ch,prop in zip("rgb",(MP.MP_AMBIENT_OCCLUSION,MP.MP_ROUGHNESS,MP.MP_METALLIC)):
        bind(g.mask((expr,"FinishORM"),ch),prop)

    mat.set_editor_property("used_with_skeletal_mesh",True)
    MEL.recompile_material(mat)
    if not LIB.save_loaded_asset(mat,False):
        raise ValueError("Cloth "+team)
    return mat


def dress(team,path,orig,target):
    data=read(BUILD/"report.json")
    for name,sha in data["inputs"].items():
        if digest(Path(name))!=sha:
            raise ValueError(name)
    wanted={"Face":u.load_asset(orig["slots"]["Face"]),"Kit":cloth(team,target)}
    folder,model=path.rsplit("/",1)
    lods=data[team]["lods"]
    task=u.AssetImportTask()
    task.filename=str(BUILD/lods[0]["fbx"])
    task.destination_path=folder
    task.destination_name=model
    task.automated=True
    task.replace_existing=True
    task.save=False
    TOOLS.import_asset_tasks([task])
    if not any(obj.get_path_name()==orig["mesh"] for obj in task.get_objects()):
        raise ValueError("Expected "+path)
    mesh=u.load_asset(path)
    for i in (1,2):
        if SKELETAL.import_lod(mesh,i,str(BUILD/lods[i]["fbx"]))!=i:
            raise ValueError("Reimport "+team)
    slots=[]
    for s in mesh.get_editor_property("materials"):
        name=s.get_editor_property("material_slot_name")
        slots.append(u.SkeletalMaterial(material_interface=wanted[str(name)],material_slot_name=name))
    mesh.set_editor_property("materials",slots)
    if not LIB.save_loaded_asset(mesh,False):
        raise ValueError(team)
    return mesh
