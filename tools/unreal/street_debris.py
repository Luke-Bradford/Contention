"""The look-dev street's debris (#557), Unreal side: strips of broken concrete, brick, glass and litter along the kerbs,
the feet of walls and the bases of damaged buildings, thicker near damage. Imported by setup_street_map.py (nothing
runs on import); street_debris_plan.py (plain Python, tested) decides where, this file makes what is placed:

  T_StreetDebris     self-made RGBA texture (this file, no other source): fragments of concrete, brick, plaster,
                     glass, charred wood and paper on a bed of dust, densest along the strip's middle line, fading out
                     at its ends and sides so a strip has no outline. A = opacity.
  M_Street_decal_debris   deferred decal material reading it.
  SM_debris_*        the Blender script's meshes (street_debris_meshes.py, from Saved/Debris), imported with Nanite OFF
                     (UE 5.8's Interchange builds a Nanite fallback at import that collapsed a road-breach mesh to 256
                     triangles in the asset-loop probe; these are 12 to 340 triangle meshes with no authored LODs to lose)
                     and no collision.
  M_Street_debris_concrete / _brick   world-projected CC0 materials for them (instanced-mesh usage on).

Placement is two instanced-mesh actors (hierarchical instances, culled by distance: one draw per mesh, not one actor per
piece) and a few hundred decal actors, all tagged "StreetDebris" so a rebuild of the debris removes exactly them.
Cosmetic only (golden rule 3): nothing here has collision and no rule reads it.
"""
import math
import os
import random

import unreal

import level_rig
import street_debris_plan
import street_ground
import vfx_textures

eal = unreal.EditorAssetLibrary
TAG = "StreetDebris"
MESH_DIR = "/Game/Environment/Street/Debris"
MESHES = {
    "chunk": ["debris_chunk_0", "debris_chunk_1", "debris_chunk_2", "debris_slab_0", "debris_slab_1"],
    "brick": ["debris_brick_0", "debris_brick_1"],
    "pile": ["debris_pile_0", "debris_pile_1", "debris_pile_2"],
}
# Decal strip: the texture covers STRIP_M metres along the strip (U) and TEX_WIDTH_M across it (V).
TEX_W, TEX_H = 1024, 640
STRIP_M, TEX_WIDTH_M = 3.4, 2.2
# Meshes drawn out to the far cull distance (PIECE_CULL_M[1]): the ones big enough to read at the RTS camera (the heaps,
# the slab fragments and the biggest chunk, 32 cm). The rest (bricks, small chunks) are small: they go at the near one.
BIG_MESHES = ("debris_pile_0", "debris_pile_1", "debris_pile_2", "debris_slab_0", "debris_slab_1", "debris_chunk_1")
# Fragments on a strip: colour (display values, as the PNG), share, size range in centimetres.
FRAGMENTS = (
    ("concrete", (0.43, 0.42, 0.40), 0.36, (2.0, 9.0)),
    ("brick", (0.40, 0.22, 0.17), 0.26, (2.5, 8.0)),
    ("plaster", (0.52, 0.49, 0.44), 0.08, (2.0, 6.0)),
    ("glass", (0.60, 0.65, 0.66), 0.04, (1.0, 3.5)),
    ("char", (0.05, 0.045, 0.04), 0.12, (2.0, 7.0)),
    ("paper", (0.55, 0.54, 0.50), 0.03, (2.0, 5.0)),
)
PIECE_CULL_M = (180.0, 320.0)    # instances fade out between these distances from the camera (per mesh kind: small, big)
FRAGMENT_COUNT = 650


