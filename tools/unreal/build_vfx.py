"""Builds the Niagara combat effects (#904) by script, through the Unreal MCP server (CLAUDE.md rule 5: no hand-made graphs).
This file is the whole definition of the look's engine side; the art is Codex's combat package (#906, tools/art/court/COMBAT.md).

  Remove-Item <checkout>/Content/Fx -Recurse    # with the editor STOPPED: the editor will not delete an asset it has loaded
  pwsh tools/unreal/start_mcp_editor.ps1 -Map /Game/Maps/LookDev -Project <checkout>/Contention.uproject   # editor + MCP
  $env:UE_MCP_TIMEOUT = '600'                   # the start script leaves a short readiness timeout in the shell
  python tools/unreal/build_vfx.py [--tex-dir <art checkout>/Saved/Court/Combat/Import/Textures]   # exits non-zero on stack errors
  pwsh tools/unreal/start_mcp_editor.ps1 -Stop

Assets (Content/ is Perforce, never git), all under /Game/Fx:
  Textures/T_Fx*            Codex's six flipbooks: fireball, dirt column, heavy and light smoke, dust burst, fire loop (8 x 8 tiles,
                            the whole clip grows inside each tile, ground pivot). Linear for the emissive pair, sRGB for the rest.
                            Since #1163 T_FxSmokeHeavy holds Codex's Billow904 smoke_heavy.png (tools/art/court/BILLOW.md), put
                            in by tools/unreal/setup_smoke_heavy.py: after a rebuild from the Combat textures, run that again, or
                            pass a --tex-dir staged by tools/art/court/billow_kit.py.
  M_FxDirtColumn, M_FxSmokeHeavy, M_FxSmokeLight, M_FxDustBurst
                            lit translucent sprites: base colour = particle colour x atlas, opacity = atlas alpha x particle alpha,
                            soft where they meet the ground (depth fade), frames blended. (Six-way light from _rlt/_bbf: next.)
  M_FxFireball, M_FxFireLoop
                            unlit translucent: emissive = particle colour (HDR gain) x the linear atlas; the clip cools itself
  M_FxGlow                  unlit additive round glow (the old T_VfxGlow sprite): the flash
  M_FxDebris                opaque lit mesh particles: base colour = particle colour
  NS_FxShellImpact          the layered shell impact on open ground: flash and light, fireball, dirt column, debris (mesh, collides
                            with the ground), ground dust, lingering smoke. User.SoilColour (linear) tints the debris from the
                            ground the shell hit; User.Scale = the weapon's size (vfx.json column_m / 8 m) x the far-camera read (both set by the C++).
  Textures/T_FxFlip_*, M_FxFlip_*
                            Codex's follow-up flipbooks (--flip-dir): muzzle flashes (rifle, MG, big gun; unlit) and impact puffs
                            (dirt, brick, wood, metal; lit, round-masked). Never streamed. Instanced quads, not Niagara: per-instance
                            custom data R, G, B, alpha, age 0-1 picks the frame. `--flip-only` rebuilds just these (editor running),
                            `--flip-only --only dust_burst` one of them.
  Textures/T_FxFlip_dust_burst, M_FxFlip_dust_burst
                            #1046: a round's dust kick on open ground, from Codex's dust_burst (--tex-dir): lit, two-sided (drawn
                            mirrored on half the hits), its foot darkened by FootTint.
  Textures/T_FxWreckScorch, M_FxWreckScorch
                            the ground scorch under a kit wreck (#1041): Codex's wreck_scorch.png (--kills-dir, Saved/Court/Combat/
                            Kills, 1024 px, sRGB, straight alpha, centred). A deferred decal: base colour = the texture, opacity =
                            its alpha. AContentionBattleView lays one per wreck drawn with a kit body. `--scorch-only` rebuilds
                            just this (editor running).
The effects are cosmetic and play from the sim's events (ContentionVfxComponent::Blast, Muzzle, ImpactPuff); nothing here feeds a rule.
fx_interim_textures.py made the placeholder atlas used before #906; kept for tests without the art checkout.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ue_mcp  # noqa: E402

ROOT = "/Game/Fx"
NS = f"{ROOT}/NS_FxShellImpact"
# asset name -> (file in --tex-dir, sRGB). Codex's gas-sim flipbooks (#906, tools/art/court/COMBAT.md): 8 x 8 tiles of 256 px,
# row-major from top left, the whole clip in each tile (it grows inside the tile), straight alpha, ground pivot (0.5, 0.9609375).
TEXTURES = {
    "T_FxFireball": ("fireball.png", False),      # linear emissive
    "T_FxDirtColumn": ("dirt_column.png", True),
    "T_FxSmokeHeavy": ("smoke_heavy.png", True),  # lit sRGB fallback; the six-way _rlt/_bbf pair comes next
    "T_FxSmokeLight": ("smoke_light.png", True),
    "T_FxDustBurst": ("dust_burst.png", True),
    "T_FxFireLoop": ("fire_loop.png", False),     # linear emissive, loops
}
PIVOT = {"x": 0.5, "y": 0.9609375}
# Codex's follow-up flipbooks (Saved/Court/Combat/Followup): key -> (file in --flip-dir, emissive, round mask). Same 8 x 8 layout
# and ground pivot. Drawn by ContentionVfxComponent as instanced camera-facing quads (EKind::Flip), not Niagara: small arms fire
# hundreds of these a second, and one instanced mesh per book draws them all in one call. Per-instance custom data: R, G, B,
# alpha, age 0-1. Round mask: the impact puffs' later frames outgrow their tile (fire4); the wreck clips (#907) stay inside
# theirs (alpha 0 on every tile edge, measured) and are tall, so a round mask would cut their tops. An optional fourth flag, foot
# fade: the fire's frames are solid flame down to the tile's foot (made to stand in a building), a hard flat base on a hull
# deck or the ground (#907 w2), so the bottom eighth of the quad fades out.
FLIPBOOKS = {
    "flash_rifle": ("flash_rifle.png", True, False), "flash_mg": ("flash_mg.png", True, False),
    "flash_tank": ("flash_tank.png", True, False),
    "puff_dirt": ("puff_dirt.png", False, True), "puff_brick": ("puff_brick.png", False, True),
    "puff_wood": ("puff_wood.png", False, True), "puff_metal": ("puff_metal.png", False, True),
    "cookoff_jet": ("cookoff_jet.png", True, False), "building_fire": ("building_fire.png", True, False, True),
    "oil_column": ("oil_column.png", False, False), "building_smoke": ("building_smoke.png", False, False),
    # #904, the tank gun's blast: the muzzle gas ahead of the barrel and the dust it lifts round the hull (a ground-hugging dome
    # that sits on the tile's foot, so its base is faded rather than masked round).
    "puff_dust": ("puff_dust.png", False, True), "collapse_dust": ("collapse_dust.png", False, False, True),
}
# #1046: books drawn from Codex's main combat package (--tex-dir) rather than the follow-up pack: key -> file. dust_burst is a
# round's dust kick on open ground (ContentionVfxComponent::ImpactPuff): it stays inside its tile (alpha 0 on every tile edge,
# measured), so no round mask; drawn mirrored on half the hits, so two-sided; its foot is darkened (earth at the base).
TEX_FLIPBOOKS = {"dust_burst": "dust_burst.png"}
# Codex's six-way lighting maps for the lit smoke books (#904): linear, same grid; rlt = lit from the right, left, top; bbf = from
# below, behind (through the thin edges), in front. Alpha = density, as the colour atlas.
SIX_WAY = {"oil_column": ("oil_column_rlt.png", "oil_column_bbf.png"),
           "building_smoke": ("building_smoke_rlt.png", "building_smoke_bbf.png")}
GLOW_TEXTURE = "/Game/Vfx/Textures/T_VfxGlow.T_VfxGlow"   # setup_vfx.py's self-made round glow
DEBRIS_MESH = "/Game/Bench/Court/Combat/Debris/SM_fragment_clod_2.SM_fragment_clod_2"  # Codex #906 clod, 13 cm (combat_import.py)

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
        if call(f"{ASSET_TS}.exists", path=path):   # a referenced asset is not deleted, silently
            raise RuntimeError(f"{path} could not be deleted (still referenced?)")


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


# material key -> asset name (--skip-materials reuses them)
MATERIALS = {"dirt": "M_FxDirtColumn", "smoke_heavy": "M_FxSmokeHeavy", "smoke_light": "M_FxSmokeLight", "dust": "M_FxDustBurst",
             "fireball": "M_FxFireball", "fire_loop": "M_FxFireLoop", "glow": "M_FxGlow", "debris": "M_FxDebris"}


def lit_flipbook(name, tex, fade_cm=120.0):
    """Smoke, dust and soil: lit translucent, so the sun and sky shade it like the ground beside it. Base colour = particle colour x
    the atlas colour, opacity = atlas alpha x particle alpha, soft where it meets the ground (depth fade), frames blended."""
    m = Mat(name, BlendMode="BLEND_Translucent", ShadingModel="MSM_DefaultLit",
            TranslucencyLightingMode="TLM_VolumetricPerVertexNonDirectional", bUsedWithNiagaraSprites=True)
    atlas = m.node("TextureSampleParameterSubUV", ParameterName="Atlas", Texture=tex, bBlend=True)
    pc = m.node("ParticleColor")
    m.out(m.mul(atlas, "RGB", pc, "RGB"), "", "MP_BaseColor")
    fade = m.node("DepthFade", FadeDistanceDefault=fade_cm)
    m.link(m.mul(atlas, "A", pc, "A"), "", fade, "Opacity")
    m.out(fade, "", "MP_Opacity")
    m.out(m.node("Constant", R=1.0), "", "MP_Roughness")
    m.out(m.node("Constant", R=0.0), "", "MP_Specular")
    return m.finish()


def fire_flipbook(name, tex):
    """Fire: unlit, emissive = particle colour (HDR gain) x the linear atlas. The clip cools itself (Codex bakes the temperature)."""
    m = Mat(name, BlendMode="BLEND_Translucent", ShadingModel="MSM_Unlit", bUsedWithNiagaraSprites=True)
    atlas = m.node("TextureSampleParameterSubUV", ParameterName="Atlas", Texture=tex, bBlend=True)
    pc = m.node("ParticleColor")
    m.out(m.mul(pc, "RGB", atlas, "RGB"), "", "MP_EmissiveColor")
    fade = m.node("DepthFade", FadeDistanceDefault=80.0)
    m.link(m.mul(atlas, "A", pc, "A"), "", fade, "Opacity")
    m.out(fade, "", "MP_Opacity")
    return m.finish()


def six_way_shade(m, uv8, rlt_tex, bbf_tex):
    """0..1: how much of the sun reaches this texel of the smoke, from Codex's six-way maps (#904). The sun's direction (toward it, the
    sky atmosphere's light 0) in the quad's tangent space weights the six maps by how far it lies to each side; the weights are
    divided by their sum so a sun on any axis gives that map alone. SixWayAxes (1, 1, 1) flips an axis if the quad's tangents run the
    other way from the maps (right = +U, below = +V, front = toward the camera)."""
    sun = m.node("Transform", TransformSourceType="TRANSFORMSOURCE_World", TransformType="TRANSFORM_Tangent")
    m.link(m.node("SkyAtmosphereLightDirection"), "", sun, "")
    axes = m.node("VectorParameter", ParameterName="SixWayAxes", DefaultValue={"R": 1.0, "G": 1.0, "B": 1.0, "A": 1.0})
    lt = m.mul(sun, "", axes, "RGB")
    pos = m.node("Saturate")
    m.link(lt, "", pos, "")
    neg = m.node("Saturate")
    m.link(m.mul(lt, "", m.node("Constant", R=-1.0), ""), "", neg, "")

    def pick(src, channel):
        mask = m.node("ComponentMask", R=channel == "R", G=channel == "G", B=channel == "B", A=False)
        m.link(src, "", mask, "")
        return mask

    def vec3(a, b, c):
        ab = m.node("AppendVector")
        m.link(a, "", ab, "A")
        m.link(b, "", ab, "B")
        abc = m.node("AppendVector")
        m.link(ab, "", abc, "A")
        m.link(c, "", abc, "B")
        return abc

    w_rlt = vec3(pick(pos, "R"), pick(neg, "R"), pick(neg, "G"))      # right (+U), left, top (-V)
    w_bbf = vec3(pick(pos, "G"), pick(neg, "B"), pick(pos, "B"))      # below (+V), behind, front (+N, the camera side)
    rlt = m.node("TextureSampleParameter2D", ParameterName="SixWayRLT", Texture=rlt_tex, SamplerType="SAMPLERTYPE_LinearColor")
    bbf = m.node("TextureSampleParameter2D", ParameterName="SixWayBBF", Texture=bbf_tex, SamplerType="SAMPLERTYPE_LinearColor")
    m.link(uv8, "", rlt, "UVs")
    m.link(uv8, "", bbf, "UVs")
    d1 = m.node("DotProduct")
    m.link(rlt, "RGB", d1, "A")
    m.link(w_rlt, "", d1, "B")
    d2 = m.node("DotProduct")
    m.link(bbf, "RGB", d2, "A")
    m.link(w_bbf, "", d2, "B")
    lit = m.node("Add")
    m.link(d1, "", lit, "A")
    m.link(d2, "", lit, "B")
    absl = m.node("Abs")
    m.link(lt, "", absl, "")
    total = m.node("DotProduct")
    m.link(absl, "", total, "A")
    m.link(m.node("Constant3Vector", Constant={"R": 1.0, "G": 1.0, "B": 1.0, "A": 1.0}), "", total, "B")
    safe = m.node("Max")
    m.link(total, "", safe, "A")
    m.link(m.node("Constant", R=0.001), "", safe, "B")
    shade = m.node("Divide")
    m.link(lit, "", shade, "A")
    m.link(safe, "", shade, "B")
    # Lerp(SixWayShadow, 1, shade): the shadowed side keeps the sky's share; the volumetric lighting still sets the overall level.
    out = m.node("LinearInterpolate")
    m.link(m.node("ScalarParameter", ParameterName="SixWayShadow", DefaultValue=0.3), "", out, "A")
    m.link(m.node("Constant", R=1.0), "", out, "B")
    m.link(shade, "", out, "Alpha")
    return out


def flip_material(key, tex, emissive, round_mask, foot_fade=False, six_way=None, dark_foot=False, two_sided=False):
    """An instanced quad playing one of Codex's 8 x 8 flipbooks by its per-instance age (custom data 4, 0-1): frame = floor(age x 64),
    UV = (quad UV + (frame mod 8, floor(frame / 8))) / 8. Flashes: unlit, emissive = colour (HDR) x the linear atlas. Puffs: lit
    translucent like the shell impact's dust. Opacity = atlas alpha x alpha (custom data 3), soft at the ground. dark_foot: the
    colour is multiplied by FootTint at the tile's foot, rising to 1 a quarter of the tile up (#1046: dust darker and earthier at
    its base). two_sided: for a book the C++ mirrors with a negative width."""
    props = dict(BlendMode="BLEND_Translucent", bUsedWithInstancedStaticMeshes=True)
    if two_sided:
        props.update(TwoSided=True)
    props.update(ShadingModel="MSM_Unlit") if emissive else props.update(
        ShadingModel="MSM_DefaultLit", TranslucencyLightingMode="TLM_VolumetricPerVertexNonDirectional")
    m = Mat(f"M_FxFlip_{key}", **props)
    cd = [m.node("PerInstanceCustomData", DataIndex=i, ConstDefaultValue=1.0 if i < 4 else 0.0) for i in range(5)]
    rg = m.node("AppendVector")
    m.link(cd[0], "", rg, "A")
    m.link(cd[1], "", rg, "B")
    rgb = m.node("AppendVector")
    m.link(rg, "", rgb, "A")
    m.link(cd[2], "", rgb, "B")
    frame = m.node("Floor")
    m.link(m.mul(cd[4], "", m.node("Constant", R=63.99), ""), "", frame, "")
    col = m.node("Fmod")
    m.link(frame, "", col, "A")
    m.link(m.node("Constant", R=8.0), "", col, "B")
    row = m.node("Floor")
    m.link(m.mul(frame, "", m.node("Constant", R=0.125), ""), "", row, "")
    cell = m.node("AppendVector")
    m.link(col, "", cell, "A")
    m.link(row, "", cell, "B")
    uv = m.node("Add")
    m.link(m.node("TextureCoordinate"), "", uv, "A")
    m.link(cell, "", uv, "B")
    atlas = m.node("TextureSampleParameter2D", ParameterName="Atlas", Texture=tex)
    uv8 = m.mul(uv, "", m.node("Constant", R=0.125), "")
    m.link(uv8, "", atlas, "UVs")
    colour = m.mul(atlas, "RGB", rgb, "")
    if six_way:
        colour = m.mul(colour, "", six_way_shade(m, uv8, *six_way), "")
    if dark_foot:
        # V runs down the tile (foot at 0.96): up = saturate((0.96 - V) x 4), 0 at the foot, 1 a quarter of the tile above it.
        v = m.node("ComponentMask", R=False, G=True, B=False, A=False)
        m.link(m.node("TextureCoordinate"), "", v, "")
        rise = m.node("Subtract")
        m.link(m.node("Constant", R=0.96), "", rise, "A")
        m.link(v, "", rise, "B")
        up = m.node("Saturate")
        m.link(m.mul(rise, "", m.node("Constant", R=4.0), ""), "", up, "")
        shade = m.node("LinearInterpolate")
        m.link(m.node("VectorParameter", ParameterName="FootTint", DefaultValue={"R": 0.55, "G": 0.47, "B": 0.4, "A": 1.0}), "",
               shade, "A")
        m.link(m.node("Constant3Vector", Constant={"R": 1.0, "G": 1.0, "B": 1.0, "A": 1.0}), "", shade, "B")
        m.link(up, "", shade, "Alpha")
        colour = m.mul(colour, "", shade, "")
    m.out(colour, "", "MP_EmissiveColor" if emissive else "MP_BaseColor")
    alpha = m.mul(atlas, "A", cd[3], "")
    if round_mask:
        # Codex's later puff frames grow past their tile, so the atlas alpha ends on the tile's straight edges (fire4: brown
        # boxes). A soft round mask over the quad hides the cut: 1 inside 0.3 of the centre, 0 at 0.5.
        centre = m.node("Constant2Vector", R=0.5, G=0.55)
        d = m.node("Distance")
        m.link(m.node("TextureCoordinate"), "", d, "A")
        m.link(centre, "", d, "B")
        edge = m.node("Subtract")
        m.link(m.node("Constant", R=0.5), "", edge, "A")
        m.link(d, "", edge, "B")
        mask = m.node("Saturate")
        m.link(m.mul(edge, "", m.node("Constant", R=5.0), ""), "", mask, "")
        alpha = m.mul(alpha, "", mask, "")
    if foot_fade:
        # V runs down the tile: 0 at the top, 1 at the foot; 1 above 7/8 of the way down, 0 at the foot.
        v = m.node("ComponentMask", R=False, G=True, B=False, A=False)
        m.link(m.node("TextureCoordinate"), "", v, "")
        rest = m.node("OneMinus")
        m.link(v, "", rest, "")
        foot = m.node("Saturate")
        m.link(m.mul(rest, "", m.node("Constant", R=8.0), ""), "", foot, "")
        alpha = m.mul(alpha, "", foot, "")
    fade = m.node("DepthFade", FadeDistanceDefault=40.0)
    m.link(alpha, "", fade, "Opacity")
    m.out(fade, "", "MP_Opacity")
    if not emissive:
        m.out(m.node("Constant", R=1.0), "", "MP_Roughness")
        m.out(m.node("Constant", R=0.0), "", "MP_Specular")
    return m.finish()


def build_flipbooks(flip_dir, tex_dir, only=None):
    books = [(k, flip_dir, v) for k, v in FLIPBOOKS.items()]
    books += [(k, tex_dir, (f, False, False)) for k, f in TEX_FLIPBOOKS.items()]   # lit, no round mask
    if only:
        books = [b for b in books if b[0] in only]
        missing = set(only) - {b[0] for b in books}
        if missing:
            sys.exit(f"--only: no such book {sorted(missing)} (books: {sorted(FLIPBOOKS) + sorted(TEX_FLIPBOOKS)})")
    # Every source (and six-way map) is checked before the first book is deleted: a missing file leaves the project as it was,
    # never half rebuilt (#1046 review).
    missing = [p for key, src_dir, (file, *_) in books
               for p in [os.path.join(src_dir, file)] + [os.path.join(src_dir, f) for f in SIX_WAY.get(key, ())]
               if not os.path.isfile(p)]
    if missing:
        sys.exit(f"missing {[os.path.abspath(p) for p in missing]}: no book built (existing assets kept)")
    for key, src_dir, (file, emissive, round_mask, *foot) in books:
        src = os.path.abspath(os.path.join(src_dir, file))
        delete_if_exists(f"{ROOT}/M_FxFlip_{key}")   # users first, as in main
        name = f"T_FxFlip_{key}"
        delete_if_exists(f"{ROOT}/Textures/{name}")
        call(f"{TEX_TS}.import_file", folder_path=f"{ROOT}/Textures", asset_name=name, source_file=src.replace("\\", "/"))
        # Never streamed: a flash lives 0.1 s, far too short to wait for its mips; streamed in a short run it drew from a 32 px mip,
        # where the tiles bleed into each other (blurred blocks and a white triangle, fire3).
        set_props(obj(f"{ROOT}/Textures/{name}"), SRGB=not emissive, NeverStream=True, LODGroup="TEXTUREGROUP_Effects")
        call(f"{ASSET_TS}.save_assets", asset_paths=[f"{ROOT}/Textures/{name}"])
        six = None
        if key in SIX_WAY:
            six = []
            for side, file6 in zip(("RLT", "BBF"), SIX_WAY[key]):
                name6 = f"{name}_{side}"
                delete_if_exists(f"{ROOT}/Textures/{name6}")
                src6 = os.path.abspath(os.path.join(src_dir, file6))
                call(f"{TEX_TS}.import_file", folder_path=f"{ROOT}/Textures", asset_name=name6, source_file=src6.replace("\\", "/"))
                set_props(obj(f"{ROOT}/Textures/{name6}"), SRGB=False, NeverStream=True, LODGroup="TEXTUREGROUP_Effects")
                call(f"{ASSET_TS}.save_assets", asset_paths=[f"{ROOT}/Textures/{name6}"])
                six.append(obj(f"{ROOT}/Textures/{name6}"))
        dust = key in TEX_FLIPBOOKS
        flip_material(key, obj(f"{ROOT}/Textures/{name}"), emissive, round_mask, bool(foot and foot[0]), six, dark_foot=dust,
                      two_sided=dust)
        print(f"flipbook {key}: built")


WRECK_SCORCH = "M_FxWreckScorch"   # the C++ contract: ContentionUnitArt::WreckScorchMaterialPath


def wreck_scorch_source(kills_dir):
    """Codex's wreck_scorch.png in kills_dir (absolute: the editor resolves relative paths from its own folder), or None."""
    src = os.path.abspath(os.path.join(kills_dir, "wreck_scorch.png"))
    return src if os.path.isfile(src) else None


