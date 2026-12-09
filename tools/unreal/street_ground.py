"""The look-dev street's ground (#462): a wet, cracked road with puddles, and yard ground blended from mud, dead grass,
leaf litter and gravel. Imported by setup_street_map.py (nothing runs on import); it builds, under the folder it is
given:

  T_StreetMasks      self-made tiling masks (this file, no other source), one texture read at several world scales:
                       R  fine "alligator" cracking (cell edges)       A  long cracks (large cell edges)
                       G, B  two slow fields, equalised (every level covers the same area): where water stands,
                             where the surface is worn, where one layer gives way to another
  M_Street_road      asphalt scan, wet all over; darker and rougher along the cracks (fine cracking only in worn
                     patches); a worn centre line; grit where the edges crumble; puddles (silt-brown, smooth
                     but no mirror, flat) where the fields are high, in the wheel ruts and in the gutters.
  M_Street_ground    dead grass, with leaf litter and mud blended in by the fields, standing water in the deepest
                     mud, and a gravel strip beside the pavements.
  M_Street_pavement  concrete slabs under the same mud and leaf litter, read from the same fields, so a patch runs
                     from the verge across the pavement.

Both materials are laid out from world position in metres (top projection), so every slab shares one continuous
pattern, and both read the distance from the street's centre line (world X = 0: the street runs north along it) for the
gutter, the centre line, the crumbled edges and the gravel strip (so a road that does not run along X = 0, like the
side street, gets the puddles and cracks but not those). The numbers in ROAD and GROUND are look constants, set by
eye against the concept frame and then checked with grade_compare.py.
"""
import os

import unreal

import level_rig
import vfx_textures

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
WRAP = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
SAMPLER = {"color": unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,
           "normal": unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
           "rough": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, "mask": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS}

ROAD = {
    "set": "Asphalt031", "tile": 4.0, "tint": (0.78, 0.78, 0.80),
    "rough": (0.22, 0.8),          # the scan's roughness spans this range: a wet film everywhere
    "crack_tile": 4.0,             # metres per repeat of the crack masks
    "crack_dark": 0.55,            # how much a crack darkens the asphalt
    "worn": (0.76, 0.86),          # fine cracking appears where the B field passes this (soft edge): a fifth of it
    # Two reads of the fields at tiles with no common multiple on a 240 m street: the pattern does not repeat.
    "field_tile": 23.0, "field2_tile": 37.0, "detail_tile": 5.3,
    "field2_stretch": 3.0,         # the second read is drawn out along the street: water lies in long shapes
    "puddle": (0.72, 0.76),        # water stands where the field passes this: a tenth of the open road, more in
                                   # the ruts and gutters
    "gutter": 0.08,                # how much the gutter band (the road's outer 1.5 m, inside each kerb) adds
    # Wheel ruts: metres from the centre line (each side), half width, and how much they add to the field.
    "ruts": {"at": (1.5, 3.1), "half": 0.3, "add": 0.09},
    # Dirty water under an overcast sky: silt-brown, not a mirror. Its colour (how far the surface goes to it),
    # roughness and specular. The specular is this low because it also caps what the water reflects at a glancing
    # angle (the engine's grazing reflectance is 50 times the head-on one, at most 1): at 0.3 a puddle seen from the
    # RTS camera was still a full mirror of the sky; at 0.12 it reflects about half of it.
    "puddle_colour": (0.050, 0.045, 0.038), "puddle_cover": 0.85, "puddle_rough": 0.2, "puddle_specular": 0.12,
    # A centre line, mostly worn away: half width, dash and gap (metres), its paint, and how much of it is left at best.
    "line": {"half": 0.06, "dash": 3.0, "gap": 4.5, "paint": (0.50, 0.50, 0.47), "left": 0.6},
    # The road's edges crumble into grit: how far in from the kerb (metres), the grit's colour and roughness.
    "edge": {"reach": 1.0, "grit": (0.10, 0.095, 0.085), "rough": 0.9},
}
GROUND = {
    "grass": {"set": "Ground109", "tile": 3.5, "tint": (0.64, 0.66, 0.54)},
    "leaves": {"set": "ScatteredLeaves009", "tile": 2.5, "tint": (0.44, 0.40, 0.34)},
    "mud": {"set": "Ground106", "tile": 3.0, "tint": (0.42, 0.46, 0.50)},   # the scan is orange-brown: pulled to grey
    "gravel": {"set": "Ground110", "tile": 4.0, "tint": (1.0, 0.96, 0.88)},
    "field_tile": 43.0, "field2_tile": 29.0, "detail_tile": 7.0,
    # Thresholds on the mean of two field reads (t leaves 2 * (1 - t)^2 above it): leaf litter on about 30 % of the
    # ground, mud on about 30 %, standing water on about 1.5 %.
    "leaf": (0.59, 0.65), "mud_edge": (0.58, 0.64), "water": (0.90, 0.93),
    "gravel_strip": (0.5, 3.5),    # metres beyond the pavement's outer edge: full gravel inside, none outside
    "mud_rough": (0.3, 0.7),
    # Standing water in the mud: as the road's puddles, and rougher still (it is shallow, over churned ground).
    "water_colour": (0.085, 0.080, 0.070), "water_cover": 0.7, "water_rough": 0.3, "water_specular": 0.1,
}
# The pavements: concrete slabs under the same mud and leaf litter as the ground beside them (the same field reads, so
# a patch of mud runs from the verge across the slabs), thinner: how much of each shows at most.
PAVEMENT = {"set": "Concrete034", "tile": 3.0, "tint": (0.50, 0.50, 0.49), "rough": (0.45, 1.0),
            "mud": 0.8, "leaves": 0.55}


