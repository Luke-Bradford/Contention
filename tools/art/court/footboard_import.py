"""Fit the new boards to an existing cab and update only its shared exterior finish."""
from pathlib import Path
import json,sys
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/"unreal")]
from footboard_project import (WORK,PLAN,BUILD,CAB,ASSET,MAP,PAINT,read,digest,independent,
                               signatures,parent,changes,seat,enamel,roster)
import import_court as c
TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
MODE=TRIAL.parent.name
if MODE not in ("Current","Other","Tyre") or TRIAL!=WORK/MODE/"Trial":raise ValueError("Private project only")
TOOLS=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
MEL,MP=c.MEL,c.MP


def inspect(model):
    c=u.StaticMeshComponent()
    c.set_static_mesh(model)
    anchors=[]
    for key in c.get_all_socket_names():
        m=c.get_socket_transform(key)
        p,r,s=m.translation,m.rotation,m.scale3d
        anchors.append([str(key),[p.x,p.y,p.z,r.x,r.y,r.z,r.w,s.x,s.y,s.z]])
    return dict(slots=[str(s.material_slot_name) for s in model.static_materials],
                mats=[s.material_interface.get_path_name() for s in model.static_materials],
                anchors=sorted(anchors),
                lods=[dict(tris=model.get_num_triangles(i),uv=TOOLS.get_num_uv_channels(model,i),
                           sections=model.get_num_sections(i),
                           mapping=[TOOLS.get_lod_material_slot(model,i,k) for k in range(model.get_num_sections(i))])
                      for i in range(model.get_num_lods())])


def weather():
    mat=u.load_asset("/Game/"+PAINT[8:-7])
    g=c.G(mat)
    def previous(field):
        return MEL.get_material_property_input_node(mat,field)
    def inputs(node):
        return MEL.get_inputs_for_material_expression(mat,node)
    def change(node,source,marker,patch):
        code=node.get_editor_property("code").replace("\r","")
        if not code.endswith((HERE/source).read_text()) or code.count(marker)!=1:
            raise ValueError("Check existing "+source)
        node.set_editor_property("code",code.replace(marker,patch))
    motion=previous(MP.MP_WORLD_POSITION_OFFSET)
    rim=previous(MP.MP_BASE_COLOR)
    mask,=[x for x in inputs(rim) if isinstance(x,u.MaterialExpressionComponentMask)]
    body,=[x for x in inputs(mask) if isinstance(x,u.MaterialExpressionCustom)]
    if not motion or rim.get_editor_property("description")!="Rim" or body.get_editor_property("description")!="Enamel":
        raise ValueError("Original paint graph")
    mark="if(Spin.r<.01) return Body.rgb;"
    change(rim,"rim.ush",mark,(HERE/"footboard_metal.ush").read_text()+"\n"+mark)
    change(body,"enamel.ush","return float4(lerp(body,base,mark),rough);",(HERE/"footboard_door.ush").read_text())
    region=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=4),""
    use=g.sat(g.add(g.mask(region,"r"),-10.))
    finish=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=1),""
    flat=g.n(u.MaterialExpressionConstant3Vector,constant=u.LinearColor(0.,0.,1.,1.)),""
    for field,value in [(MP.MP_ROUGHNESS,g.mask(finish,"r")),(MP.MP_METALLIC,g.const(.28)),
                         (MP.MP_AMBIENT_OCCLUSION,g.mask(region,"g")),(MP.MP_NORMAL,flat)]:
        pin=g.lerp((previous(field),""),value,use)
        if not MEL.connect_material_property(*pin,field):raise ValueError("Board paint")
    if previous(MP.MP_WORLD_POSITION_OFFSET)!=motion:raise ValueError("Motion disconnected")
    MEL.recompile_material(mat)
    for key,record in roster().items():
        mi=u.load_asset("/Game/Bench/Field/Fleet/MI_Transport_"+key)
        v=MEL.get_material_instance_vector_parameter_value(mi,"FleetSoil")
        if mi.get_editor_property("parent")!=mat or max(abs(a-b) for a,b in zip((v.r,v.g,v.b),record["film"]))>.00002:
            raise ValueError("Appearance changed")
    return mat


def main():
    files=changes(MODE)
    src=parent(MODE)
    before={p:digest(independent(TRIAL/p,TRIAL)) for p in files}
    if any(v!=digest(src/"Trial"/k) for k,v in before.items()):raise ValueError("Expected original cab")
    plan=read(PLAN)
    for p,sha in plan["files"].items():
        if digest(Path(p))!=sha:raise ValueError(p)
    asset=CAB if MODE=="Tyre" else ASSET
    model=u.load_asset("/Game/"+asset[8:-7])
    expected=inspect(model)
    if MODE=="Tyre":
        parked=read(enamel.rim.WORK/"Tyre/model.json")["model"]
        if expected["mats"]!=parked["materials"] or expected["slots"]!=parked["slots"]:raise ValueError("Check parked model")
    elif expected!=read(src/"model.json")["drawn"]:raise ValueError("Check driver")
    mat=weather()
    key=seat.CREW.get(MODE,"Park")
    for i,entry in enumerate(plan["models"][key]):
        if expected["lods"][i]["tris"]!=entry["original"]:raise ValueError(i)
        expected["lods"][i]["tris"]=entry["triangles"]
        if TOOLS.import_lod(model,i,str(BUILD/entry["fbx"]))!=i:raise ValueError(i)
        settings=TOOLS.get_lod_build_settings(model,i)
        settings.set_editor_property("generate_lightmap_u_vs",False)
        settings.set_editor_property("use_full_precision_u_vs",True)
        TOOLS.set_lod_build_settings(model,i,settings)
    for i,path in enumerate(expected["mats"]):
        model.set_material(i,u.load_asset(path))
    drawn=inspect(model)
    if drawn!=expected:raise ValueError("Check cab "+str(drawn))
    for obj in (mat,model):
        if not u.EditorAssetLibrary.save_loaded_asset(obj,False):raise ValueError("Save failed")
    if digest(TRIAL/MAP)!=digest(src/"Trial"/MAP):raise ValueError("Map changed")
    info=dict(mode=MODE,key=key,source=digest(src/"model.json"),before=before,
              files={p:digest(TRIAL/p) for p in files},inputs=signatures(),drawn=drawn)
    independent(TRIAL.parent/"model.json",TRIAL.parent).write_text(json.dumps(info,indent=1))
    u.log("Verified cab step and door paint")


main()
