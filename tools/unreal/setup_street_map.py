"""Build the look-dev street (#462) by script (CLAUDE.md rule 5): one ruined street taken to the visual target
(docs/art/visual-target.md, shots 1 and 2) before any more breadth. Unreal only: not a sim map, no data/.

What this file builds so far (increments 1 to 3): the street's SHELL, its GROUND, BACKDROP and SKY, and the overcast
GRADE.
  shell   a 240 m street laid out like the concept frame: road, kerbed pavements, wet verges, a precast yard wall,
          and plain blockout volumes where the panel blocks and the corner house will stand. The volumes are
          placeholders: tools/unreal/import_street_assets.py swaps each for the Blender pipeline's asset of the
          same id, as they arrive, each through the same reference-compare loop.
  ground  the road is wet, cracked asphalt with puddles; verge and yards are dead grass that thins to bare soil,
          trodden bare along the kerbs and on the paths across the yards (PATHS), darker and wetter towards the
          road, with leaf litter and standing water (street_ground.py); the kerbs are single stones, some sunk,
          tilted, missing or knocked into the road.
  backdrop  open fields, low hills and tree lines out to the horizon, in two layers of haze, so the far end of the
          street has depth behind it; on the street, rows of tall trees along the road, clumps over undergrowth in
          the yards, weeds along the yard wall, the pavements and the feet of the buildings, and a skirt of dirt
          round each base (trees, shrubs, weeds and the mud decal are the self-built set of setup_dressing.py).
  sky     an overcast cloud deck on a dome, drawn in screen brightness from a self-made noise texture (SKY).
  grade   STREET_LOOK below: level_rig.OVERCAST with the changes that bring a screenshot's measured brightness,
          contrast, saturation and colour cast per zone to the concept's (tools/unreal/grade_compare.py).

Run headless from the repo root (CONTENTION_CC0 = the ambientCG folder that tools/assets/fetch_cc0.py fills):
  set CONTENTION_CC0=D:/Contention/tools/cc0/ambientcg
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -script="<repo>/tools/unreal/setup_street_map.py" -unattended
then shoot it with tools/unreal/run_street_shots.ps1.
  CONTENTION_STREET_DEBRIS  "1": rebuild only the debris (#557, #574: street_debris.py; needs the rubble kit imported by
                            import_street_assets.py from D:/Contention/work/assets-r4): the level's debris actors (tag
                            StreetDebris), in the level as it stands. A full run builds it too when the kit is imported,
                            and says so when it is not. Default "0". It also builds the fought-over ground (#590,
                            street_fought.py: craters, yard clutter and ruts; needs D:/Contention/work/assets-r8 imported the same way)
                            and then the cars, poles and cables (#543, #542: street_roadside.py; needs the car and pole kit,
                            D:/Contention/work/assets-r9, imported the same way, and the spans generated for the pole pairs that are
                            not both upright, manifest_543.json in D:/Contention/work/543/pack). They are checked against the trees,
                            heaps, craters and buildings the level holds, and the build stops, naming both, on an overlap.
  CONTENTION_STREET_OVERRIDES  "1": (#596, street_overrides.py) rebuild the craters' and trees' own materials (a crater with its
                            pale apron faded out, bark dimmed at the foot of the trunk) and put them, and the trees' render
                            flags (out of Lumen's scene: crowns of twigs read there as solid and shaded a halo round every clump),
                            on the open level's craters and trees, in place; needs both kits imported (assets-r5, assets-r8).
                            A full run and the debris run build them too. #609: the six tree meshes are Nanite (the run sets it on
                            the meshes and the usage flag on the bark materials); this run does that in place. Default "0".
  FULL REBUILD, in this order (#600, #599; CONTENTION_STREET_MANIFEST=manifest_fragment.json for every kit but the first):
    1. this script, no switches (the level, with stand-in boxes)
    2. import_street_assets.py from D:/Contention/work/462-assets (the first street: the buildings, fences, barriers; manifest.json)
    3. import_street_assets.py for each later kit, in round order: assets-r4, r5, r6 (shelled and gutted_stack, which no later kit
       has), r7, r8, r9, 543/pack (manifest_543.json), r10, r11 (#606: the four wrecks replace r10's and the clutter kit is new; with
       CONTENTION_STREET_PUDDLES the art pack's puddle stamps, default D:/Contention/work/assets-r11/puddle_masks).
       Delete a kit's asset folders under Content/Environment/Street/Assets before importing it again ("cannot clear").
       r7 (the corner house with the damaged roof) shares an id with step 2's brick house and replaces it: skip it and the
       swap stands the old house, with the same actor count (#599; street_debris.state_problem stops the build on it).
    4. this script with CONTENTION_STREET_DEBRIS=1, LAST: it swaps the intact buildings for their damage states, puts the
       debris, the fought-over ground, the cars and poles, and the smoke plumes on the level (#605: street_plume.py,
       actors of the C++ class AContentionSmokePlume, drawn with /Game/Vfx/M_VfxPuff, so setup_vfx.py must have run).
       Plain steps 1 and 2 leave the intact buildings standing (three more than the finished level has: #600), and any import after
       it places the old building again.
       An import that stops on "cannot clear <folder>" (seen on 2026-12-10 for kits whose glTF import left a nested
       Textures/orm asset) takes the folder under Content/Environment/Street/Assets deleted first; it is replaced anyway.
    Check it with street_rebuild_dump.py before and after: street_rebuild_diff.py compares every actor's mesh path, mesh size,
    triangle count, materials and instance count, not only how many there are.
  The street's own trees (rows and yard clumps, and a snapped tree beside the worst damage) are the winter-tree kit of #573
  (street_trees.py) when import_street_assets.py has imported it from D:/Contention/work/assets-r5 (CONTENTION_STREET_MANIFEST=
  manifest_fragment.json), else the dressing set's. Only a full run places them; the far belts are the dressing set's.
  CONTENTION_STREET_GROUND  "1": rebuild only the ground (T_StreetMasks and the road, yard-ground and pavement
                            materials), in place. The level is not opened, so the buildings that
                            import_street_assets.py placed stay. It does not move the trees off a changed PATHS:
                            that takes the full run. It stops before changing anything if the street has not
                            been built; a failure after that is not undone (a material is emptied before it is
                            rebuilt, so one that fails to build is left empty): fix and run again. Default "0".

Creates, under /Game (Content/ lives in Perforce, never git):
  /Game/Environment/Street/   CC0 ambientCG textures (CC0 1.0, ambientcg.com) and one world-aligned material per
                              surface (M_Street_<name>): top-projected for ground, triplanar for walls and volumes.
                              T_StreetClouds and M_Street_Sky: the cloud deck (self-made, no source but this file).
                              T_StreetMasks, M_Street_road and M_Street_ground: street_ground.py.
  /Game/Maps/Street           the shell, the backdrop and the graded lighting. The level belongs to this script:
                              every run removes all its actors and respawns them.

Positions are sim metres (x east, y north, as ContentionCoords): the street runs north along x = 0 from y = -60 to
y = 180; the cameras of run_street_shots.ps1 look north up it.
"""
import math
import os
import random
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_rig  # noqa: E402  (this folder: the lighting rig shared with the battle and look-dev levels)
import street_debris  # noqa: E402  (this folder: the debris's instanced rubble-kit meshes, #557 and #574)
import street_fought  # noqa: E402  (this folder: craters, yard clutter and ruts, #590)
import street_fought_plan  # noqa: E402  (this folder: where the craters lie; plain Python, with tests)
import street_ground  # noqa: E402  (this folder: the road and yard-ground materials and their mask texture)
import street_overrides  # noqa: E402  (this folder: the craters' and trees' own materials, #596)
import street_puddles  # noqa: E402  (this folder: the art pack's puddle stamps placed and drawn into two masks, #606)
import street_plume  # noqa: E402  (this folder: the smoke plume and smoulders, #605)
import street_roadside  # noqa: E402  (this folder: the cars, poles and cables as instanced meshes, #543, #542)
import street_roadside_plan  # noqa: E402  (this folder: where they stand; plain Python, with tests)
import street_marks  # noqa: E402  (this folder: where the yard ground is dark, churned, sooty or littered, #592)
import street_tree_plan  # noqa: E402  (this folder: which winter tree stands where; plain Python, with tests)
import street_trees  # noqa: E402  (this folder: the winter trees' instanced meshes, #573)
import street_standins  # noqa: E402  (this folder: which blockout boxes are stand-ins, and for what; plain Python, with tests)
import street_wear  # noqa: E402  (this folder: where the ground is trodden; plain Python, with tests)
import vfx_textures  # noqa: E402  (this folder: the pure-Python noise and PNG writer of the effect sprites)