def build_wreck_scorch(src):
    """The ground scorch under a kit wreck (#1041): a translucent deferred decal, base colour = Codex's texture, opacity = its
    straight alpha, rough as dry soot. Never faded by the decal's lifetime: a wreck stays. src is wreck_scorch_source's
    path, checked before this deletes anything, so a checkout without the kill pack keeps the assets it has."""
    delete_if_exists(f"{ROOT}/{WRECK_SCORCH}")   # users first, as in main
    name = "T_FxWreckScorch"
    delete_if_exists(f"{ROOT}/Textures/{name}")
    call(f"{TEX_TS}.import_file", folder_path=f"{ROOT}/Textures", asset_name=name, source_file=src.replace("\\", "/"))
    # Never streamed: the scorch appears with the death, under the camera; a streamed first frame draws a low mip (setup_vfx.py
    # saw a blast scorch as a grey square). Clamped: the burn fades out inside the texture, its edges are clear.
    set_props(obj(f"{ROOT}/Textures/{name}"), SRGB=True, NeverStream=True, LODGroup="TEXTUREGROUP_Effects",
              AddressX="TA_Clamp", AddressY="TA_Clamp")
    call(f"{ASSET_TS}.save_assets", asset_paths=[f"{ROOT}/Textures/{name}"])
    m = Mat(WRECK_SCORCH, MaterialDomain="MD_DeferredDecal", BlendMode="BLEND_Translucent")
    tex = m.node("TextureSampleParameter2D", ParameterName="Scorch", Texture=obj(f"{ROOT}/Textures/{name}"))
    m.out(tex, "RGB", "MP_BaseColor")
    m.out(tex, "A", "MP_Opacity")
    m.out(m.node("Constant", R=0.95), "", "MP_Roughness")
    path = m.finish()
    print(f"wreck scorch: built {path}")
    return path


