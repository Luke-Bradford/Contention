"""Unreal side of the street's crater and tree material overrides (#596): street_overrides_plan.py has the formulas and the
reasons. Run from setup_street_map.py (nothing runs on import).

Each override is a material of its own at /Game/Environment/Street/M_StreetOverride_<id>, built from the textures the art
pipeline's import made for that asset (/Game/Environment/Street/Assets/<id>/T_<id>_base_color, _normal, _orm), and put on the
instanced mesh's component in the level; the imported asset's own material is not touched. A rebuild empties and rebuilds
the material in place, so the level's components keep pointing at it.
Cosmetic only (golden rule 3).
"""
import unreal

import level_rig
import street_fought_plan
import street_overrides_plan

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
ASSET_ROOT = "/Game/Environment/Street/Assets"
FOLDER = "/Game/Environment/Street"
HASH = "frac(sin(dot(floor(P.xy * 0.2), float2(12.9898, 78.233))) * 43758.5453)"   # a fixed stipple: the TSR smooths it


def _textures(asset_id):
    out = {}
    for kind in ("base_color", "normal", "orm"):
        path = f"{ASSET_ROOT}/{asset_id}/T_{asset_id}_{kind}"
        tex = unreal.load_asset(path)
        if tex is None:
            raise SystemExit(f"missing {path}: import the asset first (import_street_assets.py)")
        out[kind] = tex
    return out


