"""Materials of the benchmark scene (#757): one weathering surface master, one window-glass master, and their instances.

Run (editor closed): UnrealEditor-Cmd.exe <repo>\\Contention.uproject -run=pythonscript -script="<repo>/tools/unreal/bench_materials.py" -unattended
Input: CONTENTION_BENCH_JSON = a JSON file listing textures to import, instances to make and mesh slots to assign (see bench_spec_example below).

  /Game/Bench/Tex/T_*          imported textures (colour sRGB; normal maps with the green channel flipped when the source is OpenGL; packed
                               AO/roughness/metal and grime masks linear)
  /Game/Bench/M_BenchSurface   base colour x Tint x large-scale value variation; AO, roughness, metal from a packed map (or a roughness map);
                               grime laid by WORLD position on walls (clouds, vertical streaks, splash-back near the ground), so two copies of
                               one module never carry the same marks; per-instance Tint, DirtAmount, DirtColour, Seed
  /Game/Bench/M_BenchGlass     opaque dark glass, sharp reflection; each window cell (by world position) gets its own darkness, and a share of
                               the cells show a pale curtain or a blind behind the pane
  /Game/Bench/MI/MI_*          instances

Why world position: the PO's question on 2026-12-12 was what stops repeated modules looking copied. Marks that belong to the wall, not the module.
"""
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_rig  # noqa: E402
from town_edge_surfaces import G, finish  # noqa: E402

DIR = "/Game/Bench"
TEX = DIR + "/Tex"
MI = DIR + "/MI"
assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
ST = unreal.MaterialSamplerType
MP = unreal.MaterialProperty


def import_texture(path, name, kind, max_size=0):
    """kind: colour | normal_gl | normal_dx | linear; max_size caps the built size (0 = as authored)"""
    if not os.path.isfile(path):
        raise RuntimeError(f"texture file not found: {path}")
    t = unreal.AssetImportTask()
    level_rig.setp(t, filename=path, destination_path=TEX, destination_name=name, automated=True, replace_existing=True, save=False)
    assets.import_asset_tasks([t])
    tex = unreal.load_asset(f"{TEX}/{name}")
    if tex is None:
        raise RuntimeError(f"import of {path} produced no texture")
    if kind == "colour":
        level_rig.setp(tex, srgb=True)
    elif kind in ("normal_gl", "normal_dx"):
        level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_NORMALMAP, srgb=False, flip_green_channel=kind == "normal_gl")
    else:
        level_rig.setp(tex, srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_MASKS)
    if max_size:
        level_rig.setp(tex, max_texture_size=int(max_size))
    eal.save_loaded_asset(tex)
    return tex


