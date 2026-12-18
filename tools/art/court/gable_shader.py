"""Keep the fuel bed fixed to the roof when the gas is mirrored or the view rotates."""
from string import Template

from gable import ROOFS, box
from hearth_shader import OPEN_RAY


def geometry():
    # Derive ray lengths and height origins directly from the proxy definitions.
    params = {}
    for kind in ('sagged', 'burnt'):
        models = {box(p) for p in ROOFS if p.endswith(kind)}
        (centre, extent), = models
        params[kind] = ','.join(map(str, extent))
        params[kind+'_z'] = str(centre[2]).removeprefix('0') if 0. < centre[2] < 1. else str(centre[2])
    return params


CODE = OPEN_RAY + Template("""
float slot = floor(RoofTile+.5);
if (slot < 0. || slot > 5.) return float4(0,0,0,0);
float2 at = float2(fmod(slot,4.),floor(slot*.25));
bool sag = slot < 3.;
float3 extent = sag ? float3($sagged) : float3($burnt);
float stretch = sag ? 1.16 : .76;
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
    float3 gas = float3(q,(height/stretch+.3)/1.6);
    float3 pad = .501/float3(64.,48.,32.);
    gas = clamp(gas,pad,1.-pad);
    float4 a1 = Field.SampleLevel(FieldSampler,(tile1+gas)*.25,0);
    float4 a2 = Field.SampleLevel(FieldSampler,(tile2+gas)*.25,0);
    float4 g = lerp(a1*a1,a2*a2,frac(f));
    float k = saturate(Fire)*ds/stretch;
    float3 flame = g.r*float3(5.4,.56,.019) + g.g*float3(4.3,2.75,.46);
    rgb += remain*k*(flame + g.b*float3(.051,.026,.016));
    remain *= exp2(-8.*g.a*k);
    p0 -= delta;
}
return float4(rgb/max(.001,1.-remain),1.-remain);
""").substitute(geometry())
