"""Transient topcoat on the two hulls in the staged ammunition test."""

import unreal as ue

# Keep the impact in each hull's frame. The two meshes use different axes.
SCAR = """
float3 delta = (Rest - Contact) * .01;
float3 p = Rest * .01;
float a = sin(dot(p, float3(7.,8.,-5.)) + 1.4*cos(p.x*5.3));
float b = sin(dot(p, float3(-19.,12.,21.)) + cos(p.y*16.));
float chips = sin(p.x*68.+p.y*34.)*cos(p.z*51.-p.y*57.);
float ragged = .10*a + .056*b + .042*chips;
float d = length(delta*float3(.92,.92,1.17)) + ragged;
// Fine speckle and rubbed streaks sit in object space, even in flight.
float stain = saturate(.42 + .29*a + .35*b + .29*chips);
float runoff = sin(78.*p.x+19.*p.y+2.2*sin(16.*p.y)+p.z*3.);
float mud = (1.-smoothstep(.62,1.6,p.z-.35*a+.27*b))*saturate(.52+.4*chips+.2*runoff);
float3 finish = Prior*(.64+.49*stain+.089*runoff);
finish=lerp(finish,float3(.061,.041,.023)*(.61+.59*stain),mud*.64);
"""


def fresh(spread=".41 + .93*sqrt(t) + .12*t", intact=".74"):
    return """
// The stripped mesh already has baked rust and soot. Mix back islands of
// surviving paint beyond the burning ring. This is an approximation of
// the runner's livery, not a recovery of its atlas from the wreck.
float3 r = p - Vent*.01;
float heatDistance = length(r*float3(1.,.76,1.4)) + .32*a + .13*b + .12*chips;
float t = max(0., Seconds);
float spread = """ + spread + """;
float upper = smoothstep(.54,1.32,p.z);
float clean = smoothstep(spread-.43,spread+.75,heatDistance)*upper;
float shade = saturate(.27 + 3.8*Prior.r + .12*b + .06*chips);
float mottle = smoothstep(-.35,.25,sin(p.y*2.+.72*p.x)+.34*cos(p.x*4.-p.y)+ragged);
float3 enamel = lerp(float3(.081,.083,.042), float3(.19,.151,.091),mottle);
finish = lerp(Prior, enamel*(.41+.65*shade),""" + intact + """*clean*step(0.,Seconds));
"""


FRESH = fresh()
LOCAL_BURN = fresh(".29 + .56*sqrt(t) + .069*t", ".89")
CHIP = """
float gate = step(-.16667,Seconds);
float scuff = 1.-smoothstep(.15,.89,d);
finish = lerp(finish,float3(.009,.007,.005),.92*gate*scuff);
float metal = smoothstep(.06,.12,d)*(1.-smoothstep(.13,.22,d));
finish = lerp(finish,float3(.34,.27,.2),gate*metal);
return lerp(Prior,lerp(finish,float3(.002,.001,.001),gate*(1.-smoothstep(.08,.13,d))),step(-1.5,Seconds));
"""


# The rim sheds paint in flakes. The lee of the blast and the belly
# remain dark, while the torn upper sheet catches the light.
SPALL = """
float dry = smoothstep(.14,.9,Seconds);
float swept = smoothstep(.58,1.32,heatDistance)*(1.-smoothstep(2.35,4.5,heatDistance));
float2 st = float2(.71*p.x+.51*p.y,.67*p.y-.41*p.x+.87*p.z);
float3 charred = Texture2DSample(Soot,SootSampler,.39*st).rgb;
float3 oxideGrain = Texture2DSample(Soot,SootSampler,.137*st+float2(.17,.84)).rgb;
float flakes = smoothstep(.11,.36,.75*charred.r+.48*oxideGrain.g-.09*runoff);
float veil = saturate(.05+1.6*oxideGrain.g+.31*charred.r);
float3 oxide = lerp(float3(.103,.053,.021),float3(.288,.253,.206),flakes);
float hot = smoothstep(.1,.95,spread+.78-heatDistance);
float exposed = dry*hot*upper*swept*veil;
finish=lerp(finish,oxide*(.53+.35*flakes+.79*charred.r),exposed*(.13+.66*flakes));
finish*=1.-.64*(1.-smoothstep(.42,.91,length(r.xy)+ragged))*dry;
"""


def finish(actor, point, vent, stripped, *, under_plate=False, retain_paint=False, weather=None):
    part = actor.static_mesh_component
    m = part.get_material(0)
    lib = ue.MaterialEditingLibrary
    base = ue.MaterialProperty.MP_BASE_COLOR
    prior = lib.get_material_property_input_node(m, base)
    channel = lib.get_material_property_input_node_output_name(m, base)

    def node(kind, x, y, **options):
        obj = lib.create_material_expression(m, kind, x, y)
        for k, v in options.items():
            obj.set_editor_property(k, v)
        return obj

    def local(value, y):
        v = actor.get_actor_transform().inverse_transform_location(value)
        return node(
            ue.MaterialExpressionConstant3Vector, -1850, y, constant=ue.LinearColor(v.x, v.y, v.z, 1.0)
        )

    position = node(ue.MaterialExpressionPreSkinnedPosition, -2150, 1850)
    rest = node(ue.MaterialExpressionVertexInterpolator, -1850, 1850)
    if not lib.connect_material_expressions(position, "", rest, ""):
        raise RuntimeError("Hull position")
    age = node(
        ue.MaterialExpressionScalarParameter, -1850, 2060, parameter_name="Ignition", default_value=-2.0
    )
    links = dict(Rest=rest, Contact=local(point, 2250), Seconds=age, Prior=prior)
    if stripped:
        links["Vent"] = local(vent, 2480)
    if (stripped and under_plate) or weather is not None:
        links["Soot"] = node(ue.MaterialExpressionTextureObject, -1920, 2730,
                             texture=ue.load_asset("/Game/Environment/Vale/T_Ground112_Color"))
    # A covered hull strike leaves a soot lip behind the torn skirt.
    colour = (LOCAL_BURN if retain_paint else FRESH) if stripped else ""
    if weather is not None:
        colour += weather.WRECK if stripped else weather.DRIVING
    elif stripped and under_plate:
        colour += SPALL
    rim = CHIP.replace("gate*metal", "gate*metal*stain*.35") if under_plate else CHIP
    if weather and hasattr(weather, "TURRET"):
        links["OnTurret"] = node(ue.MaterialExpressionScalarParameter, -1850, 2910,
                                parameter_name="OnTurret", default_value=0.)
        # Both meshes share the hull master. The turret has a different
        # pivot and no side penetration. Do not duplicate the hull scar.
        colour += weather.TURRET[bool(stripped)]
    code = SCAR + colour + rim
    layer = node(
        ue.MaterialExpressionCustom,
        -530,
        1870,
        code=code,
        output_type=ue.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    inputs = []
    for name in links:
        pin = ue.CustomInput()
        pin.set_editor_property("input_name", name)
        inputs.append(pin)
    layer.set_editor_property("inputs", inputs)
    for name, src in links.items():
        if not lib.connect_material_expressions(src, channel if name == "Prior" else "", layer, name):
            raise RuntimeError(name)
    if not lib.connect_material_property(layer, "", base):
        raise RuntimeError("Hull paint")
    lib.recompile_material(m)
    return part.create_dynamic_material_instance(0, m)
