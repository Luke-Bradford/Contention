"""Builds the Niagara combat effects (#904) by script, through the Unreal MCP server (CLAUDE.md rule 5: no hand-made graphs).
Re-runnable: every asset it makes is deleted and made again, so this file is the whole definition of the look's engine side.

  pwsh tools/unreal/start_mcp_editor.ps1 -Map /Game/Maps/LookDev -Project <checkout>/Contention.uproject   # editor + MCP
  python tools/unreal/fx_interim_textures.py --out Saved/Fx/904/tex                            # interim atlas
  python tools/unreal/build_vfx.py [--tex-dir Saved/Fx/904/tex]
  pwsh tools/unreal/start_mcp_editor.ps1 -Stop

Assets (Content/ is Perforce, never git), all under /Game/Fx:
  Textures/T_FxSmoke        8 x 8 smoke flipbook (RGB baked light, A opacity). The interim atlas from fx_interim_textures.py until the
                            art atlases from the Blender gas sims arrive (docs/art/claude-brief.md); then only TEXTURES changes.
  M_FxSmoke                 lit translucent sprite: base colour = particle colour x atlas light, opacity = atlas alpha x particle alpha,
                            soft where it meets the ground (depth fade). Sub-image blending between flipbook frames.
  M_FxFire                  unlit translucent sprite: emissive = particle colour (HDR) x atlas, cooling with age (particle relative time)
  M_FxGlow                  unlit additive round glow (the old T_VfxGlow sprite): the flash
  M_FxDebris                opaque lit mesh particles: base colour = particle colour
  NS_FxShellImpact          the layered shell impact on open ground: flash and light, fireball, dirt column, debris (mesh, collides
                            with the scene depth), ground dust, lingering smoke. User parameter User.SoilColour (linear) tints the
                            column, debris and dust from the ground the shell hit (the C++ sets it from the surface it reads).
The effect is cosmetic and plays from the sim's Impact event (ContentionVfxComponent::Blast); nothing here feeds a rule.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ue_mcp  # noqa: E402

ROOT = "/Game/Fx"
NS = f"{ROOT}/NS_FxShellImpact"
TEXTURES = {"T_FxSmoke": "T_FxSmokeInterim.png"}  # asset name -> file in --tex-dir
GLOW_TEXTURE = "/Game/Vfx/Textures/T_VfxGlow.T_VfxGlow"   # setup_vfx.py's self-made round glow
DEBRIS_MESH = "/Engine/BasicShapes/Cube.Cube"              # interim clod until the art debris kit arrives

SYS_TS = "NiagaraToolsets.NiagaraToolset_System"
MAT_TS = "editor_toolset.toolsets.material.MaterialTools"
OBJ_TS = "editor_toolset.toolsets.object.ObjectTools"
ASSET_TS = "editor_toolset.toolsets.asset.AssetTools"
TEX_TS = "editor_toolset.toolsets.texture.TextureTools"
TEMPLATES = "/Niagara/DefaultAssets/Templates/Emitters"
MOD = "/Niagara/Modules"


def call(tool, **args):
    toolset, _, name = tool.rpartition(".")
    r = ue_mcp.tool("call_tool", {"toolset_name": toolset, "tool_name": name, "arguments": args})
    text = "".join(c.get("text", "") for c in r.get("content", []))
    if r.get("isError"):
        raise RuntimeError(f"{name}: {text[:2000]}")
    try:
        return json.loads(text).get("returnValue")
    except (ValueError, AttributeError):
        return text


def ref(path):
    return {"refPath": path}


def obj(path):
    """/Game/Fx/M_X -> /Game/Fx/M_X.M_X"""
    return path if "." in path.rsplit("/", 1)[-1] else f"{path}.{path.rsplit('/', 1)[-1]}"


def delete_if_exists(path):
    if call(f"{ASSET_TS}.exists", path=path):
        call(f"{ASSET_TS}.delete", path=path)


# ---------------------------------------------------------------------------------------------------------------- materials

def set_props(path, **values):
    call(f"{OBJ_TS}.set_properties", instance=ref(path), values=json.dumps(values))


class Mat:
    def __init__(self, name, **props):
        self.path = f"{ROOT}/{name}"
        delete_if_exists(self.path)
        call(f"{MAT_TS}.create_material", folder_path=ROOT, asset_name=name)
        self.obj = obj(self.path)
        set_props(self.obj, **props)
        self.n = 0

    def node(self, cls, **props):
        e = call(f"{MAT_TS}.add_expression", material_or_function=ref(self.obj),
                 expression_class=ref(f"/Script/Engine.MaterialExpression{cls}"), x=-400 - 250 * (self.n % 4), y=200 * (self.n // 4))
        self.n += 1
        path = e["refPath"]
        if props:
            set_props(path, **props)
        return path

    def link(self, src, out, dst, pin):
        call(f"{MAT_TS}.connect_expressions", from_expression=ref(src), from_output_name=out, to_expression=ref(dst), to_input_name=pin)

    def out(self, src, out, prop):
        call(f"{MAT_TS}.connect_to_output", expression=ref(src), output_name=out, material_property=prop)

    def mul(self, a, a_out, b, b_out):
        m = self.node("Multiply")
        self.link(a, a_out, m, "A")
        self.link(b, b_out, m, "B")
        return m

    def finish(self):
        call(f"{MAT_TS}.layout_expressions", material_or_function=ref(self.obj))
        call(f"{MAT_TS}.recompile", material_or_function=ref(self.obj))
        call(f"{ASSET_TS}.save_assets", asset_paths=[self.path])
        return self.obj


def build_materials(smoke_tex):
    mats = {}
    # Smoke, dust and soil: lit, so the sun and sky shade it like the ground beside it.
    m = Mat("M_FxSmoke", BlendMode="BLEND_Translucent", ShadingModel="MSM_DefaultLit",
            TranslucencyLightingMode="TLM_VolumetricPerVertexNonDirectional", bUsedWithNiagaraSprites=True)
    atlas = m.node("TextureSampleParameterSubUV", ParameterName="Atlas", Texture=smoke_tex, bBlend=True)
    pc = m.node("ParticleColor")
    m.out(m.mul(atlas, "RGB", pc, "RGB"), "", "MP_BaseColor")
    fade = m.node("DepthFade", FadeDistanceDefault=120.0)
    m.link(m.mul(atlas, "A", pc, "A"), "", fade, "Opacity")
    m.out(fade, "", "MP_Opacity")
    m.out(m.node("Constant", R=1.0), "", "MP_Roughness")
    m.out(m.node("Constant", R=0.0), "", "MP_Specular")
    mats["smoke"] = m.finish()

    # Fire: HDR particle colour x the flipbook, cooling as it ages ((1 - t)^2 on the emission).
    m = Mat("M_FxFire", BlendMode="BLEND_Translucent", ShadingModel="MSM_Unlit", bUsedWithNiagaraSprites=True)
    atlas = m.node("TextureSampleParameterSubUV", ParameterName="Atlas", Texture=smoke_tex, bBlend=True)
    pc = m.node("ParticleColor")
    age = m.node("ParticleRelativeTime")
    cool = m.node("OneMinus")
    m.link(age, "", cool, "")
    cool2 = m.mul(cool, "", cool, "")
    heat = m.mul(m.mul(pc, "RGB", atlas, "RGB"), "", cool2, "")
    m.out(heat, "", "MP_EmissiveColor")
    fade = m.node("DepthFade", FadeDistanceDefault=80.0)
    m.link(m.mul(atlas, "A", pc, "A"), "", fade, "Opacity")
    m.out(fade, "", "MP_Opacity")
    mats["fire"] = m.finish()

    # Flash: additive round glow.
    m = Mat("M_FxGlow", BlendMode="BLEND_Additive", ShadingModel="MSM_Unlit", bUsedWithNiagaraSprites=True)
    glow = m.node("TextureSampleParameter2D", ParameterName="Glow", Texture=GLOW_TEXTURE)
    pc = m.node("ParticleColor")
    m.out(m.mul(m.mul(glow, "RGB", glow, "A"), "", m.mul(pc, "RGB", pc, "A"), ""), "", "MP_EmissiveColor")
    mats["glow"] = m.finish()

    # Debris: opaque, coloured per particle.
    m = Mat("M_FxDebris", ShadingModel="MSM_DefaultLit", bUsedWithNiagaraMeshParticles=True, bUsedWithNiagaraSprites=True)
    pc = m.node("ParticleColor")
    m.out(pc, "RGB", "MP_BaseColor")
    m.out(m.node("Constant", R=0.95), "", "MP_Roughness")
    mats["debris"] = m.finish()
    return mats


# ------------------------------------------------------------------------------------------------------------------ niagara

def loc(emitter="", script="", module="", inputs=(), renderer=-1):
    return {"system": ref(obj(NS)), "emitterName": emitter, "scriptName": script, "moduleName": module,
            "rendererIndex": renderer, "inputNameStack": list(inputs)}


def value(v):
    """A Python value as a Niagara stack input value."""
    if isinstance(v, dict) and "struct" in v:
        return v
    if isinstance(v, bool):
        return {"struct": ref("/Script/Niagara.NiagaraBool"), "value": {"value": 1 if v else 0}}
    if isinstance(v, int):
        return {"struct": ref("/Script/Niagara.NiagaraInt32"), "value": {"value": v}}
    if isinstance(v, float):
        return {"struct": ref("/Script/Niagara.NiagaraFloat"), "value": {"value": v}}
    if isinstance(v, tuple) and len(v) == 2:
        return {"struct": ref("/Script/CoreUObject.Vector2f"), "value": {"x": v[0], "y": v[1]}}
    if isinstance(v, tuple) and len(v) == 3:
        return {"struct": ref("/Script/CoreUObject.Vector3f"), "value": {"x": v[0], "y": v[1], "z": v[2]}}
    if isinstance(v, tuple) and len(v) == 4:
        return {"struct": ref("/Script/CoreUObject.LinearColor"), "value": {"r": v[0], "g": v[1], "b": v[2], "a": v[3]}}
    raise TypeError(f"no Niagara value for {v!r}")


def enum(path, name, display):
    return {"struct": ref("/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum"),
            "value": {"enum": ref(path), "enumName": name, "displayName": display}}


def linked(name, type_path):
    return {"struct": ref("/Script/NiagaraEditor.NiagaraExt_StackInputData_Linked"),
            "value": {"linkedVariable": {"name": name, "type": {"classStructOrEnum": ref(type_path)}}}}


def curve(keys):
    """A float curve over normalised age: [(time, value), ...], cubic, auto tangents."""
    data = {"Curve": {"keys": [{"interpMode": "RCIM_Cubic", "tangentMode": "RCTM_Auto", "tangentWeightMode": "RCTWM_WeightedNone",
                                "time": t, "value": v, "arriveTangent": 0, "arriveTangentWeight": 0, "leaveTangent": 0,
                                "leaveTangentWeight": 0} for t, v in keys],
                      "defaultValue": 3.4028234663852886e+38, "preInfinityExtrap": "RCCE_Constant", "postInfinityExtrap": "RCCE_Constant"},
            "CurveAsset": "None", "bUseLUT": True, "bExposeCurve": False, "bOptimizeLUT": True, "bOverrideOptimizeThreshold": False,
            "OptimizeThreshold": 0.01, "ExposedName": "Float Curve"}
    return {"struct": ref("/Script/NiagaraEditor.NiagaraExt_StackInputData_DataInterface"), "value": {"propertyValues": json.dumps(data)}}


VELOCITY_MODE = "/Niagara/Enums/Utility/ENiagara_VelocityMode.ENiagara_VelocityMode"
IN_CONE = enum(VELOCITY_MODE, "ENiagara_VelocityMode::NewEnumerator2", "In Cone")
SIZE_RANDOM = enum("/Niagara/Enums/ENiagara_SizeScaleMode.ENiagara_SizeScaleMode", "ENiagara_SizeScaleMode::NewEnumerator1", "Random Uniform")
LIFE_RANDOM = enum("/Niagara/Enums/ENiagara_LifetimeMode.ENiagara_LifetimeMode", "ENiagara_LifetimeMode::NewEnumerator1", "Random")
SIZE_RANDOM_NONUNIFORM = enum("/Niagara/Enums/ENiagara_SizeScaleMode.ENiagara_SizeScaleMode", "ENiagara_SizeScaleMode::NewEnumerator2",
                              "Random Non-Uniform")
COLOUR_DIRECT = enum("/Niagara/Enums/ENiagara_ColorInitializationMode.ENiagara_ColorInitializationMode",
                     "ENiagara_ColorInitializationMode::NewEnumerator1", "Direct Set")
SOIL = linked("User.SoilColour", "/Script/CoreUObject.LinearColor")
UNIFORM_RANGED = "/Niagara/DynamicInputs/UniformRange/UniformRangedFloat.UniformRangedFloat"
MULTIPLY_FLOAT = "/Niagara/DynamicInputs/Multiply/Multiply_Float.Multiply_Float"
READ = linked("User.ReadScale", "/Script/Niagara.NiagaraFloat")
SPAWN, UPDATE, EM_UPDATE = "ParticleSpawnScript", "ParticleUpdateScript", "EmitterUpdateScript"


class Emitter:
    def __init__(self, name, template):
        self.name = name
        call(f"{SYS_TS}.AddEmitter", system=ref(obj(NS)), templateEmitter=ref(f"{TEMPLATES}/{template}.{template}"), emitterName=name)

    def set(self, script, module, inp, v):
        stack = inp if isinstance(inp, (list, tuple)) else [inp]
        call(f"{SYS_TS}.SetStackInputData", stackInputRef=loc(self.name, script, module, stack), inputData=value(v))
        return self

    def add(self, script, module_path):
        """Appends a module to the end of the stack (AddModule takes no position)."""
        top = call(f"{SYS_TS}.AddModule", moduleLocationRef=loc(self.name, script),
                   moduleAsset=ref(f"{MOD}/{module_path}.{module_path.rsplit('/', 1)[-1]}"))
        return top["moduleName"]

    def add_before_solver(self, module_path):
        """Forces and collision must run before SolveForcesAndVelocity: append, then move the solver back to the end."""
        name = self.add(UPDATE, module_path)
        self.remove(UPDATE, "SolveForcesAndVelocity")
        self.add(UPDATE, "Solvers/SolveForcesAndVelocity")
        return name

    def ranged(self, script, module, inp, lo, hi):
        """A float input drawn per particle from [lo, hi] (the UniformRangedFloat dynamic input)."""
        self.set(script, module, inp, {"struct": ref("/Script/NiagaraEditor.NiagaraExt_StackInputData_DynamicInput"),
                                       "value": {"dynamicInputAsset": ref(UNIFORM_RANGED)}})
        return self.set(script, module, [inp, "Minimum"], lo).set(script, module, [inp, "Maximum"], hi)

    def ranged_read(self, script, module, inp, lo, hi):
        """[lo, hi] per particle, times User.ReadScale (the distance read scale the C++ sets per blast, #341)."""
        dyn = {"struct": ref("/Script/NiagaraEditor.NiagaraExt_StackInputData_DynamicInput")}
        self.set(script, module, inp, {**dyn, "value": {"dynamicInputAsset": ref(MULTIPLY_FLOAT)}})
        self.set(script, module, [inp, "A"], {**dyn, "value": {"dynamicInputAsset": ref(UNIFORM_RANGED)}})
        self.set(script, module, [inp, "A", "Minimum"], lo).set(script, module, [inp, "A", "Maximum"], hi)
        return self.set(script, module, [inp, "B"], READ)

    def read_size(self):
        """Sprite growth curve times User.ReadScale, so the effect keeps its read from far cameras."""
        return self.set(UPDATE, "ScaleSpriteSize", ["Scale Factor", "Value", "Scale Curve"], READ)

    def remove(self, script, module):
        call(f"{SYS_TS}.RemoveModule", moduleToRemove=loc(self.name, script, module))

    def renderer(self, index=0, **props):
        call(f"{SYS_TS}.SetRendererData", renderer=loc(self.name, renderer=index), rendererData={"propertyValues": json.dumps(props)})
        return self

    def add_renderer(self, cls):
        r = call(f"{SYS_TS}.AddRenderer", newRendererLocation=loc(self.name), rendererClass=ref(f"/Script/Niagara.{cls}"))
        return r["index"] if isinstance(r, dict) and "index" in r else r

    def emitter(self, **props):
        call(f"{SYS_TS}.SetEmitterData", emitter=loc(self.name), emitterData={"propertyValues": json.dumps(props)})
        return self

    # common settings
    def burst(self, count, at=0.0):
        return self.set(EM_UPDATE, "SpawnBurst_Instantaneous", "Spawn Count", count).set(EM_UPDATE, "SpawnBurst_Instantaneous", "Spawn Time", at)

    def life(self, lo, hi):
        self.set(SPAWN, "InitializeParticle", "Lifetime Mode", LIFE_RANDOM)
        return self.set(SPAWN, "InitializeParticle", "Lifetime Min", lo).set(SPAWN, "InitializeParticle", "Lifetime Max", hi)

    def size(self, lo, hi):
        self.set(SPAWN, "InitializeParticle", "Sprite Size Mode", SIZE_RANDOM)
        return (self.set(SPAWN, "InitializeParticle", "Uniform Sprite Size Min", lo)
                .set(SPAWN, "InitializeParticle", "Uniform Sprite Size Max", hi))

    def colour(self, c):
        return self.set(SPAWN, "InitializeParticle", "Color", c)

    def grow(self, keys):
        return self.set(UPDATE, "ScaleSpriteSize", ["Scale Factor", "Value", "FloatCurve"], curve(keys))

    def alpha(self, keys):
        return self.set(UPDATE, "ScaleColor", ["Scale Alpha", "FloatCurve"], curve(keys))

    def flipbook(self, material):
        mod = self.add(UPDATE, "Update/SubUV/SubUVAnimation")
        self.set(UPDATE, mod, "Number Of Frames", 64.0)
        return self.renderer(0, Material=ref(material), SubImageSize={"x": 8, "y": 8}, bSubImageBlend=True, SortMode="ViewDistance")


def build_system(mats):
    delete_if_exists(NS)
    call(f"{SYS_TS}.CreateNiagaraSystem", assetName=NS.rsplit("/", 1)[-1], assetPath=ROOT,
         templateSystem=ref("/Niagara/DefaultAssets/DefaultSystem.DefaultSystem"))
    for e in (call(f"{SYS_TS}.GetSystemSummary", system=ref(obj(NS))) or {}).get("emitters", []):
        call(f"{SYS_TS}.RemoveEmitter", emitterToRemove=loc(e["emitterName"]))
    call(f"{SYS_TS}.AddUserVariables", system=ref(obj(NS)), variablesToAdd=[
        {"name": "User.SoilColour", "description": "linear soil colour of the ground hit (column, debris, dust)",
         "type": {"classStructOrEnum": ref("/Script/CoreUObject.LinearColor")}, "defaultValue": value((0.12, 0.09, 0.06, 1.0))},
        {"name": "User.ReadScale", "description": "size and reach multiplier for far cameras (ContentionVfx::ReadScale x read weight blast)",
         "type": {"classStructOrEnum": ref("/Script/Niagara.NiagaraFloat")}, "defaultValue": value(1.0)}])

    # 1. Flash: one white-orange glow for 0.08 s and a light of ~8 m radius (the light renderer reads the sprite's colour).
    e = Emitter("Flash", "SimpleSpriteBurst")
    e.burst(1).life(0.08, 0.08).colour((18.0, 9.0, 3.5, 1.0)).size(260.0, 260.0)
    e.set(SPAWN, "InitializeParticle", "UsePositionOffset", True).set(SPAWN, "InitializeParticle", "Position Offset", (0.0, 0.0, 120.0))
    e.renderer(0, Material=ref(mats["glow"]))
    e.add_renderer("NiagaraLightRendererProperties")
    # Particles.LightRadius is not written, so the radius is its default (100 cm) x RadiusScale; the colour is the sprite's.
    # Daylight: the ground barely lights up (r3 at 150 m: a full-strength pool read as a lamp), so diffuse is scaled down.
    e.renderer(1, RadiusScale=6.0, bUseInverseSquaredFalloff=False, DefaultExponent=2.0, bAffectsTranslucency=True, DiffuseScale=0.1)

    # 2. Fireball: a handful of hot, self-cooling flipbook sprites swelling out of the strike and rising.
    e = Emitter("Fireball", "OmnidirectionalBurst")
    e.burst(5).life(0.2, 0.4).size(90.0, 160.0).colour((5.0, 1.6, 0.35, 1.0))
    e.set(SPAWN, "ShapeLocation", "Sphere Radius", 60.0).set(SPAWN, "AddVelocity", "Velocity Speed", 420.0)
    e.set(UPDATE, "GravityForce", "Gravity", (0.0, 0.0, 250.0)).set(UPDATE, "Drag", "Drag", 4.0)
    e.grow([(0.0, 0.6), (0.3, 1.4), (1.0, 1.9)]).alpha([(0.0, 1.0), (0.6, 0.8), (1.0, 0.0)]).read_size()
    e.flipbook(mats["fire"])

    # 3. Dirt column: soil thrown up in a narrow cone (reference: a column 3-4 x taller than wide, brown-black), speeds spread
    # so the sprites string out into a column instead of a cap, slowing under drag and falling back, lit.
    e = Emitter("Column", "OmnidirectionalBurst")
    e.burst(54).life(2.4, 4.4).size(140.0, 260.0).colour(SOIL)
    e.set(SPAWN, "ShapeLocation", "Sphere Radius", 45.0)
    e.set(SPAWN, "AddVelocity", "Velocity Mode", IN_CONE).set(SPAWN, "AddVelocity", "Cone Axis", (0.0, 0.0, 1.0))
    e.ranged_read(SPAWN, "AddVelocity", "Velocity Speed", 500.0, 2300.0).set(SPAWN, "AddVelocity", "Cone Angle", 15.0)
    e.set(UPDATE, "GravityForce", "Gravity", (0.0, 0.0, -450.0)).set(UPDATE, "Drag", "Drag", 1.6)
    e.grow([(0.0, 0.6), (0.3, 1.4), (1.0, 2.6)]).alpha([(0.0, 1.0), (0.6, 0.85), (1.0, 0.0)]).read_size()
    e.flipbook(mats["smoke"])

    # 3b. Jets: the fibrous vertical grain of a real column (reference ref_01/ref_05): fast, narrow sprites stretched along their
    # velocity, shooting up through the column and thinning in about a second.
    e = Emitter("Jets", "OmnidirectionalBurst")
    e.burst(26).life(0.6, 1.3).colour(SOIL)
    e.set(SPAWN, "InitializeParticle", "Sprite Size Mode", SIZE_RANDOM_NONUNIFORM)
    e.set(SPAWN, "InitializeParticle", "Sprite Size Min", (40.0, 260.0))
    e.set(SPAWN, "InitializeParticle", "Sprite Size Max", (90.0, 560.0))
    e.set(SPAWN, "ShapeLocation", "Sphere Radius", 30.0)
    e.set(SPAWN, "AddVelocity", "Velocity Mode", IN_CONE).set(SPAWN, "AddVelocity", "Cone Axis", (0.0, 0.0, 1.0))
    e.ranged_read(SPAWN, "AddVelocity", "Velocity Speed", 1400.0, 3200.0).set(SPAWN, "AddVelocity", "Cone Angle", 18.0)
    e.set(UPDATE, "GravityForce", "Gravity", (0.0, 0.0, -800.0)).set(UPDATE, "Drag", "Drag", 2.2)
    e.grow([(0.0, 0.8), (1.0, 1.6)]).alpha([(0.0, 1.0), (0.5, 0.7), (1.0, 0.0)]).read_size()
    e.flipbook(mats["smoke"])
    e.renderer(0, Alignment="VelocityAligned")

    # 4. Debris: clods thrown in a wide cone, falling under gravity and landing on the terrain (CPU ray-traced collision against
    # the battle view's ground mesh, which blocks queries on every channel). A GPU sim drew nothing in the uncooked game (r4).
    e = Emitter("Debris", "UpwardMeshBurst")
    e.burst(90).life(3.0, 4.0)
    e.set(SPAWN, "InitializeParticle", "Color Mode", COLOUR_DIRECT).colour(SOIL)
    # spawned above the crater lip: at ground height the depth collision stopped every clod on its first frame (r3)
    e.set(SPAWN, "InitializeParticle", "UsePositionOffset", True).set(SPAWN, "InitializeParticle", "Position Offset", (0.0, 0.0, 80.0))
    # 5-15 cm: at 40 m a speck of 2-4 px, as the references' flecks; larger cubes read as boxes (r5)
    e.set(SPAWN, "InitializeParticle", "Mesh Uniform Scale Min", 0.05).set(SPAWN, "InitializeParticle", "Mesh Uniform Scale Max", 0.15)
    e.set(SPAWN, "AddVelocity", "Cone Axis", (0.0, 0.0, 1.0))
    e.ranged_read(SPAWN, "AddVelocity", "Velocity Speed", 700.0, 2600.0).set(SPAWN, "AddVelocity", "Cone Angle", 55.0)
    e.set(UPDATE, "Drag", "Drag", 0.3)   # the template's drag kept the clods inside the column (r5); clods are flung wide
    e.add_before_solver("Collision/Collision")   # the template already has gravity and drag
    e.renderer(0, Meshes=[{"mesh": ref(DEBRIS_MESH), "scale": {"x": 1, "y": 1, "z": 1}}], OverrideMaterials=[{"explicitMat": ref(mats["debris"])}],
               bOverrideMaterials=True)

    # 5. Ground dust: a low skirt pushed out along the ground, pale soil, a few seconds.
    e = Emitter("Dust", "OmnidirectionalBurst")
    e.burst(12).life(2.2, 3.4).size(220.0, 360.0).colour(SOIL)
    e.set(SPAWN, "ShapeLocation", "Sphere Radius", 140.0).ranged_read(SPAWN, "AddVelocity", "Velocity Speed", 550.0, 750.0)
    e.set(SPAWN, "AddVelocity", "Origin Offset", (0.0, 0.0, 250.0))  # push out from a point above: outward and down
    e.set(UPDATE, "GravityForce", "Gravity", (0.0, 0.0, 0.0)).set(UPDATE, "Drag", "Drag", 2.6)
    e.grow([(0.0, 0.6), (1.0, 2.2)]).alpha([(0.0, 0.0), (0.08, 0.55), (1.0, 0.0)]).read_size()
    e.flipbook(mats["smoke"])

    # 6. Lingering smoke: what hangs over the strike once the column falls, rising slowly and leaning downwind.
    e = Emitter("Smoke", "OmnidirectionalBurst")
    e.burst(9, at=0.35).life(9.0, 14.0).size(300.0, 480.0).colour((0.17, 0.13, 0.09, 0.45))
    e.set(SPAWN, "ShapeLocation", "Sphere Radius", 150.0).set(SPAWN, "AddVelocity", "Velocity Speed", 120.0)
    e.set(UPDATE, "GravityForce", "Gravity", (60.0, 20.0, 35.0)).set(UPDATE, "Drag", "Drag", 0.35)
    e.grow([(0.0, 0.7), (0.4, 1.8), (1.0, 3.0)]).alpha([(0.0, 0.0), (0.06, 0.9), (0.5, 0.6), (1.0, 0.0)]).read_size()
    e.flipbook(mats["smoke"])

    call(f"{ASSET_TS}.save_assets", asset_paths=[NS])
    state = call(f"{SYS_TS}.GetSystemCompileState", system=ref(obj(NS)))
    issues = call(f"{SYS_TS}.GetStackIssues", system=ref(obj(NS)))
    return state, issues


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tex-dir", default="Saved/Fx/904/tex")
    ap.add_argument("--skip-materials", action="store_true")
    args = ap.parse_args()
    ue_mcp.connect()
    textures = {}
    for name, file in TEXTURES.items():
        src = os.path.abspath(os.path.join(args.tex_dir, file))  # the editor resolves relative paths from its own folder
        if not args.skip_materials:
            delete_if_exists(f"{ROOT}/Textures/{name}")
            call(f"{TEX_TS}.import_file", folder_path=f"{ROOT}/Textures", asset_name=name, source_file=src.replace("\\", "/"))
            call(f"{ASSET_TS}.save_assets", asset_paths=[f"{ROOT}/Textures/{name}"])   # import leaves it unsaved
        textures[name] = obj(f"{ROOT}/Textures/{name}")
    if args.skip_materials:
        mats = {k: obj(f"{ROOT}/{n}") for k, n in (("smoke", "M_FxSmoke"), ("fire", "M_FxFire"), ("glow", "M_FxGlow"), ("debris", "M_FxDebris"))}
    else:
        mats = build_materials(textures["T_FxSmoke"])
    state, issues = build_system(mats)
    print(f"compile: {state.get('aggregateStatus')}, errors {state.get('bHasErrors')}, warnings {state.get('bHasWarnings')}")
    for i in issues.get("issues", []):
        if i["severity"] != "Info":   # version upgrade notes from the engine's templates are Info
            print(f"{i['severity']}: {i['location']['emitterName']} {i['stackDisplayPath']}: {i['shortDescription']}: "
                  f"{i['longDescription'][:300]} fixes={[f.get('description', f) if isinstance(f, dict) else f for f in i['fixes']]}")


if __name__ == "__main__":
    main()
