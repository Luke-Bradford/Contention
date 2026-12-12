"""The TownEdge object register (#719): every object a viewer can single out in the target frame
`D:/Contention/work/concept-city/town_edge_sun.png`, studied object by object (look-only reference: never traced, projected or used as a texture;
the outlines below are hand-read from it and nothing is copied but the layout).

Two parts:
  OBJECTS    the register: id, class, depth tier is derived, `outline` = image-space polygon of the visible faces (1672 x 941 pixels, the
             picture's own size), and how the object is built. Buildings carry a ground quad (three image points: left, front and right
             corner at ground level; the fourth follows), eave and ridge heights, roof, material class and two colour sample points.
  MATCH CAMERA  the frozen camera that the register's ground is placed through (`CAMERA`, from docs/research/art-2026-12/outside-review-plan.md
             section 2, then corrected by the engine overlay).

`python tools/unreal/town_edge_register.py write` back-projects every ground point through the camera onto the ground plane and writes
`tools/unreal/town_edge_plan.json`: positions in metres (datum: tram median beside the zebra; +Y up the avenue, +X toward the square),
sizes, heights, facing, colour sampled from the target, and the register in the form `tools/art/match_report.py` reads. The scene is
built from that file only (`setup_town_edge.py`), so a register entry and a scene object share one id.
Pure Python (numpy, Pillow); no engine.
"""
from __future__ import annotations

import json
import math
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
TARGET = pathlib.Path("D:/Contention/work/concept-city/town_edge_sun.png")
FRAME = (1672, 941)

# Match camera (sim metres, z above the datum), horizontal field of view in degrees; yaw is the heading measured from +Y toward -X.
CAMERA = {"x": 50.0, "y": -75.0, "z": 49.0, "pitch_down": 17.5, "yaw_toward_minus_x": 13.0, "hfov": 56.0}


def ell(cx, cy, rx, ry, n=14):
    return [[round(cx + rx * math.cos(2 * math.pi * i / n), 1), round(cy + ry * math.sin(2 * math.pi * i / n), 1)] for i in range(n)]