CC0 = os.environ.get("CONTENTION_CC0")
if not CC0 or not os.path.isdir(CC0):
    raise SystemExit("set CONTENTION_CC0 to the ambientCG folder from tools/assets/fetch_cc0.py")
STREET_DIR = "/Game/Environment/Street"
MAP_PATH = "/Game/Maps/Street"

# The grade. Each value was set against the concept frame by measurement (grade_compare.py), not by eye; the PR that
# changes one records the table before and after.
STREET_LOOK = {
    **level_rig.OVERCAST,
    # A heavier, lower sky than the farm map's: a faint sun (no cast shadows to speak of) under a flat sky light that
    # carries the scene. The sky light is this strong because its capture sees only the bare atmosphere: no cloud
    # layer (the sky is the dome below, SKY) and, past the fog cutoff, no fog.
    "sun_lux": 1.5, "sun_shadow_amount": 0.25, "sun_colour": (1.0, 0.94, 0.90),  # warm (level_rig.OVERCAST)
    "sky_light_intensity": 250.0,
    # The bare atmosphere is a blue sky: tinted back to the grey of a cloud deck.
    "sky_light_colour": (1.0, 0.89, 0.71),
    # No volumetric clouds; the atmosphere stays for the sky light, with its aerial perspective turned down (over the
    # dome's kilometres it painted everything white).
    "clouds": False, "aerial_perspective_scale": 0.05,
    # Haze that greys the far end of the street and lifts the blacks with distance: a thin deep layer.
    "fog_density": 0.003, "fog_falloff": 0.12, "fog_inscatter": (1.75, 2.1, 2.6), "fog_start_cm": 1500.0,
    # No fog on the dome itself (it is past the cutoff, and fades to the fog's colour at its horizon by its own
    # material): fogged like the ground, the deck's lowest ten degrees, all an oblique camera sees of it, were blank.
    "fog_cutoff_m": 6000.0,
    # One fixed exposure for every camera (the light here never changes), in stops: the level carries it, no camera
    # meters. 0.1 of a stop either way moves the ground's measured brightness by about 0.12 of a stop, and the sky
    # (drawn in screen brightness) hardly at all. The sun, sky light and fog numbers above are only meaningful
    # together with it: scale all three and this must move the other way.
    # (Until #507 this level, like every level of the rig, held one more post-process volume per rebuild, 59 by the
    # end, and their blend set the exposure and grade: no number here was a control. level_rig now empties volumes.)
    "exposure_fixed": -1.8,
    # Low contrast and a soft toe: an overcast day has no deep blacks, and the concept's darkest twentieth is 0.15.
    "saturation": 0.6, "contrast": 0.86, "film_toe": 0.28,
    "gain": (0.96, 1.0, 1.06), "vignette": 0.35, "bloom": 0.1,
    # Second fog layer: the first is a thin deep haze, this one a dense low mist that sits in the hollows and at the
    # feet of the tree lines, so each belt of the backdrop is a step paler than the one before it.
    "fog2_density": 0.004, "fog2_falloff": 0.5, "fog2_height_m": 0.0,
}

# The sky: an overcast cloud deck drawn on a dome, in SCREEN brightness (the material divides by the
# exposure), because under auto exposure a physical sky is several stops above a dark wet street and clips to white
# whatever the grade does. Colours are display-linear; `horizon` is what the deck fades to low down, where the fog
# takes over. Set by measurement against the concept's far zone (grade_compare.py).
SKY = {
    "radius_m": 8000.0,
    "dark": (0.10, 0.12, 0.16), "light": (0.62, 0.75, 0.95), "horizon": (0.27, 0.335, 0.44),
    "horizon_k": 14.0,     # how fast the deck gives way to the horizon colour with elevation (higher = lower band)
    "scale": (0.45, 0.12),  # texture repeats per unit of projected deck: cloud cells, and the large masses over them
}

# The backdrop: what stands between the street and the horizon, so the far zone has depth.
#   FIELD   open ground out to the dome; HILLS low wooded rises (flattened spheres: centre x, y, size x, y, height).
#   BELTS   tree lines (the bare trees of setup_dressing.py, self-built): from (x0, y0) to (x1, y1), depth, count,
#           size factor. Far belts are larger, so they read as masses through the haze. No pines: a tall trunk under
#           a round crown, alone on a skyline, read as a toy.
#   ROWS    street trees in a line each side of the road: x, from y, to y, spacing, share of gaps.
#   CLUMPS  stands of trees over undergrowth in the yards: inside x0, y0, x1, y1, how many clumps.
#   CONTACT what grows and gathers where things meet the ground: weeds along the yard wall, the pavements' outer
#           edges and the feet of the buildings, and a skirt of dirt (the dressing set's mud decal) round each base.
FIELD_M = 16000.0
HILLS = [
    (-900, 1500, 1800, 900, 32), (700, 1900, 2200, 1000, 48), (200, 2900, 3200, 1300, 80),
    (1800, 800, 1200, 1700, 40), (-1900, 600, 1300, 1900, 35), (0, -1900, 2600, 900, 35),
]
BELTS = [
    (-320, 228, 320, 236, 30, 180, 1.0),
    (-560, 345, 560, 330, 45, 240, 1.2),
    (-900, 540, 900, 560, 60, 320, 1.4),
    (-1500, 900, 1500, 880, 90, 360, 1.8),
    (-185, -110, -200, 330, 22, 90, 1.0), (190, -110, 205, 330, 22, 90, 1.0),
    (-400, -150, -420, 540, 40, 100, 1.3), (410, -150, 425, 540, 40, 100, 1.3),
    (-420, -170, 420, -180, 30, 100, 1.1),
]
BELT_COPSE = 14  # trees to a copse in a belt, about
# The west row stands behind the yard wall; the east row just outside the 3 m the placement keeps clear of a pavement
# (at 9.8 m it stood inside that margin, and not one of its trees was placed).
ROWS = [(-11.8, -55, 175, 11.0, 0.15), (10.6, -55, 175, 11.0, 0.15)]
CLUMPS = [(-75, -55, -14, 175, 12), (14, -55, 85, 175, 12)]
CLUMP = {"trees": (3, 6), "radius": 7.0, "undergrowth": (5, 9), "undergrowth_radius": 10.0}
# Ground this script keeps bare (x0, y0, x1, y1): an asset's debris lies there. The first panel block's torn corner
# (the pipeline's torn_corner state, #585) has a bank of rubble south-east of the footprint (since round seven, #588, the
# separate debris_bank field), and street_debris.py lays kit heaps round it, so the ground stays bare of trees and shrubs.
KEEP_CLEAR = [(-34.0, 54.0, -9.5, 74.0)]
CONTACT = {"weed_spacing": 0.9, "weed_share": 0.45, "weed_out": 0.3, "skirt_spacing": 5.0, "skirt_size": (2.5, 4.0)}
# The upright trees of the set. Not the birches, the limes or the willow: their trunks lean a long way (the crown
# sits 1.1 to 1.7 m off the foot of a 9 to 11 m tree), and stood in a row they read as fallen. Not the oaks: theirs
# keep clumps of dry leaves, which read as blocks this close.
BARE_TREES = ["tree_hornbeam_0", "tree_hornbeam_1", "tree_alder_0"]
SNAGS = ["snag_0", "snag_1"]  # dead trunks: one tree in ten of the far belts (scaled up for the street they are posts)
# Street trees are old and tall beside nine storeys; the set's trees are 7.5 to 11 m, made for a farm.
STREET_TREE_SCALE = (1.6, 2.2)
SHRUBS = ["shrub_0", "shrub_1", "shrub_2", "bracken_0", "bracken_1"]
WEEDS = ["weeds_0", "weeds_1", "grass_0", "grass_1", "grass_2", "tussock_0"]
MUD_DECAL = "/Game/Environment/Dressing/M_Decal_mud"
DRESSING_MESHES = "/Game/Environment/Dressing/Meshes"

