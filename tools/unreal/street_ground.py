"""The look-dev street's ground (#462): a wet, cracked road with puddles, and yard ground blended from mud, dead grass,
leaf litter and gravel. Imported by setup_street_map.py (nothing runs on import); it builds, under the folder it is
given:

  T_StreetMasks      self-made tiling masks (this file, no other source), one texture read at several world scales:
                       R  fine "alligator" cracking (cell edges)       A  long cracks (large cell edges)
                       G, B  two slow fields, equalised (every level covers the same area): where water stands,
                             where the surface is worn, where one layer gives way to another
  T_StreetSpecks     the yards' flecks and tufts (street_specks.py: R soil, G dead grass), read by world position.
  M_Street_road      asphalt scan, wet all over; darker and rougher along the cracks (fine cracking only in worn
                     patches); a worn centre line; grit where the edges crumble; water (dark, smooth but no
                     mirror, flat) along the gutters, a little in the wheel ruts and rarely on the open road, each
                     pool inside a damp, darker margin (street_surface.py).
  M_Street_ground    dead grass, its scan read twice (the second read larger, turned and shifted, shown in patches:
                     street_surface.py) so its repeat draws no grid across a yard. It thins to bare soil over tens
                     of metres where the fields say the ground is poor, is trodden to soil along the kerbs and on
                     the paths across the yards, and is darker and wetter towards the road; leaf litter; standing
                     water; gravel beside the hard surfaces. #592: what else varies the yards is placed, not noise
                     (street_marks.py): dark damp ground at buildings' feet and round craters, churned soil in the
                     craters, soot round the damage, dark soil and litter under trees. #596: flecks of bare soil and tufts of
                     dead grass, scattered by use and damage (street_specks.py, T_StreetSpecks), break up the open
                     yard at the RTS camera. Every layer's edge is frayed at the size of a tussock, so from the RTS camera a layer fades in and has no outline.
  M_Street_pavement  concrete slabs under the same soil and leaf litter, read from the same fields, so a patch runs
                     from the verge across the pavement.

All three are laid out from world position in metres (top projection), so every slab shares one continuous pattern.
The road reads the distance from the street's centre line (world X = 0: the street runs north along it) for the
gutter, the centre line and the crumbled edges (so a road that does not run along X = 0, like the side street, gets
the puddles and cracks but not those). The ground and the pavements read the distance to the nearest hard surface
and to the nearest path, from the layout setup_street_map.py hands over (street_wear.py). The numbers in ROAD and
GROUND are look constants, set by eye against the concept frame and then checked with grade_compare.py.
"""
import os

import unreal

import level_rig
import street_marks
import street_puddles
import street_specks
import street_surface
import street_wear
import vfx_textures

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
WRAP = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
SAMPLER = {"color": unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,
           "normal": unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
           "rough": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, "mask": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS}