def build_masks(folder, asset_tools):
    """T_StreetMasks: see the module text. Pure Python, tiling; cracks are the edges between the cells of jittered
    points (the difference of the distances to the two nearest), looked up through a little noise so they wander."""
    size = 512
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Saved", "Street")
    os.makedirs(out_dir, exist_ok=True)
    source = os.path.abspath(os.path.join(out_dir, "T_StreetMasks.png"))

    def points(cells, seed):
        return [[(vfx_textures.hash2(i, j, seed), vfx_textures.hash2(i, j, seed + 7)) for i in range(cells)]
                for j in range(cells)]

    def edge(u, v, cells, pts, width):
        """1 on a cell edge, falling to 0 over `width` (in cells)."""
        x, y = u * cells, v * cells
        ci, cj = int(x) % cells, int(y) % cells
        d1 = d2 = 9.0
        for dj in (-1, 0, 1):
            for di in (-1, 0, 1):
                px, py = pts[(cj + dj) % cells][(ci + di) % cells]
                dx, dy = (int(x) + di + px) - x, (int(y) + dj + py) - y
                d = (dx * dx + dy * dy) ** 0.5
                if d < d1:
                    d1, d2 = d, d1
                elif d < d2:
                    d2 = d
        return 1.0 - vfx_textures.smooth(0.0, width, d2 - d1)

    def equalised(values):
        """Each value replaced by its rank, 0..1: the field then covers every level evenly, so a threshold t in a
        material leaves 1 - t of the ground above it, whatever the noise's own distribution."""
        order = sorted(range(len(values)), key=values.__getitem__)
        out = [0.0] * len(values)
        for rank, index in enumerate(order):
            out[index] = rank / (len(values) - 1)
        return out

    fine, coarse = points(12, 31), points(4, 57)
    channels = {"r": [], "g": [], "b": [], "a": []}
    for y in range(size):
        v = y / size
        for x in range(size):
            u = x / size
            # Two wanders: a slow one that bends the long cracks, a quick one that roughens every edge.
            su = 0.06 * (vfx_textures.fbm(u, v, 61, 2, 3) - 0.5)
            sv = 0.06 * (vfx_textures.fbm(u, v, 67, 2, 3) - 0.5)
            qu = 0.012 * (vfx_textures.fbm(u, v, 71, 3, 16) - 0.5)
            qv = 0.012 * (vfx_textures.fbm(u, v, 83, 3, 16) - 0.5)
            channels["r"].append(edge(u + su * 0.3 + qu, v + sv * 0.3 + qv, 12, fine, 0.06))
            channels["g"].append(vfx_textures.fbm(u, v, 101, 5, 3))
            channels["b"].append(vfx_textures.fbm(u, v, 131, 5, 3))
            # Long cracks: the cell edges, but only stretches of them (a third noise breaks the net up).
            run = vfx_textures.smooth(0.52, 0.60, vfx_textures.fbm(u, v, 151, 3, 4))
            channels["a"].append(edge(u + su + qu, v + sv + qv, 4, coarse, 0.03) * run)
    channels["g"], channels["b"] = equalised(channels["g"]), equalised(channels["b"])
    rgba = [c for pixel in zip(channels["r"], channels["g"], channels["b"], channels["a"]) for c in pixel]
    vfx_textures.write_png(source, size, size, rgba)
    task = unreal.AssetImportTask()
    level_rig.setp(task, filename=source, destination_path=folder, destination_name="T_StreetMasks", automated=True,
                   replace_existing=True, save=False)
    asset_tools.import_asset_tasks([task])
    tex = unreal.load_asset(f"{folder}/T_StreetMasks")
    if tex is None:
        raise SystemExit(f"import of {source} made no texture")
    level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_MASKS, srgb=False)
    eal.save_loaded_asset(tex)
    return tex