# Surfaces: ambientCG set, metres per repeat, tint (multiplies the scan's colour), lowest roughness (the scan's
# roughness spans this..1: lower = wetter), and how the texture is projected.
# (The road, "asphalt", the yard ground, "verge", and the "pavement" are street_ground.py's blended materials.)
SURFACES = {
    # Kerb stones: an older, darker, damper concrete than the paving slabs.
    "kerb": {"set": "Concrete046", "tile": 1.7, "tint": (0.50, 0.50, 0.47), "rough": 0.4, "triplanar": True},
    "panel": {"set": "Concrete047A", "tile": 3.0, "tint": (0.60, 0.59, 0.56), "rough": 0.7, "triplanar": True},
    "wall": {"set": "Concrete042A", "tile": 2.5, "tint": (0.55, 0.54, 0.52), "rough": 0.65, "triplanar": True},
    "plaster": {"set": "Plaster001", "tile": 3.0, "tint": (0.66, 0.60, 0.50), "rough": 0.8, "triplanar": True},
    "roof": {"set": "RoofingTiles012A", "tile": 2.0, "tint": (0.50, 0.30, 0.25), "rough": 0.6, "triplanar": True},
    # The backdrop: winter fields, and the same ground darker on the wooded hills (seen only through the haze).
    "field": {"set": "Grass004", "tile": 9.0, "tint": (0.62, 0.50, 0.40), "rough": 0.85, "triplanar": False},
    "hill": {"set": "Grass004", "tile": 14.0, "tint": (0.30, 0.31, 0.27), "rough": 0.9, "triplanar": False},
}

# The shell: (surface, centre x, centre y, size x, size y, height, base z), metres. Flat slabs sit a little proud of
# the verge so nothing z-fights.
ROAD_HALF = 4.5
PAVE = 2.5
# Levels, metres above the verge's soil (z = 0). The carriageway lies BELOW the ground beside it, as a road does: the
# pavements are all but flush with the verge and the kerb's face drops 15 cm to the road. (With the road and the
# pavements standing proud of the verge, the street read as a raised slab between two pale bands.)
KERB = 0.02       # the pavements' surface
ROAD_TOP = -0.13  # the road's surface
ROAD_MID_Y, ROAD_LENGTH = 60.0, 240.0
VERGE_HALF = 350.0                                    # the verge reaches this far from (0, ROAD_MID_Y)
# The side street: centre line, width, where it ends, and how far from its centre line no tree may stand.
SIDE_STREET = {"y": 120.0, "width": 7.0, "east": 80.0, "clear": 7.0}
# Kerb stones: width, length and height of one (metres), set 2 cm proud of the pavement along both edges of the road.
# A worn kerb line: every stone sinks and leans a little; one in ten is gone and one in twenty lies knocked into
# the road. (Plain blocks: a bevelled kerb is a mesh for the asset pipeline, not for this script.)
KERB_STONE = (0.15, 1.0, 0.32)
KERBS = {"proud": 0.02, "sink": 0.03, "yaw_deg": 1.5, "lean_deg": 2.5, "missing": 0.10, "knocked": 0.05}
_SIDE_S = SIDE_STREET["y"] - SIDE_STREET["width"] / 2   # the side street's south and north edges
_SIDE_N = SIDE_STREET["y"] + SIDE_STREET["width"] / 2
_ROAD_S, _ROAD_N = ROAD_MID_Y - ROAD_LENGTH / 2, ROAD_MID_Y + ROAD_LENGTH / 2
_VERGE_S, _VERGE_N = ROAD_MID_Y - VERGE_HALF, ROAD_MID_Y + VERGE_HALF


