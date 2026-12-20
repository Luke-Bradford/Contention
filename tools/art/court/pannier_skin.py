"""Pannier. Per-instance Render data is seed, damage, x, z, heat, y (turret cm)."""

# Leave existing study releases reproducible. Swap only the two surface
# sections in the private driving material. The hit gate remains in brew_finish.
import keel_skin

DRIVING = keel_skin.DRIVING + """
float rearDeck = (1.-smoothstep(-2.21,-1.31,local.x))*smoothstep(1.46,1.72,local.z);
float rubbed = smoothstep(.021,.146,Prior.r+.045*grit);
float3 enamelWear = Prior*float3(.77,.83,.72)*(.93+.32*grit);
finish=lerp(finish,enamelWear,(.16+.21*rearDeck)*rubbed);
float fuel = smoothstep(.11,.48,grit+.14*b+.13*a)*rearDeck;
finish*=1.-.41*fuel;
float rackBlue = smoothstep(.001,.016,Prior.b-Prior.r)*smoothstep(1.21,1.55,local.z)
               *(1.-smoothstep(-1.83,-1.21,local.x));
finish=lerp(finish,float3(.075,.067,.041)*(.81+.71*grit),rackBlue);
float spray = smoothstep(.51,.94,local.z+.19*b+.11*grit)*(1.-smoothstep(.89,1.51,local.z+.27*grit));
finish=lerp(finish,deposit*.79,sides*spray*saturate(.31+.54*grit));
"""

SLEEVE = """
    // Sun-bleached sleeve between the measured collars. Retain the recess,
    // the dark muzzle and the different finish on the fume extractor.
    float bands = min(min(abs(q.x-2.92),abs(q.x-3.32)),min(abs(q.x-4.96),abs(q.x-5.25)));
    float clampShade = smoothstep(.024,.061,bands);
    float jacketEnd = 1.-smoothstep(5.21,5.75,q.x+.23*grit);
    float3 oxidised = float3(.183,.178,.129)*(.92+.48*grit+.087*b);
    float banding = lerp(.38,1.,clampShade)*(.83+.17*sleeve);
    painted = lerp(painted,oxidised*banding, .89*jacket*jacketEnd);
    painted *= 1.+.16*smoothstep(.63,1.03,q.z);
"""
TURRET = tuple(s.replace(keel_skin.TOP, keel_skin.TOP + SLEEVE) for s in keel_skin.TURRET)
WRECK = keel_skin.WRECK

def recoat(old):
    """Allow the exact patch to be applied twice in one editor session."""
    original = keel_skin.DRIVING + keel_skin.TURRET[0]
    updated = DRIVING + TURRET[0]
    if old.count(updated) == 1:
        return old
    if old.count(original) != 1:
        raise ValueError("Wrong hull shader")
    return old.replace(original, updated)


# Keep the hit, heat and hinge response. Mud adheres most on the return behind
# the front idler. The rails and shoe rub are much less absorbent than the apron.
FITTINGS = keel_skin.FITTINGS.replace("float2 hit=", """
float belt = 1.-smoothstep(1.01,1.57,h+.24*speckle+.083*drip);
float churn = .61+.35*cos(along*1.87+1.2*speckle);
float film = smoothstep(.09,.66,wear+.48*speckle+.13*drip);
coat = lerp(coat,float3(.122,.085,.053)*(.74+speckle),belt*churn*film);
float handWear = smoothstep(1.58,1.69,h)*smoothstep(.082,.23,Tint.r);
coat *= 1.+.52*handWear;
float2 hit=""")