ROAD = {
    "set": "Asphalt031", "tile": 4.0, "tint": (0.36, 0.36, 0.38),
    "rough": (0.12, 0.55),         # #600: after rain, the film is thicker: smoother everywhere
    "crack_tile": 4.0,             # metres per repeat of the crack masks
    "crack_dark": 0.55,            # how much a crack darkens the asphalt
    "worn": (0.76, 0.86),          # fine cracking appears where the B field passes this (soft edge): a fifth of it
    # Two reads of the fields at tiles with no common multiple on a 240 m street: the pattern does not repeat.
    "field_tile": 23.0, "field2_tile": 37.0, "detail_tile": 5.3,
    "field2_stretch": 3.0,         # the second read is drawn out along the street: water lies in long shapes
    # Where water lies (street_surface.road_water). It stands where the fields' mean, with what the gutter and the
    # ruts add, passes "puddle" (a wide edge: a pool thins out, it is not cut out). On the open road that is rare.
    # #606: the gutter band and the ruts add no water now: they drew long regular strips along the street. The standing
    # water is the art pack's irregular puddle stamps (street_puddles.py, read from T_StreetPuddles_road); these
    # fields only leave the odd pool on the open road.
    "puddle": (0.80, 0.88),
    "gutter": 0.0,
    "ragged": 0.04,                # how far the quick field moves a pool's edge
    # Around a pool the asphalt is damp: darker (to "damp_dark" of its colour), from "damp_margin" below the pool's
    # own threshold. The margin is what keeps a pool from reading as a stencilled shape.
    "damp_margin": 0.16, "damp_dark": 0.55,
    # Wheel ruts: metres from the centre line (each side), half width, and how much they add to the field.
    "ruts": {"at": (1.5, 3.1), "half": 0.3, "add": 0.0},
    # Water under an overcast sky: flat, smooth, paler than the damp asphalt round it (#609; the #606 stamps in near-black
    # (0.03) with roughness 0.2 and specular 0.12 read from 40 m as dark oil blots). Its colour (how far the surface goes
    # to it: the dirty water's own, so it holds a pale grey from above where the sky does not mirror), roughness and
    # specular. The specular also sets what the water mirrors of the sky (the engine's grazing reflectance is 50 times
    # the head-on one, at most 1): 1.0 blew the 5 m view's far pools out to white, 0.3 left them dark from 40 m; 0.5
    # reads as grey sky in a smooth pool from both.
    "puddle_colour": (0.085, 0.085, 0.080), "puddle_cover": 0.92, "puddle_rough": 0.04, "puddle_specular": 0.5,
    # A pool's thin edge is dull before it is smooth: the specular is down at this share of a pool, and the
    # roughness falls with the square of the share. With both falling together the edge, smooth but still at the
    # asphalt's specular, mirrored more sky than the pool did and drew a pale line around it from the 5 m camera.
    "puddle_dull": 0.8,
    # A centre line, mostly worn away: half width, dash and gap (metres), its paint, and how much of it is left at best.
    "line": {"half": 0.06, "dash": 3.0, "gap": 4.5, "paint": (0.50, 0.50, 0.47), "left": 0.6},
    # The road's edges crumble into grit: how far in from the kerb (metres), the grit's colour and roughness.
    "edge": {"reach": 1.0, "grit": (0.10, 0.095, 0.085), "rough": 0.9},
    # #557 lived-on road. "macro": value mottle from the slow fields (darkest, brightest multiplier). "patch": repairs
    # and filled holes, straight-edged blocks of fresh, darker asphalt on a cell grid (metres), the "share" of cells
    # and their darkness. "mud": tracked in from the yards, a tongue of up to "reach" metres past the kerb line,
    # drawn out along the street by the second field; its colour and cover. "rut": tyre ruts darken the wheel tracks
    # (metres from the centre line, half width, darkness). "grime": the kerbside band of oil and dirt (metres, darkness).
    "macro": (0.72, 1.18),
    "patch": {"cell": (3.2, 2.1), "share": 0.07, "dark": 0.62},
    "mud": {"reach": 3.2, "colour": (0.13, 0.105, 0.08), "cover": 0.75},
    "rut": {"at": (1.5, 3.1), "half": 0.4, "dark": 0.78},
    "grime": {"band": 1.4, "dark": 0.62},
}
GROUND = {
    # The grass scan is read twice (street_surface.py): one read alone drew its 3.5 m repeat across every yard as
    # a grid of cells from the RTS camera. "second": the other read (metres per repeat, degrees its grid is turned,
    # its shift in repeats); it shows where the masks' fields, read at "by" metres per repeat (slow, quick) and
    # weighed by "weights", pass through "edge": patches of a few metres, smaller than a lattice needs to show.
    "grass": {"set": "Ground109", "tile": 3.5, "tint": (0.37, 0.32, 0.22),
              "second": {"tile": 5.9, "turn": 33.0, "offset": (0.37, 0.61), "edge": (0.40, 0.60),
                         "weights": (0.35, 0.65)},
              "by": (19.0, 6.1)},
    # Leaf litter: the scan is orange (its mean is three parts red to one and a half green), so the tint leans
    # blue to leave a dull brown; orange litter was half of what read as camouflage from the RTS camera.
    "leaves": {"set": "ScatteredLeaves009", "tile": 2.5, "tint": (0.25, 0.30, 0.42)},
    # Bare soil. The scan is orange-brown too; "sat" keeps that share of the tinted colour (0 = grey, 1 = all of
    # it). A third darker than the grass and a little warmer: darker than that, or greyer, and a path read as
    # tarmac.
    "mud": {"set": "Ground106", "tile": 3.0, "tint": (0.36, 0.33, 0.30), "sat": 0.8},
    "gravel": {"set": "Ground110", "tile": 4.0, "tint": (1.0, 0.96, 0.88)},
    # The masks' slow fields are read at five scales with no common multiple. "big" sets where the ground is poor
    # (shapes of 50 m and more), the two middle ones break its outline up, "detail" makes edges ragged at a few
    # metres and "fine" frays them at the size of a tussock.
    "big_tile": 167.0, "field_tile": 43.0, "field2_tile": 29.0, "detail_tile": 7.0,
    # "fine" is the mean of two reads, each (metres per repeat, degrees its grid is turned): one read alone showed
    # its own 1.9 m repeat from the RTS camera, as a lattice of squares along the world's axes.
    "fine_reads": ((1.9, 27.0), (3.3, -41.0)),
    "weights": (0.5, 0.3, 0.2),    # big, field, field2 in the soil's blend: they add up to 1
    # Bare soil by the blend of the fields: none below ramp[0], the most ("most", 0..1) from ramp[1] up. A wide ramp:
    # the grass thins over tens of metres, it does not stop at a line.
    "soil": {"ramp": (0.38, 0.85), "most": 0.88},
    # Leaf litter the same way, thin, and by the two middle fields only ("weights": field, field2; they add up to
    # 1): litter lies in drifts of a few metres, not in fifty-metre fields.
    "leaf": {"ramp": (0.45, 0.85), "most": 0.5, "weights": (0.6, 0.4)},
    # Trodden ground (street_wear.py gives the distances). "kerb": the band beside the road and pavements, metres
    # from the hard surface (full wear inside band[0], none past band[1]), its edge thrown about by "ragged" metres.
    # "path": the same across a path's edge (metres from it, negative on the path); "wander" metres of sideways
    # drift along its length (half of it each way); "thin" is how much wear the faintest stretch keeps.
    "kerb": {"band": (0.2, 4.5), "ragged": 2.5, "most": 0.9},
    "path": {"edge": (-0.3, 1.8), "ragged": 2.0, "wander": 3.0, "thin": 0.55},
    # Every layer's edge is frayed by the fine field: the layer shows where its amount plus the field (times "by",
    # centred) passes through "edge". So half an amount is a half-and-half scatter of tufts and soil, not a tint.
    "fray": {"edge": (0.30, 0.70), "by": 0.6},
    # Wetter near the road: within "reach" metres of a hard surface the soil gains ground ("soil" is added to the
    # blend) and water stands more readily ("water", added to its field). How wet a spot is, 0..1: "by_road" at
    # the kerb, falling to none at "reach", plus up to "by_low" where the water's field is high ("low": from, to).
    # A wet spot is darker (to "dark" of its colour when fully wet) and its soil shines ("mud_rough" in place of
    # the dry range below; the grass stays matt).
    "wet": {"reach": 14.0, "soil": 0.12, "water": 0.05, "by_road": 0.8, "low": (0.6, 0.9), "by_low": 0.5,
            "dark": 0.62, "mud_rough": (0.4, 0.7),
            # #600: after rain the whole yard is damp: "base" is wetness everywhere (0..1; the low spots and the road
            # side add to it), and "grass_rough" is what wet dead grass drops to (it stays matt when dry).
            "base": 0.4, "grass_rough": 0.8},
    # Standing water where the mean of the two middle fields passes this (t leaves 2 * (1 - t)^2 above it: 2 %
    # of open ground, more at the kerb); "water_ragged" is how far the detail field moves its edge.
    "water": (0.90, 0.95), "water_ragged": 0.10,
    "gravel_strip": (0.5, 3.5),    # metres beyond the hard surface: full gravel inside, none outside
    "gravel_under": 0.6,           # how much of the gravel the kerb's dirt hides
    # Dry soil is matt: at the old 0.3 to 0.7 every bare patch mirrored the overcast sky and read blue-grey.
    "mud_rough": (0.55, 0.9),
    # Standing water in the mud: as the road's puddles, and rougher still (it is shallow, over churned ground).
    "water_colour": (0.085, 0.080, 0.070), "water_cover": 0.7, "water_rough": 0.3, "water_specular": 0.1,
}
# The pavements: concrete slabs under the same mud and leaf litter as the ground beside them (the same field reads, so
# a patch of mud runs from the verge across the slabs), thinner: how much of each shows at most.
PAVEMENT = {"set": "Concrete034", "tile": 3.0, "tint": (0.20, 0.20, 0.197), "rough": (0.25, 0.8),
            "mud": 0.8, "leaves": 0.55,
            # #557: grime (a share of the colour taken out where the slow fields are high), and the verge's soil
            # creeping in from the pavement's outer edge: metres in, and how much of it at the edge.
            "grime": 0.4, "creep": {"reach": 1.4, "most": 0.9}}