def _slab(surface, x0, x1, y0, y1, top):
    """A ground slab from its edges and the level of its top (it goes a metre down)."""
    return (surface, (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, 1.0 + top, -1.0)


BOXES = [
    _slab("asphalt", -ROAD_HALF, ROAD_HALF, _ROAD_S, _ROAD_N, ROAD_TOP),
    # Side street to the east at the far end (the concept's road bends away behind the corner house).
    _slab("asphalt", ROAD_HALF, SIDE_STREET["east"], _SIDE_S, _SIDE_N, ROAD_TOP),
    # The pavements start behind the kerb stones (KERBS above), which stand between them and the road; the east one
    # breaks for the side street.
    _slab("pavement", -(ROAD_HALF + PAVE), -(ROAD_HALF + KERB_STONE[0]), _ROAD_S, _ROAD_N, KERB),
    _slab("pavement", ROAD_HALF + KERB_STONE[0], ROAD_HALF + PAVE, _ROAD_S, _SIDE_S, KERB),
    _slab("pavement", ROAD_HALF + KERB_STONE[0], ROAD_HALF + PAVE, _SIDE_N, _ROAD_N, KERB),
    # The verge, in pieces round the sunken road and side street: west of the road, east of it south and north of
    # the side street, beyond the side street's end, and across the road's line beyond both its ends.
    _slab("verge", -VERGE_HALF, -ROAD_HALF, _VERGE_S, _VERGE_N, 0.0),
    _slab("verge", ROAD_HALF, VERGE_HALF, _VERGE_S, _SIDE_S, 0.0),
    _slab("verge", ROAD_HALF, VERGE_HALF, _SIDE_N, _VERGE_N, 0.0),
    _slab("verge", SIDE_STREET["east"], VERGE_HALF, _SIDE_S, _SIDE_N, 0.0),
    _slab("verge", -ROAD_HALF, ROAD_HALF, _VERGE_S, _ROAD_S, 0.0),
    _slab("verge", -ROAD_HALF, ROAD_HALF, _ROAD_N, _VERGE_N, 0.0),
    # Precast yard wall along the west pavement, with a gap where a panel has gone: stand-ins for the four 22 m wall runs
    # of the props kit (yard_wall_a to _d, street_standins.py), which an import of them removes.
    *street_standins.wall_boxes(),
    # Blockouts (placeholders): the nine-storey panel block west of the street, a second one beyond the side street,
    # the three-storey corner house on the east side with its roof.
    ("panel", -42, 78, 46, 13, 27.0, 0.0),
    ("panel", 46, 168, 40, 13, 27.0, 0.0),
    ("plaster", 21, 24, 13, 26, 9.5, 0.0),
    ("roof", 21, 24, 14, 27, 0.4, 9.5),
]
# Stand-ins by BOXES index -> the ids of the assets that will replace them (the asset manifest of the Blender pipeline
# names its assets the same; the roof goes with the house, a wall slab with its two runs). They are the last six of
# BOXES: street_standins.py has the layout and checks it.
try:
    STAND_INS = street_standins.stand_in_ids([box[0] for box in BOXES])
except ValueError as _problem:
    raise SystemExit(f"STAND_INS is out of step with BOXES: {_problem}")

# Worn ground (street_wear.py; street_ground.py draws it). HARD: what the yards' ground is worn and wet beside, the
# road with its pavements and the side street (x0, y0, x1, y1). PATHS: the lines people walk across the yards, each
# (half width in metres, points): bare soil in the grass, and no tree or shrub stands within PATH_CLEAR of one.
HARD = [(-(ROAD_HALF + PAVE), _ROAD_S, ROAD_HALF + PAVE, _ROAD_N),
        (ROAD_HALF, _SIDE_S, SIDE_STREET["east"], _SIDE_N)]
PATHS = [
    # Through the gap in the yard wall to the first panel block's entrances (its south face), south of the rubble.
    (0.7, [(-7.0, 37.0), (-20.0, 44.0), (-37.0, 52.0), (-48.0, 68.5)]),
    (1.0, [(-64.0, 69.8), (-36.0, 69.8)]),                                   # along that block's entrance front
    # Round the south end of the yard wall and across the west yard to the same block.
    (0.6, [(-7.0, -13.0), (-30.0, 10.0), (-52.0, 40.0), (-58.0, 68.5)]),
    # From the east pavement past the corner house's north end and across the east yard to the side street.
    (0.6, [(7.0, 40.5), (16.0, 39.5), (30.0, 44.0), (44.0, 80.0), (40.0, 116.5)]),
    # From the side street and from the east pavement to the second panel block's entrance front.
    (0.7, [(34.0, 123.5), (38.0, 142.0), (44.0, 160.2)]),
    (0.6, [(7.0, 146.0), (18.0, 152.0), (28.0, 159.5)]),
    (1.0, [(28.0, 160.3), (64.0, 160.3)]),
]
PATH_CLEAR = 1.5
try:
    WEAR = {"rects": street_wear.check_rects(HARD), "segs": street_wear.segments(PATHS)}
except street_wear.WearError as error:
    raise SystemExit(f"HARD or PATHS: {error}")

# CONTENTION_STREET_GROUND=1: rebuild only these and their mask texture, in place; the level is not opened.
GROUND_MATERIALS = ("M_Street_road", "M_Street_ground", "M_Street_pavement")
GROUND_ONLY = os.environ.get("CONTENTION_STREET_GROUND", "0")
if GROUND_ONLY not in ("0", "1"):
    raise SystemExit(f"CONTENTION_STREET_GROUND={GROUND_ONLY!r}: expected 0 or 1")

# Debris (#557, street_debris.py). Where it lies: along both kerbs (pavement side and gutter), the wall's two faces
# and the buildings' bases; thicker within a damage's radius (x, y, radius, weight: street_debris_plan.py). The damage
# is where the layout already has it: the first panel block's fallen corner (KEEP_CLEAR), the wall's gap, the barriers
# on the road, the corner house's feet.
DEBRIS_DAMAGE = [(-22.0, 64.0, 14.0, 0.45), (-8.2, 37.0, 9.0, 0.6), (1.5, 33.0, 7.0, 0.5), (0.5, 93.0, 7.0, 0.5),
                 (19.0, 36.0, 10.0, 0.5), (19.0, 12.0, 8.0, 0.4),
                 (-9.0, 66.0, 12.0, 0.45)]   # (the yard wall and west kerb in front of the damaged block, #583)
# The panel blocks' damage states (#585, the art pipeline's round six, 45.4 x 12.4 m, entrances on the -y face): each stands
# where its intact block was, (asset id, x, y, yaw_deg, id of the block it replaces). The near-left block is torn open
# at its east end, which is its street end; the far-right one is gutted. Round seven (#588) puts their rubble in debris
# fields of their own, placed by street_debris.py's FIELDS, and the brick house stands in its damaged-roof state.
BLOCK_STATES = [("torn_corner", -42.0, 78.0, 0.0, "panel_block_a"), ("gutted_stack", 46.0, 168.0, 0.0, "panel_block_b"),
                ("corner_house", 21.0, 24.0, 270.0, "corner_house")]
# The fought-over ground (#590, street_fought.py): craters, household clutter and tyre ruts in the yards. DEBRIS_DAMAGE is
# the kerb and wall's; the yards were hit too, so these add where the fighting was across them: in front of each damaged
# block, and across the middle of the east yard. (x, y, radius, weight) as DEBRIS_DAMAGE.
FOUGHT_DAMAGE = DEBRIS_DAMAGE + [(-24.0, 58.0, 16.0, 0.5), (-50.0, 62.0, 14.0, 0.4), (43.0, 150.0, 14.0, 0.5),
                                 (30.0, 60.0, 16.0, 0.35), (20.0, 140.0, 14.0, 0.3)]
# Open ground the craters, clutter and ruts may lie on: the yards, past the pavements and the yard wall.
FOUGHT_YARDS = [(-75.0, -55.0, -9.5, 175.0), (9.0, -55.0, 85.0, 175.0)]
# Ground they may not: the side street, and every building's footprint with a margin (the clutter is blown out of the flats
# but does not lie in them; the footprints are BOXES' panel and plaster stand-ins, which the damage states share).
FOUGHT_MARGIN = 2.0
# The round-eleven clutter (#606, street_clutter_plan.py): (kind, (x0, y0, x1, y1), z), sim metres. The yards, the pavements inside
# by the kerb (past the kerb stones, to 0.2 m short of the pavement's outer edge) and the two outer lanes of the road (the
# centre line is left passable).
CLUTTER_ZONES = ([("yard", rect, 0.0) for rect in FOUGHT_YARDS]
                 + [("kerb", (-(ROAD_HALF + PAVE - 0.2), _ROAD_S, -(ROAD_HALF + 0.3), _ROAD_N), KERB),
                    ("kerb", (ROAD_HALF + 0.3, _ROAD_S, ROAD_HALF + PAVE - 0.2, _ROAD_N), KERB)]
                 + [("road", (-(ROAD_HALF - 0.2), _ROAD_S, -1.0, _ROAD_N), ROAD_TOP),
                    ("road", (1.0, _ROAD_S, ROAD_HALF - 0.2, _ROAD_N), ROAD_TOP)])
# The road's craters (#590), by hand: on the carriageway between the barrier lines (damage at y 33 and 93), one in each lane.
FOUGHT_ROAD_CRATERS = [(1.5, 15.0, "crater_asphalt_360"), (-2.0, 72.0, "crater_asphalt_180")]
# Cars (#543, #628; street_roadside.py): (x, y, yaw_deg, body, state), yaw anticlockwise from east, the car facing +X at 0. Along
# the kerbs the cars face the way the lane runs (east lane north, west lane south) and are parked or abandoned, with a shot-up
# pickup, a crushed saloon and a flipped hatch among them; the yards' are parked beside the yard wall and the houses; the burnt and
# husk ones stand near the damaged blocks, and one burnt car lies skewed in the road beyond the near barriers, where the concept
# frame has it. All nine bodies are here, and every state of the fleet. No two neighbours are the same variant
# (street_roadside_plan.cars picks them); the build stops, naming both, when one overlaps a tree, a heap, a crater, a building,
# a barrier or a pole.
ROADSIDE_CARS = [
    (3.3, -38.0, 90.0, "panel_van", "parked"), (-3.3, -24.0, 270.0, "hatch", "flipped"),
    (3.3, -6.0, 90.0, "estate", "abandoned"), (-3.3, 8.0, 270.0, "pickup", "shot_up"),
    (1.9, 47.0, 215.0, "saloon", "burnt"),
    (3.3, 62.0, 88.0, "minibus", "parked"), (-3.3, 108.0, 268.0, "box_lorry", "parked"),
    (3.3, 134.0, 92.0, "saloon", "crushed"), (-3.3, 150.0, 270.0, "city_bus", "abandoned"),
    (-17.5, 20.0, 95.0, "hatch", "parked"), (-16.0, 44.0, 80.0, "estate", "parked"),
    (-50.0, 66.0, 15.0, "saloon", "husk"), (-30.0, 47.0, 160.0, "minibus", "burnt"),
    (33.0, 33.0, 250.0, "panel_van", "burnt"), (22.0, 150.0, 100.0, "pickup", "husk"),
    (18.0, 0.0, 100.0, "mpv", "parked"),
]
# The pole line (#542): x, the first pole's y, the spacing (35 m takes the kit's own span between two upright poles), and the
# poles in order. Along the east pavement's outer edge; the leaning ones lean towards the road, the snapped one is last and its
# top lies across the near lane.
ROADSIDE_POLES = {"x": 6.3, "y0": -16.0, "spacing": 35.0,
                  "poles": ("pole_timber_upright", "pole_concrete_upright", "pole_timber_leaning", "pole_concrete_upright",
                            "pole_concrete_leaning", "pole_concrete_snapped")}
OVERRIDES_ONLY = os.environ.get("CONTENTION_STREET_OVERRIDES", "0")
if OVERRIDES_ONLY not in ("0", "1"):
    raise SystemExit(f"CONTENTION_STREET_OVERRIDES={OVERRIDES_ONLY!r}: expected 0 or 1")
DEBRIS_ONLY = os.environ.get("CONTENTION_STREET_DEBRIS", "0")
if DEBRIS_ONLY not in ("0", "1"):
    raise SystemExit(f"CONTENTION_STREET_DEBRIS={DEBRIS_ONLY!r}: expected 0 or 1")


def debris_lines():
    """The lines the debris lies along (street_debris_plan.py): the kerb on the pavement side and in the gutter, both
    faces of the yard wall, the base of each building stand-in."""
    out = []
    for side in (-1, 1):
        spans = [(_ROAD_S, _SIDE_S), (_SIDE_N, _ROAD_N)] if side > 0 else [(_ROAD_S, _ROAD_N)]
        for y0, y1 in spans:
            out.append((side * (ROAD_HALF + KERB_STONE[0]), y0, side * (ROAD_HALF + KERB_STONE[0]), y1, side, 0, KERB, "kerb"))
            out.append((side * ROAD_HALF, y0, side * ROAD_HALF, y1, -side, 0, ROAD_TOP, "gutter"))
    for y0, y1, _ids in street_standins.WALL_SLABS:
        half = street_standins.WALL_THICKNESS / 2
        out.append((street_standins.WALL_X - half, y0, street_standins.WALL_X - half, y1, -1, 0, 0.0, "wall"))
        out.append((street_standins.WALL_X + half, y0, street_standins.WALL_X + half, y1, 1, 0, KERB, "wall"))
    for i, (surface, cx, cy, sx, sy, _h, _base) in enumerate(BOXES):
        if i in STAND_INS and surface in ("panel", "plaster"):
            x0, x1, y0, y1 = cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2
            out += [(x0, y0, x0, y1, -1, 0, 0.0, "base"), (x1, y0, x1, y1, 1, 0, 0.0, "base"),
                    (x0, y0, x1, y0, 0, -1, 0.0, "base"), (x0, y1, x1, y1, 0, 1, 0.0, "base")]
    return out


assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
WRAP = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
_TEXTURES = {}


def texture_set(aid):
    """Import an ambientCG set's colour, normal and roughness maps once."""
    if aid in _TEXTURES:
        return _TEXTURES[aid]
    out = {}
    for key, suffix, kind in (("color", "Color", "color"), ("normal", "NormalDX", "normal"), ("rough", "Roughness", "mask")):
        source = f"{CC0}/{aid}/{aid}_2K-JPG_{suffix}.jpg"
        if not os.path.isfile(source):
            raise SystemExit(f"missing CC0 texture {source}: fetch the set with tools/assets/fetch_cc0.py")
        task = unreal.AssetImportTask()
        task.filename = source
        task.destination_path = STREET_DIR
        task.destination_name = f"T_{aid}_{suffix}"
        task.automated = True
        task.replace_existing = True
        task.save = False
        assets.import_asset_tasks([task])
        tex = unreal.load_asset(f"{STREET_DIR}/T_{aid}_{suffix}")
        if tex is None:
            raise SystemExit(f"import of {source} made no texture at {STREET_DIR}/T_{aid}_{suffix}")
        if kind == "normal":
            level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_NORMALMAP, srgb=False)
        elif kind == "mask":
            level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_MASKS, srgb=False)
        eal.save_loaded_asset(tex)
        out[key] = tex
    _TEXTURES[aid] = out
    return out