# Use two frequencies of the same local soil as the existing Ardent set.
GRAIN = """
float3 p = float3(Rest.y, -Rest.x, Rest.z)*.01;
float2 uv = float2(.81*p.x+.56*p.y, .84*p.z-.25*p.x+.48*p.y);
float2 seed = PaintSeed*float2(.729,.486);
float3 fines = Texture2DSample(Soil, SoilSampler,uv*.76+seed).rgb;
float3 dust = Texture2DSample(Soil, SoilSampler,uv*.287+seed.yx).rgb;
float grit = clamp(3.16*(fines.r-dust.r),-.46,.46);
float ash = saturate(Heat*(1.28+.8*grit));
"""

CAGE = GRAIN + """
float glass = step(Tint.r*2., Tint.b);
float trim = smoothstep(.21,.26,Tint.r);
float paint = smoothstep(.064,.1,Tint.r)*(1.-trim);
float breakup = smoothstep(-.08,.25,sin(3.7*p.y+2.56*p.x+1.57*p.z)+.67*grit);
float3 base = Tint*lerp(float3(1.05,1.08,1.02),float3(.48,.64,.58),paint*breakup);
float seams = smoothstep(.71,1.02,p.z);
float3 coat = base*(.68+.52*seams+.43*grit);
coat = lerp(coat,float3(.21,.168,.101),saturate(.08+.37*grit)*paint);
coat = lerp(coat,float3(.014,.05,.051),glass);
coat = lerp(coat,float3(.017,.012,.008)*(.86+.65*grit),ash);
float rough = saturate(.63+.19*grit-.32*trim-.50*glass+.32*ash);
return float4(coat,rough);
"""

# The same ragged boundary in both the colour and the opacity pass.
EDGE = """
float3 cm = float3(Rest.y,-Rest.x,Rest.z) - float3(HitX,Offset,HitZ);
float torn = 1.46*sin(.67*cm.y-.32*cm.z)+1.34*cos(.37*cm.x+.78*cm.y+.5*cm.z);
float radius = length(cm*float3(.91,.79,1.04))+torn;
"""
LOAD = GRAIN + EDGE + """
float shade = smoothstep(.57,1.14,p.z+.073*grit);
float crease = .55+.45*sin(27.*p.x+9.*p.z+1.7*sin(12.*p.y+grit));
float pale = smoothstep(.16,.31,Tint.r);
float3 fabric = Tint*(.57+.38*shade+.41*grit)*lerp(1.,.69+.18*crease,pale);
float wet = 1.-smoothstep(.68,1.09,p.z+.18*grit+.04*crease);
fabric *= 1.-.36*wet;
float rub = (1.-smoothstep(3.,13.,radius))*step(.5,Damage);
float singe = (1.-smoothstep(11.,35.,radius+grit*9.))*step(1.5,Damage);
float3 soot = float3(.015,.011,.008)*(.88+.82*grit);
fabric = lerp(fabric,float3(.36,.265,.158),rub);
fabric = lerp(fabric,soot,max(singe,ash));
float fringe = step(1.5,Damage)*(1.-smoothstep(9.,10.5,radius));
fabric = lerp(fabric,float3(.204,.127,.052),fringe*(1.-ash));
return float4(fabric,saturate(.88+.14*grit));
"""
CUT = EDGE + """
return Damage<1.5?1.:step(9.,radius);
"""
PINS = ("Rest", "HitX", "HitZ", "Offset", "Damage")

# On a penetration, split the tensioned top of the roll. The high side
# catches on the binding, the other side drops towards the supporting deck.
# World gravity on a seated vehicle only. The marks stay in rest coordinates.
SAG = EDGE + """
float saddle = 1.-smoothstep(6.,42.,radius);
float fold = smoothstep(-5.,7.,cm.x-.53*cm.y+torn);
float loose = .5+.5*cos(.52*cm.y+.15*cm.x);
float cloth = smoothstep(-206.,-197.,Rest.y);
float freeHeight = max(0.,Rest.z-lerp(55.,77.,cloth));
float drop = min(24.,freeHeight*.76)*saddle*lerp(.34+.15*loose,1.,fold);
return float3(0.,0.,-drop*step(1.5,Damage));
"""