class Graph:
    """A material under construction: nodes laid out in a column, links that raise when they fail."""

    def __init__(self, folder, name, asset_tools):
        path = f"{folder}/{name}"
        if eal.does_asset_exist(path):
            eal.delete_asset(path)
        self.name = name
        self.mat = asset_tools.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
        self.y = 0
        self.world = self.node(unreal.MaterialExpressionWorldPosition, -1700)

    def node(self, cls, x, **props):
        e = mel.create_material_expression(self.mat, cls, x, self.y)
        self.y += 140
        level_rig.setp(e, **props)
        return e

    def link(self, a, out, b, inp):
        if not mel.connect_material_expressions(a, out, b, inp):
            raise RuntimeError(f"{self.name}: cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")

    def uv(self, tile_m, offset=(0.0, 0.0), stretch_y=1.0):
        """World XY in repeats of tile_m metres, shifted by offset (in repeats) so two reads of one texture differ.
        stretch_y draws the pattern out along world Y (the street) by that factor."""
        scale = self.node(unreal.MaterialExpressionMultiply, -1500, const_b=0.01 / tile_m)
        self.link(self.world, "", scale, "A")
        mask = self.node(unreal.MaterialExpressionComponentMask, -1350, r=True, g=True, b=False, a=False)
        self.link(scale, "", mask, "")
        if stretch_y != 1.0:
            squeeze = self.node(unreal.MaterialExpressionConstant2Vector, -1350, r=1.0, g=1.0 / stretch_y)
            stretched = self.node(unreal.MaterialExpressionMultiply, -1275)
            self.link(mask, "", stretched, "A")
            self.link(squeeze, "", stretched, "B")
            mask = stretched
        shift = self.node(unreal.MaterialExpressionConstant2Vector, -1350, r=offset[0], g=offset[1])
        add = self.node(unreal.MaterialExpressionAdd, -1200)
        self.link(mask, "", add, "A")
        self.link(shift, "", add, "B")
        return add

    def sample(self, texture, kind, uv):
        s = self.node(unreal.MaterialExpressionTextureSample, -1000, texture=texture, sampler_type=SAMPLER[kind],
                      sampler_source=WRAP)
        self.link(uv, "", s, "UVs")
        return s

    def world_axis(self, axis):
        """World position along "x" or "y", in centimetres."""
        m = self.node(unreal.MaterialExpressionComponentMask, -1350, r=axis == "x", g=axis == "y", b=False, a=False)
        self.link(self.world, "", m, "")
        return m

    def custom(self, description, out_type, code, inputs):
        """A Custom (HLSL) node; inputs is a list of (name, expression, output name)."""
        c = self.node(unreal.MaterialExpressionCustom, -600)
        pins = []
        for name, _expr, _out in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        level_rig.setp(c, description=description, output_type=out_type, inputs=pins, code=code)
        for name, expr, out in inputs:
            self.link(expr, out, c, name)
        return c

    def finish(self, colour, rough, normal, specular):
        mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
        mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
        mel.connect_material_property(normal, "", unreal.MaterialProperty.MP_NORMAL)
        mel.connect_material_property(specular, "", unreal.MaterialProperty.MP_SPECULAR)
        mel.recompile_material(self.mat)
        eal.save_loaded_asset(self.mat)
        return self.mat