def debris_texture(out_dir):
    """Write T_StreetDebris.png into out_dir and return its path. Deterministic (fixed seed)."""
    rng = random.Random(5571)
    w, h = TEX_W, TEX_H
    px_per_m = w / STRIP_M
    # Dust bed: value noise on a coarse grid, read bilinearly (a per-pixel fbm would take a minute of pure Python).
    cw, ch = 64, 40
    coarse = [[vfx_textures.fbm(x / cw, y / ch, 91, 3, 4) for x in range(cw)] for y in range(ch)]

    def noise(u, v):
        fx, fy = u * (cw - 1), v * (ch - 1)
        x0, y0 = int(fx), int(fy)
        x1, y1 = min(x0 + 1, cw - 1), min(y0 + 1, ch - 1)
        tx, ty = fx - x0, fy - y0
        top = coarse[y0][x0] * (1 - tx) + coarse[y0][x1] * tx
        bottom = coarse[y1][x0] * (1 - tx) + coarse[y1][x1] * tx
        return top * (1 - ty) + bottom * ty

    r = [0.0] * (w * h)
    g = [0.0] * (w * h)
    b = [0.0] * (w * h)
    a = [0.0] * (w * h)
    for y in range(h):
        v = y / (h - 1)
        across = math.exp(-(((v - 0.5) / 0.30) ** 2))
        for x in range(w):
            u = x / (w - 1)
            i = y * w + x
            r[i], g[i], b[i] = 0.075, 0.065, 0.055
            a[i] = min(1.0, 0.40 * across * (0.35 + 0.9 * noise(u, v)))
    shares = [f[2] for f in FRAGMENTS]
    for _ in range(FRAGMENT_COUNT):
        # Across the strip the fragments thin out: a gaussian about the middle, wider than the dust's.
        cu = rng.random()
        cv = min(0.97, max(0.03, rng.gauss(0.5, 0.2)))
        name, colour, _share, (lo, hi) = rng.choices(FRAGMENTS, weights=shares)[0]
        size = rng.uniform(lo, hi) * rng.random() ** 0.7 * 0.01 * px_per_m + 2.0
        along, wide = size * rng.uniform(0.6, 1.5), size * rng.uniform(0.5, 1.0)
        turn = rng.uniform(0, math.pi)
        cs, sn = math.cos(turn), math.sin(turn)
        shade = rng.uniform(0.75, 1.15)
        # Where the strip fades out the fragment is thinner too, so no outline of fragments shows.
        edge = min(1.0, cu / 0.07, (1 - cu) / 0.07, cv / 0.06, (1 - cv) / 0.06)
        if rng.random() > edge:
            continue
        reach = int(max(along, wide)) + 1
        cx, cy = cu * (w - 1), cv * (h - 1)
        for yy in range(max(0, int(cy) - reach), min(h, int(cy) + reach + 1)):
            for xx in range(max(0, int(cx) - reach), min(w, int(cx) + reach + 1)):
                dx, dy = xx - cx, yy - cy
                if abs(dx * cs + dy * sn) <= along and abs(-dx * sn + dy * cs) <= wide:
                    i = yy * w + xx
                    # A lit top and a darker low side: cheap relief that reads as a chunk, not a stain.
                    lit = 1.0 + 0.25 * (dy * cs - dx * sn) / max(wide, 1.0) * -1.0
                    if name == "glass":
                        lit = 1.0 + 0.4 * rng.random()
                    r[i], g[i], b[i] = (min(1.0, c * shade * lit) for c in colour)
                    a[i] = 1.0
    rgba = [c for px in zip(r, g, b, a) for c in px]
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.abspath(os.path.join(out_dir, "T_StreetDebris.png"))
    vfx_textures.write_png(path, w, h, rgba)
    return path


def import_texture(path, folder, asset_tools):
    task = unreal.AssetImportTask()
    level_rig.setp(task, filename=path, destination_path=folder, destination_name="T_StreetDebris", automated=True,
                   replace_existing=True, save=False)
    asset_tools.import_asset_tasks([task])
    tex = unreal.load_asset(f"{folder}/T_StreetDebris")
    if tex is None:
        raise SystemExit(f"import of {path} made no texture")
    # Decal textures with an alpha: sRGB colour, no mip fade-out of the alpha (compression keeps the alpha channel).
    level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_DEFAULT, srgb=True)
    eal.save_loaded_asset(tex)
    return tex


