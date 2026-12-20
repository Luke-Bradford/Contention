"""Optional final layer on a freshly built Vale material. No additional scan or UV layout."""

import unreal as ue

lib = ue.MaterialEditingLibrary

SURFACE = """
float2 uv = AreaUV.xy;
float inside = all(uv > 0.) && all(uv < 1.) ? 1. : 0.;
float3 ink = saturate(float3(1.-TrackData.r, TrackData.g, TrackData.b)) * (inside * saturate(Amount));
float3 ground = Prior.rgb;
float light = dot(ground, float3(.3,.58,.12));
// The same pressure turns up less fresh earth on an already bare lane.
// Resolve tread scratches from the existing ground, without a second noise tile.
float soil = smoothstep(.004,.038,ground.r - ground.g);
float grain = smoothstep(.042,.17,light);
float strength = lerp(.66,1.04,grain)*(1.-.29*soil);
// Once a pad covers a broken lip it is pressed back into the soil.
float rim = ink.b * (1.-smoothstep(.22,.83,ink.r));
ink.rg = saturate(ink.rg*strength);
float3 mud = min(ground*float3(.78,.59,.43),float3(.081,.049,.026)) + .085*light;
float3 compressed = ground*(1.-.59*ink.r);
float3 torn = lerp(compressed, mud * (.87-.49*ink.r), .87*ink.g);
float3 crumbs = ground*float3(1.18,1.06,.89)+float3(.021,.014,.006);
float3 lifted = lerp(torn, crumbs, rim);
float rough = lerp(Dry.r, min(Dry.r,.54), ink.r*ink.g);
return float4(lifted, rough);
"""


# The Vale procedural patch has +X east, +Y south tangents. Convert screen
# derivatives of the filtered height to slopes in those axes, in metres.
TRACK_HEIGHT = """
float3 ink = saturate(float3(1.-TrackData.r,TrackData.g,TrackData.b));
float rim = ink.b * (1.-smoothstep(.22,.83,ink.r));
float heightM = .023*rim - .046*ink.g - .019*ink.r*ink.g;
"""

GROOVE = """
float2 dx = ddx(LocationCm.xy*.01);
float2 dy = ddy(LocationCm.xy*.01);
float det = dx.x*dy.y - dx.y*dy.x;
/* HEIGHT_METRES */
float2 slope = float2(dy.y,-dy.x)*ddx(heightM) + float2(-dx.y,dx.x)*ddy(heightM);
float fade = 1.-smoothstep(.075,.27,max(length(dx),length(dy)));
float2 uv = AreaUV.xy;
float enabled = all(uv>0.) && all(uv<1.) && abs(det)>1e-8 ? saturate(Amount)*fade : 0.;
float2 grad = slope*sign(det)/max(1.e-8,abs(det));
float2 relief = clamp(grad,-.32,.32)*enabled;
return any(relief) ? normalize(float3(Prior.xy-relief,Prior.z)) : Prior;
"""


def connect(mat, default_tex, *, prefix="Tread", surface=SURFACE, height=TRACK_HEIGHT, surface_inputs=None):
    """Call once after the normal ground graph is built, before recompile and save."""
    base = ue.MaterialProperty.MP_BASE_COLOR
    rough = ue.MaterialProperty.MP_ROUGHNESS
    normal = ue.MaterialProperty.MP_NORMAL
    old = [
        (
            lib.get_material_property_input_node(mat, p),
            lib.get_material_property_input_node_output_name(mat, p),
        )
        for p in (base, rough, normal)
    ]
    if not all(pair[0] for pair in old):
        raise ValueError("Expected a ground colour and roughness")

    def node(kind, x, y, **props):
        n = lib.create_material_expression(mat, kind, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def link(src, dst, name, port=""):
        if not lib.connect_material_expressions(src, port, dst, name):
            raise RuntimeError("Failed material connection " + name)

    def code(y, body, kind, **sources):
        result = node(ue.MaterialExpressionCustom, 560, y, code=body, output_type=kind)
        pins = []
        for name in sources:
            pin = ue.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        result.set_editor_property("inputs", pins)
        for name, (src, port) in sources.items():
            link(src, result, name, port)
        return result

    position = node(ue.MaterialExpressionWorldPosition, -750, 3580)
    area = node(
        ue.MaterialExpressionVectorParameter,
        -750,
        3840,
        parameter_name=prefix + "Area",
        default_value=ue.LinearColor(0, 0, 0, 0),
    )
    amount = node(
        ue.MaterialExpressionScalarParameter, -750, 4140, parameter_name=prefix + "Amount", default_value=0.0
    )
    uv = code(
        3300,
        "return (LocationCm.xy*float2(.01,-.01) - Area.xy)*Area.z;",
        ue.CustomMaterialOutputType.CMOT_FLOAT2,
        LocationCm=(position, ""),
        Area=(area, ""),
    )
    mask = node(
        ue.MaterialExpressionTextureSampleParameter2D,
        850,
        3350,
        parameter_name=prefix + "Mask",
        texture=default_tex,
        sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
        sampler_source=ue.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS,
    )
    link(uv, mask, "UVs")
    out = code(
        3910,
        surface,
        ue.CustomMaterialOutputType.CMOT_FLOAT4,
        Prior=old[0],
        Dry=old[1],
        TrackData=(mask, "RGB"),
        Amount=(amount, ""),
        AreaUV=(uv, ""),
        **(surface_inputs or {}),
    )
    groove = code(
        4440,
        GROOVE.replace("/* HEIGHT_METRES */", height),
        ue.CustomMaterialOutputType.CMOT_FLOAT3,
        Prior=old[2],
        TrackData=(mask, "RGB"),
        Amount=(amount, ""),
        AreaUV=(uv, ""),
        LocationCm=(position, ""),
    )
    if not lib.connect_material_property(groove, "", normal):
        raise RuntimeError("Unable to connect groove normals")
    outputs = []
    for p, rgb in ((base, True), (rough, False)):
        chan = node(
            ue.MaterialExpressionComponentMask, 1320, 3950 if rgb else 4180, r=rgb, g=rgb, b=rgb, a=not rgb
        )
        link(out, chan, "")
        if not lib.connect_material_property(chan, "", p):
            raise RuntimeError("Unable to connect " + str(p))
        outputs.append(chan)
    outputs.append(groove)
    return tuple(src for src, _ in old), tuple(outputs)