def build_surface(name, spec):
    """A world-aligned material: the texture is laid in metres from world position, so every box of a surface shares
    one continuous pattern whatever its size. Triplanar surfaces project along all three axes (walls, volumes)."""
    path = f"{STREET_DIR}/M_Street_{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mat = assets.create_asset(f"M_Street_{name}", STREET_DIR, unreal.Material, unreal.MaterialFactoryNew())
    tex = texture_set(spec["set"])
    rows = {"y": 0}

    def node(cls, x, **props):
        e = mel.create_material_expression(mat, cls, x, rows["y"])
        rows["y"] += 150
        level_rig.setp(e, **props)
        return e

    def link(a, out, b, inp):
        if not mel.connect_material_expressions(a, out, b, inp):
            raise RuntimeError(f"M_Street_{name}: cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")

    wp = node(unreal.MaterialExpressionWorldPosition, -1500)
    scale = node(unreal.MaterialExpressionMultiply, -1300, const_b=0.01 / spec["tile"])
    link(wp, "", scale, "A")

    def plane(r, g, b):
        m = node(unreal.MaterialExpressionComponentMask, -1100, r=r, g=g, b=b, a=False)
        link(scale, "", m, "")
        return m

    def sample(key, uv):
        st = {"color": unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, "normal": unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
              "rough": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS}[key]
        s = node(unreal.MaterialExpressionTextureSample, -900, texture=tex[key], sampler_type=st, sampler_source=WRAP)
        link(uv, "", s, "UVs")
        return s

    top = plane(True, True, False)
    if spec["triplanar"]:
        # Weights from the surface normal: |n| sharpened, so each face takes the projection it faces.
        normal = node(unreal.MaterialExpressionVertexNormalWS, -1100)
        weights = node(unreal.MaterialExpressionCustom, -900, description="TriplanarWeights",
                       code="float3 w = pow(abs(N), 6.0); return w / max(w.x + w.y + w.z, 1e-4);",
                       output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", "N")
        weights.set_editor_property("inputs", [ci])
        link(normal, "", weights, "N")
        planes = {"B": top, "G": plane(True, False, True), "R": plane(False, True, True)}  # weight channel -> UV plane

        def blended(key, out=""):
            acc = None
            for channel, uv in planes.items():
                term = node(unreal.MaterialExpressionMultiply, -600)
                link(sample(key, uv), out, term, "A")
                mask = node(unreal.MaterialExpressionComponentMask, -750, r=channel == "R", g=channel == "G",
                            b=channel == "B", a=False)
                link(weights, "", mask, "")
                link(mask, "", term, "B")
                if acc is None:
                    acc = term
                else:
                    add = node(unreal.MaterialExpressionAdd, -450)
                    link(acc, "", add, "A")
                    link(term, "", add, "B")
                    acc = add
            return acc

        colour = blended("color")
        rough_tex, rough_out = blended("rough", "R"), ""
    else:
        colour = sample("color", top)
        rough_tex, rough_out = sample("rough", top), "R"
        mel.connect_material_property(sample("normal", top), "", unreal.MaterialProperty.MP_NORMAL)

    tint = node(unreal.MaterialExpressionConstant3Vector, -450, constant=unreal.LinearColor(*spec["tint"], 1.0))
    base = node(unreal.MaterialExpressionMultiply, -300)
    link(colour, "", base, "A")
    link(tint, "", base, "B")
    mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = node(unreal.MaterialExpressionLinearInterpolate, -300, const_a=spec["rough"], const_b=1.0)
    link(rough_tex, rough_out, rough, "Alpha")
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def build_map(materials, sky):
    level_rig.open_empty_level(MAP_PATH)
    level_rig.spawn_lighting(STREET_LOOK)
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")  # 1 m, with collision: the camera rides the ground by a trace
    if cube is None:
        raise SystemExit("cannot load /Engine/BasicShapes/Cube")
    for i, (surface, cx, cy, sx, sy, height, base) in enumerate(BOXES):
        # Sim metres to world centimetres: north is -Y (ContentionCoords).
        actor = level_rig.spawn(unreal.StaticMeshActor, (cx * 100.0, -cy * 100.0, (base + height / 2.0) * 100.0))
        actor.set_actor_label(f"StandIn_{'_'.join(STAND_INS[i])}_{i}" if i in STAND_INS else f"Street_{surface}_{i}")
        if i in STAND_INS:
            actor.tags = [unreal.Name("StandIn"), *(unreal.Name(asset_id) for asset_id in STAND_INS[i])]
        smc = actor.static_mesh_component
        smc.set_static_mesh(cube)
        smc.set_material(0, materials[surface])
        actor.set_actor_scale3d(unreal.Vector(sx, sy, height))
    build_kerbs(cube, materials["kerb"])
    build_backdrop(materials, sky)
    level_rig.spawn(unreal.PlayerStart, (0, 0, 200))
    build_debris()
    build_roadside()
    build_plumes()
    level_rig.save_level(MAP_PATH)


def build_kerbs(cube, material):
    """The kerb line, stone by stone, along both edges of the road (see KERBS). No collision: nothing here needs to
    stand on a kerb, and the camera's ground trace should not step up 16 cm at every stone."""
    rng = random.Random(4621)  # its own fixed seed: the trees of the backdrop keep theirs
    width, length, height = KERB_STONE
    top = KERB + KERBS["proud"]
    count = {"set": 0, "missing": 0, "knocked": 0}
    for side in (-1, 1):
        for n in range(int(ROAD_LENGTH / length)):
            y = _ROAD_S + (n + 0.5) * length
            roll = rng.random()
            if side > 0 and _SIDE_S - length / 2 < y < _SIDE_N + length / 2:
                continue  # no kerb across the side street, nor a stone that would reach into its mouth
            if roll < KERBS["missing"]:
                count["missing"] += 1
                continue
            if roll < KERBS["missing"] + KERBS["knocked"]:
                # On its side on the road, a little way in from where it stood: turned a quarter about its length
                # (pitch; a roll would stand it on end), so its width is now its height.
                x = side * (ROAD_HALF - rng.uniform(0.25, 0.6))
                location = (x * 100.0, -y * 100.0, (ROAD_TOP + width / 2.0) * 100.0)
                rotation = (0.0, 90.0, rng.uniform(-40.0, 40.0))
                count["knocked"] += 1
            else:
                x = side * (ROAD_HALF + width / 2.0)
                z = top - height / 2.0 - rng.uniform(0.0, KERBS["sink"])
                location = (x * 100.0, -y * 100.0, z * 100.0)
                rotation = (rng.uniform(-KERBS["lean_deg"], KERBS["lean_deg"]), 0.0,
                            rng.uniform(-KERBS["yaw_deg"], KERBS["yaw_deg"]))
                count["set"] += 1
            actor = level_rig.spawn(unreal.StaticMeshActor, location, rotation)
            actor.set_actor_label(f"Street_kerb_{'w' if side < 0 else 'e'}_{n}")
            smc = actor.static_mesh_component
            smc.set_static_mesh(cube)
            smc.set_material(0, material)
            smc.set_collision_profile_name("NoCollision")
            actor.set_actor_scale3d(unreal.Vector(width, length - 0.01, height))
    print(f"CONTENTION street kerbs: {count['set']} set, {count['knocked']} knocked into the road, "
          f"{count['missing']} missing")


def build_cloud_texture():
    """The cloud deck's texture, self-made: tiling warped noise (grey: 0 = a cloud's dark belly, 1 = a thin bright
    patch), written to Saved/Street and imported."""
    size = 512
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Saved", "Street")
    os.makedirs(folder, exist_ok=True)
    source = os.path.abspath(os.path.join(folder, "T_StreetClouds.png"))
    rgba = []
    for y in range(size):
        v = y / size
        for x in range(size):
            u = x / size
            # Warp the lookup by two more noise fields: long soft rolls instead of round blobs. Every term has
            # period 1, so the result still tiles.
            wu = u + 0.22 * (vfx_textures.fbm(u, v, 11, 3, 2) - 0.5)
            wv = v + 0.22 * (vfx_textures.fbm(u, v, 23, 3, 2) - 0.5)
            n = vfx_textures.fbm(wu, wv, 5, 6, 3)
            g = vfx_textures.smooth(0.25, 0.75, n)
            rgba.extend((g, g, g, 1.0))
    vfx_textures.write_png(source, size, size, rgba)
    task = unreal.AssetImportTask()
    level_rig.setp(task, filename=source, destination_path=STREET_DIR, destination_name="T_StreetClouds",
                   automated=True, replace_existing=True, save=False)
    assets.import_asset_tasks([task])
    tex = unreal.load_asset(f"{STREET_DIR}/T_StreetClouds")
    if tex is None:
        raise SystemExit(f"import of {source} made no texture")
    level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_MASKS, srgb=False)
    eal.save_loaded_asset(tex)
    return tex


