"""One oil film and an optional depth-clipped flame above its wet front."""
from hearth_shader import OPEN_RAY

ATLAS = 'SpillAtlas'
NAME = 'SpillFire'
SLOTS = ('CellId', 'SpanCm', 'AgeS', 'Heat', 'Scorch', 'Cycle', 'LeanX', 'LeanY', 'Phase')

ADDRESS = """
float index = clamp(round(CellId),0.,63.);
float2 tile = 128.*float2(fmod(index,8.),floor(index/8.))+.5;
"""

# Grid, placement and triangle orientation come from SM_Rim, at unit scale.
MOVE = ADDRESS + """
float2 uv = (tile+round(LocalCm.xy*.04+14.)*4.)/1024.;
float h = Bed.SampleLevel(BedSampler,uv,0.).a;
return float3(0.,0.,(h-.5)*SpanCm+.35+SpanCm/510.);
"""

# Interpolate first contact and pooled depth premultiplied by footprint.
WET = """
float2 film = saturate(m.gb/max(m.r,.001));
float elapsed = AgeS-5.4*film.x;
float wet = smoothstep(0.,.23,elapsed)*m.r;
float burning = saturate(Heat)*smoothstep(.12,.62,elapsed)*smoothstep(.55,.91,wet);
"""

CHART = ADDRESS + """
float2 uv = (tile+clamp(56.+LocalCm.xy*.16,0.,112.))/1024.;
float4 m = Bed.SampleLevel(BedSampler,uv,0.);
""" + WET + """
float2 q = LocalCm.xy+271.*Phase;
float grain = .5+.18*sin(dot(q,float2(.45,-.36)))+.18*cos(.51*q.y+.23*q.x)
             +.14*sin(dot(q,float2(.08,.12))+.8*sin(.19*q.x));
float pulse = .65+.35*sin(Cycle*6.2831853+grain*5.+.09*q.x);
return float4(wet,film.y,grain,pulse*burning);
"""

COVER = 'return Chart.x+.2*(Chart.z-.5);'
PAINT = """
float g = Chart.z;
float sheen = smoothstep(.18,.92,Chart.y)*(1.-saturate(Scorch));
float charred = saturate(Scorch)*smoothstep(.1,.67,Chart.x);
float3 oil = lerp(float3(.029,.023,.017),float3(.006,.008,.010),sheen);
float3 ash = float3(.008,.006,.005)*(1.+g*1.65);
return float4(lerp(oil,ash,charred)*(.63+.69*g),lerp(.72+.20*charred,.16,sheen));
"""
NORMAL = """
float3 n = cross(ddx(P),ddy(P));
return normalize(n.z<0. ? -n : n);
"""
EMBERS = 'return float3(.32,.049,.005)*Chart.w*(.32+.68*Chart.y);'

# Use the same damp front for emitting gas. Back-project along the wind,
# sampling the local road height again at the foot of the wind-displaced ray.
BURN = 'float Fire = Heat;\n'+OPEN_RAY+ADDRESS+"""
float heightM = 1.6+SpanCm*.01;
float3 box = float3(9.,9.,heightM);
float path = length(span*box);
float lod = smoothstep(6000.,15500.,RearDepth);
int steps = (int)clamp(ceil(path*lerp(13.,7.5,lod)),6.,lerp(43.,26.,lod));
float ds = path/steps;
float2 lean = float2(LeanX,LeanY);
float t = frac(Cycle)*64.;
float a0 = floor(t), a1 = fmod(a0+1.,64.);
float3 first = float3(fmod(a0,4.),fmod(floor(a0*.25),4.),floor(a0/16.));
float3 next = float3(fmod(a1,4.),fmod(floor(a1*.25),4.),floor(a1/16.));
float through = 1.;
float3 radiance = 0.;
[loop]
for (int i=0;i<steps;++i) {
    float3 v = (startRay-span*((i+.5)/steps)-.5)*box;
    float z = v.z+.74;
    float2 coord = clamp(56.+16.*v.xy,0.,112.);
    float ground = (Bed.SampleLevel(BedSampler,(tile+coord)/1024.,0.).a-.5)*SpanCm*.01;
    float2 foot = v.xy-lean*max(0.,z-ground);
    coord = clamp(56.+16.*foot,0.,112.);
    float4 m = Bed.SampleLevel(BedSampler,(tile+coord)/1024.,0.);
    if(m.r<=.55) continue;
    float altitude = z-(m.a-.5)*SpanCm*.01;
    if(altitude<0.) continue;
""" + WET + """
    if(burning<=0.) continue;
    float fuel = .27+.73*film.y;
    float up = altitude/(1.35*sqrt(fuel*burning));
    if(up>=1.) continue;
    // Fold a slice of the animated hull gas along the irregular fuel bed.
    float2 wave = foot*float2(3.1,3.7)+float2(9.8,16.3)*Phase;
    float2 xy = .5+.184*sin(wave+.85*sin(wave.yx+up*1.7))+.061*sin(wave*3.7-up*4.);
    float3 uvw = float3(xy,.065+.92*up);
    float4 f0 = Field.SampleLevel(FieldSampler,(first+uvw)*.25,0.);
    float4 f1 = Field.SampleLevel(FieldSampler,(next+uvw)*.25,0.);
    float4 gas = lerp(f0*f0,f1*f1,frac(t));
    float alpha = 1.-exp(-ds*gas.a*16.*burning*fuel);
    float2 ember = gas.rg/max(.0001,gas.a);
    float3 light = float3(.014,.009,.006)+ember.r*float3(2.1,.24,.008)+ember.g*float3(2.7,1.8,.27);
    radiance += through*alpha*light;
    through *= 1.-alpha;
    if(through<.005) break;
}
return float4(radiance/max(1.e-6,1.-through),1.-through);
"""