def import_mesh(path, folder, name, nanite=True):
    """One FBX as one static mesh (combined), no materials or textures from the file; replaces an existing asset and keeps its slots by name."""
    if not os.path.isfile(path):
        raise RuntimeError(f"mesh file not found: {path}")
    ui = unreal.FbxImportUI()
    level_rig.setp(ui, import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False, import_animations=False,
                   mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH)
    level_rig.setp(ui.static_mesh_import_data, combine_meshes=True, generate_lightmap_u_vs=False, auto_generate_collision=True,
                   normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    t = unreal.AssetImportTask()
    level_rig.setp(t, filename=path, destination_path=folder, destination_name=name, automated=True, replace_existing=True, save=True, options=ui)
    assets.import_asset_tasks([t])
    mesh = unreal.load_asset(f"{folder}/{name}")
    if mesh is None:
        raise RuntimeError(f"import of {path} produced no mesh")
    if nanite:
        ns = mesh.get_editor_property("nanite_settings")
        ns.enabled = True
        mesh.set_editor_property("nanite_settings", ns)
    eal.save_loaded_asset(mesh)
    tris = mesh.get_num_triangles(0)
    b = mesh.get_bounding_box()
    unreal.log(f"CONTENTION bench mesh {name}: {tris} triangles, size cm {b.max.x - b.min.x:.0f} x {b.max.y - b.min.y:.0f} x {b.max.z - b.min.z:.0f}")
    return mesh


def new_material(name):
    path = f"{DIR}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    m = assets.create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())
    level_rig.setp(m, used_with_nanite=True)      # all benchmark meshes are Nanite; without the flag the game logs a warning per instance
    return m


def if_(g, a, b, gt, eq, lt):
    """a > b ? gt : a == b ? eq : lt (the If node's pins are named with the operators)."""
    return g.op(unreal.MaterialExpressionIf, **{"A": a, "B": b, "A > B": gt, "A == B": eq, "A < B": lt})


def wall_coords(g, local=False):
    """(horizontal, height) along a wall in cm; horizontal is X on faces whose normal points along Y, else Y.
    local=True measures in the mesh's own space (for per-opening values that must not move with the actor); the face test still uses
    the world normal, which is the same choice for a building turned by any multiple of 90 degrees."""
    w = (g.n(unreal.MaterialExpressionWorldPosition), "")
    if local:
        t = g.n(unreal.MaterialExpressionTransformPosition, transform_source_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
                transform_type=unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
        g.link(w[0], w[1], t, "")
        w = (t, "")
    nrm = g._unary(unreal.MaterialExpressionAbs, (g.n(unreal.MaterialExpressionVertexNormalWS), ""))
    along_y = if_(g, g.mask(nrm, "g"), g.mask(nrm, "r"), g.const(1), g.const(1), g.const(0))
    horiz = g.lerp(g.mask(w, "g"), g.mask(w, "r"), along_y)
    return horiz, g.mask(w, "b"), w, nrm


def build_surface(name, d_colour, d_normal, d_orm, d_grunge, packed, scan=False, d_ao=None):
    m = new_material(name)
    g = G(m)
    if packed or scan:
        uv = (g.n(unreal.MaterialExpressionTextureCoordinate), "")
        uvt = g.mul(uv, g.scalar("Tile", 1.0))
    else:
        # tiling sets on parts with no useful UVs (roof decks, copings, stacks): mapped by world position, top-down on upward faces and
        # along the wall elsewhere; Tile = metres one repeat covers
        h0, z0, w0, _ = wall_coords(g)
        up0 = if_(g, g.mask((g.n(unreal.MaterialExpressionVertexNormalWS), ""), "b"), g.const(0.7), g.const(1), g.const(1), g.const(0))
        flat = g.mask2(w0, "rg")
        wall = g.append2(h0, g.mul(z0, -1.0))
        uvt = g.op(unreal.MaterialExpressionDivide, A=g.lerp(wall, flat, up0), B=g.mul(g.scalar("Tile", 2.0), 100.0))
    bc = g.tex("BaseColor", ST.SAMPLERTYPE_COLOR, d_colour, uvt)
    nm = g.tex("Normal", ST.SAMPLERTYPE_NORMAL, d_normal, uvt)
    orm = g.tex("ORM" if packed else "Roughness", ST.SAMPLERTYPE_MASKS, d_orm, uvt)
    horiz, height, w, nrm = wall_coords(g)
    seed = g.scalar("Seed", 0.0)

    # upward faces (ground, roofs, ledges): grime laid top-down by world X/Y; walls: along the wall and up it
    up_sel = if_(g, g.mask((g.n(unreal.MaterialExpressionVertexNormalWS), ""), "b"), g.const(0.7), g.const(1), g.const(1), g.const(0))
    gu_src = g.lerp(horiz, g.mask(w, "r"), up_sel)
    gv_src = g.lerp(height, g.mask(w, "g"), up_sel)

    def grime(h_m, z_m, chan, off):
        z_m = g.lerp(g.const(z_m), g.const(h_m), up_sel)       # no vertical stretch on flat ground
        u = g.add(g.mul(gu_src, 1.0 / (h_m * 100.0)), g.add(seed, off))
        v = g.op(unreal.MaterialExpressionDivide, A=g.mul(gv_src, -0.01), B=z_m)
        t = g.tex("Grunge", ST.SAMPLERTYPE_MASKS, d_grunge, g.append2(u, v))
        return (t, chan)

    cloud = grime(4.0, 5.0, "R", 0.0)
    streak = grime(2.2, 16.0, "G", 0.37)
    speck = grime(1.6, 1.6, "B", 0.71)
    macro = grime(23.0, 23.0, "R", 0.19)
    # splash-back: strongest in the first metre above the ground, gone by SplashHeight
    splash_h = g.scalar("SplashHeight", 160.0)
    splash = g.mul(g.sat(g.add(g.mul(g.op(unreal.MaterialExpressionDivide, A=height, B=splash_h), -1.0), 1.0)), g.add(g.mul(up_sel, -1.0), 1.0))
    # upward faces (ledges, sills, roofs) collect more dirt
    up = g.sat(g.mask((g.n(unreal.MaterialExpressionVertexNormalWS), ""), "b"))
    amount = g.scalar("DirtAmount", 0.6)
    raw = g.add(g.add(g.mul(cloud, 0.28), g.mul(g.mul(streak, streak), 0.85)), g.add(g.mul(g.mul(splash, splash), 0.95), g.add(g.mul(speck, 0.18), g.mul(up, 0.35))))
    dirt = g.sat(g.mul(g.add(g.mul(raw, amount), -0.16), 1.25))
    tint = g.vec("Tint", (1, 1, 1, 1))
    value = g.add(g.mul(macro, g.scalar("MacroVariation", 0.22)), g.add(g.mul(g.scalar("MacroVariation", 0.22), -0.5), 1.0))
    base = g.mul(g.mul((bc, "RGB"), tint), value)
    dirt_col = g.vec("DirtColour", (0.42, 0.40, 0.37, 1))
    colour = g.lerp(base, g.mul(base, dirt_col), dirt)
    rough_src = (orm, "G") if packed else (orm, "R")
    if scan:
        # scanned facades carry their glass in the same texture set: the panes are the only smooth, pale areas (roughness under ~0.25).
        # There the surface becomes dark glass with its own per-window darkness; grime stays off it.
        glass = g.sat(g.mul(g.add(g.mul(rough_src, -1.0), g.scalar("GlassRoughBelow", 0.28)), 12.0))
        fl = unreal.MaterialExpressionFloor
        lh, lz, _, _ = wall_coords(g, local=True)
        cx = g._unary(fl, g.op(unreal.MaterialExpressionDivide, A=lh, B=g.scalar("CellW", 50.0)))
        cz = g._unary(fl, g.op(unreal.MaterialExpressionDivide, A=g.add(lz, g.mul(g.scalar("CellZ0", 150.0), -1.0)), B=g.scalar("CellH", 460.0)))
        hsh = g._unary(unreal.MaterialExpressionFrac, g.mul(g._unary(unreal.MaterialExpressionSine, g.add(g.mul(cx, 12.9898), g.mul(cz, 78.233))), 43758.5453))
        pane = g.lerp(g.const(0.012), g.const(0.07), hsh)
        pane3 = g.append2(g.append2(pane, g.mul(pane, 1.04)), g.mul(pane, 1.12))
        dirt = g.mul(dirt, g.add(g.mul(glass, -1.0), 1.0))
        colour = g.lerp(g.lerp(base, g.mul(base, dirt_col), dirt), pane3, glass)
        rough = g.lerp(g.lerp(g.mul(rough_src, g.scalar("RoughnessScale", 1.0)), g.const(0.93), g.mul(dirt, 0.6)), g.const(0.07), glass)
        aot = g.tex("AO", ST.SAMPLERTYPE_MASKS, d_ao, uvt)
        ao = g.lerp((aot, "R"), g.const(1.0), glass)
        mel.connect_material_property(ao[0], ao[1], MP.MP_AMBIENT_OCCLUSION)
    else:
        rough = g.lerp(g.mul(rough_src, g.scalar("RoughnessScale", 1.0)), g.const(0.93), g.mul(dirt, 0.6))
    mel.connect_material_property(colour[0], colour[1], MP.MP_BASE_COLOR)
    mel.connect_material_property(nm, "RGB", MP.MP_NORMAL)
    mel.connect_material_property(rough[0], rough[1], MP.MP_ROUGHNESS)
    if packed:
        ao = g.lerp((orm, "R"), g.mul((orm, "R"), 0.8), dirt)
        mel.connect_material_property(ao[0], ao[1], MP.MP_AMBIENT_OCCLUSION)
        mel.connect_material_property(orm, "B", MP.MP_METALLIC)
    finish(m)
    return m


def build_glass(name):
    m = new_material(name)
    g = G(m)
    horiz, height, w, nrm = wall_coords(g, local=True)
    # one cell per bay and storey in the mesh's own space: CellW x CellH from CellZ0 (the height of the first storey line), so a cell
    # boundary falls on the storey joint and the bay joint, never across a pane
    cw, ch = g.scalar("CellW", 300.0), g.scalar("CellH", 300.0)
    fl = unreal.MaterialExpressionFloor
    cx = g._unary(fl, g.op(unreal.MaterialExpressionDivide, A=horiz, B=cw))
    cz = g._unary(fl, g.op(unreal.MaterialExpressionDivide, A=g.add(height, g.mul(g.scalar("CellZ0", 125.0), -1.0)), B=ch))
    depth = g._unary(fl, g.mul(g.add(g.mask(w, "r"), g.mask(w, "g")), 1.0 / 400.0))

    def hash01(k1, k2, k3):
        s = g.add(g.add(g.mul(cx, k1), g.mul(cz, k2)), g.mul(depth, k3))
        return g._unary(unreal.MaterialExpressionFrac, g.mul(g._unary(unreal.MaterialExpressionSine, s), 43758.5453))

    h1, h2 = hash01(12.9898, 78.233, 37.719), hash01(39.3468, 11.1351, 83.1554)
    dark = g.lerp(g.const(0.012), g.const(0.05), h1)
    room = g.append2(g.append2(dark, g.mul(dark, 1.05)), g.mul(dark, 1.15))
    # a share of the cells are a little paler and warmer (a net curtain or a blind well behind the pane); no hard shapes: the cell grid
    # does not know where the glazing bars are, and a rectangle that cuts a pane reads as a fault (seen in the first capture)
    curtain_on = if_(g, h2, g.scalar("CurtainShare", 0.35), g.const(0), g.const(0), g.const(1))
    cur_col = g.lerp(g.vec("CurtainA", (0.16, 0.15, 0.13, 1)), g.vec("CurtainB", (0.09, 0.10, 0.11, 1)), h1)
    colour = g.lerp(room, cur_col, g.mul(curtain_on, 0.8))
    mel.connect_material_property(colour[0], colour[1], MP.MP_BASE_COLOR)
    level_rig.setp(m, two_sided=True)      # the kit's panes face inward on some modules; without this they vanish and the sun shines through
    rough = g.lerp(g.const(0.05), g.const(0.16), h2)
    mel.connect_material_property(rough[0], rough[1], MP.MP_ROUGHNESS)
    finish(m)
    return m


def instance(name, parent, textures=None, scalars=None, vectors=None):
    path = f"{MI}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mi = assets.create_asset(name, MI, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for k, v in (textures or {}).items():
        mel.set_material_instance_texture_parameter_value(mi, k, v)
    for k, v in (scalars or {}).items():
        mel.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, v in (vectors or {}).items():
        mel.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v))
    eal.save_loaded_asset(mi)
    return mi