class _Builder:
    def __init__(self, asset_id, asset_tools):
        self.id = asset_id
        name = f"M_StreetOverride_{asset_id}"
        path = f"{FOLDER}/{name}"
        if eal.does_asset_exist(path):
            self.mat = unreal.load_asset(path)
            if not isinstance(self.mat, unreal.Material):
                raise RuntimeError(f"{path} exists and is not a material")
            mel.delete_all_material_expressions(self.mat)
        else:
            self.mat = asset_tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
        self.y = 0

    def node(self, cls, x, **props):
        e = mel.create_material_expression(self.mat, cls, x, self.y)
        self.y += 140
        level_rig.setp(e, **props)
        return e

    def link(self, a, out, b, inp):
        if not mel.connect_material_expressions(a, out, b, inp):
            raise RuntimeError(f"{self.id}: cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")

    def custom(self, description, code, inputs, out_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1):
        c = self.node(unreal.MaterialExpressionCustom, -400, description=description, output_type=out_type, code=code)
        pins = []
        for name, _e, _o in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        c.set_editor_property("inputs", pins)
        for name, expr, out in inputs:
            self.link(expr, out, c, name)
        return c

    def local_position(self):
        """The world position of the pixel in the instance's own space, centimetres (INSTANCE, not LOCAL: the instanced mesh component
        sits at the origin, so its local space is the world)."""
        world = self.node(unreal.MaterialExpressionWorldPosition, -1200)
        t = self.node(unreal.MaterialExpressionTransformPosition, -1000)
        level_rig.setp(t, transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
                       transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
        self.link(world, "", t, "")
        return t, world

    def surface(self, textures):
        """(base colour, roughness, normal) samplers of the asset's own textures on its own UVs."""
        uv = self.node(unreal.MaterialExpressionTextureCoordinate, -1200)
        out = {}
        for kind, sampler in (("base_color", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),
                              ("normal", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL),
                              ("orm", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)):
            s = self.node(unreal.MaterialExpressionTextureSample, -900, texture=textures[kind], sampler_type=sampler)
            self.link(uv, "", s, "UVs")
            out[kind] = s
        return out

    def finish(self, colour, samplers, opacity_mask=None, nanite=False):
        mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
        mel.connect_material_property(samplers["orm"], "G", unreal.MaterialProperty.MP_ROUGHNESS)
        mel.connect_material_property(samplers["normal"], "", unreal.MaterialProperty.MP_NORMAL)
        if opacity_mask is not None:
            level_rig.setp(self.mat, blend_mode=unreal.BlendMode.BLEND_MASKED)
            mel.connect_material_property(opacity_mask, "", unreal.MaterialProperty.MP_OPACITY_MASK)
        # Without this flag an instanced mesh draws the default material ("missing usage flag InstancedStaticMeshes" in the log).
        level_rig.setp(self.mat, used_with_instanced_static_meshes=True)
        # A Nanite mesh draws the default material unless its material has this flag ("missing usage flag Nanite" in the log).
        if nanite:
            level_rig.setp(self.mat, used_with_nanite=True)
        mel.recompile_material(self.mat)
        eal.save_loaded_asset(self.mat)
        unreal.log(f"CONTENTION street override: {self.id} material rebuilt and saved")
        return self.mat


def build_crater(asset_id, half_m, asset_tools):
    """The crater's override: its own colour, tinted, with the apron faded out round the pit (street_overrides_plan.crater_hlsl)."""
    textures = _textures(asset_id)   # before the material is emptied: a missing texture changes nothing
    b = _Builder(asset_id, asset_tools)
    lp, world = b.local_position()
    s = b.surface(textures)
    alpha = b.custom("CraterApron", street_overrides_plan.crater_hlsl(half_m * 100.0), [("LP", lp, "")])
    mask = b.custom("CraterStipple", f"return step({HASH}, A);", [("A", alpha, ""), ("P", world, "")])
    tint = b.node(unreal.MaterialExpressionConstant3Vector, -700, constant=unreal.LinearColor(*street_overrides_plan.CRATER_TINT, 1.0))
    colour = b.node(unreal.MaterialExpressionMultiply, -500)
    b.link(s["base_color"], "RGB", colour, "A")
    b.link(tint, "", colour, "B")
    return b.finish(colour, s, mask)


def build_tree(asset_id, asset_tools):
    """The tree's override: its own bark, dimmed at the foot of the trunk (street_overrides_plan.trunk_hlsl)."""
    textures = _textures(asset_id)   # before the material is emptied: a missing texture changes nothing
    b = _Builder(asset_id, asset_tools)
    lp, _world = b.local_position()
    s = b.surface(textures)
    light = b.custom("TrunkFoot", street_overrides_plan.trunk_hlsl(), [("LP", lp, "")])
    colour = b.node(unreal.MaterialExpressionMultiply, -500)
    b.link(s["base_color"], "RGB", colour, "A")
    b.link(light, "", colour, "B")
    return b.finish(colour, s, nanite=street_overrides_plan.TREE_NANITE)


def build_all(crater_half_m, tree_ids, asset_tools):
    """{asset id: Material} for the soil craters (crater_half_m: {id: half size in metres}) and the trees."""
    out = {}
    for cid, half in sorted(crater_half_m.items()):
        out[cid] = build_crater(cid, half, asset_tools)
    for tid in sorted(tree_ids):
        out[tid] = build_tree(tid, asset_tools)
    return out


def load(asset_id):
    """The built override for an asset, or None (nothing built yet: the imported material stays)."""
    m = unreal.load_asset(f"{FOLDER}/M_StreetOverride_{asset_id}")
    return m if isinstance(m, unreal.Material) else None


def dress_tree(comp, variant):
    """A tree variant's instanced component: the built bark override when there is one, and the render flags of
    street_overrides_plan.TREE_FLAGS."""
    material = load(variant)
    if material is not None:
        comp.set_material(0, material)
    level_rig.setp(comp, **street_overrides_plan.TREE_FLAGS)
    mesh = comp.get_editor_property("static_mesh")
    settings = mesh.get_editor_property("nanite_settings")
    if street_overrides_plan.TREE_NANITE != bool(settings.enabled):
        mesh.modify(True)   # (setting a property does not dirty the package, and a clean one is not saved)
        settings.enabled = street_overrides_plan.TREE_NANITE
        mesh.set_editor_property("nanite_settings", settings)
        if not unreal.EditorAssetLibrary.save_loaded_asset(mesh, only_if_is_dirty=False):
            raise RuntimeError(f"cannot save {mesh.get_path_name()}")


def apply_in_level():
    """Put the built overrides on the open level's soil craters and trees (the actors tagged StreetFought and StreetTree, labelled
    Fought_<id> and Trees_<variant>). Returns the number of components changed."""
    craters = set(street_fought_plan.SOIL_CRATERS)
    changed = 0
    for actor in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        label = actor.get_actor_label()
        if unreal.Name("StreetFought") in actor.tags and label.startswith("Fought_") and label[len("Fought_"):] in craters:
            asset_id = label[len("Fought_"):]
        elif unreal.Name("StreetTree") in actor.tags and label.startswith("Trees_"):
            asset_id = label[len("Trees_"):]
        else:
            continue
        material = load(asset_id)
        comp = actor.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
        if material is None or comp is None:
            continue
        if asset_id in craters:
            comp.set_material(0, material)
        else:
            dress_tree(comp, asset_id)
        actor.modify(True)
        changed += 1
    return changed
