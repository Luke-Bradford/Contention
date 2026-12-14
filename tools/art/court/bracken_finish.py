"""Only change the strength of the grass blade highlight beside the southern crossing."""
from pathlib import Path
import json,sys
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from bracken_blade import TRIAL,SOURCE,BLADE,REPORT,WORK,independent,inputs,digest
import import_court as c


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:
        raise ValueError("Private blade project only")
    if REPORT.exists() or digest(independent(TRIAL/BLADE,TRIAL))!=digest(SOURCE/BLADE):
        raise ValueError("Original blade required")
    mat=u.load_asset("/Game/"+BLADE[8:-7])
    g=c.G(mat)
    mp=u.MaterialProperty
    def source(prop):return c.MEL.get_material_property_input_node(mat,prop)
    props=[mp.MP_BASE_COLOR,mp.MP_NORMAL,mp.MP_ROUGHNESS,mp.MP_OPACITY_MASK,mp.MP_WORLD_POSITION_OFFSET]
    keep=[source(k) for k in props]
    spec=source(mp.MP_SPECULAR)
    if not all(keep) or abs(spec.get_editor_property("r")-.216)>.001:
        raise ValueError("Recheck blade inputs")
    pins=[u.CustomInput(),u.CustomInput()]
    for pin,name in zip(pins,("World","Surface")):pin.set_editor_property("input_name",name)
    node=g.n(u.MaterialExpressionCustom,description="Dry stalks at the southern crossing",inputs=pins,
             output_type=u.CustomMaterialOutputType.CMOT_FLOAT1,code="""
        float2 xy=World.xy*float2(.01,-.01);
        float2 field=(xy-float2(501.9,60.0))/float2(42.0,72.0);
        float taper=1.-smoothstep(.41,1.,dot(field,field));
        return lerp(Surface,.018,taper);
        """)
    g.link(g.n(u.MaterialExpressionWorldPosition),"",node,"World")
    g.link(spec,"",node,"Surface")
    if not c.MEL.connect_material_property(node,"",mp.MP_SPECULAR):raise ValueError("Blade highlight")
    if source(mp.MP_SPECULAR)!=node or keep!=[source(k) for k in props]:raise ValueError("Blade graph changed")
    c.MEL.recompile_material(mat)
    if not c.LIB.save_loaded_asset(mat,False):raise ValueError("Blade material")
    row=dict(inputs=inputs(),blade=digest(TRIAL/BLADE),preserved=[v.get_name() for v in keep])
    independent(REPORT,WORK).write_text(json.dumps(row,indent=1))
    u.log("Verified the dry blade material")


main()
