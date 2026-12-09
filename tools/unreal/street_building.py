"""The building material of the look-dev street (#462): one master material for every building of the Blender asset
pipeline, and one instance of it per surface layer of each building. Imported by import_street_assets.py (nothing
runs on import).

Why: the pipeline's hand-off textures bake a whole nine-storey block into one 4K image, 46 pixels to the metre: the
surface's grain is gone, and how dirty or worn a wall is was fixed when it was baked. Its layers manifest
(street_layers.py) says what each surface is instead: a CC0 tiling texture set (ambientCG, CC0 1.0, from the
CONTENTION_CC0 folder that tools/assets/fetch_cc0.py fills), a tint, and how much dirt and edge wear it takes from
the baked masks. This material rebuilds that shader (tools/art/pipeline/assetlib.py `layer_material`) in the engine:

  the surface   the layer's ambientCG set, box-projected in the mesh's own space, one repeat per TileM metres (so the
                pattern stays on the building when it is turned), times Tint; or Tint alone for a plain layer.
                The colour and roughness maps are read as they are; the relief comes from the set's normal map (the
                pipeline's preview bumps the height map instead).
  the masks     the asset's masks_aeg image on UV 0 (R ambient occlusion, 1 = open; G edge wear; B grime and streaks):
                  occluded = saturate((1 - R) * OCCLUDED_GAIN)
                  dirt     = saturate((occluded + B) * Dirt)        -> the colour goes to DirtColour, rougher
                  wear     = saturate(G * (1 - occluded) * Wear)    -> the colour goes to WearColour
                and R, squeezed into AO_FLOOR..1, is the ambient occlusion

and adds three things the pipeline's shader does not have, on textured layers only (LOOK; with texture_contrast 1
and the two macro numbers 0 it is the pipeline's shader again):
  TextureContrast   the scan's variation about its mean colour, stretched
  MacroDirt         patches of extra grime from a slow noise field over the whole building
  MacroTone         a slow drift of tone over the whole building

Under /Game/Environment/Street (Content/ lives in Perforce, never git):
  Building/M_StreetBuilding         the master for layers with a texture set
  Building/M_StreetBuilding_plain   the master for plain-colour layers (no texture reads but the masks)
  Building/T_StreetBuilding_mask    the masters' default mask (open, no wear, no grime), made here
  T_<set>_<map>                     the CC0 sets, shared with setup_street_map.py (imported here when not there yet)
  Assets/<id>/T_<id>_masks_aeg      the asset's masks
  Assets/<id>/MI_<id>_<layer>       one instance per layer; the mesh's material slot of that name takes it
"""
import os

import unreal

import level_rig
import street_layers
import vfx_textures

STREET_DIR = "/Game/Environment/Street"
BUILDING_DIR = f"{STREET_DIR}/Building"
MASTER = {True: "M_StreetBuilding", False: "M_StreetBuilding_plain"}   # textured -> asset name
OCCLUDED_GAIN = 2.0           # assetlib.py: how fast occlusion counts as dirt
DIRT_ROUGHNESS = 0.3          # assetlib.py: roughness added where the surface is fully dirty
AO_FLOOR = 0.35               # tools/art/pipeline/handoff.py AO_FLOOR: nothing is occluded to black
BLEND_SHARPNESS = 4.0         # box projection: |normal| to this power weighs the three planes
NORMAL_STRENGTH = 1.0         # default of the NormalStrength parameter
SMALLEST_MIP = 15.0           # a mip level past the last of any texture: the sampler clamps it to the 1 x 1 mip
STREET_MASKS = f"{STREET_DIR}/T_StreetMasks"   # setup_street_map.py's tiling noise (street_ground.build_masks)
# What this material adds to the pipeline's shader. Look constants: the masters' parameter defaults (every instance
# takes them), set by eye on the street's three cameras beside the concept frame.
LOOK = {
    "texture_contrast": 1.8,   # TextureContrast
    "macro_tile_m": 19.0,      # metres to one repeat of the slow fields
    "macro_patch": (0.55, 0.85),   # the grime field's levels between which a patch comes in (it is equalised: the
                                   # upper 45 % of a facade has some, the upper 15 % all of it)
    "macro_dirt": 0.35,        # MacroDirt: how much grime a full patch adds (as the masks' B does)
    "macro_tone": 0.12,        # MacroTone: the tone drifts by this share, darker and lighter
}

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
WRAP = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
SAMPLER = {"color": unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, "normal": unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
           "rough": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS}