def build_sky():
    """M_Street_Sky: the overcast deck, unlit, seen from inside the dome. The deck is a flat layer looked at along the
    view direction (direction.xy / height), so cloud cells shrink and crowd toward the horizon as a real layer's do;
    low down it fades to the horizon colour. Emissive is multiplied by the inverse of the eye adaptation: the SKY
    colours are screen brightness, whatever the exposure. Not a sky material (is_sky): the sky light's capture must
    keep seeing the atmosphere, not this dome."""
    path = f"{STREET_DIR}/M_Street_Sky"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mat = assets.create_asset("M_Street_Sky", STREET_DIR, unreal.Material, unreal.MaterialFactoryNew())
    level_rig.setp(mat, shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True)
    view = mel.create_material_expression(mat, unreal.MaterialExpressionCameraVectorWS, -900, 0)
    tex = mel.create_material_expression(mat, unreal.MaterialExpressionTextureObject, -900, 200)
    tex.set_editor_property("texture", build_cloud_texture())

    def vec(c):
        return "float3(%.4f, %.4f, %.4f)" % tuple(c)

    deck = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, -600, 0)
    inputs = []
    for name in ("V", "Tex"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", name)
        inputs.append(ci)
    level_rig.setp(deck, description="OvercastDeck", output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                   inputs=inputs, code=(
                       "float3 d = normalize(-V);\n"  # V points from the pixel to the camera
                       "float up = max(d.z, 0.0);\n"
                       "float2 uv = d.xy / (up + 0.10);\n"
                       f"float a = Texture2DSample(Tex, TexSampler, uv * {SKY['scale'][0]:.4f}"
                       " + float2(0.13, 0.37)).r;\n"
                       f"float b = Texture2DSample(Tex, TexSampler, uv * {SKY['scale'][1]:.4f}).r;\n"
                       "float c = saturate(a * 0.55 + b * 0.75 - 0.15);\n"
                       f"float3 cloud = lerp({vec(SKY['dark'])}, {vec(SKY['light'])}, c);\n"
                       f"return lerp(cloud, {vec(SKY['horizon'])}, exp(-up * {SKY['horizon_k']:.3f}));"))
    for a, b, inp in ((view, deck, "V"), (tex, deck, "Tex")):
        if not mel.connect_material_expressions(a, "", b, inp):
            raise RuntimeError(f"M_Street_Sky: cannot connect {a.get_name()} -> OvercastDeck.{inp}")
    inverse = mel.create_material_expression(mat, unreal.MaterialExpressionEyeAdaptationInverse, -600, 300)
    out = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -300, 100)
    if not (mel.connect_material_expressions(deck, "", out, "A")
            and mel.connect_material_expressions(inverse, "", out, "B")):
        raise RuntimeError("M_Street_Sky: cannot connect the emissive")
    mel.connect_material_property(out, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def dressing_mesh(name):
    mesh = unreal.load_asset(f"{DRESSING_MESHES}/SM_{name}")
    if mesh is None:
        raise SystemExit(f"missing {DRESSING_MESHES}/SM_{name}: build the dressing set first "
                         "(tools/unreal/dressing_meshes.py in Blender, then setup_dressing.py)")
    return mesh


def build_backdrop(materials, sky):
    """Everything that is scenery: the sky dome, open fields, low wooded hills and the tree lines behind the street;
    the street trees, yard clumps, weeds and dirt skirts on it. No collision (the camera rides the street's ground,
    and nothing walks here), and no part in the sim."""
    rng = random.Random(462)  # a fixed seed: the same trees in the same places every build

    def place(mesh, label, x, y, z, scale, yaw=0.0, material=None, shadow=True):
        # street_wear.world_cm: the same rule the ground material undoes, so the paths lie where clear() says.
        actor = level_rig.spawn(unreal.StaticMeshActor, (*street_wear.world_cm(x, y), z * 100.0), (0, 0, yaw))
        actor.set_actor_label(label)
        smc = actor.static_mesh_component
        smc.set_static_mesh(mesh)
        if material is not None:
            smc.set_material(0, material)
        # The profile, not set_collision_enabled alone: the camera finds the ground by a trace, and a dome that still
        # answered it put the camera on top of the sky.
        smc.set_collision_profile_name("NoCollision")
        level_rig.setp(smc, cast_shadow=shadow)
        actor.set_actor_scale3d(scale if isinstance(scale, unreal.Vector) else unreal.Vector(scale, scale, scale))
        return actor

    sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")  # 1 m across
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    if sphere is None or cube is None:
        raise SystemExit("cannot load the engine's basic shapes")
    dome = place(sphere, "Street_Sky", 0, 0, 0, 2.0 * SKY["radius_m"], material=sky, shadow=False)
    # The dome is a picture, not a light: keep it out of Lumen and the distance fields.
    level_rig.setp(dome.static_mesh_component, affect_dynamic_indirect_lighting=False,
                   affect_distance_field_lighting=False, visible_in_ray_tracing=False)
    # The fields' top is under the sunken road, so they never show through it.
    place(cube, "Street_field", 0, ROAD_MID_Y, ROAD_TOP - 0.12 - 1.0, unreal.Vector(FIELD_M, FIELD_M, 2.0),
          material=materials["field"], shadow=False)
    for i, (cx, cy, sx, sy, height) in enumerate(HILLS):
        place(sphere, f"Street_hill_{i}", cx, cy, 0, unreal.Vector(sx, sy, 2.0 * height), material=materials["hill"])

    bare = [dressing_mesh(n) for n in BARE_TREES]
    snags = [dressing_mesh(n) for n in SNAGS]
    shrubs = [dressing_mesh(n) for n in SHRUBS]
    weeds = [dressing_mesh(n) for n in WEEDS]
    count = 0
    # The street's own trees (rows and clumps): the winter-tree kit (#573) when it is imported, else the dressing set's. The
    # sites and their draws are the same either way, so nothing else in the level moves with the kit.
    tree_kit = street_trees.load_kit()
    sites = []
    if tree_kit is None:
        print("CONTENTION street trees: the winter-tree kit is not imported, the dressing set's trees stand in. Run "
              "import_street_assets.py with CONTENTION_STREET_ASSETS=D:/Contention/work/assets-r5 "
              "CONTENTION_STREET_MANIFEST=manifest_fragment.json, then this script")

    def belt_tree():
        return rng.choice(snags) if rng.random() < 0.1 else rng.choice(bare)
    for b, (x0, y0, x1, y1, depth, n, size) in enumerate(BELTS):
        # A belt is a string of copses with gaps between them, not an even line: each tree stands near one of a
        # handful of centres along the belt.
        length = math.hypot(x1 - x0, y1 - y0)
        centres = [rng.random() for _ in range(max(3, n // BELT_COPSE))]
        for _ in range(n):
            t = min(1.0, max(0.0, rng.choice(centres) + rng.gauss(0.0, depth * 0.6) / length))  # not past its ends
            across = rng.gauss(0.0, depth * 0.35)
            x = x0 + (x1 - x0) * t - (y1 - y0) / length * across
            y = y0 + (y1 - y0) * t + (x1 - x0) / length * across
            # Far belts sit in the haze: their shadows would cost and show nothing.
            place(belt_tree(), f"Street_belt{b}_{count}", x, y, 0, size * rng.uniform(0.8, 1.25),
                  rng.uniform(0, 360), shadow=size <= 1.2)
            count += 1

    def kept_clear(x, y):
        return any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in KEEP_CLEAR)

    def clear(x, y):
        """A yard position that is off the road, the pavements and the side street, outside every volume, off
        the ground kept clear for debris and off the trodden paths."""
        if abs(x) < ROAD_HALF + PAVE + 2.0 or (x > 0 and abs(y - SIDE_STREET["y"]) < SIDE_STREET["clear"]):
            return False
        if kept_clear(x, y) or street_wear.path_distance(x, y, WEAR["segs"]) < PATH_CLEAR:
            return False
        for surface, cx, cy, sx, sy, _h, _base in BOXES:
            if surface in ("verge", "asphalt"):
                continue  # open ground; the roads are ruled out above
            if abs(x - cx) < sx / 2 + 3.0 and abs(y - cy) < sy / 2 + 3.0:
                return False
        return True

    for r, (x, y0, y1, spacing, gaps) in enumerate(ROWS):
        y = y0
        while y < y1:
            ty = y + rng.uniform(-0.2, 0.2) * spacing
            if rng.random() >= gaps and clear(x, ty):
                old, tx = rng.choice(bare), x + rng.uniform(-0.6, 0.6)
                old_scale, old_yaw = rng.uniform(*STREET_TREE_SCALE), rng.uniform(0, 360)
                if tree_kit is None:
                    place(old, f"Street_row{r}_{count}", tx, ty, 0, old_scale, old_yaw)
                else:
                    sites.append(("row", tx, ty))
                count += 1
            y += spacing

    def around(x, y, radius):
        angle, distance = rng.uniform(0.0, 2.0 * math.pi), radius * math.sqrt(rng.random())
        return x + distance * math.cos(angle), y + distance * math.sin(angle)

    shrub_count = 0
    for x0, y0, x1, y1, n in CLUMPS:
        placed = 0
        for _ in range(n * 20):  # rejection sampling with a bound: a yard that is all building takes what fits
            if placed == n:
                break
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            if not clear(x, y):
                continue
            for _t in range(rng.randint(*CLUMP["trees"])):
                tx, ty = around(x, y, CLUMP["radius"])
                if clear(tx, ty):
                    old, old_scale, old_yaw = rng.choice(bare), rng.uniform(1.1, STREET_TREE_SCALE[1]), rng.uniform(0, 360)
                    if tree_kit is None:
                        place(old, f"Street_clump_tree_{count}", tx, ty, 0, old_scale, old_yaw)
                    else:
                        sites.append(("clump", tx, ty))
                    count += 1
            for _shrub in range(rng.randint(*CLUMP["undergrowth"])):
                sx, sy = around(x, y, CLUMP["undergrowth_radius"])
                if clear(sx, sy):
                    place(rng.choice(shrubs), f"Street_clump_shrub_{shrub_count}", sx, sy, 0, rng.uniform(0.8, 1.5),
                          rng.uniform(0, 360), shadow=False)
                    shrub_count += 1
            placed += 1

    if tree_kit is not None:
        # A storm-snapped tree beside the heaviest damage, then the whole plan as one instanced mesh per variant.
        snag_at = street_tree_plan.snag_sites(DEBRIS_DAMAGE, [(x, y) for _k, x, y in sites], clear)
        street_trees.spawn_all(tree_kit, street_tree_plan.plan(sites, snag_at))   # (count already holds the row and clump trees)

    # Ground contact. Lines to grow weeds along (x0, y0, x1, y1, the side the weeds stand on as a unit normal): both
    # faces of the yard wall, the pavements' outer edges, and round each building; dirt skirts round the buildings.
    lines, bases = [], []
    for i, (surface, cx, cy, sx, sy, _h, _base) in enumerate(BOXES):
        x0, x1, y0, y1 = cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2
        if surface == "wall":
            lines += [(x0, y0, x0, y1, -1, 0), (x1, y0, x1, y1, 1, 0)]
        elif surface == "pavement":
            outer = x0 if cx < 0 else x1
            lines.append((outer, y0, outer, y1, -1 if cx < 0 else 1, 0))
        elif i in STAND_INS and surface != "roof":
            sides = [(x0, y0, x0, y1, -1, 0), (x1, y0, x1, y1, 1, 0), (x0, y0, x1, y0, 0, -1), (x0, y1, x1, y1, 0, 1)]
            lines += sides
            bases += sides
    weed_count = 0
    for x0, y0, x1, y1, nx, ny in lines:
        length = math.hypot(x1 - x0, y1 - y0)
        for k in range(int(length / CONTACT["weed_spacing"])):
            if rng.random() >= CONTACT["weed_share"]:
                continue
            t = (k + rng.random()) * CONTACT["weed_spacing"] / length
            out = CONTACT["weed_out"] * rng.uniform(0.3, 1.6)
            wx, wy = x0 + (x1 - x0) * t + nx * out, y0 + (y1 - y0) * t + ny * out
            if kept_clear(wx, wy):
                continue
            place(rng.choice(weeds), f"Street_weed_{weed_count}", wx, wy, 0, rng.uniform(0.8, 1.6),
                  rng.uniform(0, 360), shadow=False)
            weed_count += 1
    mud = unreal.load_asset(MUD_DECAL)
    if mud is None:
        raise SystemExit(f"missing {MUD_DECAL}: build the dressing set first (setup_dressing.py)")
    skirts = 0
    for x0, y0, x1, y1, nx, ny in bases:
        length = math.hypot(x1 - x0, y1 - y0)
        for k in range(int(length / CONTACT["skirt_spacing"]) + 1):
            t = min(1.0, (k + rng.uniform(0.2, 0.8)) * CONTACT["skirt_spacing"] / length)
            half = rng.uniform(*CONTACT["skirt_size"]) / 2.0
            # A decal box looking straight down, centred a little outside the wall line so it also climbs the wall's
            # foot: its X is the depth it projects through.
            actor = level_rig.spawn(unreal.DecalActor, ((x0 + (x1 - x0) * t + nx * 0.4) * 100.0,
                                                        -(y0 + (y1 - y0) * t + ny * 0.4) * 100.0, 0.0),
                                    (rng.uniform(0, 360), -90, 0))
            actor.set_actor_label(f"Street_skirt_{skirts}")
            actor.decal.set_decal_material(mud)
            level_rig.setp(actor.decal, decal_size=unreal.Vector(60.0, half * 100.0, half * 100.0))
            skirts += 1
    print(f"CONTENTION street backdrop: {len(HILLS)} hills, {count} trees, {weed_count} weeds, {skirts} dirt skirts")


def fought_keep_out():
    """Ground the fought-over clutter may not lie on (street_fought_plan.py): every building's footprint with a margin, and
    the side street."""
    keep_out = [(cx - sx / 2 - FOUGHT_MARGIN, cy - sy / 2 - FOUGHT_MARGIN, cx + sx / 2 + FOUGHT_MARGIN, cy + sy / 2 + FOUGHT_MARGIN)
                for surface, cx, cy, sx, sy, _h, _base in BOXES if surface in ("panel", "plaster")]
    keep_out.append((ROAD_HALF, _SIDE_S - FOUGHT_MARGIN, SIDE_STREET["east"], _SIDE_N + FOUGHT_MARGIN))
    return keep_out


def ground_marks(trees):
    """What the yard ground is marked by (#592, street_marks.py), from the positions the level already has: the buildings'
    footprints, the soil craters of the same plan street_fought.py places (it is deterministic, so this is where they are),
    the damage list, and the trees (sim metres, from street_trees.read_positions; [] when none stand yet)."""
    footprints = [(cx - sx / 2, cy - sy / 2, cx + sx / 2, cy + sy / 2)
                  for surface, cx, cy, sx, sy, _h, _base in BOXES if surface in ("panel", "plaster")]
    craters = [(c["x"], c["y"], street_fought_plan.CRATER_RADIUS_M[c["id"]] * c["scale"])
               for c in street_fought_plan.craters(FOUGHT_YARDS, fought_keep_out(), FOUGHT_DAMAGE, FOUGHT_ROAD_CRATERS)
               if c["surface"] == "soil"]
    # Only the yards' trees: the rows by the road stand on the pavements' verge, which has its own soil.
    yard_trees = [t for t in trees if abs(t[0]) > ROAD_HALF + PAVE + 2.0]
    return street_marks.check(footprints, craters, FOUGHT_DAMAGE, yard_trees)


PUDDLE_STAMPS = os.environ.get("CONTENTION_STREET_PUDDLES", "D:/Contention/work/assets-r11/puddle_masks")   # the art pack's stamps (#606)


def build_puddle_textures():
    """Place the puddle stamps (street_puddles.py: seeded, from the constants of this script alone, so a ground-only run
    places the same ones), draw them into the two mask textures (Saved/Street) and import those. Returns the textures."""
    road, yard = street_puddles.plan(ROAD_HALF, (_ROAD_S, _ROAD_N), FOUGHT_YARDS, fought_keep_out(), FOUGHT_DAMAGE, HARD)
    out_dir = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Saved", "Street"))
    os.makedirs(out_dir, exist_ok=True)
    paths = street_puddles.bake(PUDDLE_STAMPS, out_dir, road, yard)
    print(f"CONTENTION street puddles: {len(road)} road and kerb stamps, {len(yard)} yard stamps")
    return street_ground.build_puddle_textures(STREET_DIR, assets, paths)


def build_ground_materials(trees=()):
    """The road, yard ground and pavement materials and their mask texture (street_ground.py). trees: street tree
    positions in sim metres, for the litter under them ([]: none, a full run's first pass, before the trees stand)."""
    try:
        masks = street_ground.build_masks(STREET_DIR, assets)
        puddles = build_puddle_textures()
        return {"asphalt": street_ground.build_road(STREET_DIR, assets, texture_set, masks, ROAD_HALF, puddles),
                "verge": street_ground.build_ground(
                    STREET_DIR, assets, texture_set, masks, WEAR, puddles, ground_marks(trees),
                    street_ground.build_specks(STREET_DIR, assets, DEBRIS_DAMAGE,
                                               lambda x, y: street_wear.path_distance(x, y, WEAR["segs"]))),
                "pavement": street_ground.build_pavement(STREET_DIR, assets, texture_set, masks, WEAR, puddles)}
    except Exception:
        # An existing material is emptied before it is rebuilt (street_ground.Graph logs each one as it does so):
        # say what state that leaves, then let the failure stop the run.
        unreal.log_error("CONTENTION street ground: the build failed part way. A material logged as 'emptied' "
                         "above and not as 'rebuilt' is empty or half built in the level until the next "
                         f"successful run ({', '.join(GROUND_MATERIALS)}).")
        raise


def build_materials():
    materials = {name: build_surface(name, spec) for name, spec in SURFACES.items()}
    materials.update(build_ground_materials())
    return materials


def build_debris():
    """The debris (#557, kit of #574; street_debris.py) in the open level: instanced meshes of the rubble kit imported by
    import_street_assets.py. Every actor of an earlier build is removed first. Returns False, having changed nothing,
    when the kit is not imported."""
    meshes = street_debris.load_kit()
    if meshes is None:
        print("CONTENTION street debris NOT built: the rubble kit is not imported. Run import_street_assets.py with "
              "CONTENTION_STREET_ASSETS=D:/Contention/work/assets-r4 CONTENTION_STREET_MANIFEST=manifest_fragment.json, then this "
              "script with CONTENTION_STREET_DEBRIS=1")
        return False
    removed = street_debris.remove_old()
    print(f"CONTENTION street debris: removed {removed} earlier actors")
    street_debris.spawn_all(meshes, debris_lines(), DEBRIS_DAMAGE, BLOCK_STATES)
    fought = street_fought.load_kit()
    if fought is None:
        print("CONTENTION street fought ground NOT built: the round-eight kit is not imported. Run import_street_assets.py with "
              "CONTENTION_STREET_ASSETS=D:/Contention/work/assets-r8 CONTENTION_STREET_MANIFEST=manifest_fragment.json, then this script")
        return True
    print(f"CONTENTION street fought: removed {street_fought.remove_old()} earlier actors")
    street_fought.spawn_all(fought, FOUGHT_YARDS, fought_keep_out(), FOUGHT_DAMAGE, FOUGHT_ROAD_CRATERS, ROAD_TOP, CLUTTER_ZONES)
    return True


def ground_z(x, y):
    """The height in metres of the ground at a place: the sunken road and the side street, the pavements, or the yards."""
    if abs(x) < ROAD_HALF or (x >= ROAD_HALF and x <= SIDE_STREET["east"] and _SIDE_S <= y <= _SIDE_N):
        return ROAD_TOP
    if abs(x) < ROAD_HALF + PAVE:
        return KERB
    return 0.0


def build_roadside():
    """The cars, poles and cables (#543, #542; street_roadside.py), in the open level after its trees, debris and fought-over
    ground: nothing of them may overlap those (the run stops, naming both, if one does; the small debris under a car is taken
    out). Returns False, having changed nothing, when the round-nine kit is not imported."""
    cars = street_roadside_plan.cars(ROADSIDE_CARS)
    line = street_roadside_plan.pole_line(ROADSIDE_POLES["x"], ROADSIDE_POLES["y0"], ROADSIDE_POLES["spacing"],
                                          ROADSIDE_POLES["poles"])
    meshes = street_roadside.load_kit(street_roadside.kit_ids(cars, line))
    if meshes is None:
        print("CONTENTION street roadside NOT built: the car and pole kit is not imported. Run import_street_assets.py with "
              "CONTENTION_STREET_ASSETS=D:/Contention/work/assets-r9 CONTENTION_STREET_MANIFEST=manifest_fragment.json, then again with "
              "CONTENTION_STREET_ASSETS=D:/Contention/work/543/pack CONTENTION_STREET_MANIFEST=manifest_543.json (the generated spans), "
              "then this script")
        return False
    street_roadside.spawn_all(meshes, cars, line, ground_z)   # checks the plan first; only then removes the old and places
    return True


def build_plumes():
    """The black plume and the two smoulders (#605, street_plume.py): cosmetic actors; they need no kit, only the C++ class."""
    print(f"CONTENTION street plumes: {street_plume.spawn_all(ground_z)} placed")


def build_overrides():
    """The craters' and trees' own materials (#596, street_overrides.py), from the textures the art kits' imports made. False,
    having built nothing, when either kit is not imported (the imported materials then stand)."""
    if street_trees.load_kit() is None or street_fought.load_kit() is None:
        print("CONTENTION street overrides NOT built: the tree kit (assets-r5) or the round-eight kit (assets-r8) is not imported")
        return False
    street_overrides.build_all({c: street_fought_plan.CRATER_RADIUS_M[c] for c in street_fought_plan.SOIL_CRATERS},
                               street_tree_plan.VARIANTS, assets)
    return True


if OVERRIDES_ONLY == "1":
    # Only the craters' and trees' materials, put on the level as it stands.
    if not eal.does_asset_exist(MAP_PATH):
        raise SystemExit(f"CONTENTION_STREET_OVERRIDES=1 needs {MAP_PATH}: run without it first. Nothing was changed.")
    if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(MAP_PATH):
        raise SystemExit(f"cannot load {MAP_PATH}")
    if not build_overrides():
        raise SystemExit("CONTENTION_STREET_OVERRIDES=1: a kit is not imported. Nothing was changed.")
    print(f"CONTENTION street overrides put on {street_overrides.apply_in_level()} components")
    level_rig.save_level(MAP_PATH)
elif DEBRIS_ONLY == "1":
    # Only the debris, in the level as it stands (the imported buildings stay); needs the street built.
    if not eal.does_asset_exist(MAP_PATH):
        raise SystemExit(f"CONTENTION_STREET_DEBRIS=1 needs {MAP_PATH}: run without it first. Nothing was changed.")
    if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(MAP_PATH):
        raise SystemExit(f"cannot load {MAP_PATH}")
    build_overrides()   # the craters it places wear them
    if not build_debris():
        raise SystemExit("CONTENTION_STREET_DEBRIS=1: the rubble kit is not imported. Nothing was changed.")
    build_roadside()   # the debris it takes small pieces out of has just been rebuilt
    build_plumes()
    level_rig.save_level(MAP_PATH)
    print("CONTENTION street debris rebuilt in place (the rest of the level was not touched)")
elif GROUND_ONLY == "1":
    for _name in GROUND_MATERIALS:
        if not eal.does_asset_exist(f"{STREET_DIR}/{_name}"):
            raise SystemExit(f"CONTENTION_STREET_GROUND=1 rebuilds the ground of a street that exists, and "
                             f"{STREET_DIR}/{_name} does not: run without it first. Nothing was changed.")
    # The level is opened only to read where the trees stand (the litter under them); nothing in it is changed.
    if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(MAP_PATH):
        raise SystemExit(f"cannot load {MAP_PATH}. Nothing was changed.")
    _trees = street_trees.read_positions()
    build_ground_materials(_trees)
    print(f"CONTENTION street ground rebuilt in place (the level was not touched; {len(_trees)} trees read): "
          + ", ".join(GROUND_MATERIALS))
else:
    build_overrides()   # the trees and craters it places wear them
    build_map(build_materials(), build_sky())
    # The trees stand now: draw the litter under them (the ground is rebuilt in place, the slabs keep their material).
    build_ground_materials(street_trees.read_positions())
    print("CONTENTION street map ready:", MAP_PATH)