# #557 macro variation of the yards, cut by #592: the free-floating 167 m and 43 m fields drew round blotches that the RTS
# camera read as camouflage paint. They stay at a few percent ("value": darkest, brightest multiplier; "damp": the share
# of the colour left in the dampest patch), too little to make a shape. What varies the yards now is street_marks.py.
YARD_MACRO = {"value": (0.97, 1.03), "damp": (0.96, 0.8)}
# #592 what lived-on and fought-over ground looks like (street_marks.py says where). "foot": the share of the colour
# left in dark damp ground at buildings' feet and round craters. "soil_dark": all bare soil, as a share of its scan
# (trampled paths read against the grass). "churn_dark": bare churned soil, as a share of the soil's colour. "soot":
# black dust round the damage (its colour, and how far the ground goes to it at most). "litter": dark soil and leaf
# litter under trees (how much of each shows, and the share of the colour left; #596: slight, under-tree ground was a
# dark cloud round every clump at 150 m).
MARKS = {"foot": 0.5, "soil_dark": 0.88, "churn_dark": 0.6, "soot": {"colour": (0.045, 0.043, 0.04), "cover": 0.9},
         "litter": {"soil": 0.3, "leaves": 0.25, "dark": 0.85}}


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
        self.name = name
        if eal.does_asset_exist(path):
            # Emptied and rebuilt in place, not deleted: the level's slabs keep the material they point at, so the
            # ground can be rebuilt without rebuilding the level (setup_street_map.py CONTENTION_STREET_GROUND).
            self.mat = unreal.load_asset(path)
            if not isinstance(self.mat, unreal.Material):
                raise RuntimeError(f"{path} exists and is not a material")
            mel.delete_all_material_expressions(self.mat)
            # Until finish() logs "rebuilt", this material is empty or half built: the log names it if a step fails.
            unreal.log(f"CONTENTION street ground: {path} emptied for a rebuild in place")
        else:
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

    def uv(self, tile_m, offset=(0.0, 0.0), stretch_y=1.0, turn_deg=0.0):
        """World XY in repeats of tile_m metres, shifted by offset (in repeats) so two reads of one texture differ.
        stretch_y draws the pattern out along world Y (the street) by that factor; turn_deg turns the texture's
        grid off the world's axes."""
        scale = self.node(unreal.MaterialExpressionMultiply, -1500, const_b=0.01 / tile_m)
        self.link(self.world, "", scale, "A")
        mask = self.node(unreal.MaterialExpressionComponentMask, -1350, r=True, g=True, b=False, a=False)
        self.link(scale, "", mask, "")
        if turn_deg != 0.0:
            mask = self.custom("Turn", unreal.CustomMaterialOutputType.CMOT_FLOAT2,
                               street_surface.turn_hlsl(turn_deg), [("P", mask, "")])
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

    def stamps(self, texture, mask, blur=0.0):
        """A sample of a puddle mask texture (street_puddles.py) at the world position: the mask is `mask` (x0, x1, y0,
        y1 in sim metres; world Y is minus sim y), clamped, so outside it and in the stamps' dry margins it reads 0.
        blur: a mip bias, for a soft read of the coverage (the damp margin round a pool)."""
        w = mask["x1"] - mask["x0"]
        h = mask["y1"] - mask["y0"]
        uv = self.custom("StampUV", F2, f"return float2((WX * 0.01 - {mask['x0']:.4f}) / {w:.4f}, "
                                        f"({mask['y1']:.4f} + WY * 0.01) / {h:.4f});",
                         [("WX", self.world_axis("x"), ""), ("WY", self.world_axis("y"), "")])
        props = {"texture": texture, "sampler_type": SAMPLER["mask"]}
        if blur:
            props.update(mip_value_mode=unreal.TextureMipValueMode.TMVM_MIP_BIAS, const_mip_value=blur)
        s = self.node(unreal.MaterialExpressionTextureSample, -1000, **props)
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
        unreal.log(f"CONTENTION street ground: {self.name} rebuilt and saved")
        return self.mat