F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
F4 = unreal.CustomMaterialOutputType.CMOT_FLOAT4


def vec(c):
    return "float3(%.4f, %.4f, %.4f)" % tuple(c)


def build_road(folder, asset_tools, texture_set, masks, half_width):
    """half_width: metres from the street's centre line to the kerb."""
    R = ROAD
    g = Graph(folder, "M_Street_road", asset_tools)
    tex = texture_set(R["set"])
    uv = g.uv(R["tile"])
    colour, normal, rough = g.sample(tex["color"], "color", uv), g.sample(tex["normal"], "normal", uv), \
        g.sample(tex["rough"], "rough", uv)
    cracks = g.sample(masks, "mask", g.uv(R["crack_tile"]))
    field = g.sample(masks, "mask", g.uv(R["field_tile"], (0.37, 0.11)))
    field2 = g.sample(masks, "mask", g.uv(R["field2_tile"], (0.83, 0.59), R["field2_stretch"]))
    detail = g.sample(masks, "mask", g.uv(R["detail_tile"], (0.71, 0.23)))
    # Water: two reads of the slow fields, the fast one to fray the edge, plus where it gathers: the wheel ruts and
    # the gutters (a band inside each kerb).
    ruts = R["ruts"]
    puddle = g.custom("Puddle", F1, (
        "float ax = abs(WX) * 0.01;\n"
        f"float gutter = smoothstep({half_width - 1.5:.2f}, {half_width - 0.3:.2f}, ax)"
        f" * (1.0 - smoothstep({half_width - 0.05:.2f}, {half_width + 0.1:.2f}, ax));\n"
        f"float rut = max(1.0 - abs(ax - {ruts['at'][0]:.2f}) / {ruts['half']:.2f},"
        f" 1.0 - abs(ax - {ruts['at'][1]:.2f}) / {ruts['half']:.2f});\n"
        f"float water = (Field + Field2) * 0.5 + (Detail - 0.5) * 0.06 + gutter * {R['gutter']:.3f}"
        f" + saturate(rut) * {ruts['add']:.3f};\n"
        f"return smoothstep({R['puddle'][0]:.4f}, {R['puddle'][1]:.4f}, water);"),
        [("Field", field, "G"), ("Field2", field2, "B"), ("Detail", detail, "G"), ("WX", g.world_axis("x"), "")])
    # Marks: x the centre line's paint (dashes along the street, eaten by the fast field), y the grit at the edges
    # (the outer metre, ragged by both fields).
    line, edge = R["line"], R["edge"]
    marks = g.custom("RoadMarks", unreal.CustomMaterialOutputType.CMOT_FLOAT2, (
        "float ax = abs(WX) * 0.01;\n"
        f"float dash = step(frac(WY * 0.01 / {line['dash'] + line['gap']:.2f}),"
        f" {line['dash'] / (line['dash'] + line['gap']):.4f});\n"
        f"float paint = (1.0 - smoothstep({line['half']:.3f}, {line['half'] + 0.03:.3f}, ax)) * dash"
        f" * smoothstep(0.30, 0.65, DetailG) * {line['left']:.3f};\n"
        f"float grit = smoothstep({half_width - edge['reach']:.2f}, {half_width - 0.1:.2f}, ax + (DetailB - 0.5) * 0.9)"
        " * smoothstep(0.25, 0.6, FieldG);\n"
        "return float2(paint, grit);"),
        [("WX", g.world_axis("x"), ""), ("WY", g.world_axis("y"), ""), ("DetailG", detail, "G"),
         ("DetailB", detail, "B"), ("FieldG", field2, "G")])
    crack = g.custom("Crack", F1, (
        f"return max(Fine * smoothstep({R['worn'][0]:.3f}, {R['worn'][1]:.3f}, Worn), Long);"),
        [("Fine", cracks, "R"), ("Long", cracks, "A"), ("Worn", field, "B")])
    base = g.custom("RoadColour", F3, (
        f"float3 c = Base * {vec(R['tint'])} * lerp(0.86, 1.12, Worn);\n"   # worn patches a little paler or darker
        f"c = lerp(c, {vec(line['paint'])}, M.x);\n"
        f"c = lerp(c, {vec(edge['grit'])}, M.y * 0.85);\n"
        f"c *= 1.0 - {R['crack_dark']:.3f} * C;\n"
        f"return lerp(c, {vec(R['puddle_colour'])}, P * {R['puddle_cover']:.3f});"),
        [("Base", colour, ""), ("Worn", detail, "B"), ("C", crack, ""), ("P", puddle, ""), ("M", marks, "")])
    rough_out = g.custom("RoadRough", F1, (
        f"float r = lerp({R['rough'][0]:.3f}, {R['rough'][1]:.3f}, Scan);\n"
        "r = lerp(r, 0.9, C * 0.6);\n"
        f"r = lerp(r, {edge['rough']:.3f}, M.y);\n"
        f"return lerp(r, {R['puddle_rough']:.3f}, P);"),
        [("Scan", rough, "R"), ("C", crack, ""), ("P", puddle, ""), ("M", marks, "")])
    normal_out = g.custom("RoadNormal", F3, "return normalize(lerp(N, float3(0.0, 0.0, 1.0), P));",
                          [("N", normal, ""), ("P", puddle, "")])
    specular = g.custom("RoadSpecular", F1, f"return lerp(0.5, {R['puddle_specular']:.3f}, P);", [("P", puddle, "")])
    return g.finish(base, rough_out, normal_out, specular)


