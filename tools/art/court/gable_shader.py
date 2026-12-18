"""Keep the fuel bed fixed to the roof when the gas is mirrored or the view rotates."""
from decimal import Decimal
from string import Template

from gable import ROOFS, STRETCH, box
from hearth_shader import OPEN_RAY


def literal(value):
    """Emit fixed point, preserving the fractional spelling of the released material."""
    number = Decimal(str(value))
    if not number.is_finite():
        raise ValueError('Nonfinite HLSL scalar')
    whole, _, fraction = format(number, 'f').partition('.')
    if whole == '0' and fraction:
        return '.'+fraction
    return whole+'.'+(fraction or '0')


def geometry():
    # Derive ray lengths and height origins directly from the proxy definitions.
    params = {}
    for kind in ('sagged', 'burnt'):
        models = {box(p) for p in ROOFS if p.endswith(kind)}
        (centre, extent), = models
        params[kind] = ','.join(map(literal, extent))
        params[kind+'_z'] = literal(centre[2])
        params[kind+'_stretch'] = literal(STRETCH[kind])
    return params


# Limit amplification of weak alpha when converting energy to source
# colour. The denominator is continuous at .003, with a change of slope.
# Light and opacity both use absorb, so a zero fade extinguishes both.
CODE = OPEN_RAY + Template("""
float slot = floor(RoofTile+.5);
if (slot < 0. || slot > 5.) return float4(0,0,0,0);
float2 at = float2(fmod(slot,4.),floor(slot*.25));
bool sag = slot < 3.;
float3 extent = sag ? float3($sagged) : float3($burnt);
float stretch = sag ? $sagged_stretch : $burnt_stretch;
float f = frac(Cycle)*64.;
float2 times = float2(floor(f),fmod(floor(f)+1.,64.));
float2 x = fmod(times,4.), y = fmod(floor(times*.25),4.), z = floor(times/16.);
float3 tile1 = float3(x.x,y.x,z.x), tile2 = float3(x.y,y.y,z.y);
int n = (int)lerp(32.,16.,smoothstep(6500.,16000.,RearDepth));
float ds = length(span*extent)/n;
float3 delta = span/n;
float3 p0 = startRay - .5*delta;
float3 rgb = 0.;
float remain = 1.;
[loop]
for (int i=0; i<n; ++i) {
    float2 uv = clamp(p0.xy,.501/64.,1.-.501/64.);
    float level = Texture2DSampleLevel(Bed,BedSampler,(at+uv)/float2(4.,2.),0).r;
    float height = (p0.z-.5)*extent.z+(sag ? $sagged_z : $burnt_z) - (level*255.-128.)/127.;
    float2 q = sag ? float2(p0.y,1.-p0.x) : p0.xy;
    if (MirrorFire>.5) q.x = 1.-q.x;
    // The bed is uneven. Use the actual clearance to the top of this bay at
    // each point. Keep the buried gas on its original depth scale.
    float clearance = height + (1.-p0.z)*extent.z;
    float rise = saturate(height/max(.01,clearance));
    float zGas = min(height,0.)/stretch + rise*(.60+.54*rise);

    // Flames merge across the narrow axis as they lift away from the six
    // sources. Keep the outer fringe clear of the sides and lid.
    float spread = smoothstep(0.,.35,rise);
    float2 wide = .5 + (q-.5)*(1.-float2(.17,.50)*spread);
    float2 edge = min(q,1.-q);
    float fade = smoothstep(0.,.12,min(min(edge.x,edge.y),1.-rise));
    float3 gas = float3(wide,(zGas+.3)/1.6);
    float3 pad = .501/float3(64.,48.,32.);
    gas = clamp(gas,pad,1.-pad);
    float4 a1 = Field.SampleLevel(FieldSampler,(tile1+gas)*.25,0);
    float4 a2 = Field.SampleLevel(FieldSampler,(tile2+gas)*.25,0);
    float4 g = lerp(a1*a1,a2*a2,frac(f));
    // Integrate emission over the same optical thickness as absorption so
    // a coarser distant step doesn't turn the hot core white.
    float absorb = 1.-exp2(-8.*g.a*fade*saturate(Fire)*ds/stretch);
    float3 flame = g.r*float3(1.95,.28,.017) + g.g*float3(1.40,1.10,.24);
    float3 source = flame + g.b*float3(.009,.004,.002);
    rgb += remain*absorb*source/max(.003,g.a);
    remain *= 1.-absorb;
    p0 -= delta;
}
return float4(rgb/max(.001,1.-remain),1.-remain);
""").substitute(geometry())
