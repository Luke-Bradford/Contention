"""Adapt the existing Eject plumes and chipped solids to an upright shot over uneven terrain."""

import eject
from strata import ACROSS, CELLS, SIDE

ATLAS_NAME = "ShotGround"

# A single point fetch gives all four corners in sim order, independent of the hardware filter.
# Transform UE shot XY (metres) by the instance yaw, then turn world south into sim north.
QUERY = """
struct FShotSurface {
    float Z(Texture2D T, int2 origin, float2 grid, float2 heading, float2 xy) {
        float2 p = grid + float2(dot(heading*float2(1.,-1.), xy), -dot(heading.yx, xy));
        float2 uv = frac(p);
        int2 cell = clamp(int2(floor(p)), int2(0,0), int2(LAST_CELL,LAST_CELL));
        float4 corners = T.Load(int3(origin+cell,0));
        float4 w = float4(1.-max(uv.x,uv.y),max(0.,uv.x-uv.y),max(0.,uv.y-uv.x),min(uv.x,uv.y));
        return dot(corners,w);
    }
};
FShotSurface bedQuery;
int siteId = clamp(int(round(BedSlot)), 0, LAST_SLOT);
int2 siteOrigin = TILE_SIDE * int2(siteId % TILES, siteId / TILES);
float2 siteGrid = float2(GridEast,GridNorth);
float2 siteYaw = float2(YawC,YawS);
""".replace("LAST_CELL", str(CELLS-1)).replace("LAST_SLOT", str(ACROSS**2-1)).replace(
    "TILE_SIDE", str(SIDE)).replace("TILES", str(ACROSS))


def ground(xy):
    return f"(BedLow+BedSpan*bedQuery.Z(Bed,siteOrigin,siteGrid,siteYaw,{xy}))"


def replace(src, old, new):
    if src.count(old) != 1:
        raise ValueError("Check the shared Eject shader at " + old)
    return src.replace(old, new)


def plume(gain=""):
    src = eject.dust(gain)
    # Whole column stays vertical. Stretch only between the actual foot and the fixed top.
    # The opaque depth and the bed test both still clip deposits, including over actors.
    src = replace(src, "float gap = abs(hit.z*7.6-.2);", QUERY + """
float boxHeight = 7.6+BedSpan;
float bottom = BedLow-.2;
float gap = abs(hit.z*boxHeight+bottom-""" + ground("(hit.xy-.5)*16.") + ");")
    src = replace(src, "(upper-p.z)/r.z", "((.2+BedSpan+7.2*upper)/boxHeight-p.z)/r.z")
    src = replace(src, "(.2/7.6-p.z)/r.z", "(.2/boxHeight-p.z)/r.z")
    src = replace(src, "float3(16.,16.,7.6)", "float3(16.,16.,boxHeight)")
    src = replace(src, "uvw.z=(uvw.z*7.6-.2)/7.2;", """
        float floorM = """ + ground("(uvw.xy-.5)*16.") + """;
        uvw.z=(uvw.z*boxHeight+bottom-floorM)/(7.2-floorM);
        if (uvw.z<=0. || uvw.z>=1.) continue;""")
    return eject.shaders(src)


def debris(cue):
    """Use the same flight times and spin. Let each underside vertex settle onto its triangle."""
    src = {"verge": eject.EARTH_MOVE, "road": eject.MOVE}[cue]
    src = replace(src, "if (dt>=travel+bounce) return float3(0,0,0);", QUERY + """
if (dt>=travel+bounce) return float3(0.,0.,100.*""" + ground("LocalCm.xy*.01") + ");")
    # Launch from the local bed. Aim at the first contact rather than following each fold in flight.
    # The collision floor is cosmetic. Only the brief skip and resting base follow the relief.
    return replace(src, eject.DISPLACE, """
float3 chip = rotated*saturate(dt*90.);
float2 pos = centre + chip.xy;
float floorCm = 100.*""" + ground("pos*.01") + """;
float z = floorCm + lift + chip.z;
if (dt < travel) {
    float takeoff = """ + ground("axis*.32") + """;
    float arrival = """ + ground("(land*.954+v.xy)*.01") + """;
    float arc = 100.*lerp(takeoff,arrival,t)+lift+chip.z;
    z = max(floorCm,arc);
}
return float3(pos,z)-LocalCm;
""")