def ground_mix(g, masks, pavement_edge):
    """The node that says what lies where on the ground: x leaf litter, y mud, z gravel strip, w standing water (the
    core of the mud). The ground and the pavements both read it, so their patches meet."""
    G = GROUND
    field = g.sample(masks, "mask", g.uv(G["field_tile"], (0.19, 0.53)))
    field2 = g.sample(masks, "mask", g.uv(G["field2_tile"], (0.47, 0.91)))
    detail = g.sample(masks, "mask", g.uv(G["detail_tile"], (0.61, 0.07)))
    return g.custom("GroundMix", F4, (
        f"float leaf = smoothstep({G['leaf'][0]:.3f}, {G['leaf'][1]:.3f},"
        " (FieldB + Field2G) * 0.5 + (DetailG - 0.5) * 0.18);\n"
        "float m = (FieldG + Field2B) * 0.5 + (DetailB - 0.5) * 0.18;\n"
        f"float mud = smoothstep({G['mud_edge'][0]:.3f}, {G['mud_edge'][1]:.3f}, m);\n"
        f"float water = smoothstep({G['water'][0]:.3f}, {G['water'][1]:.3f}, m);\n"
        f"float gravel = 1.0 - smoothstep({pavement_edge + G['gravel_strip'][0]:.2f},"
        f" {pavement_edge + G['gravel_strip'][1]:.2f}, abs(WX) * 0.01);\n"
        "return float4(leaf, mud, gravel * (1.0 - mud) * 0.85, water);"),
        [("FieldG", field, "G"), ("FieldB", field, "B"), ("Field2G", field2, "G"), ("Field2B", field2, "B"),
         ("DetailG", detail, "G"), ("DetailB", detail, "B"), ("WX", g.world_axis("x"), "")])