def build_materials(tex):
    mats = {
        "dirt": lit_flipbook(MATERIALS["dirt"], tex["T_FxDirtColumn"]),
        "smoke_heavy": lit_flipbook(MATERIALS["smoke_heavy"], tex["T_FxSmokeHeavy"], 200.0),
        "smoke_light": lit_flipbook(MATERIALS["smoke_light"], tex["T_FxSmokeLight"], 200.0),
        "dust": lit_flipbook(MATERIALS["dust"], tex["T_FxDustBurst"]),
        "fireball": fire_flipbook(MATERIALS["fireball"], tex["T_FxFireball"]),
        "fire_loop": fire_flipbook(MATERIALS["fire_loop"], tex["T_FxFireLoop"]),
    }

    # Flash: additive round glow.
    m = Mat(MATERIALS["glow"], BlendMode="BLEND_Additive", ShadingModel="MSM_Unlit", bUsedWithNiagaraSprites=True)
    glow = m.node("TextureSampleParameter2D", ParameterName="Glow", Texture=GLOW_TEXTURE)
    pc = m.node("ParticleColor")
    m.out(m.mul(m.mul(glow, "RGB", glow, "A"), "", m.mul(pc, "RGB", pc, "A"), ""), "", "MP_EmissiveColor")
    mats["glow"] = m.finish()

    # Debris: opaque, coloured per particle.
    m = Mat(MATERIALS["debris"], ShadingModel="MSM_DefaultLit", bUsedWithNiagaraMeshParticles=True, bUsedWithNiagaraSprites=True)
    pc = m.node("ParticleColor")
    # x0.4: freshly thrown subsoil is wet and dark, and a clod is mostly its shaded side; at the soil's own colour the sunlit
    # clods read as pale grey flecks against the dark smoke (r14, r15), where the references show dark ones
    m.out(m.mul(pc, "RGB", m.node("Constant", R=0.4), ""), "", "MP_BaseColor")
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
READ = linked("User.Scale", "/Script/Niagara.NiagaraFloat")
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
        """[lo, hi] per particle, times User.Scale (weapon size x distance read, set by the C++ per blast, #341)."""
        dyn = {"struct": ref("/Script/NiagaraEditor.NiagaraExt_StackInputData_DynamicInput")}
        self.set(script, module, inp, {**dyn, "value": {"dynamicInputAsset": ref(MULTIPLY_FLOAT)}})
        self.set(script, module, [inp, "A"], {**dyn, "value": {"dynamicInputAsset": ref(UNIFORM_RANGED)}})
        self.set(script, module, [inp, "A", "Minimum"], lo).set(script, module, [inp, "A", "Maximum"], hi)
        return self.set(script, module, [inp, "B"], READ)

    def read_size(self):
        """Sprite growth curve times User.Scale: the weapon's size and the read from far cameras."""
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

    def clip(self, material, tilt_deg):
        """One of Codex's clips (#906): the whole event grows inside each tile, so the sprite keeps its size, stands on its ground
        pivot, plays the 64 frames once over its life and stays upright (the template spins sprites 0-360, which laid r7's
        column on its side): rotation within +-tilt_deg. No push, no gravity: the motion is in the frames."""
        self.set(SPAWN, "InitializeParticle", "Sprite Rotation Angle Min", -tilt_deg)
        self.set(SPAWN, "InitializeParticle", "Sprite Rotation Angle Max", tilt_deg)
        self.set(SPAWN, "AddVelocity", "Velocity Speed", 0.0)
        self.set(UPDATE, "GravityForce", "Gravity", (0.0, 0.0, 0.0)).set(UPDATE, "Drag", "Drag", 0.0)
        self.flipbook(material)
        return self.renderer(0, PivotInUVSpace=PIVOT)