PARAMETER = {"color": "Color", "normal": "Normal", "rough": "Rough"}   # map -> texture parameter name
F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
F2 = unreal.CustomMaterialOutputType.CMOT_FLOAT2
F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
F4 = unreal.CustomMaterialOutputType.CMOT_FLOAT4


def import_texture(asset_tools, source, folder, name, kind):
    """Import one image as a texture asset; kind is "color" (sRGB), "normal" or anything else (linear masks)."""
    task = unreal.AssetImportTask()
    level_rig.setp(task, filename=source, destination_path=folder, destination_name=name, automated=True,
                   replace_existing=True, save=False)
    asset_tools.import_asset_tasks([task])
    tex = unreal.load_asset(f"{folder}/{name}")
    if not isinstance(tex, unreal.Texture2D):
        raise SystemExit(f"import of {source} made no texture at {folder}/{name}")
    if kind == "color":
        level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_DEFAULT, srgb=True)
    elif kind == "normal":
        level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_NORMALMAP, srgb=False)
    else:
        level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_MASKS, srgb=False)
    eal.save_loaded_asset(tex)
    return tex


class Library:
    """The shared parts, each made once a run: the CC0 sets, the default mask and the two masters."""

    def __init__(self, asset_tools, cc0_root, default_set):
        """default_set: the CC0 set the texture parameters default to (a parameter with no texture does not
        compile); None when no layer has a texture."""
        self.asset_tools, self.cc0_root, self.default_set = asset_tools, cc0_root, default_set
        self._sets, self._masters, self._default_mask = {}, {}, None

    def texture_set(self, name):
        """{map: texture} of an ambientCG set. The assets are the ones setup_street_map.py makes (same folder, same
        names): a set that is already there is used as it is."""
        if name not in self._sets:
            out = {}
            sources = street_layers.cc0_files(self.cc0_root, name)
            for key, suffix in street_layers.CC0_MAPS:
                path = f"{STREET_DIR}/T_{name}_{suffix}"
                tex = unreal.load_asset(path) if eal.does_asset_exist(path) else None
                out[key] = tex or import_texture(self.asset_tools, sources[key], STREET_DIR, f"T_{name}_{suffix}", key)
            self._sets[name] = out
        return self._sets[name]

    def street_masks(self):
        tex = unreal.load_asset(STREET_MASKS) if eal.does_asset_exist(STREET_MASKS) else None
        if tex is None:
            raise SystemExit(f"{STREET_MASKS} is not built: run tools/unreal/setup_street_map.py first")
        return tex

    def default_mask(self):
        path = f"{BUILDING_DIR}/T_StreetBuilding_mask"
        if self._default_mask is None and eal.does_asset_exist(path):
            self._default_mask = unreal.load_asset(path)   # one flat colour: an earlier run's is the same texture
        if self._default_mask is None:
            out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Saved", "Street")
            os.makedirs(out_dir, exist_ok=True)
            source = os.path.abspath(os.path.join(out_dir, "T_StreetBuilding_mask.png"))
            vfx_textures.write_png(source, 4, 4, [1.0, 0.0, 0.0, 1.0] * 16)
            self._default_mask = import_texture(self.asset_tools, source, BUILDING_DIR, "T_StreetBuilding_mask", "mask")
        return self._default_mask

    def master(self, textured):
        if textured not in self._masters:
            self._masters[textured] = build_master(self, textured)
        return self._masters[textured]


