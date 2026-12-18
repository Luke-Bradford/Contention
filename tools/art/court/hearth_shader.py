"""HLSL for the two #1035 opening materials. Wall coordinates are local UE centimetres."""

OPEN_RAY = """
// Only the back face runs. Parameter t is the fraction of the ray from that face to the eye.
// Instance coordinates include arbitrary yaw and non-uniform scale from the room's placement.
if (Side > 0 || Fire <= 0 || RearDepth <= 0) return float4(0,0,0,0);
float3 p = LocalCm*.01+.5;
float3 r = (LocalEyeCm-LocalCm)*.01;
float3 inv = (step(0,r)*2.-1.)/max(abs(r),1e-7);
float3 a = -p*inv, b = (1.-p)*inv;
float3 hi = max(a,b), lo = min(a,b);
float nearT = min(1.,min(hi.x,min(hi.y,hi.z)));
float farT = max(saturate(1.-OpaqueDepth/RearDepth),max(lo.x,max(lo.y,lo.z)));
if (nearT <= farT) return float4(0,0,0,0);
float3 startRay = p+r*nearT;
float3 span = r*(nearT-farT);
"""

# The two receivers use the same deposit curve. Accumulate optical
# depth per opening. The head stains first, the cooler tip follows.
DEPOSIT = """
float lag = .23*m.b;
float wet = saturate((age-lag)/(1.-lag));
float ink = saturate((m.r-.015)*1.02)*wet;
"""

PANEL_RAY = """
// Procedural walls have a solid panel. Only draw the +Y face. Integrate into the room
// from that face. A ray entering the pane obliquely runs out of room on the far jamb.
if (LocalCm.y < 49.99 || LocalEyeCm.y <= 50. || WidthRatio <= 0. || HeightRatio <= 0.)
    return float4(0,0,0,0);
float2 q = float2(LocalCm.x*.01/WidthRatio, (.5+LocalCm.z*.01)/HeightRatio-.5);
float2 uv = (float2(TemplateX,TemplateTop) + float2(q.x*1.02,(q.y-.5)*1.15)
             + float2(.25,.45))/float2(4.5,9.4);
float2 dx = ddx(128.*uv), dy = ddy(128.*uv);
float mip = clamp(.5*log2(max(1.,max(dot(dx,dx),dot(dy,dy)))),0.,3.);
if (max(abs(q.x),abs(q.y)) > .5) {
    float pad = .501*exp2(ceil(mip))/128.;
    float2 tile = float2(fmod(floor(MarkTile),16.),floor(MarkTile/16.));
    float3 m = Texture2DSampleLevel(Streak,StreakSampler,(tile+clamp(uv,pad,1.-pad))/16.,mip).rgb;
    float border = smoothstep(0.,.06,.5-max(abs(LocalCm.x),abs(LocalCm.z))*.01);
    float age = saturate(Coat);
""" + DEPOSIT + """
    ink = .975*(1.-exp2(-4.6*ink));
    float warmth = saturate(Heat)*m.g*.46;
    float alpha = max(ink,warmth);
    float3 lit = ink*float3(.005,.004,.003)+warmth*float3(.39,.067,.009);
    return float4(lit/max(alpha,.001),border*alpha);
}
if (Fire <= 0.) return float4(0,0,0,0);
float3 room = float3(1./(WidthRatio*1.536), 1., 1.12/(HeightRatio*1.536));
float3 startRay = float3(.5+q.x/1.536,1.,.5+q.y*1.12/1.536);
float3 r = (LocalCm-LocalEyeCm)*.01*room;
float3 inv = (step(0,r)*2.-1.)/max(abs(r),1e-7);
float3 hi = max(-startRay*inv,(1.-startRay)*inv);
// MARCH subtracts each delta. Step into the box starting at the pane.
float3 span = -r*max(0.,min(hi.x,min(hi.y,hi.z)));
"""

MARCH = """
float f = frac(Cycle)*64.;
float2 times = float2(floor(f),fmod(floor(f)+1.,64.));
float2 x = fmod(times,4.), y = fmod(floor(times*.25),4.), z = floor(times/16.);
float3 tile1 = float3(x.x,y.x,z.x), tile2 = float3(x.y,y.y,z.y);
int n = (int)lerp(20.,10.,smoothstep(6500.,16000.,RearDepth));
float ds = length(span*float3(1.536,1.024,1.536))/n;
float3 delta = span/n;
float3 uvw = startRay - .5*delta;
float3 rgb = 0;
float remain = 1.;
[loop]
for(int i=0;i<n;i++) {
    float3 pad = .5/float3(48.,32.,48.);
    float3 uv = clamp(uvw,pad,1.-pad);
    uv.x = MirrorFire>.5 ? 1.-uv.x : uv.x;
    float4 u = Field.SampleLevel(FieldSampler,(tile1+uv)*.25,0);
    float4 v = Field.SampleLevel(FieldSampler,(tile2+uv)*.25,0);
    float4 g = lerp(u*u,v*v,frac(f));
    float k = saturate(Fire);
    float absorb = 1.-exp2(-9.*g.a*ds*k);
    float3 energy = g.r*float3(4.6,.48,.021) + g.g*float3(4.1,2.9,.42);
    rgb += remain*ds*k*energy;
    remain *= 1.-absorb;
    uvw -= delta;
}
return float4(rgb/max(.001,1.-remain),1.-remain);
"""

FLAME = OPEN_RAY + MARCH
PANE = PANEL_RAY + MARCH

WALL = """
// Masks have individual, padded tiles. Explicit LOD keeps the entire footprint in one tile.
float2 uv = (LocalCm.xz*.01+float2(.25,.45))/float2(4.5,9.4);
float2 dx = ddx(uv*128.), dy = ddy(uv*128.);
float mip = min(3.,.5*log2(max(1.,max(dot(dx,dx),dot(dy,dy)))));
float inset = .501*exp2(ceil(mip))/128.;
uv = clamp(uv,inset,1.-inset);
float soot = 0., warmth = 0.;
float coats[5] = {Coat0,Coat1,Coat2,Coat3,Coat4};
float lights[5] = {Heat0,Heat1,Heat2,Heat3,Heat4};
[unroll]
for (int i=0;i<5;i++) {
    if(i < WindowCount && FirstTile >= 1. && FirstTile+i <= 255.) {
        float idx = floor(FirstTile)+i;
        float2 tile = float2(fmod(idx,16.),floor(idx/16.));
        float3 m = Texture2DSampleLevel(Streak,StreakSampler,(tile+uv)/16.,mip).rgb;
        float age = saturate(coats[i]);
""" + DEPOSIT + """
        soot = max(soot,ink);
        warmth += saturate(lights[i])*m.g;
    }
}
// Restrict the long trail to the street side. Light still reaches into the reveal.
float outside = smoothstep(-32.,-5.,LocalCm.y);
float coverage = 1.-exp2(-4.6*soot*outside);
float3 colour = lerp(Original,min(Original,float3(.006,.0045,.0035)),coverage);
return float4(colour*Shade,saturate(warmth)*lerp(1.,.42,outside));
"""