def build_ground(folder, asset_tools, texture_set, masks, pavement_edge):
    """pavement_edge: metres from the street's centre line to the pavement's outer edge."""
    G = GROUND
    g = Graph(folder, "M_Street_ground", asset_tools)
    layers = {}
    for name in ("grass", "leaves", "mud", "gravel"):
        tex = texture_set(G[name]["set"])
        uv = g.uv(G[name]["tile"])
        layers[name] = {"color": g.sample(tex["color"], "color", uv)}
        if name in ("grass", "mud"):  # the two that carry the relief; leaves and gravel borrow the grass normal
            layers[name]["normal"] = g.sample(tex["normal"], "normal", uv)
            layers[name]["rough"] = g.sample(tex["rough"], "rough", uv)
    mix = ground_mix(g, masks, pavement_edge)
    base = g.custom("GroundColour", F3, (
        f"float3 c = Grass * {vec(G['grass']['tint'])};\n"
        f"c = lerp(c, Leaves * {vec(G['leaves']['tint'])}, W.x);\n"
        f"c = lerp(c, Mud * {vec(G['mud']['tint'])}, W.y);\n"
        f"c = lerp(c, Gravel * {vec(G['gravel']['tint'])}, W.z);\n"
        f"return lerp(c, {vec(G['water_colour'])}, W.w * {G['water_cover']:.3f});"),
        [("Grass", layers["grass"]["color"], ""), ("Leaves", layers["leaves"]["color"], ""),
         ("Mud", layers["mud"]["color"], ""), ("Gravel", layers["gravel"]["color"], ""), ("W", mix, "")])
    rough_out = g.custom("GroundRough", F1, (
        "float r = lerp(0.85, 1.0, GrassR);\n"
        "r = lerp(r, 0.75, W.x);\n"   # damp leaves
        f"r = lerp(r, lerp({G['mud_rough'][0]:.3f}, {G['mud_rough'][1]:.3f}, MudR), W.y);\n"
        f"return lerp(r, {G['water_rough']:.3f}, W.w);"),
        [("GrassR", layers["grass"]["rough"], "R"), ("MudR", layers["mud"]["rough"], "R"), ("W", mix, "")])
    normal_out = g.custom("GroundNormal", F3, (
        "float3 n = lerp(GrassN, MudN, W.y);\n"
        "return normalize(lerp(n, float3(0.0, 0.0, 1.0), W.w));"),
        [("GrassN", layers["grass"]["normal"], ""), ("MudN", layers["mud"]["normal"], ""), ("W", mix, "")])
    specular = g.custom("GroundSpecular", F1, f"return lerp(0.5, {G['water_specular']:.3f}, W.w);", [("W", mix, "")])
    return g.finish(base, rough_out, normal_out, specular)


def build_pavement(folder, asset_tools, texture_set, masks, pavement_edge):
    """M_Street_pavement: the slabs, with the ground's mud and leaf litter carried across them (PAVEMENT)."""
    G, P = GROUND, PAVEMENT
    g = Graph(folder, "M_Street_pavement", asset_tools)
    slab = texture_set(P["set"])
    uv = g.uv(P["tile"])
    colour, normal, rough = g.sample(slab["color"], "color", uv), g.sample(slab["normal"], "normal", uv), \
        g.sample(slab["rough"], "rough", uv)
    mud = g.sample(texture_set(G["mud"]["set"])["color"], "color", g.uv(G["mud"]["tile"]))
    leaves = g.sample(texture_set(G["leaves"]["set"])["color"], "color", g.uv(G["leaves"]["tile"]))
    mix = ground_mix(g, masks, pavement_edge)
    base = g.custom("PavementColour", F3, (
        f"float3 c = Slab * {vec(P['tint'])};\n"
        f"c = lerp(c, Leaves * {vec(G['leaves']['tint'])}, W.x * {P['leaves']:.3f});\n"
        f"return lerp(c, Mud * {vec(G['mud']['tint'])}, W.y * {P['mud']:.3f});"),
        [("Slab", colour, ""), ("Leaves", leaves, ""), ("Mud", mud, ""), ("W", mix, "")])
    rough_out = g.custom("PavementRough", F1, (
        f"float r = lerp({P['rough'][0]:.3f}, {P['rough'][1]:.3f}, Scan);\n"
        f"return lerp(r, {G['mud_rough'][0]:.3f}, W.y * {P['mud']:.3f});"),
        [("Scan", rough, "R"), ("W", mix, "")])
    specular = g.node(unreal.MaterialExpressionConstant, -600, r=0.5)
    return g.finish(base, rough_out, normal, specular)