def build_decal_material(folder, asset_tools, texture):
    path = f"{folder}/M_Street_decal_debris"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mat = asset_tools.create_asset("M_Street_decal_debris", folder, unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary
    level_rig.setp(mat, material_domain=unreal.MaterialDomain.MD_DEFERRED_DECAL, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT)
    tex = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -500, 0)
    level_rig.setp(tex, texture=texture, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -500, 250)
    level_rig.setp(rough, r=0.9)
    mel.connect_material_property(tex, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(tex, "A", unreal.MaterialProperty.MP_OPACITY)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def build_piece_material(folder, asset_tools, texture_set, name, spec):
    """M_Street_debris_<name>: a CC0 set projected from above and along both sides, tinted, dirtied."""
    g = street_ground.Graph(folder, f"M_Street_debris_{name}", asset_tools)
    tex = texture_set(spec["set"])
    uv = g.uv(spec["tile"])
    colour = g.sample(tex["color"], "color", uv)
    normal = g.sample(tex["normal"], "normal", uv)
    rough = g.sample(tex["rough"], "rough", uv)
    level_rig.setp(g.mat, used_with_instanced_static_meshes=True)
    tinted = g.custom("DebrisColour", street_ground.F3, (
        f"return C * {street_ground.vec(spec['tint'])} * 0.85;"), [("C", colour, "")])
    rough_out = g.custom("DebrisRough", street_ground.F1, "return lerp(0.55, 1.0, R);", [("R", rough, "R")])
    specular = g.node(unreal.MaterialExpressionConstant, -600, r=0.4)
    return g.finish(tinted, rough_out, normal, specular)


def import_meshes(src_dir, asset_tools, concrete, brick):
    """The FBX files of street_debris_meshes.py as SM_<name> under MESH_DIR: Nanite off, no collision, the two
    materials on the slots called concrete and brick. Returns {name: mesh}."""
    names = sorted(n for group in MESHES.values() for n in group)
    for n in names:
        path = os.path.join(src_dir, f"{n}.fbx")
        if not os.path.isfile(path):
            raise SystemExit(f"missing {path}: run tools/unreal/street_debris_meshes.py in Blender first")
    tasks = []
    for n in names:
        t = unreal.AssetImportTask()
        level_rig.setp(t, filename=os.path.join(src_dir, f"{n}.fbx"), destination_path=MESH_DIR,
                       destination_name=f"SM_{n}", automated=True, replace_existing=True, replace_existing_settings=True,
                       save=False)
        tasks.append(t)
    asset_tools.import_asset_tasks(tasks)
    out = {}
    for n in names:
        mesh = unreal.load_asset(f"{MESH_DIR}/SM_{n}")
        if mesh is None:
            raise SystemExit(f"import of {n}.fbx made no mesh at {MESH_DIR}/SM_{n}")
        nanite = mesh.get_editor_property("nanite_settings")
        nanite.set_editor_property("enabled", False)
        mesh.set_editor_property("nanite_settings", nanite)
        for i, slot in enumerate(mesh.static_materials):
            mesh.set_material(i, brick if "brick" in str(slot.material_slot_name).lower() else concrete)
        eal.save_loaded_asset(mesh)
        unreal.log(f"CONTENTION street debris: SM_{n}: {mesh.get_num_triangles(0)} "
                   f"triangles, {mesh.get_num_lods()} LOD, nanite {mesh.get_editor_property('nanite_settings').get_editor_property('enabled')}")
        out[n] = mesh
    eal.save_directory(MESH_DIR, only_if_is_dirty=False, recursive=True)
    return out


def remove_old():
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    old = [a for a in actors.get_all_level_actors() if unreal.Name(TAG) in a.tags]
    for a in old:
        actors.destroy_actor(a)
    return len(old)


def spawn_all(meshes, decal_material, lines, damage):
    """Place the plan: decal strips and the instanced pieces. Returns (decals, pieces)."""
    strips = street_debris_plan.strips(lines, damage)
    pieces = street_debris_plan.pieces(lines, damage)
    for n, s in enumerate(strips):
        # The decal projects along its X axis, looking down (pitch -90); its roll turns it about that axis, so its
        # long axis (Y) points along the strip. World Y runs south: the sim's y is negated.
        ax, ay = math.cos(math.radians(s["yaw_deg"])), math.sin(math.radians(s["yaw_deg"]))
        roll = math.degrees(math.atan2(ax, -ay))
        actor = level_rig.spawn(unreal.DecalActor, (s["x"] * 100.0, -s["y"] * 100.0, s["z"] * 100.0), (roll, -90.0, 0.0))
        actor.set_actor_label(f"Debris_strip_{n}")
        actor.tags = [unreal.Name(TAG)]
        actor.decal.set_decal_material(decal_material)
        level_rig.setp(actor.decal, decal_size=unreal.Vector(40.0, s["length"] * 50.0, s["width"] * 50.0))
    groups = {}
    for p in pieces:
        kind = "pile" if p["pile"] else ("brick" if p["u"] < 0.45 else "chunk")
        names = MESHES[kind]
        mesh = names[int(p["u"] * 997) % len(names)]
        groups.setdefault(mesh, []).append(p)
    for mesh_name, items in sorted(groups.items()):
        actor = level_rig.spawn(unreal.Actor, (0, 0, 0))
        actor.set_actor_label(f"Debris_{mesh_name}")
        actor.tags = [unreal.Name(TAG)]
        comp = unreal.new_object(unreal.HierarchicalInstancedStaticMeshComponent, outer=actor, name="Pieces")
        actor.set_editor_property("root_component", comp)
        comp.set_static_mesh(meshes[mesh_name])
        comp.set_collision_profile_name("NoCollision")
        level_rig.setp(comp, cast_shadow=False)
        big = mesh_name in BIG_MESHES
        comp.set_editor_property("instance_start_cull_distance", int(PIECE_CULL_M[1 if big else 0] * 100.0))
        comp.set_editor_property("instance_end_cull_distance", int(PIECE_CULL_M[1 if big else 0] * 100.0 * 1.4))
        transforms = []
        for p in items:
            transforms.append(unreal.Transform(
                unreal.Vector(p["x"] * 100.0, -p["y"] * 100.0, (p["z"] - 0.015) * 100.0),
                unreal.Rotator(roll=p["roll_deg"], pitch=p["pitch_deg"], yaw=p["yaw_deg"]),
                unreal.Vector(*(p["scale"],) * 3)))
        comp.add_instances(transforms, False, False)
    unreal.log(f"CONTENTION street debris: {len(strips)} decal strips, {len(pieces)} pieces in {len(groups)} "
               "instanced-mesh actors")
    return len(strips), len(pieces)
