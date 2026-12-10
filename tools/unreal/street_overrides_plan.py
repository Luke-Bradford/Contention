"""What the look-dev street's crater and tree materials do differently from the art pipeline's baked ones (#596). Plain Python, no
Unreal, so the formulas have tests (test_street_overrides_plan.py); street_overrides.py builds the materials from them.

Both are drawn in the mesh's own local space (a Transform Position node, world to local, per instance), in centimetres:
  craters  the baked soil craters carry an apron of pale blue-grey grass round the dark pit, cut off at the mesh's edge: from
           150 m it read as a lighter plate lying on the yard. The apron now fades out (dithered) over FADE_AT of the mesh's
           half size, so only the pit and its ejecta are left, and the whole colour is TINT of the scan.
  trees    the baked bark's lower trunk read as pale stumps at the foot of a clump. The colour is dimmed to TRUNK_DARK of itself
           below TRUNK_FOOT_CM (local height) and back to full by TRUNK_UP_CM: wet, dirty bark at the foot of the trunk.
"""

FADE_AT = (0.55, 0.95)       # crater: share of the mesh's half size where the apron starts to go and where it is gone
CRATER_TINT = (0.86, 0.84, 0.80)
TRUNK_FOOT_CM = 220.0        # tree: below this local height the bark is darkest
TRUNK_UP_CM = 650.0          # and at this height it is the baked colour
TRUNK_DARK = 0.42
# The trees' render flags. A winter crown is thousands of twigs; the distance fields (what the engine's distance-field lighting
# traces) hold it as a solid blob, which shaded the ground under and round every clump as a dark cloud several crowns wide at
# 150 m (#596). With the flag off the trees keep their own shading and their shadows; the ground round them is lit as open
# ground. (Lumen's own scene, "affect_dynamic_indirect_lighting", was not the cause: A/B shots.)
TREE_FLAGS = {"affect_distance_field_lighting": False}
# The tree meshes are Nanite (#609), and their bark materials carry the usage flag for it (without the flag a Nanite mesh
# draws the default material). Their 143 instances are 2.4 M triangles of twigs: as ordinary meshes, hidden from the RTS camera's
# frame they gave 84 -> 97 fps, and their shadows alone were 10 of those. As Nanite meshes the frame is 87 fps by itself (84 before) and
# 97 with the two renderer settings of Config/DefaultEngine.ini (those two alone: 85), so both are needed.
TREE_NANITE = True


def smooth(lo, hi, v):
    """HLSL smoothstep(lo, hi, v)."""
    t = min(1.0, max(0.0, (v - lo) / (hi - lo)))
    return t * t * (3.0 - 2.0 * t)


def crater_alpha(x_cm, y_cm, half_cm):
    """How much of the crater mesh shows at the local position (x, y), centimetres from its centre: 1 in the pit, 0 past the apron."""
    d = (x_cm * x_cm + y_cm * y_cm) ** 0.5 / half_cm
    return 1.0 - smooth(FADE_AT[0], FADE_AT[1], d)


def trunk_light(z_cm):
    """The share of the baked bark colour at local height z (centimetres)."""
    return TRUNK_DARK + (1.0 - TRUNK_DARK) * smooth(TRUNK_FOOT_CM, TRUNK_UP_CM, z_cm)


def crater_hlsl(half_cm):
    """Custom node body: LP (the local position, float3, centimetres) in, the apron's alpha out (float1)."""
    if not half_cm > 0.0:
        raise ValueError(f"crater half size {half_cm!r} must be positive")
    return (f"float d = length(LP.xy) / {half_cm:.3f};\n"
            f"return 1.0 - smoothstep({FADE_AT[0]:.3f}, {FADE_AT[1]:.3f}, d);")


def trunk_hlsl():
    """Custom node body: LP in, the share of the bark colour out (float1)."""
    return (f"return lerp({TRUNK_DARK:.3f}, 1.0, smoothstep({TRUNK_FOOT_CM:.1f}, {TRUNK_UP_CM:.1f}, LP.z));")