def build_master(library, textured):
    """M_StreetBuilding (textured) or M_StreetBuilding_plain: see the module text. An existing master is emptied and
    rebuilt in place, so the instances of earlier imports keep their parent."""
    name = MASTER[textured]
    path = f"{BUILDING_DIR}/{name}"
    mat = unreal.load_asset(path) if eal.does_asset_exist(path) else None
    if mat is None:
        mat = library.asset_tools.create_asset(name, BUILDING_DIR, unreal.Material, unreal.MaterialFactoryNew())
    else:
        mel.delete_all_material_expressions(mat)
    # The normal leaves the graph in world space (it is built in the mesh's space from three projections).
    level_rig.setp(mat, used_with_nanite=True, tangent_space_normal=not textured)
    column = {"y": 0}

    def node(cls, x, **props):
        e = mel.create_material_expression(mat, cls, x, column["y"])
        column["y"] += 150
        level_rig.setp(e, **props)
        return e

    def link(a, out, b, inp):
        if not mel.connect_material_expressions(a, out, b, inp):
            raise RuntimeError(f"{name}: cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")

    def custom(description, out_type, code, inputs):
        """A Custom (HLSL) node; inputs is a list of (name, expression, output name)."""
        c = node(unreal.MaterialExpressionCustom, -500)
        pins = []
        for pin_name, _expr, _out in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", pin_name)
            pins.append(pin)
        level_rig.setp(c, description=description, output_type=out_type, inputs=pins, code=code)
        for pin_name, expr, out in inputs:
            link(expr, out, c, pin_name)
        return c

    def scalar(parameter, default):
        return node(unreal.MaterialExpressionScalarParameter, -900, parameter_name=parameter, default_value=default)

    def vector(parameter, default):
        return node(unreal.MaterialExpressionVectorParameter, -900, parameter_name=parameter,
                    default_value=unreal.LinearColor(*default, 1.0))

    masks = node(unreal.MaterialExpressionTextureSampleParameter2D, -900, parameter_name="Mask",
                 texture=library.default_mask(), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    if textured:
        defaults = library.texture_set(library.default_set)
        # The mesh's own space, so the pattern is fixed to the building: position in centimetres, and the normal.
        world = node(unreal.MaterialExpressionWorldPosition, -1900)
        local = node(unreal.MaterialExpressionTransformPosition, -1750,
                     transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
                     transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
        link(world, "", local, "")
        normal_ws = node(unreal.MaterialExpressionVertexNormalWS, -1900)
        normal_local = node(unreal.MaterialExpressionTransform, -1750,
                            transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
                            transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
        link(normal_ws, "", normal_local, "")
        tile = scalar("TileM", 2.0)
        # One plane per axis the surface can face. U runs along a horizontal axis and V down the wall (texture rows
        # run downwards), so a set with a direction (boards, courses of brick) stands upright.
        planes = {axis: custom(f"Plane{axis}", F2, f"return {uv} * (0.01 / max(Tile, 0.01));",
                               [("P", local, ""), ("Tile", tile, "")])
                  for axis, uv in (("X", "float2(P.y, -P.z)"), ("Y", "float2(P.x, -P.z)"), ("Z", "float2(P.x, P.y)"))}
        weights = custom("BoxWeights", F3,
                         f"float3 w = pow(abs(normalize(N)), {BLEND_SHARPNESS:.1f}); return w / max(w.x + w.y + w.z, 1e-4);",
                         [("N", normal_local, "")])

        def samples(key):
            out = {}
            for axis, uv in planes.items():
                s = node(unreal.MaterialExpressionTextureSampleParameter2D, -1100, parameter_name=PARAMETER[key],
                         texture=defaults[key], sampler_type=SAMPLER[key], sampler_source=WRAP)
                link(uv, "", s, "UVs")
                out[axis] = s
            return out

        def blended(key, out_type, out):
            s = samples(key)
            return custom(f"Box{PARAMETER[key]}", out_type, "return X * W.x + Y * W.y + Z * W.z;",
                          [("X", s["X"], out), ("Y", s["Y"], out), ("Z", s["Z"], out), ("W", weights, "")])

        # The set's mean colour is its smallest mip. Around it the scan's own variation is stretched by
        # TextureContrast (1 = the scan as it is, the pipeline's preview): ambientCG sets are flat, and at the
        # pipeline's tints a wall read as one tone from every camera.
        mean = node(unreal.MaterialExpressionTextureSampleParameter2D, -1100, parameter_name=PARAMETER["color"],
                    texture=defaults["color"], sampler_type=SAMPLER["color"], sampler_source=WRAP,
                    mip_value_mode=unreal.TextureMipValueMode.TMVM_MIP_LEVEL, const_mip_value=SMALLEST_MIP)
        base = custom("Contrast", F3, "return max(Mean + (Scan - Mean) * K, 0.0);",
                      [("Scan", blended("color", F3, ""), ""), ("Mean", mean, ""),
                       ("K", scalar("TextureContrast", LOOK["texture_contrast"]), "")])
        rough = blended("rough", F1, "R")
        # Slow fields over the whole building (the street's own tiling noise, T_StreetMasks G and B, read through the
        # same box projection): patches of extra grime, and a drift of tone, so a facade is not one even sheet at
        # 150 m. x = grime patches, y = tone.
        field_uv = {axis: custom(f"Field{axis}", F2, f"return UV * (Tile / {LOOK['macro_tile_m']:.1f});",
                                 [("UV", uv, ""), ("Tile", tile, "")]) for axis, uv in planes.items()}
        f = {}
        for axis, uv in field_uv.items():
            f[axis] = node(unreal.MaterialExpressionTextureSample, -1100, texture=library.street_masks(),
                           sampler_type=SAMPLER["rough"], sampler_source=WRAP)
            link(uv, "", f[axis], "UVs")
        field = custom("BoxField", F2, "return (X * W.x + Y * W.y + Z * W.z).gb;",
                       [("X", f["X"], ""), ("Y", f["Y"], ""), ("Z", f["Z"], ""), ("W", weights, "")])
        # Each projection's tangent normal tilts the surface along its plane's U and V (the planes above); the
        # result is in the mesh's space and goes to world space.
        n = samples("normal")
        bent = custom("BoxNormal", F3, (
            "float3 tilt = W.x * float3(0.0, X.x, -X.y) + W.y * float3(Y.x, 0.0, -Y.y) + W.z * float3(Z.x, Z.y, 0.0);\n"
            "return normalize(normalize(N) + tilt * Strength);"),
            [("X", n["X"], ""), ("Y", n["Y"], ""), ("Z", n["Z"], ""), ("W", weights, ""), ("N", normal_local, ""),
             ("Strength", scalar("NormalStrength", NORMAL_STRENGTH), "")])
        normal_out = node(unreal.MaterialExpressionTransform, -300,
                          transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                          transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        link(bent, "", normal_out, "")
        mel.connect_material_property(normal_out, "", unreal.MaterialProperty.MP_NORMAL)
    else:
        base = node(unreal.MaterialExpressionConstant3Vector, -700, constant=unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
        rough = node(unreal.MaterialExpressionConstant, -700, r=1.0)
        field = node(unreal.MaterialExpressionConstant2Vector, -700, r=0.0, g=0.5)   # no patches, even tone

    patch = LOOK["macro_patch"]
    surface = custom("Surface", F4, (
        f"float occluded = saturate((1.0 - M.r) * {OCCLUDED_GAIN:.2f});\n"
        f"float patch = smoothstep({patch[0]:.3f}, {patch[1]:.3f}, F.x) * MacroDirt;\n"
        "float dirt = saturate((occluded + M.b + patch) * Dirt);\n"
        "float wear = saturate(M.g * (1.0 - occluded) * Wear);\n"
        "float3 c = Base * Tint * (1.0 + (F.y - 0.5) * 2.0 * MacroTone);\n"
        "c = lerp(c, WearColour, wear);\n"
        "c = lerp(c, DirtColour, dirt);\n"
        f"return float4(c, saturate(R * Roughness + dirt * {DIRT_ROUGHNESS:.2f}));"),
        [("M", masks, ""), ("Base", base, ""), ("R", rough, ""), ("F", field, ""),
         ("MacroDirt", scalar("MacroDirt", LOOK["macro_dirt"]), ""),
         ("MacroTone", scalar("MacroTone", LOOK["macro_tone"]), ""),
         ("Tint", vector("Tint", (0.6, 0.6, 0.6)), ""),
         ("WearColour", vector("WearColour", (0.42, 0.40, 0.37)), ""),
         ("DirtColour", vector("DirtColour", (0.035, 0.030, 0.024)), ""),
         ("Roughness", scalar("Roughness", 1.0), ""), ("Dirt", scalar("Dirt", 0.7), ""),
         ("Wear", scalar("Wear", 0.35), "")])
    colour = node(unreal.MaterialExpressionComponentMask, -300, r=True, g=True, b=True, a=False)
    link(surface, "", colour, "")
    roughness = node(unreal.MaterialExpressionComponentMask, -300, r=False, g=False, b=False, a=True)
    link(surface, "", roughness, "")
    occlusion = custom("Occlusion", F1, f"return {AO_FLOOR:.2f} + {1.0 - AO_FLOOR:.2f} * M.r;", [("M", masks, "")])
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(roughness, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(occlusion, "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    mel.connect_material_property(scalar("Metallic", 0.0), "", unreal.MaterialProperty.MP_METALLIC)
    mel.connect_material_property(scalar("Specular", 0.5), "", unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def slot_names(mesh):
    return [str(m.get_editor_property("material_slot_name")) for m in mesh.get_editor_property("static_materials")]


def apply_layers(library, asset, layers, folder, mesh, warn):
    """Give `mesh` (in `folder`) the building material: import the asset's masks, make one instance per layer that a
    material slot names, and set it on that slot. A slot with no layer keeps the material it has. Returns the number
    of slots set."""
    asset_id = asset["id"]
    names = slot_names(mesh)
    plan, warnings = street_layers.slot_plan(names, layers["layers"])
    for line in warnings:
        warn(f"asset {asset_id}: {line}")
    mask = import_texture(library.asset_tools, layers["mask"], folder, f"T_{asset_id}_masks_aeg", "mask")
    made = {}
    for slot, layer in enumerate(plan):
        if layer is None:
            continue
        if layer["name"] not in made:
            made[layer["name"]] = build_instance(library, asset_id, layer, layers["dirt_rgb"], folder, mask)
        mesh.set_material(slot, made[layer["name"]])   # (the static_materials array hands back copies: set_material)
    eal.save_loaded_asset(mesh)
    textured = sum(1 for layer in layers["layers"]
                   if layer["name"] in made and street_layers.instance_parameters(layer, layers["dirt_rgb"])["textured"])
    unreal.log(f"CONTENTION street asset {asset_id}: building material on {sum(p is not None for p in plan)} of "
               f"{len(names)} slots ({len(made)} layers, {textured} textured)")
    return len(made)


def build_instance(library, asset_id, layer, dirt_rgb, folder, mask):
    name = f"MI_{asset_id}_{layer['name']}"
    if eal.does_asset_exist(f"{folder}/{name}") and not eal.delete_asset(f"{folder}/{name}"):
        raise SystemExit(f"asset {asset_id}: cannot replace {folder}/{name}")
    p = street_layers.instance_parameters(layer, dirt_rgb)
    mi = library.asset_tools.create_asset(name, folder, unreal.MaterialInstanceConstant,
                                          unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, library.master(p["textured"]))
    textures = {"Mask": mask}
    if p["textured"]:
        textures.update({PARAMETER[key]: tex for key, tex in library.texture_set(layer["texture"]).items()})
    for key, tex in textures.items():
        mel.set_material_instance_texture_parameter_value(mi, key, tex)
    for key, value in p["scalars"].items():
        mel.set_material_instance_scalar_parameter_value(mi, key, value)
    for key, value in p["vectors"].items():
        mel.set_material_instance_vector_parameter_value(mi, key, unreal.LinearColor(*value, 1.0))
    mel.update_material_instance(mi)
    # The setters' return value says nothing (it was false on every successful set, engine 5.8): read every value
    # back instead.
    failed = [key for key, tex in textures.items() if mel.get_material_instance_texture_parameter_value(mi, key) != tex]
    failed += [key for key, value in p["scalars"].items()
               if abs(mel.get_material_instance_scalar_parameter_value(mi, key) - value) > 1e-4]
    for key, value in p["vectors"].items():
        got = mel.get_material_instance_vector_parameter_value(mi, key)
        if max(abs(got.r - value[0]), abs(got.g - value[1]), abs(got.b - value[2])) > 1e-4:
            failed.append(key)
    if failed:
        raise SystemExit(f"asset {asset_id}: {name}: could not set {', '.join(failed)} (not a parameter of "
                         f"{MASTER[p['textured']]}?)")
    eal.save_loaded_asset(mi)
    return mi