def build_system(mats):
    delete_if_exists(NS)
    call(f"{SYS_TS}.CreateNiagaraSystem", assetName=NS.rsplit("/", 1)[-1], assetPath=ROOT,
         templateSystem=ref("/Niagara/DefaultAssets/DefaultSystem.DefaultSystem"))
    for e in (call(f"{SYS_TS}.GetSystemSummary", system=ref(obj(NS))) or {}).get("emitters", []):
        call(f"{SYS_TS}.RemoveEmitter", emitterToRemove=loc(e["emitterName"]))
    call(f"{SYS_TS}.AddUserVariables", system=ref(obj(NS)), variablesToAdd=[
        {"name": "User.SoilColour", "description": "linear soil colour of the ground hit (column, debris, dust)",
         "type": {"classStructOrEnum": ref("/Script/CoreUObject.LinearColor")}, "defaultValue": value((0.12, 0.09, 0.06, 1.0))},
        {"name": "User.Scale", "description": "size and reach: the weapon's column_m / 8 m (81 mm) x the far-camera read scale (C++)",
         "type": {"classStructOrEnum": ref("/Script/Niagara.NiagaraFloat")}, "defaultValue": value(1.0)}])

    # 1. Flash: one white-orange glow for 0.08 s and a light of ~8 m radius (the light renderer reads the sprite's colour).
    e = Emitter("Flash", "SimpleSpriteBurst")
    e.burst(1).life(0.06, 0.06).colour((4.0, 2.0, 0.8, 1.0)).size(150.0, 150.0)  # r12: 18,9,3.5 burnt a white disk close up; r15: 7,3.6,1.4 at 220 still a 3 m white disc on sunlit grass
    e.set(SPAWN, "InitializeParticle", "UsePositionOffset", True).set(SPAWN, "InitializeParticle", "Position Offset", (0.0, 0.0, 120.0))
    e.renderer(0, Material=ref(mats["glow"]))
    e.add_renderer("NiagaraLightRendererProperties")
    # Particles.LightRadius is not written, so the radius is its default (100 cm) x RadiusScale; the colour is the sprite's.
    # Daylight: the ground barely lights up (r3 at 150 m: a full-strength pool read as a lamp), so diffuse is scaled down.
    e.renderer(1, RadiusScale=6.0, bUseInverseSquaredFalloff=False, DefaultExponent=2.0, bAffectsTranslucency=True, DiffuseScale=0.1)

    # Sizes: the 81 mm reference blast. Codex's content fills only part of its tile (r8 at Codex's medium band, 6-8 m sprites, gave a
    # 3 m column), so the sprites are sized for what the frames show against the reference stills: a dirt column 10-15 m high.
    # User.Scale (weapon size x far-camera read) scales them per blast. Lifetimes: the clip's own length (combat.json duration_s), a little spread.
    # 2. Fireball: two hot sprites, 0.5 s, a little apart so it is not one disc.
    e = Emitter("Fireball", "OmnidirectionalBurst")
    e.burst(2).life(0.3, 0.4).size(520.0, 640.0).colour((0.4, 0.2, 0.08, 0.8))  # 3-4 m fire at 81 mm; x3 white ring (r9), 15 m pink sheet (r13), white core at 45 m (r14): the atlas is bright on its own
    e.set(SPAWN, "ShapeLocation", "Sphere Radius", 60.0)
    e.grow([(0.0, 1.0), (1.0, 1.1)]).alpha([(0.0, 1.0), (1.0, 1.0)]).read_size()
    e.clip(mats["fireball"], 8.0)

    # 3. Dirt column: three of Codex's columns overlapping (its frames carry the jets and the thrown clods), 1.5 s.
    e = Emitter("Column", "OmnidirectionalBurst")
    e.burst(3).life(1.5, 1.9).colour((1.0, 1.0, 1.0, 1.0))
    # Tall and narrow: the reference columns stand 3-4 x higher than wide; Codex's square tiles gave a squat bush (r10).
    e.set(SPAWN, "InitializeParticle", "Sprite Size Mode", SIZE_RANDOM_NONUNIFORM)
    e.set(SPAWN, "InitializeParticle", "Sprite Size Min", (1300.0, 2600.0)).set(SPAWN, "InitializeParticle", "Sprite Size Max", (1600.0, 3200.0))
    e.set(SPAWN, "ShapeLocation", "Sphere Radius", 70.0)
    e.grow([(0.0, 1.0), (1.0, 1.1)]).alpha([(0.0, 1.0), (1.0, 1.0)]).read_size()
    e.clip(mats["dirt"], 7.0)

    # 4. Debris: clods thrown in a wide cone, falling under gravity and landing on the terrain (CPU ray-traced collision against
    # the battle view's ground mesh, which blocks queries on every channel). A GPU sim drew nothing in the uncooked game (r4).
    e = Emitter("Debris", "UpwardMeshBurst")
    e.burst(90).life(3.0, 4.0)
    e.set(SPAWN, "InitializeParticle", "Color Mode", COLOUR_DIRECT).colour(SOIL)
    # spawned above the crater lip: at ground height the depth collision stopped every clod on its first frame (r3)
    e.set(SPAWN, "InitializeParticle", "UsePositionOffset", True).set(SPAWN, "InitializeParticle", "Position Offset", (0.0, 0.0, 80.0))
    # Codex's 13 cm clod at 0.5-1.2: 6-16 cm lumps, specks at 40 m as the references' flecks (cubes read as boxes, r5 and r8)
    e.set(SPAWN, "InitializeParticle", "Mesh Uniform Scale Min", 0.5).set(SPAWN, "InitializeParticle", "Mesh Uniform Scale Max", 1.2)
    e.set(SPAWN, "AddVelocity", "Cone Axis", (0.0, 0.0, 1.0))
    e.ranged_read(SPAWN, "AddVelocity", "Velocity Speed", 700.0, 2600.0).set(SPAWN, "AddVelocity", "Cone Angle", 55.0)
    e.set(UPDATE, "Drag", "Drag", 0.3)   # the template's drag kept the clods inside the column (r5); clods are flung wide
    e.add_before_solver("Collision/Collision")   # the template already has gravity and drag
    e.renderer(0, Meshes=[{"mesh": ref(DEBRIS_MESH), "scale": {"x": 1, "y": 1, "z": 1}}], OverrideMaterials=[{"explicitMat": ref(mats["debris"])}],
               bOverrideMaterials=True)

    # 5. Ground dust: Codex's dust burst in a ring round the strike, rolling out slowly along the ground, 2 s. The atlas is near
    # white; in full sun it read as cotton wool over the column (r8), so it is tinted to dry soil and kept thin.
    e = Emitter("Dust", "OmnidirectionalBurst")
    e.burst(5).life(2.0, 2.6).size(900.0, 1200.0).colour((0.40, 0.36, 0.30, 0.55))
    e.set(SPAWN, "ShapeLocation", "Sphere Radius", 300.0)
    e.grow([(0.0, 1.0), (1.0, 1.25)]).alpha([(0.0, 1.0), (1.0, 1.0)]).read_size()
    e.clip(mats["dust"], 10.0)
    e.set(SPAWN, "AddVelocity", "Velocity Speed", 160.0).set(UPDATE, "Drag", "Drag", 1.0)

    # 6. Lingering smoke: Codex's heavy smoke from 0.35 s, its 8 s clip stretched over 10-14 s, rising slowly and leaning downwind.
    e = Emitter("Smoke", "OmnidirectionalBurst")
    e.burst(4, at=0.35).life(10.0, 14.0).size(1900.0, 2400.0).colour((0.55, 0.47, 0.38, 0.85))  # r9: blue-grey; refs brown-black
    e.set(SPAWN, "ShapeLocation", "Sphere Radius", 420.0)   # 150 cm stacked the three into one round blob (r10)
    e.grow([(0.0, 1.0), (1.0, 1.35)]).alpha([(0.0, 1.0), (0.85, 1.0), (1.0, 0.0)]).read_size()
    e.clip(mats["smoke_heavy"], 10.0)
    e.set(UPDATE, "GravityForce", "Gravity", (60.0, 20.0, 30.0)).set(UPDATE, "Drag", "Drag", 0.35)

    call(f"{ASSET_TS}.save_assets", asset_paths=[NS])
    state = call(f"{SYS_TS}.GetSystemCompileState", system=ref(obj(NS)))
    issues = call(f"{SYS_TS}.GetStackIssues", system=ref(obj(NS)))
    return state, issues


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tex-dir", default="Saved/Court/Combat/Import/Textures")  # Codex's package (CONTENTION_COMBAT)
    ap.add_argument("--skip-materials", action="store_true")
    ap.add_argument("--flip-dir", default="Saved/Court/Combat/Followup/Textures")  # Codex's follow-up pack
    ap.add_argument("--flip-only", action="store_true", help="build only the instanced flipbook materials (muzzle flashes, puffs)")
    ap.add_argument("--only", nargs="+", metavar="BOOK", help="with --flip-only: just these books (e.g. dust_burst)")
    ap.add_argument("--kills-dir", default="Saved/Court/Combat/Kills/Textures")  # Codex's vehicle kill pack (#907, #1041)
    ap.add_argument("--scorch-only", action="store_true", help="build only the wreck scorch decal (#1041)")
    args = ap.parse_args()
    # The scorch's source is checked before the editor is reached and anything deleted (#1041 review).
    scorch_src = wreck_scorch_source(args.kills_dir)
    if args.scorch_only and not scorch_src:
        sys.exit(f"{os.path.abspath(args.kills_dir)} has no wreck_scorch.png (Codex's kill pack, Saved/Court/Combat/Kills): "
                 "nothing deleted, nothing built")
    ue_mcp.connect()
    if args.only and not args.flip_only:
        sys.exit("--only needs --flip-only")
    if args.flip_only:
        build_flipbooks(args.flip_dir, args.tex_dir, args.only)
        return
    if args.scorch_only:
        build_wreck_scorch(scorch_src)
        return
    # Codex's crater material (#906 staging, combat_import.py) lacks the instanced-mesh usage flag; the map view draws craters as
    # instances, so without it the game falls back to the default material (grey craters, r12 barrage). Set it here until the
    # importer does.
    for m in ("/Game/Bench/Court/Combat/M_Loam",):
        if call(f"{ASSET_TS}.exists", path=m):
            set_props(obj(m), bUsedWithInstancedStaticMeshes=True)
            call(f"{MAT_TS}.recompile", material_or_function=ref(obj(m)))
            call(f"{ASSET_TS}.save_assets", asset_paths=[m])
    textures = {}
    if not args.skip_materials:
        # Users first: the editor refuses to delete a texture a material or the system still references (2026-12-15).
        delete_if_exists(NS)
        for name in MATERIALS.values():
            delete_if_exists(f"{ROOT}/{name}")
    for name, (file, srgb) in TEXTURES.items():
        src = os.path.abspath(os.path.join(args.tex_dir, file))  # the editor resolves relative paths from its own folder
        if not args.skip_materials:
            delete_if_exists(f"{ROOT}/Textures/{name}")
            call(f"{TEX_TS}.import_file", folder_path=f"{ROOT}/Textures", asset_name=name, source_file=src.replace("\\", "/"))
            set_props(obj(f"{ROOT}/Textures/{name}"), SRGB=srgb)
            call(f"{ASSET_TS}.save_assets", asset_paths=[f"{ROOT}/Textures/{name}"])   # import leaves it unsaved
        textures[name] = obj(f"{ROOT}/Textures/{name}")
    if args.skip_materials:
        mats = {k: obj(f"{ROOT}/{n}") for k, n in MATERIALS.items()}
    else:
        mats = build_materials(textures)
    if not args.skip_materials:
        build_flipbooks(args.flip_dir, args.tex_dir)
        if scorch_src:
            build_wreck_scorch(scorch_src)
        else:   # the rest of the effects do not need it: keep whatever scorch the project has and go on
            print(f"wreck scorch: skipped, no wreck_scorch.png in {os.path.abspath(args.kills_dir)} (existing assets kept)")
    state, issues = build_system(mats)
    print(f"compile: {state.get('aggregateStatus')}, errors {state.get('bHasErrors')}, warnings {state.get('bHasWarnings')}")
    errors = 0
    for i in issues.get("issues", []):
        if i["severity"] != "Info":   # version upgrade notes from the engine's templates are Info
            errors += i["severity"] == "Error"
            print(f"{i['severity']}: {i['location']['emitterName']} {i['stackDisplayPath']}: {i['shortDescription']}: "
                  f"{i['longDescription'][:300]} fixes={[f.get('description', f) if isinstance(f, dict) else f for f in i['fixes']]}")
    if errors or state.get("bHasErrors"):
        # A broken system crashes the game when ContentionVfxComponent loads it (2026-12-15): never hand one to a capture run.
        sys.exit(f"{errors} stack errors: the system is not usable; fix and rebuild")


if __name__ == "__main__":
    main()