def rect(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


OBJECTS: list[dict] = []


def add(**kw):
    OBJECTS.append(kw)


def bld(id, outline, base, eave, ridge, roof, wall, wall_px, roof_px, storeys=2, material="plaster", roof_mat="tile", ridge_along="long", cls="building"):
    add(id=id, kind="building", **{"class": cls}, outline=outline, base=base, eave=eave, ridge=ridge, roof=roof, wall=wall,
        wall_px=wall_px, roof_px=roof_px, storeys=storeys, material=material, roof_material=roof_mat, ridge_along=ridge_along)


def tree(id, cx, cy, rx, ry, base, tone="ochre", leaf=0.6, cls="canopy"):
    """A crown ellipse read from the target (centre, radii in pixels) and the trunk's ground point."""
    add(id=id, kind="tree", **{"class": cls}, outline=ell(cx, cy, rx, ry), base=list(base), tone=tone, leaf=leaf, crown_px=[cx, cy])


def ground(id, outline, material, cls="ground", sample=None, kind="ground", **extra):
    add(id=id, kind=kind, **{"class": cls}, outline=outline, material=material, sample=sample, **extra)


# --------------------------------------------------------------------------------------------------------------------
# Ground and paved areas. The avenue is built in world metres from the left kerb trace (see AVENUE below): its parts carry no outline
# here; `derive_avenue` fills them in from the projected world polygons, and the report's check for them is therefore the geometry.
KERB_LEFT_PX = [(40, 941), (150, 815), (245, 720), (350, 615), (450, 535), (550, 455), (582, 420), (690, 340), (760, 285), (830, 220),
                (900, 165), (960, 122), (1025, 95), (1080, 67), (1110, 42)]
AVENUE_SECTION_M = [("walk_l", 3.0, "walk"), ("carriageway_l", 7.0, "asphalt"), ("tram", 7.0, "tram"), ("carriageway_r", 7.0, "asphalt"), ("walk_r", 3.0, "walk")]
RAIL_PX = [(-40, 740), (0, 722), (150, 640), (300, 545), (400, 480), (475, 432), (546, 355), (636, 302), (675, 257), (668, 218), (633, 196),
           (578, 190), (520, 186)]

ground("square", [[785, 548], [1160, 393], [1262, 405], [1340, 405], [1500, 462], [1262, 680], [1180, 648], [965, 583]], "cobble", cls="paving")
ground("zebra", [[392, 818], [540, 816], [546, 848], [395, 852]], "paint", cls="road")
ground("yard", [[0, 330], [80, 325], [190, 310], [240, 300], [300, 300], [440, 300], [480, 330], [420, 395], [335, 425], [250, 470], [165, 502],
                [30, 572], [0, 588]], "yard_concrete")
ground("field_far_r", [[1340, 52], [1672, 50], [1672, 112], [1560, 115], [1420, 100], [1340, 85]], "field")
ground("belt_far_r", [[1090, 22], [1672, 8], [1672, 50], [1340, 52], [1260, 62], [1090, 55]], "tree_belt", cls="canopy")
ground("district_far_r", [[1150, 60], [1340, 60], [1340, 110], [1672, 112], [1672, 200], [1480, 205], [1250, 200], [1150, 170]], "garden_roofs", cls="building")
ground("district_mid_r", [[1380, 112], [1672, 118], [1672, 262], [1560, 255], [1420, 235], [1380, 190]], "garden_roofs", cls="building")
ground("garden_beds_r", [[1275, 740], [1672, 650], [1672, 941], [1280, 941], [1230, 860]], "garden")
ground("plots_mid_l", [[640, 200], [780, 195], [820, 285], [700, 290], [650, 260]], "garden")

# --------------------------------------------------------------------------------------------------------------------
# Buildings, near to far. base = three image points at ground level (left, front, right corner); the hidden back corner follows.
bld("house_sw", [[556, 850], [640, 772], [740, 790], [790, 820], [900, 850], [1040, 900], [1040, 941], [560, 941]],
    [[556, 960], [700, 1012], [980, 945]], 6.4, 10.5, "hip", "brick", [600, 905], [640, 825], 3, "brick", "slate")
bld("house_yellow", [[703, 598], [790, 566], [880, 590], [965, 628], [964, 726], [905, 742], [830, 752], [740, 722], [705, 705]],
    [[705, 708], [828, 752], [965, 727]], 6.4, 10.2, "hip", "ochre", [740, 680], [800, 610], 2, "plaster", "slate")
bld("house_green", [[927, 686], [985, 650], [1060, 628], [1165, 690], [1208, 722], [1205, 790], [1195, 835], [1105, 850], [1000, 830], [935, 800]],
    [[934, 792], [1098, 850], [1206, 812]], 6.4, 10.6, "hip", "green_grey", [1000, 760], [1060, 690], 2, "plaster", "tile")
bld("house_brick_r", [[1313, 645], [1385, 590], [1420, 585], [1480, 625], [1482, 650], [1478, 700], [1440, 708], [1330, 690], [1315, 655]],
    [[1318, 690], [1440, 708], [1480, 688]], 6.0, 9.2, "hip", "brick", [1380, 680], [1400, 620], 2, "brick", "zinc")
bld("house_green_r", [[1425, 520], [1475, 480], [1540, 480], [1580, 515], [1578, 560], [1575, 598], [1520, 602], [1430, 575]],
    [[1430, 578], [1522, 602], [1578, 585]], 6.4, 10.0, "hip", "green_grey", [1500, 570], [1510, 510], 2, "plaster", "tile")
bld("house_brown_r", [[1498, 440], [1545, 412], [1600, 415], [1620, 440], [1618, 470], [1585, 495], [1525, 480], [1498, 468]],
    [[1500, 470], [1560, 490], [1618, 470]], 6.0, 9.0, "hip", "brick", [1560, 470], [1550, 435], 2, "brick", "tile")
bld("house_yellow_rr", [[1560, 300], [1600, 282], [1650, 288], [1672, 300], [1672, 345], [1560, 345]],
    [[1562, 342], [1620, 350], [1690, 335]], 5.5, 8.2, "hip", "ochre", [1620, 330], [1620, 295], 2, "plaster", "tile")
bld("house_edge_r", [[1618, 395], [1650, 365], [1672, 358], [1672, 425], [1618, 420]],
    [[1618, 425], [1660, 433], [1700, 420]], 5.5, 8.0, "hip", "ochre", [1650, 410], [1650, 375], 2, "plaster", "slate")
bld("shed_a", [[1272, 732], [1318, 712], [1352, 722], [1350, 745], [1330, 758], [1275, 752]],
    [[1275, 755], [1330, 760], [1352, 745]], 2.4, 3.2, "gable", "zinc", [1320, 745], [1315, 727], 1, "timber", "zinc")
bld("shed_greenhouse", [[1555, 695], [1578, 672], [1605, 682], [1598, 715], [1558, 712]],
    [[1558, 714], [1598, 716], [1606, 700]], 1.9, 2.7, "gable", "glass", [1580, 703], [1580, 685], 1, "glass", "glass")
bld("shed_c", [[1585, 592], [1608, 575], [1630, 585], [1628, 610], [1590, 610]],
    [[1588, 611], [1628, 612], [1634, 598]], 2.2, 3.0, "gable", "timber", [1610, 600], [1610, 585], 1, "timber", "zinc")
bld("shed_d", [[1038, 915], [1060, 885], [1090, 895], [1085, 935], [1042, 938]],
    [[1040, 940], [1086, 942], [1094, 925]], 2.2, 3.4, "gable", "timber", [1065, 925], [1065, 900], 1, "timber", "zinc")
bld("house_bottom_r", [[1150, 925], [1190, 880], [1250, 890], [1265, 941], [1150, 941]],
    [[1148, 950], [1260, 960], [1290, 930]], 5.5, 8.0, "hip", "brick", [1210, 935], [1210, 905], 2, "brick", "slate")
bld("shed_e", [[1488, 820], [1505, 800], [1520, 808], [1518, 838], [1490, 838]],
    [[1490, 840], [1518, 840], [1522, 826]], 2.0, 2.8, "gable", "timber", [1505, 830], [1505, 810], 1, "timber", "zinc")

# Church: a nave, the tower and the spire as three objects.
bld("church_nave", [[1283, 330], [1335, 290], [1378, 275], [1441, 253], [1483, 304], [1482, 385], [1436, 408], [1378, 412], [1283, 405]],
    [[1279, 402], [1380, 412], [1483, 388]], 9.5, 14.5, "gable", "brick", [1440, 370], [1440, 295], 1, "brick", "slate", ridge_along="long")
bld("church_tower", [[1318, 305], [1318, 245], [1327, 227], [1376, 227], [1378, 245], [1378, 305]],
    [[1318, 398], [1350, 410], [1380, 396]], 20.0, 20.0, "flat", "brick", [1348, 270], [1348, 270], 1, "brick", "slate")
add(id="church_spire", kind="spire", **{"class": "building"}, outline=[[1351, 153], [1378, 232], [1318, 232]], tower="church_tower", height=10.0,
    roof_px=[1350, 205], roof_material="slate")

# Shop row: a frontage line (two image points at ground level) and a depth; masses are consecutive pieces of it.
SHOP_FRONT_PX = [(835, 482), (1165, 342)]
SHOP_DEPTH_M = 9.0

SHOP_ROW_OUTLINE = [(818, 410), (875, 368), (945, 352), (1002, 338), (1055, 321), (1091, 311), (1112, 307), (1165, 330), (1165, 345),
                    (1100, 372), (1000, 415), (900, 460), (838, 488), (815, 470)]
SHOP_PIECES = [("shop_a", 815, 905, 4.6, [855, 450], [850, 395]), ("shop_b", 905, 1000, 6.8, [950, 415], [950, 365]),
               ("shop_c", 1000, 1095, 5.4, [1050, 380], [1050, 335]), ("shop_d", 1095, 1172, 5.2, [1130, 350], [1130, 322])]

# Houses behind the square and the shops.
for hid, ol, b, e, r, w, wp, rp in [
        ("midhouse_1", [[896, 262], [930, 252], [985, 255], [1015, 272], [1013, 305], [985, 320], [935, 325], [900, 300]], [[900, 308], [950, 328], [1012, 308]], 6.5, 9.5, "ochre", [940, 300], [960, 268]),
        ("midhouse_2", [[1072, 258], [1112, 232], [1160, 246], [1172, 290], [1105, 300], [1072, 288]], [[1072, 292], [1108, 302], [1172, 292]], 6.0, 9.0, "ochre", [1110, 285], [1120, 258]),
        ("midhouse_3", [[1118, 285], [1160, 262], [1215, 268], [1232, 300], [1215, 325], [1150, 330], [1118, 310]], [[1120, 318], [1155, 332], [1230, 318]], 6.0, 9.2, "ochre", [1170, 310], [1180, 280]),
        ("midhouse_4", [[1172, 225], [1200, 205], [1245, 215], [1250, 238], [1180, 245]], [[1175, 245], [1210, 250], [1252, 240]], 6.0, 9.0, "ochre", [1210, 232], [1210, 215]),
        ("midhouse_5", [[1248, 262], [1290, 242], [1305, 255], [1300, 282], [1252, 285]], [[1252, 285], [1285, 290], [1303, 282]], 5.8, 8.5, "ochre", [1280, 272], [1280, 252])]:
    bld(hid, ol, b, e, r, "hip", w, wp, rp, 2, "plaster", "tile")

# Industry on the left.
bld("hall_a", [[241, 262], [285, 245], [420, 230], [443, 250], [443, 300], [420, 306], [300, 308], [244, 300]],
    [[244, 300], [441, 307], [446, 262]], 6.2, 8.2, "gable", "concrete", [340, 285], [350, 252], 1, "concrete", "zinc")
bld("hall_b_brick", [[22, 360], [70, 312], [135, 296], [230, 300], [317, 320], [318, 380], [250, 398], [120, 398], [38, 395]],
    [[24, 384], [222, 402], [318, 386]], 5.8, 8.2, "gable", "brick", [140, 385], [200, 330], 1, "brick", "zinc")
add(id="stack", kind="stack", **{"class": "building"}, outline=[[145, 268], [158, 268], [158, 393], [145, 393]], base=[152, 393], height=20.0, diameter=1.5)
bld("shed_yard_1", [[460, 258], [480, 252], [497, 258], [497, 276], [462, 278]], [[462, 278], [497, 278], [500, 262]], 2.8, 3.6, "gable", "plaster", [480, 272], [480, 258], 1, "plaster", "zinc")
bld("shed_yard_2", [[672, 285], [700, 275], [730, 285], [730, 300], [672, 300]], [[672, 302], [730, 302], [734, 290]], 2.8, 3.6, "gable", "concrete", [700, 295], [700, 280], 1, "concrete", "zinc")
bld("shed_yard_3", [[345, 330], [375, 322], [405, 332], [405, 348], [345, 350]], [[345, 352], [405, 350], [410, 338]], 3.0, 4.0, "gable", "concrete", [375, 342], [375, 328], 1, "concrete", "zinc")
bld("shed_red_l", [[58, 460], [90, 445], [180, 450], [188, 478], [185, 510], [60, 512]], [[60, 514], [185, 512], [192, 490]], 3.6, 5.2, "gable", "brick", [120, 495], [120, 462], 1, "brick", "zinc")
bld("shed_yard_4", [[440, 292], [490, 292], [510, 305], [505, 322], [440, 322]], [[440, 324], [505, 324], [512, 310]], 3.0, 4.2, "gable", "plaster", [475, 315], [475, 297], 1, "plaster", "zinc")

# Left-hand mid-distance blocks: low brick blocks, slabs and towers.
bld("lowblk_a", [[621, 150], [700, 130], [745, 123], [782, 125], [782, 160], [740, 180], [660, 190], [625, 195]],
    [[625, 196], [700, 192], [782, 162]], 11.5, 12.5, "flat", "brick", [690, 165], [700, 130], 4, "brick", "bitumen")
bld("lowblk_b", [[780, 110], [830, 100], [848, 108], [848, 150], [782, 150]], [[782, 150], [846, 152], [850, 138]], 12.0, 13.0, "flat", "brick", [815, 130], [815, 103], 4, "brick", "bitumen")
bld("slab_white_m", [[848, 100], [895, 96], [900, 128], [850, 135]], [[850, 136], [900, 130], [905, 118]], 15.0, 16.0, "flat", "concrete", [875, 118], [875, 98], 5, "panel", "bitumen")
bld("lowhouse_m", [[754, 175], [785, 158], [812, 165], [814, 185], [760, 192]], [[758, 193], [814, 187], [820, 172]], 4.5, 7.0, "hip", "ochre", [790, 182], [785, 165], 2, "plaster", "tile")
bld("tower_yellow", [[600, 45], [664, 40], [668, 150], [612, 152]], [[612, 153], [668, 150], [672, 120]], 44.0, 44.5, "flat", "ochre", [640, 100], [635, 43], 14, "panel", "bitumen")
bld("slab_g1", [[672, 45], [705, 38], [705, 100], [672, 105]], [[672, 105], [705, 100], [708, 85]], 26.0, 27.0, "flat", "concrete", [690, 80], [690, 42], 9, "panel", "bitumen")
bld("slab_g2", [[708, 35], [742, 30], [742, 95], [708, 100]], [[708, 100], [742, 96], [746, 82]], 27.0, 28.0, "flat", "concrete", [725, 75], [725, 33], 9, "panel", "bitumen")
bld("slab_g3", [[750, 25], [832, 30], [832, 100], [750, 100]], [[750, 100], [832, 100], [840, 80]], 30.0, 31.0, "flat", "concrete", [790, 70], [790, 28], 11, "panel", "bitumen")
bld("tower_b", [[900, 32], [945, 26], [947, 100], [902, 102]], [[902, 102], [947, 100], [952, 86]], 36.0, 37.0, "flat", "concrete", [925, 70], [925, 30], 12, "panel", "bitumen")
bld("slab_big", [[29, 112], [170, 103], [334, 96], [335, 150], [335, 200], [120, 205], [48, 200]],
    [[48, 202], [200, 206], [335, 202]], 22.0, 23.0, "flat", "green_grey", [180, 160], [180, 103], 9, "panel", "bitumen")
bld("slab_mid", [[330, 80], [578, 67], [578, 125], [500, 130], [335, 130]], [[335, 132], [500, 132], [578, 126]], 19.0, 20.0, "flat", "green_grey", [450, 100], [450, 72], 7, "panel", "bitumen")
bld("slab_tl_1", [[0, 60], [108, 58], [108, 98], [0, 100]], [[0, 100], [108, 98], [112, 88]], 20.0, 21.0, "flat", "ochre", [60, 85], [60, 60], 7, "panel", "bitumen")
bld("slab_tl_2", [[112, 57], [272, 57], [272, 96], [112, 98]], [[112, 98], [272, 96], [276, 86]], 20.0, 21.0, "flat", "green_grey", [190, 85], [190, 60], 7, "panel", "bitumen")
bld("lowblk_far_l1", [[0, 226], [60, 215], [110, 230], [100, 255], [0, 262]], [[0, 262], [100, 256], [112, 240]], 9.0, 10.0, "flat", "brick", [50, 245], [50, 220], 3, "brick", "bitumen")
bld("lowblk_far_l2", [[110, 205], [190, 200], [225, 205], [228, 240], [115, 245]], [[115, 246], [225, 240], [232, 224]], 9.0, 10.0, "flat", "brick", [170, 232], [170, 205], 3, "brick", "bitumen")
add(id="city_far_l", kind="mass", **{"class": "building"}, outline=[[0, 10], [560, 10], [560, 64], [330, 68], [0, 70]], mass="slabs", height=22.0, depth_m=520.0)
add(id="city_far_m", kind="mass", **{"class": "building"}, outline=[[560, 8], [900, 10], [900, 36], [560, 42]], mass="slabs", height=20.0, depth_m=700.0)
add(id="houses_far_r1", kind="mass", **{"class": "building"}, outline=[[1170, 125], [1340, 125], [1340, 195], [1170, 195]], mass="houses", height=7.0, depth_m=300.0)
add(id="houses_far_r2", kind="mass", **{"class": "building"}, outline=[[1380, 125], [1672, 125], [1672, 205], [1380, 205]], mass="houses", height=7.0, depth_m=350.0)
add(id="houses_far_r3", kind="mass", **{"class": "building"}, outline=[[1380, 205], [1672, 210], [1672, 262], [1560, 262], [1380, 235]], mass="houses", height=7.0, depth_m=300.0)

# --------------------------------------------------------------------------------------------------------------------
# Canopy: crowns the viewer can single out (centre, radii read from the target; base = trunk foot).
for tid, cx, cy, rx, ry, base, tone, leaf in [
        ("t_sq_1", 1135, 430, 36, 28, (1135, 462), "bare", 0.25), ("t_sq_2", 1360, 452, 32, 40, (1362, 500), "bare", 0.3),
        ("t_sq_3", 1220, 556, 38, 42, (1225, 600), "ochre", 0.5), ("t_sq_4", 980, 505, 45, 38, (982, 548), "ochre", 0.55),
        ("t_church_1", 1260, 330, 38, 50, (1262, 395), "ochre", 0.7), ("t_church_2", 1507, 365, 52, 54, (1500, 435), "ochre", 0.7),
        ("t_church_3", 1200, 330, 30, 40, (1205, 385), "ochre", 0.6), ("t_shop_1", 825, 345, 38, 48, (835, 425), "ochre", 0.7),
        ("t_shop_2", 790, 440, 30, 55, (800, 520), "ochre", 0.7), ("t_av_1", 740, 540, 30, 25, (740, 565), "bare", 0.2),
        ("t_av_2", 620, 440, 22, 26, (640, 470), "bare", 0.3), ("t_house_1", 920, 740, 40, 40, (920, 790), "ochre", 0.7),
        ("t_house_2", 1195, 735, 32, 45, (1200, 790), "ochre", 0.7), ("t_house_3", 800, 745, 45, 40, (795, 800), "ochre", 0.7),
        ("t_house_4", 1000, 800, 45, 45, (1000, 850), "ochre", 0.6), ("t_garden_1", 1440, 840, 45, 40, (1440, 880), "red", 0.7),
        ("t_garden_2", 1640, 745, 32, 55, (1640, 800), "ochre", 0.7), ("t_bottom_1", 500, 905, 50, 38, (500, 941), "bare", 0.2),
        ("t_ll_red", 165, 705, 42, 48, (170, 780), "red", 0.8), ("t_ll_gold", 250, 640, 32, 40, (255, 690), "ochre", 0.8),
        ("t_ll_edge", 25, 840, 42, 85, (30, 925), "ochre", 0.7), ("t_ll_2", 80, 775, 40, 38, (80, 820), "ochre", 0.7),
        ("t_rail_1", 350, 555, 25, 35, (352, 600), "ochre", 0.7), ("t_rail_2", 440, 480, 25, 38, (445, 520), "ochre", 0.7),
        ("t_rail_3", 190, 415, 38, 32, (190, 450), "ochre", 0.7), ("t_yard_1", 220, 395, 35, 32, (222, 425), "ochre", 0.8),
        ("t_yard_2", 360, 330, 25, 35, (365, 370), "ochre", 0.7), ("t_mid_av_1", 695, 235, 35, 40, (700, 280), "ochre", 0.7),
        ("t_mid_av_2", 590, 240, 28, 30, (590, 275), "ochre", 0.7), ("t_mid_av_3", 820, 185, 22, 28, (822, 205), "ochre", 0.8),
        ("t_far_1", 475, 160, 35, 30, (480, 185), "dark", 0.9), ("t_far_2", 395, 170, 30, 30, (400, 192), "ochre", 0.8),
        ("conifer_1", 386, 133, 15, 26, (386, 158), "conifer", 0.95), ("conifer_2", 437, 214, 9, 18, (437, 232), "conifer", 0.95),
        ("t_church_4", 1380, 590, 30, 30, (1380, 640), "ochre", 0.6), ("t_far_r_1", 1480, 130, 40, 30, (1480, 160), "ochre", 0.8),
        ("t_far_r_2", 1430, 210, 28, 30, (1430, 235), "ochre", 0.8), ("t_far_r_3", 1120, 440, 22, 25, (1122, 470), "ochre", 0.5)]:
    tree(tid, cx, cy, rx, ry, base, tone, leaf)

add(id="scrub_rail_l", kind="canopy_group", **{"class": "canopy"}, outline=[[0, 560], [200, 470], [330, 430], [360, 480], [200, 590], [60, 690], [0, 700]], tone="scrub", density=0.7)
add(id="scrub_rail_r", kind="canopy_group", **{"class": "canopy"}, outline=[[380, 420], [470, 380], [560, 330], [680, 300], [690, 370], [560, 460], [470, 530], [420, 520]], tone="scrub", density=0.7)
add(id="belt_mid_l", kind="canopy_group", **{"class": "canopy"}, outline=[[330, 130], [620, 120], [650, 190], [520, 215], [350, 205]], tone="mixed", density=0.8)
add(id="belt_gardens_r", kind="canopy_group", **{"class": "canopy"}, outline=[[1160, 760], [1300, 730], [1340, 800], [1270, 880], [1170, 850]], tone="ochre", density=0.7)
add(id="belt_horizon", kind="canopy_group", **{"class": "canopy"}, outline=[[0, 2], [1672, 2], [1672, 12], [0, 14]], tone="far", density=0.8)
# Canopy the pass-3 register did not have (#733): the crowns that hide the target's ground. Outlines read from the target (and from tools/art/canopy_mask.py's
# colour mask); the trees are the tree set's, scattered over each outline by setup_town_edge.group_instances.
KERB_L = KERB_LEFT_PX
add(id="street_trees_l", kind="canopy_group", **{"class": "canopy"}, tone="ochre", z_mid=6.0, density=0.8,
    outline=[[max(0, x - 10), max(2, y - 55)] for x, y in KERB_L[:13]] + [[max(0, x - 60), max(2, y - 170)] for x, y in reversed(KERB_L[:13])])
add(id="yard_trees_l", kind="canopy_group", **{"class": "canopy"}, outline=[[0, 300], [120, 270], [240, 230], [330, 205], [355, 250], [250, 310], [120, 365], [0, 410]], tone="mixed", z_mid=6.0, density=0.6)
add(id="av_trees_far_r", kind="canopy_group", **{"class": "canopy"}, outline=[[870, 300], [920, 220], [1000, 150], [1060, 90], [1100, 62], [1092, 115], [1030, 195], [965, 285], [905, 345]], tone="ochre", z_mid=6.0, density=0.7)
add(id="plots_mid_trees", kind="canopy_group", **{"class": "canopy"}, outline=[[640, 205], [780, 198], [820, 285], [700, 292], [650, 262]], tone="mixed", z_mid=6.0, density=0.7)
add(id="church_trees", kind="canopy_group", **{"class": "canopy"}, outline=[[1090, 290], [1230, 250], [1290, 300], [1250, 370], [1130, 385], [1100, 350]], tone="ochre", z_mid=6.0, density=0.6)
add(id="back_gardens_r", kind="canopy_group", **{"class": "canopy"}, outline=[[1380, 305], [1500, 282], [1672, 300], [1672, 350], [1540, 362], [1400, 352]], tone="ochre", z_mid=6.0, density=0.7)
add(id="gardens_r_mid", kind="canopy_group", **{"class": "canopy"}, outline=[[1490, 545], [1600, 522], [1672, 502], [1672, 600], [1560, 622], [1495, 602]], tone="mixed", z_mid=6.0, density=0.6)
add(id="gardens_r_low", kind="canopy_group", **{"class": "canopy"}, outline=[[1190, 722], [1300, 706], [1460, 692], [1560, 652], [1672, 632], [1672, 941], [1240, 941], [1195, 872]], tone="mixed", z_mid=6.0, density=0.55)

# --------------------------------------------------------------------------------------------------------------------
# Vehicles (outline = the body as drawn; base = ground contact centre; yaw facing along the avenue away from the camera unless "toward").
for vid, kind, ol, base, facing in [
        ("truck_1", "truck", [[560, 592], [615, 592], [618, 640], [610, 656], [565, 654]], (590, 646), "away"),
        ("truck_2", "truck", [[617, 526], [660, 526], [664, 572], [657, 580], [622, 578]], (640, 572), "away"),
        ("truck_3", "truck", [[663, 482], [702, 482], [704, 522], [698, 527], [668, 524]], (684, 520), "away"),
        ("car_1", "car", [[187, 805], [230, 805], [232, 835], [188, 842]], (210, 838), "away"),
        ("car_2", "car", [[457, 532], [485, 532], [486, 552], [458, 556]], (472, 553), "toward"),
        ("car_3", "car", [[560, 439], [582, 439], [583, 452], [561, 456]], (571, 453), "away"),
        ("car_4", "car", [[776, 354], [792, 354], [792, 366], [776, 368]], (784, 366), "away"),
        ("car_5", "car", [[656, 350], [668, 350], [669, 360], [657, 362]], (662, 360), "toward"),
        ("car_6", "car", [[794, 337], [803, 337], [803, 346], [794, 347]], (798, 346), "away"),
        ("car_7", "car", [[740, 266], [750, 266], [750, 274], [740, 275]], (745, 274), "away"),
        ("car_8", "car", [[822, 220], [830, 220], [830, 228], [822, 229]], (826, 228), "away")]:
    add(id=vid, kind="vehicle", **{"class": "vehicle"}, outline=ol, base=list(base), vehicle=kind, facing=facing)

for pid, (px, py) in {"p_1": (813, 505), "p_2": (880, 524), "p_3": (900, 530), "p_4": (1040, 417), "p_5": (1232, 414), "p_6": (1294, 430),
                      "p_7": (1291, 450), "p_8": (1264, 541), "p_9": (1322, 596), "p_10": (1135, 622), "p_11": (1142, 622), "p_12": (1453, 483),
                      "p_13": (1414, 540), "p_14": (880, 510), "p_15": (685, 590), "p_16": (1089, 380)}.items():
    add(id=pid, kind="person", **{"class": "people"}, outline=[[px - 3, py - 14], [px + 3, py - 14], [px + 3, py], [px - 3, py]], base=[px, py + 1])

# --------------------------------------------------------------------------------------------------------------------
# Objects the viewer can single out that the scene does not build yet (listed in the report, not in the scene). Pass 3 (#731) built the avenue's
# poles and wires, the lamps, the benches, the plot and yard fences, the rail's sleepers and the yard's stacks as dressing: they are not register
# objects, so the match report does not score them.
DEFERRED = {
    "plot_hedges": "hedges along the plots and the low stone wall of the church plot", "road_furniture": "tram stops, signs, bins, the bollards at the crossing",
    "pavement_trees": "the street trees along the walks (they are canopy-group stand-ins)", "plot_clutter": "the sheds' wood piles, water butts, cold frames, washing lines",
}

# --------------------------------------------------------------------------------------------------------------------
# Camera model and the world


def camera_basis(c=CAMERA):
    y, p = math.radians(c["yaw_toward_minus_x"]), math.radians(c["pitch_down"])
    d = np.array([-math.sin(y), math.cos(y), 0.0])
    fwd = np.array([d[0] * math.cos(p), d[1] * math.cos(p), -math.sin(p)])
    right = np.array([d[1], -d[0], 0.0])
    up = np.cross(right, fwd)
    f = (FRAME[0] / 2) / math.tan(math.radians(c["hfov"]) / 2)
    return np.array([c["x"], c["y"], c["z"]]), fwd, right, up, f


def to_ground(u, v, z=0.0, c=CAMERA):
    pos, fwd, right, up, f = camera_basis(c)
    ray = fwd + right * (u - FRAME[0] / 2) / f - up * (v - FRAME[1] / 2) / f
    t = (z - pos[2]) / ray[2]
    return pos + ray * t


def project(p, c=CAMERA):
    pos, fwd, right, up, f = camera_basis(c)
    v = np.asarray(p, float) - pos
    z = v @ fwd
    return FRAME[0] / 2 + f * (v @ right) / z, FRAME[1] / 2 - f * (v @ up) / z


def tier_of(distance_m: float) -> str:
    return "near" if distance_m < 100.0 else ("mid" if distance_m < 400.0 else "far")


def _clip_x(poly, x0, x1):
    """Sutherland-Hodgman clip of an image polygon to x0 <= x <= x1."""
    def clip(pts, inside, inter):
        out = []
        for i, p in enumerate(pts):
            q = pts[(i + 1) % len(pts)]
            if inside(p):
                out.append(p)
                if not inside(q):
                    out.append(inter(p, q))
            elif inside(q):
                out.append(inter(p, q))
        return out
    def at_x(x):
        return lambda p, q: (x, p[1] + (q[1] - p[1]) * (x - p[0]) / (q[0] - p[0]))
    pts = clip([tuple(p) for p in poly], lambda p: p[0] >= x0, at_x(x0))
    return clip(pts, lambda p: p[0] <= x1, at_x(x1)) if pts else []


def _world_line(px_points, z=0.0):
    return [to_ground(u, v, z)[:2] for u, v in px_points]


def _smooth(points, k=2):
    pts = np.array(points, float)
    out = pts.copy()
    for i in range(len(pts)):
        lo, hi = max(0, i - k), min(len(pts), i + k + 1)
        out[i] = pts[lo:hi].mean(axis=0)
    out[0], out[-1] = pts[0], pts[-1]
    return out


def _normals(poly):
    """Right-hand normals of a polyline in world (+X side when it runs +Y)."""
    pts = np.asarray(poly, float)
    t = np.gradient(pts, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    return np.stack([t[:, 1], -t[:, 0]], axis=1), t


def _densify(poly, step=4.0):
    pts = np.asarray(poly, float)
    out = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        n = max(1, int(np.linalg.norm(b - a) / step))
        out += [a + (b - a) * k / n for k in range(1, n + 1)]
    return np.array(out)


def avenue_centreline():
    """The left kerb traced in the target, taken to the ground, smoothed, extended 40 m toward the camera and 900 m away."""
    k1 = _smooth(_world_line(KERB_LEFT_PX), 1)
    near_dir = (k1[0] - k1[2]) / np.linalg.norm(k1[0] - k1[2])
    far_dir = (k1[-1] - k1[-4]) / np.linalg.norm(k1[-1] - k1[-4])
    k1 = np.vstack([k1[0] + near_dir * 40.0, k1[0] + near_dir * 15.0, k1, k1[-1] + far_dir * 300.0, k1[-1] + far_dir * 900.0])
    return k1


def avenue_polygon(k1, off0, off1, step=3.0):
    pts = _densify(k1, step)
    n, _ = _normals(pts)
    left = pts + n * off0
    right = pts + n * off1
    return np.vstack([left, right[::-1]])


def derive_avenue():
    """Avenue parts in world metres and, projected, their outlines. The lateral offsets are the plan's section (walks 3 m, carriageways 7 m,
    tram reservation 7 m, 27 m in all), measured from the traced left kerb; the check of this derivation is the engine overlay."""
    k1 = avenue_centreline()
    out, edge = [], 0.0
    for name, width, material in AVENUE_SECTION_M:
        poly = avenue_polygon(k1, edge, edge + width)
        out.append((name, poly, material))
        edge += width
    return k1, out


def outline_of_world(poly_xy, z=0.0):
    pts = []
    pos, fwd = camera_basis()[:2]
    for x, y in poly_xy:
        d = float((np.array([x, y, z]) - pos) @ fwd)
        if d < 3.0:
            continue
        pts.append(project((x, y, z)))
    return pts


def clip_to_frame(poly):
    """Clip a projected polygon to the frame (Sutherland-Hodgman, four edges)."""
    W, H = FRAME
    def clip(pts, inside, inter):
        out = []
        for i, p in enumerate(pts):
            q = pts[(i + 1) % len(pts)]
            if inside(p):
                out.append(p)
                if not inside(q):
                    out.append(inter(p, q))
            elif inside(q):
                out.append(inter(p, q))
        return out
    pts = [tuple(p) for p in poly]
    for inside, inter in (
            (lambda p: p[0] >= 0, lambda p, q: (0, p[1] + (q[1] - p[1]) * (0 - p[0]) / (q[0] - p[0]))),
            (lambda p: p[0] <= W, lambda p, q: (W, p[1] + (q[1] - p[1]) * (W - p[0]) / (q[0] - p[0]))),
            (lambda p: p[1] >= 0, lambda p, q: (p[0] + (q[0] - p[0]) * (0 - p[1]) / (q[1] - p[1]), 0)),
            (lambda p: p[1] <= FRAME[1], lambda p, q: (p[0] + (q[0] - p[0]) * (FRAME[1] - p[1]) / (q[1] - p[1]), FRAME[1]))):
        if not pts:
            break
        pts = clip(pts, inside, inter)
    return pts


def lit_colour(img, point, patch=14):
    """The lit value of a surface (#731): the median of the brighter half of the pixels in a patch around a point. Windows, shadow, a chimney or
    a gap in the patch are the darker half; the wall or roof is what is left. The pass 2 sampler (median of a 9 x 9 patch) read several walls
    near black."""
    arr = np.asarray(img, dtype=np.uint8)
    x, y = int(point[0]), int(point[1])
    px = arr[max(0, y - patch):y + patch + 1, max(0, x - patch):x + patch + 1].reshape(-1, 3).astype(float)
    lum = px @ np.array([0.2126, 0.7152, 0.0722])
    return [int(v) for v in np.median(px[lum >= np.median(lum)], axis=0)]


def sample_colour(img, outline=None, point=None, patch=4):
    """Median sRGB (0..255) of a patch around a point, or of the pixels inside an outline."""
    from PIL import Image, ImageDraw
    arr = np.asarray(img, dtype=np.uint8)
    if point is not None:
        x, y = int(point[0]), int(point[1])
        x0, x1, y0, y1 = max(0, x - patch), min(FRAME[0], x + patch + 1), max(0, y - patch), min(FRAME[1], y + patch + 1)
        px = arr[y0:y1, x0:x1].reshape(-1, 3)
    else:
        mask = Image.new("L", (FRAME[0], FRAME[1]), 0)
        ImageDraw.Draw(mask).polygon([tuple(p) for p in outline], fill=1)
        px = arr[np.asarray(mask, bool)]
        if len(px) == 0:
            px = arr[:1, :1].reshape(-1, 3)
    return [int(v) for v in np.median(px, axis=0)]


def crown_colour(img, outline):
    """Crown colour: the median of the lit crown pixels inside the ellipse, leaving out the darkest third (gaps, trunk, shade between leaves)
    and the brightest tenth (sky through the crown), so a crown reads as its leaf colour and not as the mean of leaf and gap."""
    from PIL import Image, ImageDraw
    arr = np.asarray(img, dtype=np.uint8)
    mask = Image.new("L", (FRAME[0], FRAME[1]), 0)
    ImageDraw.Draw(mask).polygon([tuple(p) for p in outline], fill=1)
    px = arr[np.asarray(mask, bool)].astype(float)
    if len(px) < 10:
        return sample_colour(img, outline=outline)
    lum = px @ np.array([0.2126, 0.7152, 0.0722])
    lo, hi = np.percentile(lum, 33), np.percentile(lum, 90)
    keep = px[(lum >= lo) & (lum <= hi)]
    return [int(v) for v in np.median(keep, axis=0)]


def fit_height(d, top_v):
    """The register's outline says where the top of a building shows. Pitched roofs: the ridge height that puts the highest projected roof point on
    that row (eave kept); flat roofs: the eave height. Corners are the building's ground quad (read from the target), so this reads the register only.
    Changes are limited to 45% of the first value, and recorded in `height_fit`."""
    a, b, c, e = [np.array(p) for p in d["quad_world"]]
    centre = (a + b + c + e) / 4.0
    ab, bc = np.linalg.norm(b - a), np.linalg.norm(c - b)
    long_axis = (b - a) / ab if ab >= bc else (c - b) / bc
    hr = max(ab, bc) / 2.0
    hc = min(ab, bc) / 2.0
    flat = d["roof"] == "flat"
    ridge_half = max(hr - hc, 0.0) if d["roof"] == "hip" else hr

    def top_row(eave, ridge):
        z_top = eave + 0.45 if flat else ridge
        pts = [(*(centre + long_axis * k), z_top) for k in (-ridge_half, ridge_half)] + [(*q, eave + (0.45 if flat else 0.0)) for q in (a, b, c, e)]
        return min(project(p)[1] for p in pts)

    first = (d["eave"], d["ridge"])
    lo, hi = (first[0] * 0.55, first[0] * 1.45) if flat else (first[0] + 0.8, first[1] * 1.45)
    if top_row(*( (hi, hi) if flat else (first[0], hi))) > top_v or top_row(*((lo, lo) if flat else (first[0], lo))) < top_v:
        return                      # the target's top row lies outside what a 45% change reaches: keep the register's heights, the report shows it
    for _ in range(40):
        mid = (lo + hi) / 2
        row = top_row(mid, mid) if flat else top_row(first[0], mid)
        lo, hi = (mid, hi) if row > top_v else (lo, mid)
    h = round((lo + hi) / 2, 2)
    if flat:
        d["eave"], d["ridge"] = h, round(h + 0.5, 2)
    else:
        rise_cap = 1.2 * hc if d["storeys"] >= 2 else 0.45 * hc      # a pitched roof rises at most 0.6 of its span (houses); halls and sheds are shallower
        d["ridge"] = round(min(h, d["eave"] + rise_cap), 2) if d["id"] != "church_nave" else h
    d["height_fit"] = {"from": [first[0], first[1]], "to": [d["eave"], d["ridge"]], "top_row_px": round(top_v, 1)}


def full_register():
    """The register in file order: authored objects, then the shop row pieces, the avenue parts and the rail line (derived)."""
    objs = [dict(o) for o in OBJECTS]
    k1, parts = derive_avenue()
    for name, poly, material in parts:
        ol = clip_to_frame(outline_of_world(poly))
        if len(ol) >= 3:
            objs.append({"id": f"avenue_{name}", "kind": "avenue_part", "class": "road" if material != "walk" else "paving", "outline": [[round(x, 1), round(y, 1)] for x, y in ol],
                         "material": material, "world": [[round(float(x), 2), round(float(y), 2)] for x, y in poly]})
    # Rail: a ballast formation 6 m wide along the traced line.
    rail = _smooth(_world_line(RAIL_PX), 1)
    rail = np.vstack([rail[0] + (rail[0] - rail[1]) / np.linalg.norm(rail[0] - rail[1]) * 60.0, rail])
    bank = avenue_polygon(rail, -3.0, 3.0, 3.0)
    ol = clip_to_frame(outline_of_world(bank, 0.3))
    objs.append({"id": "rail_line", "kind": "rail", "class": "ground", "outline": [[round(x, 1), round(y, 1)] for x, y in ol], "material": "ballast",
                 "world": [[round(float(x), 2), round(float(y), 2)] for x, y in bank], "centre": [[round(float(x), 2), round(float(y), 2)] for x, y in rail]})
    # Shop pieces: frontage line split where the image x says, a depth behind it.
    f0, f1 = [to_ground(u, v)[:2] for u, v in SHOP_FRONT_PX]
    for sid, x0, x1, h, wp, rp in SHOP_PIECES:
        def at_x(x):
            lo, hi = 0.0, 1.0
            for _ in range(40):
                mid = (lo + hi) / 2
                p = f0 + (f1 - f0) * mid
                u, _v = project((p[0], p[1], 0.0))
                lo, hi = (mid, hi) if u < x else (lo, mid)
            return f0 + (f1 - f0) * (lo + hi) / 2
        objs.append({"id": sid, "kind": "shop", "class": "building", "outline": [[round(a, 1), round(b, 1)] for a, b in _clip_x(SHOP_ROW_OUTLINE, x0, x1)],
                     "front": [at_x(x0).tolist(), at_x(x1).tolist()], "depth": SHOP_DEPTH_M, "height": h, "wall_px": wp, "roof_px": rp})
    return objs


def write_plan(out=HERE / "town_edge_plan.json"):
    from PIL import Image
    img = Image.open(TARGET).convert("RGB")
    objs = full_register()
    plan_objects, register = [], []
    pos = camera_basis()[0]
    for o in objs:
        d = dict(o)
        kind = d["kind"]
        # World footprint and depth tier.
        if kind == "building":
            a, b, c = [to_ground(u, v)[:2] for u, v in d["base"]]
            d["quad_world"] = [a.tolist(), b.tolist(), c.tolist(), (a + c - b).tolist()]
            ab, bc = np.linalg.norm(b - a), np.linalg.norm(c - b)
            d["size_m"] = [round(float(ab), 2), round(float(bc), 2)]
            centre = (a + c) / 2
            d["centre_world"] = [round(float(centre[0]), 2), round(float(centre[1]), 2)]
            dist = float(np.linalg.norm(np.array([*centre, 0.0]) - pos))
            fit_height(d, min(p[1] for p in d["outline"]))
            d["facing_deg"] = round(math.degrees(math.atan2((b - a)[1], (b - a)[0])) - 90.0, 1)
        elif kind in ("tree", "stack", "person", "vehicle"):
            b = to_ground(*d["base"])[:2]
            d["base_world"] = [round(float(b[0]), 2), round(float(b[1]), 2)]
            dist = float(np.linalg.norm(np.array([*b, 0.0]) - pos))
            if kind == "stack":
                top_v = min(p[1] for p in d["outline"])
                lo_h, hi_h = 5.0, 60.0
                for _ in range(40):
                    mid = (lo_h + hi_h) / 2
                    lo_h, hi_h = (mid, hi_h) if project((b[0], b[1], mid))[1] > top_v else (lo_h, mid)
                d["height"] = round((lo_h + hi_h) / 2, 2)
                width_px = max(p[0] for p in d["outline"]) - min(p[0] for p in d["outline"])
                d["diameter"] = round(width_px * dist / camera_basis()[4], 2)
        elif kind == "shop":
            m = (np.array(d["front"][0]) + np.array(d["front"][1])) / 2
            dist = float(np.linalg.norm(np.array([*m, 0.0]) - pos))
        else:
            if "world" in d:
                pts = np.array(d["world"])
            else:
                # Masses and canopy groups: the outline is where the objects show, at about half their height, so the ground region they stand
                # on is found at that height (the far houses, slabs and belts line up with their outline instead of standing behind it).
                z_mid = {"mass": d.get("height", 0.0) / 2, "canopy_group": d.get("z_mid", 8.0 if d["outline"][0][1] < 120 else 3.5)}.get(kind, 0.0)
                pts = np.array([to_ground(u, v, z_mid)[:2] for u, v in d["outline"]])
            d["world"] = [[round(float(x), 2), round(float(y), 2)] for x, y in pts] if "world" not in d else d["world"]
            dist = float(np.linalg.norm(np.array([*pts.mean(axis=0), 0.0]) - pos))
        d["distance_m"] = round(dist, 1)
        d["tier"] = tier_of(dist)
        # Colours from the target (sRGB), looked at once and written down.
        if kind in ("building", "shop"):
            d["wall_srgb"] = lit_colour(img, d["wall_px"])
            d["roof_srgb"] = lit_colour(img, d["roof_px"])
        elif kind == "spire":
            d["roof_srgb"] = lit_colour(img, d["roof_px"])
        elif kind == "tree":
            d["crown_srgb"] = crown_colour(img, d["outline"])
        else:
            d["srgb"] = sample_colour(img, outline=d["outline"])
        plan_objects.append(d)
        register.append({"id": d["id"], "class": d["class"], "tier": d["tier"], "outline": d["outline"]})
    plan = {"frame": list(FRAME), "target": "D:/Contention/work/concept-city/town_edge_sun.png (look-only)", "camera": CAMERA,
            "datum": "x east, y north (sim metres); (0,0) is the tram median beside the foreground zebra; ground z = 0",
            "tolerance": {"near": {"offset": 0.02, "iou": 0.6}, "mid": {"offset": 0.02, "iou": 0.6}, "far": {"offset": 0.03, "iou": 0.5}},
            "coverage_gate_pp": 10, "offset_only_classes": ["people"], "deferred": DEFERRED, "objects": plan_objects}
    out.write_text(json.dumps(plan, indent=1), encoding="utf-8")
    print(f"{len(plan_objects)} objects -> {out}")
    from collections import Counter
    print(Counter(o["tier"] for o in plan_objects), Counter(o["kind"] for o in plan_objects))
    return plan


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "write":
        write_plan()
    else:
        print(len(OBJECTS), "authored register objects")
