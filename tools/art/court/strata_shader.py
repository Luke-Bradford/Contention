"""Adapt the existing Eject plumes and chipped solids to an upright shot over uneven terrain."""

import eject
from strata import ACROSS, CELLS, RISE, SIDE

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
float boxHeight = rise+.4+BedSpan;
float bottom = BedLow-.2;
float gap = abs(hit.z*boxHeight+bottom-""" + ground("(hit.xy-.5)*16.") + ");")
    src = replace(src, "(upper-p.z)/r.z", "((.2+BedSpan+rise*upper)/boxHeight-p.z)/r.z")
    src = replace(src, "(.2/7.6-p.z)/r.z", "(.2/boxHeight-p.z)/r.z")
    src = replace(src, "float3(16.,16.,7.6)", "float3(16.,16.,boxHeight)")
    src = replace(src, "uvw.z=(uvw.z*7.6-.2)/7.2;", """
        float floorM = """ + ground("(uvw.xy-.5)*16.") + """;
        uvw.z=(uvw.z*boxHeight+bottom-floorM)/(rise-floorM);
        if (uvw.z<=0. || uvw.z>=1.) continue;""")
    # The plane version assumes a matching central crater decal. Here cover
    # the receiver only where it still follows the pre-hit survey. A deep
    # cut exposes the actual displaced ground and its original decal.
    start = src.index("        float2 patchUV")
    end = src.index("    }\n    cover =", start)
    src = src[:start] + """
        float2 fleck = .5;
        [branch] if (radius<4.6) {
            float2 uv = .5+.67*xy+float2(.14-.28*Seed,.12);
            fleck = Texture2DSampleLevel(Fallout,FalloutSampler,uv,0).rg;
        }
        float2 axis = normalize(float2(1.,Seed*2.-1.));
        float offset = dot(xy,axis)*16.;
        float ragged = radius+.76*(.48-fleck.x)+.38*(.55-a.r)+.23*offset;
        float tear = 1.-smoothstep(.68,1.94,ragged);
        float spit = smoothstep(.44,.93,fleck.y*a.r)*(1.-smoothstep(2.2,3.2,ragged));
        float spoil = (.31*scuff+.27*settle)*max(tear,.66*spit);
        float fresh = smoothstep(0.,4.,frame);
        raw = saturate(fresh*tear*.92+spoil+.46*pits);
        float core = 1.-smoothstep(.21,1.57,ragged);
        float grain = (.58+.70*fleck.x+.33*a.r)*(1.-.68*pits);
        deposit = float3(.071,.039,.019)*grain*(1.-.68*core);
""" + src[end:]
    src = replace(src, "(.09+1.11*shade*shade)*(.35+.65*loft)",
                  "(.27+1.87*shade*shade)*(.59+.89*loft)")
    src = replace(src, "(.29*toss)", "((.03+.24*Seed)*toss)")
    # Prevent an entire row of pixels from sampling the same slice of a
    # narrow rising streamer. A fixed pixel offset avoids animated sparkle.
    src = replace(src, "float3 q = p+r*nearT-.5*delta;", """
    float2 pixel = floor(Parameters.SvPosition.xy);
    float phase = frac(52.982*frac(dot(pixel,float2(.06711,.005837))));
    float3 q = p+r*nearT-(.09+.82*phase)*delta;""")
    src = replace(src, "lerp(21.,13.,farView)", "lerp(earth?31.:21.,earth?16.:13.,farView)")
    # Give the dry dust a sunlit edge above the dense core. A fast
    # contact shadow dies with the column. Keep the asphalt fan lower.
    src = replace(src, "light = lerp(light,wet,toss);", """
            float rim = smoothstep(.01,.25,shade)*smoothstep(.17,.68,uvw.z);
            light = lerp(light,wet,toss)+1.24*rim*toss;
        """)
    src = replace(src, "1.-.57*toss*(1.-smoothstep(.04,.37,extinction))",
                  "1.34+.66*toss*(1.-smoothstep(.04,.37,extinction))")
    src = replace(src, "float opacity=1.-exp", "if (!earth) extinction *= 1.81;\n        float opacity=1.-exp")
    src = replace(src, "float light = .21+1.06*shade;",
                  "float light = earth ? .21+1.06*shade : .31+1.63*shade;")
    src = replace(src, "cover = raw*BedAmount", """
    if (earth && frame<46. && Amount>0.) {
        float reach = smoothstep(0.,5.,frame)*(1.-smoothstep(13.,46.,frame));
        float2 umbra = 16.*xy+float2(SunX,-SunY)*reach*3.;
        float occlusion = reach*Amount*.48*(1.-smoothstep(.42,3.65,length(umbra)+.48*(.5-a.r)));
        float previous = saturate(raw);
        raw = previous+occlusion*(1.-previous);
        deposit *= previous*(1.-occlusion)/max(.001,raw);
    }
    cover = raw*BedAmount""")
    return {cue: f"const float rise = {RISE[cue]};\n" + code for cue, code in eject.shaders(src).items()}


def debris(cue):
    """Use the same flight times and spin. Let each underside vertex settle onto its triangle."""
    src = {"verge": eject.EARTH_MOVE, "road": eject.MOVE}[cue]
    if cue == "verge":
        # Stretch the loose soil around a solid chip differently with each throw.
        src = replace(src, "rotated *= 1.+shell*(.48+.42*spin);", """
float spread = frac(dot(Landing,float2(39.2,75.4)) + spin);
rotated *= 1.+shell*float3(.14+1.37*spread,1.13-.95*spread,.14+.71*spin);
""")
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