F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
F2 = unreal.CustomMaterialOutputType.CMOT_FLOAT2
F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
F4 = unreal.CustomMaterialOutputType.CMOT_FLOAT4


def vec(c):
    return "float3(%.4f, %.4f, %.4f)" % tuple(c)


def build_puddle_textures(folder, asset_tools, paths):
    """T_StreetPuddles_road and _yard from the PNGs street_puddles.bake wrote (paths: {"road": file, "yard": file}): linear,
    clamped, so a read outside the mask is its dry border. Returns {"road": texture, "yard": texture}."""
    out = {}
    for name, source in paths.items():
        task = unreal.AssetImportTask()
        level_rig.setp(task, filename=source, destination_path=folder, destination_name=f"T_StreetPuddles_{name}",
                       automated=True, replace_existing=True, save=False)
        asset_tools.import_asset_tasks([task])
        tex = unreal.load_asset(f"{folder}/T_StreetPuddles_{name}")
        if tex is None:
            raise SystemExit(f"import of {source} made no texture")
        level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_MASKS, srgb=False,
                       address_x=unreal.TextureAddress.TA_CLAMP, address_y=unreal.TextureAddress.TA_CLAMP)
        eal.save_loaded_asset(tex)
        out[name] = tex
    return out


def build_road(folder, asset_tools, texture_set, masks, half_width, puddles):
    """half_width: metres from the street's centre line to the kerb. puddles: build_puddle_textures()'s result."""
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
    # Water: x a pool, y the damp margin around it. Two reads of the slow fields, the quick one to fray the edge,
    # plus where it gathers: the gutters (a band inside each kerb) and the wheel ruts.
    puddle = g.custom("Puddle", F2, street_surface.road_water_hlsl(*street_surface.check_road_water(R, half_width)),
                      [("Field", field, "G"), ("Field2", field2, "B"), ("Detail", detail, "G"),
                       ("WX", g.world_axis("x"), "")])
    # #606: the art pack's puddle stamps (x coverage, y the damp margin from a blurred read, z the depth) join the fields' pools.
    stamp, soft = g.stamps(puddles["road"], street_puddles.ROAD_MASK), g.stamps(puddles["road"], street_puddles.ROAD_MASK, 3.0)
    puddle = g.custom("PuddleStamps", F3, "return float3(max(P.x, S.r), max(P.y, max(S.r, saturate(B.r * 4.0))), S.g);",
                      [("P", puddle, ""), ("S", stamp, ""), ("B", soft, "")])
    # Marks: x the centre line's paint (dashes along the street, eaten by the fast field), y the grit at the edges
    # (the outer metre, ragged by both fields).
    line, edge = R["line"], R["edge"]
    marks = g.custom("RoadMarks", F2, (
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
    # #557: what has happened to the road. x slow value mottle, y repair patches, z tyre ruts, w kerbside grime; and
    # the mud the yards' traffic has tracked on. The side street (it runs along X) has the mottle and the patches only.
    patch, rut, grime, mud = R["patch"], R["rut"], R["grime"], R["mud"]
    wear_road = g.custom("RoadWear", F4, (
        "float ax = abs(WX) * 0.01;\n"
        f"float onmain = 1.0 - step({half_width + 0.05:.3f}, ax);\n"
        "float macro = smoothstep(0.15, 0.85, saturate(FieldB * 0.6 + Field2G * 0.4));\n"
        f"float2 cellsize = float2({patch['cell'][0]:.3f}, {patch['cell'][1]:.3f});\n"
        "float2 cp = float2(WX, WY) * 0.01 / cellsize;\n"
        "float2 cell = floor(cp);\n"
        "float h = frac(sin(dot(cell, float2(12.9898, 78.233))) * 43758.5453);\n"
        "float h2 = frac(sin(dot(cell, float2(39.346, 11.135))) * 43758.5453);\n"
        "float2 f = frac(cp);\n"
        "float2 lo = float2(0.08 + 0.3 * h2, 0.08 + 0.25 * frac(h2 * 7.3));\n"
        "float2 hi = lo + float2(0.4 + 0.2 * frac(h2 * 3.1), 0.45);\n"
        f"float patch = step({1.0 - patch['share']:.3f}, h) * step(lo.x, f.x) * step(f.x, hi.x)"
        " * step(lo.y, f.y) * step(f.y, hi.y);\n"
        f"float rd = min(abs(ax - {rut['at'][0]:.3f}), abs(ax - {rut['at'][1]:.3f}));\n"
        f"float rut = (1.0 - smoothstep({rut['half'] * 0.5:.3f}, {rut['half'] * 1.4:.3f}, rd))"
        " * smoothstep(0.25, 0.65, Field2G) * onmain;\n"
        f"float kerb = smoothstep({half_width - grime['band']:.3f}, {half_width:.3f}, ax + (DetailG - 0.5) * 0.6)"
        " * (0.5 + 0.5 * Field2G) * onmain;\n"
        "return float4(macro, patch, rut, kerb);"),
        [("WX", g.world_axis("x"), ""), ("WY", g.world_axis("y"), ""), ("FieldB", field, "B"),
         ("Field2G", field2, "G"), ("DetailG", detail, "G")])
    mud_road = g.custom("RoadMud", F1, (
        "float ax = abs(WX) * 0.01;\n"
        "float t = smoothstep(0.35, 0.8, Field2G);\n"
        f"float depth = ax - ({half_width:.3f} - {mud['reach']:.3f} * t) + (DetailG - 0.5) * 0.8;\n"
        f"return smoothstep(0.0, 0.7, depth) * (1.0 - step({half_width + 0.05:.3f}, abs(WX) * 0.01));"),
        [("WX", g.world_axis("x"), ""), ("Field2G", field2, "G"), ("DetailG", detail, "G")])
    base = g.custom("RoadColour", F3, (
        f"float3 c = Base * {vec(R['tint'])} * lerp(0.86, 1.12, Worn);\n"   # worn patches a little paler or darker
        f"c *= lerp({R['macro'][0]:.3f}, {R['macro'][1]:.3f}, Wr.x);\n"
        f"c *= lerp(1.0, {patch['dark']:.3f}, Wr.y);\n"
        f"c *= lerp(1.0, {rut['dark']:.3f}, Wr.z);\n"
        f"c *= lerp(1.0, {grime['dark']:.3f}, Wr.w);\n"
        f"c = lerp(c, {vec(mud['colour'])}, Mud * {mud['cover']:.3f});\n"
        f"c = lerp(c, {vec(line['paint'])}, M.x);\n"
        f"c = lerp(c, {vec(edge['grit'])}, M.y * 0.85);\n"
        f"c *= 1.0 - {R['crack_dark']:.3f} * C;\n"
        f"c *= lerp(1.0, {R['damp_dark']:.3f}, P.y);\n"
        f"return lerp(c, {vec(R['puddle_colour'])} * lerp(1.3, 0.75, P.z), P.x * {R['puddle_cover']:.3f});"),
        [("Base", colour, ""), ("Worn", detail, "B"), ("C", crack, ""), ("P", puddle, ""), ("M", marks, ""),
         ("Wr", wear_road, ""), ("Mud", mud_road, "")])
    rough_out = g.custom("RoadRough", F1, (
        f"float r = lerp({R['rough'][0]:.3f}, {R['rough'][1]:.3f}, Scan);\n"
        "r = lerp(r, 0.9, C * 0.6);\n"
        "r = lerp(r, 0.8, Wr.y);\n"      # a repair is matt, new, dry
        "r = lerp(r, 0.85, Mud);\n"
        f"r = lerp(r, {edge['rough']:.3f}, M.y);\n"
        f"return lerp(r, {R['puddle_rough']:.3f} * lerp(1.0, 0.6, P.z), P.x * P.x);"),
        [("Scan", rough, "R"), ("C", crack, ""), ("P", puddle, ""), ("M", marks, ""), ("Wr", wear_road, ""),
         ("Mud", mud_road, "")])
    normal_out = g.custom("RoadNormal", F3, "return normalize(lerp(N, float3(0.0, 0.0, 1.0), P.x * P.x));",
                          [("N", normal, ""), ("P", puddle, "")])
    specular = g.custom("RoadSpecular", F1, (
        f"return lerp(0.5, {R['puddle_specular']:.3f}, saturate(P.x / {R['puddle_dull']:.3f}));"), [("P", puddle, "")])
    return g.finish(base, rough_out, normal_out, specular)


def ground_mix(g, masks, wear, trodden, puddles):
    """The nodes that say what lies where on the ground. Returns (mix, wet): mix is x leaf litter, y bare soil,
    z gravel strip, w standing water; wet is 0..1, how wet the surface is. The ground and the pavements both read
    them, so their patches meet. wear: {"rects", "segs"} from street_wear.py. trodden: False on the pavements (slabs
    do not wear to soil where people walk). puddles: build_puddle_textures()'s result (#606: the yard stamps are standing
    water)."""
    G = GROUND
    big = g.sample(masks, "mask", g.uv(G["big_tile"], (0.29, 0.77)))
    field = g.sample(masks, "mask", g.uv(G["field_tile"], (0.19, 0.53)))
    field2 = g.sample(masks, "mask", g.uv(G["field2_tile"], (0.47, 0.91)))
    detail = g.sample(masks, "mask", g.uv(G["detail_tile"], (0.61, 0.07)))
    (tile_a, turn_a), (tile_b, turn_b) = G["fine_reads"]
    fine = g.sample(masks, "mask", g.uv(tile_a, (0.13, 0.41), turn_deg=turn_a))
    fine2 = g.sample(masks, "mask", g.uv(tile_b, (0.67, 0.29), turn_deg=turn_b))
    kerb, path, fray, wet, soil, leaf = G["kerb"], G["path"], G["fray"], G["wet"], G["soil"], G["leaf"]
    place = g.custom("GroundPlace", F2, (
        "float2 Warp = Noise.gb - 0.5;\n" + street_wear.hlsl(wear["rects"], wear["segs"], path["wander"])),
        [("WX", g.world_axis("x"), ""), ("WY", g.world_axis("y"), ""), ("Noise", field2, "")])
    w_big, w_field, w_field2 = G["weights"]
    if trodden:
        local = (
            f"float near = 1.0 - smoothstep(0.0, {wet['reach']:.3f}, Place.x);\n"
            f"float kerb = (1.0 - smoothstep({kerb['band'][0]:.3f}, {kerb['band'][1]:.3f},"
            f" Place.x + (DetailG - 0.5) * {kerb['ragged']:.3f})) * {kerb['most']:.3f};\n"
            f"float path = (1.0 - smoothstep({path['edge'][0]:.3f}, {path['edge'][1]:.3f},"
            f" Place.y + (DetailB - 0.5) * {path['ragged']:.3f}))"
            f" * lerp({path['thin']:.3f}, 1.0, smoothstep(0.2, 0.6, Field2G));\n"
            "float trod = max(kerb, path);\n")
    else:
        # A pavement is a hard surface itself: it takes the soil the fields give it, with no more of it (and no
        # wear) for being beside the road. With the road's share added the slabs were mostly soil, and the clean
        # ones left between read as frost.
        local = "float near = 0.0;\nfloat trod = 0.0;\n"
    body = (
        "float FineG = (Fine.g + Fine2.b) * 0.5;\n"
        "float FineB = (Fine.b + Fine2.g) * 0.5;\n"
        f"float m = BigG * {w_big:.3f} + FieldG * {w_field:.3f} + Field2B * {w_field2:.3f};\n"
        f"float lf = FieldB * {leaf['weights'][0]:.3f} + Field2G * {leaf['weights'][1]:.3f};\n"
        + local +
        f"float soil = smoothstep({soil['ramp'][0]:.3f}, {soil['ramp'][1]:.3f}, m + near * {wet['soil']:.3f})"
        f" * {soil['most']:.3f};\n"
        f"float wm = (FieldG + Field2B) * 0.5 + (DetailB - 0.5) * {G['water_ragged']:.3f}"
        f" + near * {wet['water']:.3f};\n"
        f"float water = max(smoothstep({G['water'][0]:.3f}, {G['water'][1]:.3f}, wm), Stamp.r);\n"
        f"float dirt = max(smoothstep({fray['edge'][0]:.3f}, {fray['edge'][1]:.3f},"
        f" max(soil, trod) + (FineG - 0.5) * {fray['by']:.3f}), water);\n"
        f"float leaf = smoothstep({fray['edge'][0]:.3f}, {fray['edge'][1]:.3f},"
        f" smoothstep({leaf['ramp'][0]:.3f}, {leaf['ramp'][1]:.3f}, lf) * {leaf['most']:.3f} * (1.0 - trod)"
        f" + (FineB - 0.5) * {fray['by']:.3f});\n"
        f"float gravel = (1.0 - smoothstep({G['gravel_strip'][0]:.3f}, {G['gravel_strip'][1]:.3f}, Place.x))"
        f" * (1.0 - {G['gravel_under']:.3f} * dirt);\n"
        f"float wet = saturate({wet['base']:.3f} + near * {wet['by_road']:.3f}"
        f" + smoothstep({wet['low'][0]:.3f}, {wet['low'][1]:.3f}, wm) * {wet['by_low']:.3f} + Stamp.r * 0.5);\n")
    inputs = [("BigG", big, "G"), ("FieldG", field, "G"), ("FieldB", field, "B"),
              ("Field2G", field2, "G"), ("Field2B", field2, "B"), ("DetailG", detail, "G"), ("DetailB", detail, "B"),
              ("Fine", fine, ""), ("Fine2", fine2, ""), ("Place", place, ""),
              ("Stamp", g.stamps(puddles["yard"], street_puddles.YARD_MASK), "")]
    mix = g.custom("GroundMix", F4, body + "return float4(leaf, dirt, gravel, water);", inputs)
    return mix, g.custom("GroundWet", F1, body + "return wet;", inputs), place, detail


def mud_colour(sample_name):
    """HLSL statements that leave the soil's colour in `mud`, from its scan's sample: tinted, then part of its
    colour taken out."""
    M = GROUND["mud"]
    return (f"float3 mud = {sample_name} * {vec(M['tint'])};\n"
            f"mud = lerp(dot(mud, float3(0.30, 0.59, 0.11)).xxx, mud, {M['sat']:.3f});\n")


# #596 the flecks: the texture's extent in metres (it covers the yards with a margin) and its pixels per metre, how much of the
# soil's colour a soil fleck shows, how dark it is, and how much a dead-grass tuft shows and the factor it brightens the colour by.
SPECKS = {"extent": (-90.0, -60.0, 90.0, 185.0), "px_per_m": 6, "soil": 0.8, "soil_dark": 0.8, "tuft": 0.6,
          "tuft_gain": (1.28, 1.2, 1.02)}


def build_specks(folder, asset_tools, damage, path_distance):
    """T_StreetSpecks (street_specks.py): the yards' soil flecks and dead-grass tufts, by the damage list and the paths."""
    soil_p, tuft_p = street_specks.chances(damage, path_distance)
    w, h, rgba = street_specks.field(SPECKS["extent"], SPECKS["px_per_m"], soil_p, tuft_p)
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Saved", "Street")
    os.makedirs(out_dir, exist_ok=True)
    source = os.path.abspath(os.path.join(out_dir, "T_StreetSpecks.png"))
    vfx_textures.write_png(source, w, h, rgba)
    task = unreal.AssetImportTask()
    level_rig.setp(task, filename=source, destination_path=folder, destination_name="T_StreetSpecks", automated=True,
                   replace_existing=True, save=False)
    asset_tools.import_asset_tasks([task])
    tex = unreal.load_asset(f"{folder}/T_StreetSpecks")
    if tex is None:
        raise SystemExit(f"import of {source} made no texture")
    # Clamped: outside the extent the lookup reads the (clear) edge. Masks, linear, with mips (at 150 m a fleck is a pixel).
    level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_MASKS, srgb=False,
                   address_x=unreal.TextureAddress.TA_CLAMP, address_y=unreal.TextureAddress.TA_CLAMP)
    eal.save_loaded_asset(tex)
    return tex


def specks_uv(g):
    """A Custom node: the world position's place in T_StreetSpecks (u east, v from the north edge), float2."""
    x0, y0, x1, y1 = SPECKS["extent"]
    return g.custom("SpeckUV", F2, (
        f"return float2((WX * 0.01 - {x0:.3f}) / {x1 - x0:.3f}, ({y1:.3f} + WY * 0.01) / {y1 - y0:.3f});"),
        [("WX", g.world_axis("x"), ""), ("WY", g.world_axis("y"), "")])


def build_ground(folder, asset_tools, texture_set, masks, wear, puddles, marks=None, specks=None):
    """puddles: build_puddle_textures()'s result. wear: where the ground is trodden and wet: {"rects": street_wear.check_rects(...), "segs":
    street_wear.segments(...)}. marks: street_marks.check()'s result (footprints, craters, damage, tree discs), or None
    for a yard with none of them. specks: T_StreetSpecks (build_specks), or None for a yard without flecks."""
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
    # The grass's second read (colour and roughness; the relief stays the first read's: a turned normal map would
    # need its vectors turned back, and under this sky the relief does not show from the RTS camera).
    second = street_surface.check_second(G["grass"]["tile"], G["grass"]["second"])
    grass = texture_set(G["grass"]["set"])
    uv2 = g.uv(second["tile"], second["offset"], turn_deg=second["turn"])
    grass2 = {"color": g.sample(grass["color"], "color", uv2), "rough": g.sample(grass["rough"], "rough", uv2)}
    slow_tile, quick_tile = G["grass"]["by"]
    share = g.custom("GrassSecond", F1, street_surface.second_share_hlsl(second), [
        ("Slow", g.sample(masks, "mask", g.uv(slow_tile, (0.53, 0.17))), "B"),
        ("Quick", g.sample(masks, "mask", g.uv(quick_tile, (0.09, 0.71))), "G")])
    mix, wet, _place, detail = ground_mix(g, masks, wear, True, puddles)   # detail: the quick field, which frays the marks' edges
    # #557: value and damp patches at the scale of the RTS view (YARD_MACRO).
    macro = g.custom("YardMacro", F2, (
        f"return float2(lerp({YARD_MACRO['value'][0]:.3f}, {YARD_MACRO['value'][1]:.3f}, smoothstep(0.1, 0.9, Big)),"
        f" lerp(1.0, {YARD_MACRO['damp'][0]:.3f}, smoothstep(0.55, 0.85, Field)));"),
        [("Big", g.sample(masks, "mask", g.uv(G["big_tile"], (0.71, 0.33))), "G"),
         ("Field", g.sample(masks, "mask", g.uv(G["field_tile"], (0.83, 0.12))), "B")])
    # #592: dark wet feet, churned soil, soot and litter, from known positions (street_marks.py).
    placed = g.custom("GroundMarks", F4, street_marks.hlsl(*(marks or ([], [], [], []))),
                      [("WX", g.world_axis("x"), ""), ("WY", g.world_axis("y"), ""), ("Rough", detail, "G")])
    K, soot, litter = MARKS, MARKS["soot"], MARKS["litter"]
    # #596: flecks of bare soil and tufts of dead grass; with no texture the weights read zero.
    fleck = g.sample(specks, "mask", specks_uv(g)) if specks is not None else g.node(
        unreal.MaterialExpressionConstant4Vector, -1000, constant=unreal.LinearColor(0.0, 0.0, 0.0, 0.0))
    base = g.custom("GroundColour", F3, (
        f"float3 c = lerp(Grass, Grass2, S) * {vec(G['grass']['tint'])};\n"
        "c *= Macro.x;\n"
        f"c = lerp(c, Leaves * {vec(G['leaves']['tint'])}, W.x);\n"
        + mud_colour("Mud") +
        f"c = lerp(c, mud * {K['soil_dark']:.3f}, W.y);\n"
        f"c = lerp(c, mud * {SPECKS['soil_dark']:.3f}, Fleck.r * {SPECKS['soil']:.3f});\n"
        f"c = lerp(c, c * {vec(SPECKS['tuft_gain'])}, Fleck.g * {SPECKS['tuft']:.3f});\n"
        f"c = lerp(c, mud * {K['churn_dark']:.3f}, M.y);\n"
        f"c = lerp(c, mud * {litter['dark']:.3f}, M.w * {litter['soil']:.3f});\n"
        f"c = lerp(c, Leaves * {vec(G['leaves']['tint'])} * {litter['dark']:.3f}, M.w * {litter['leaves']:.3f});\n"
        f"c = lerp(c, Gravel * {vec(G['gravel']['tint'])}, W.z);\n"
        f"c *= lerp(1.0, {G['wet']['dark']:.3f}, Wet);\n"
        f"c *= lerp(1.0, {K['foot']:.3f}, M.x);\n"
        f"c = lerp(c, {vec(soot['colour'])}, M.z * {soot['cover']:.3f});\n"
        "c *= Macro.y;\n"
        f"return lerp(c, {vec(G['water_colour'])}, W.w * {G['water_cover']:.3f});"),
        [("M", placed, ""), ("Fleck", fleck, ""), ("Macro", macro, ""), ("Grass", layers["grass"]["color"], ""), ("Grass2", grass2["color"], ""), ("S", share, ""),
         ("Leaves", layers["leaves"]["color"], ""),
         ("Mud", layers["mud"]["color"], ""), ("Gravel", layers["gravel"]["color"], ""), ("W", mix, ""),
         ("Wet", wet, "")])
    wet_rough = G["wet"]["mud_rough"]
    rough_out = g.custom("GroundRough", F1, (
        # The grass stays matt wet or dry: lower, a low sun glints off it.
        "float r = lerp(0.85, 1.0, lerp(GrassR, Grass2R, S));\n"
        f"r = lerp(r, {G['wet']['grass_rough']:.3f}, Wet * 0.7);\n"   # #600: wet dead grass shines a little
        "r = lerp(r, 0.75, W.x);\n"   # damp leaves
        f"float dry = lerp({G['mud_rough'][0]:.3f}, {G['mud_rough'][1]:.3f}, MudR);\n"
        f"float soaked = lerp({wet_rough[0]:.3f}, {wet_rough[1]:.3f}, MudR);\n"
        "r = lerp(r, lerp(dry, soaked, Wet), W.y);\n"
        f"return lerp(r, {G['water_rough']:.3f}, W.w);"),
        [("GrassR", layers["grass"]["rough"], "R"), ("Grass2R", grass2["rough"], "R"), ("S", share, ""),
         ("MudR", layers["mud"]["rough"], "R"), ("W", mix, ""), ("Wet", wet, "")])
    normal_out = g.custom("GroundNormal", F3, (
        "float3 n = lerp(GrassN, MudN, W.y);\n"
        "return normalize(lerp(n, float3(0.0, 0.0, 1.0), W.w));"),
        [("GrassN", layers["grass"]["normal"], ""), ("MudN", layers["mud"]["normal"], ""), ("W", mix, "")])
    specular = g.custom("GroundSpecular", F1, f"return lerp(0.25, {G['water_specular']:.3f}, W.w);", [("W", mix, "")])
    return g.finish(base, rough_out, normal_out, specular)


def build_pavement(folder, asset_tools, texture_set, masks, wear, puddles):
    """M_Street_pavement: the slabs, with the ground's soil and leaf litter carried across them (PAVEMENT).
    wear, puddles: as build_ground."""
    G, P = GROUND, PAVEMENT
    g = Graph(folder, "M_Street_pavement", asset_tools)
    slab = texture_set(P["set"])
    uv = g.uv(P["tile"])
    colour, normal, rough = g.sample(slab["color"], "color", uv), g.sample(slab["normal"], "normal", uv), \
        g.sample(slab["rough"], "rough", uv)
    mud = g.sample(texture_set(G["mud"]["set"])["color"], "color", g.uv(G["mud"]["tile"]))
    leaves = g.sample(texture_set(G["leaves"]["set"])["color"], "color", g.uv(G["leaves"]["tile"]))
    mix, _wet, place, detail = ground_mix(g, masks, wear, False, puddles)
    cr = P["creep"]
    # #557: x grime (slow, from the fields), y the verge's soil creeping in over the outer edge, ragged by the
    # detail field (place.x is the distance to the road-and-pavement block's edge: negative inside).
    edges = g.custom("PavementEdge", F2, (
        f"float grime = smoothstep(0.35, 0.85, Wide) * {P['grime']:.3f};\n"
        f"float creep = (1.0 - smoothstep(0.0, {cr['reach']:.3f}, -Place.x + (Rough - 0.5) * 0.9)) * {cr['most']:.3f};\n"
        "return float2(grime, saturate(creep));"),
        [("Wide", g.sample(masks, "mask", g.uv(G["field_tile"], (0.4, 0.8))), "G"), ("Rough", detail, "G"),
         ("Place", place, "")])
    base = g.custom("PavementColour", F3, (
        f"float3 c = Slab * {vec(P['tint'])};\n"
        "c *= 1.0 - E.x;\n"
        f"c = lerp(c, Leaves * {vec(G['leaves']['tint'])}, W.x * {P['leaves']:.3f});\n"
        + mud_colour("Mud") +
        f"c = lerp(c, mud, W.y * {P['mud']:.3f});\n"
        "return lerp(c, mud, E.y);"),
        [("Slab", colour, ""), ("Leaves", leaves, ""), ("Mud", mud, ""), ("W", mix, ""), ("E", edges, "")])
    rough_out = g.custom("PavementRough", F1, (
        f"float r = lerp({P['rough'][0]:.3f}, {P['rough'][1]:.3f}, Scan);\n"
        f"return lerp(r, {G['mud_rough'][0]:.3f}, W.y * {P['mud']:.3f});"),
        [("Scan", rough, "R"), ("W", mix, "")])
    specular = g.node(unreal.MaterialExpressionConstant, -600, r=0.5)
    return g.finish(base, rough_out, normal, specular)
