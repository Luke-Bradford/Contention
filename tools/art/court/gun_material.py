"""Run 13 turret study. Append to an in-memory copy of the existing local movement graph."""

import unreal as ue

# Local translation, in cm. UV2.x selects only the moving gun vertices.
TRAVEL = """
return Spin + (Anim.x < -.5 ? Slide.xyz : float3(0.,0.,0.));
"""

# The disabled sleeve exposes dark steel and ragged strips of worn metal.
# This is a state of the mechanism, independent of where the round hit.
WEAR = """
float loadAmount = saturate(Failed);
float3 p = LP * .01;
float2 uv = float2(.87*p.x+.51*p.y, .86*p.z-.43*p.x+.68*p.y);
float3 fines = Texture2DSample(Soil, SoilSampler, uv*.57).rgb;
float3 dust = Texture2DSample(Soil, SoilSampler, uv*.185+.32).rgb;
float grit = clamp((fines.r-dust.r)*3.2,-.44,.46);
float h = p.z + 1.68*Turret;
"""
COAT = """float splash = (1.-smoothstep(.44,1.53,h+.31*grit)) * saturate(.47+1.45*grit);
float top = smoothstep(1.08,1.59,h);
float stain = smoothstep(.084,.36,sin(2.75*p.x+3.1*p.y+.46*p.z)+.57*cos(4.7*p.y)+1.5*grit);
float3 enamel = Base*lerp(float3(.72,.79,.76),float3(.30,.38,.33),stain*top);
enamel *= .88+.59*grit;
float3 clay = float3(.075,.047,.027) * (.84+grit);
enamel = lerp(enamel,clay,splash);
float blue = smoothstep(.025,.1,Base.b-Base.r);
enamel = lerp(enamel,Base*.55,blue);
"""
BARREL = """if (Anim.x >= -.5) return enamel;
float3 sleeve = lerp(enamel,Base*.91,.78);
float u = length(p.xz - Pivot.xy);
float a = p.y * 19. + p.z * 31.;
float b = sin(a + sin(13. * u + p.y * 9.));
float streak = sin(p.z * 193. + p.y * 104. + sin(a * 4.) + u * 4.);
float strip = smoothstep(.06,.14,u) * (1. - smoothstep(1.77,2.3,u + b * .17));
float torn = smoothstep(.54,.78,streak + .29 * b);
float ring = 1.-smoothstep(.018,.048,abs(u - 1.24 + .023*b));
float3 bare = float3(.025,.022,.018) + Base * .075 + .016 * b;
bare += (ring * .26 + torn * (.09 + .045 * b)) * float3(.96,.91,.82);
return lerp(sleeve, bare, strip * loadAmount);
"""
SLEEVE = WEAR + COAT + BARREL


def connect(mat):
    """Run on a disposable staging master before creating the tank MIDs. Do not save."""
    lib = ue.MaterialEditingLibrary
    prop = ue.MaterialProperty
    target = lib.get_material_property_input_node(mat, prop.MP_WORLD_POSITION_OFFSET)
    base = lib.get_material_property_input_node(mat, prop.MP_BASE_COLOR)
    if not isinstance(target, ue.MaterialExpressionTransform) or not isinstance(base, ue.MaterialExpressionMultiply):
        raise ValueError("Unexpected tank master")
    (spin,) = lib.get_inputs_for_material_expression(mat, target)
    if not isinstance(spin, ue.MaterialExpressionCustom) or "GunPitch" not in spin.get_editor_property("code"):
        raise ValueError("Missing original gun movement")

    def node(kind, y, **props):
        item = lib.create_material_expression(mat, kind, -2400, y)
        for k, v in props.items():
            item.set_editor_property(k, v)
        return item

    def custom(y, code, **sources):
        block = node(ue.MaterialExpressionCustom, y, code=code, output_type=ue.CustomMaterialOutputType.CMOT_FLOAT3)
        inputs = []
        for name in sources:
            entry = ue.CustomInput()
            entry.set_editor_property("input_name", name)
            inputs.append(entry)
        block.set_editor_property("inputs", inputs)
        for name, src in sources.items():
            if not lib.connect_material_expressions(src, "", block, name):
                raise RuntimeError(name)
        return block

    uv = node(ue.MaterialExpressionTextureCoordinate, 2700, coordinate_index=2)
    motion = custom(2900, TRAVEL, Spin=spin, Anim=uv,
                    Slide=node(ue.MaterialExpressionVectorParameter, 3100, parameter_name="SlideCm",
                               default_value=ue.LinearColor(0, 0, 0, 0)))
    position = node(ue.MaterialExpressionPreSkinnedPosition, 4100)
    rest = node(ue.MaterialExpressionVertexInterpolator, 4310)
    if not lib.connect_material_expressions(position, "", rest, ""):
        raise RuntimeError("Rest position")
    soil = ue.load_asset("/Game/Environment/Vale/T_Ground112_Color")
    if not soil:
        raise ValueError("Missing ground scan")
    finish = custom(3300, SLEEVE, Base=base, Anim=uv, LP=rest,
                    Soil=node(ue.MaterialExpressionTextureObject, 3500, texture=soil),
                    Turret=node(ue.MaterialExpressionScalarParameter, 4530, parameter_name="OnTurret", default_value=0.),
                    Pivot=node(ue.MaterialExpressionTextureCoordinate, 3700, coordinate_index=1),
                    Failed=node(ue.MaterialExpressionScalarParameter, 3900, parameter_name="GunLoss", default_value=0.))
    if not lib.connect_material_expressions(motion, "", target, ""):
        raise ValueError("Gun travel")
    if not lib.connect_material_property(finish, "", prop.MP_BASE_COLOR):
        raise ValueError("Sleeve finish")
    lib.recompile_material(mat)