def main():
    spec_path = os.environ.get("CONTENTION_BENCH_JSON")
    if not spec_path or not os.path.isfile(spec_path):
        raise RuntimeError("CONTENTION_BENCH_JSON must name the spec file")
    with open(spec_path, encoding="utf-8") as f:
        spec = json.load(f)
    for m in spec.get("import_meshes", []):
        import_mesh(m["file"], m["folder"], m["name"], m.get("nanite", True))
    tex = {name: import_texture(t["file"], name, t["kind"], t.get("max_size", 0)) for name, t in spec["textures"].items()}
    d = spec["defaults"]
    surf = build_surface("M_BenchSurface", tex[d["colour"]], tex[d["normal"]], tex[d["orm"]], tex[d["grunge"]], packed=True)
    surf_r = build_surface("M_BenchSurfaceR", tex[d["colour"]], tex[d["normal"]], tex[d["roughness"]], tex[d["grunge"]], packed=False)
    scan = build_surface("M_BenchScan", tex[d["colour"]], tex[d["normal"]], tex[d["roughness"]], tex[d["grunge"]], packed=False, scan=True, d_ao=tex[d["roughness"]])
    glass = build_glass("M_BenchGlass")
    made = {"M_BenchGlass": glass}
    for name, i in spec["instances"].items():
        if i["parent"] == "glass":
            made[name] = instance(name, glass, scalars=i.get("scalars"), vectors=i.get("vectors"))
            continue
        if i["parent"] == "scan":
            t = {"BaseColor": tex[i["colour"]], "Normal": tex[i["normal"]], "Roughness": tex[i["roughness"]], "AO": tex[i["ao"]], "Grunge": tex[d["grunge"]]}
            made[name] = instance(name, scan, t, i.get("scalars"), i.get("vectors"))
            continue
        packed = "orm" in i
        t = {"BaseColor": tex[i["colour"]], "Normal": tex[i["normal"]], "Grunge": tex[d["grunge"]]}
        t["ORM" if packed else "Roughness"] = tex[i["orm"] if packed else i["roughness"]]
        made[name] = instance(name, surf if packed else surf_r, t, i.get("scalars"), i.get("vectors"))
    for mesh_path, slots in spec.get("meshes", {}).items():
        mesh = unreal.load_asset(mesh_path)
        if mesh is None:
            raise RuntimeError(f"mesh not found: {mesh_path}")
        names = [str(s.material_slot_name) for s in mesh.static_materials]
        for slot, mat in slots.items():
            if slot not in names:
                continue        # one slot table serves several meshes of a kit; a mesh takes the slots it has
            mesh.set_material(names.index(slot), made[mat])
        eal.save_loaded_asset(mesh)
    unreal.log(f"CONTENTION bench materials: {len(tex)} textures, {len(made)} materials")


main()
