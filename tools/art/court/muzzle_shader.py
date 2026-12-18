"""Custom material expressions for the two #1081 volume flipbooks."""
COMMON = """
// Rear faces start at the far plane of the box. March towards them from the near plane.
// r goes from that rear point to the eye in unit cube space. Depth is view Z.
if (Side>0. || Amount<=0. || RearDepth<=0. || Life<=0. || Life>=1.) return float4(0,0,0,0);
float3 p = LocalCm*.01+.5;
float3 r = (LocalEyeCm-LocalCm)*.01;
float3 inv = (step(0,r)*2.-1.)/max(abs(r),1e-7);
float3 a = -p*inv, b = (1.-p)*inv;
float3 lo = min(a,b), hi = max(a,b);
float nearT = min(1.,min(hi.x,min(hi.y,hi.z)));
float farT = max(saturate(1.-OpaqueDepth/RearDepth),max(lo.x,max(lo.y,lo.z)));
if (nearT<=farT) return float4(0,0,0,0);
float3 extent = r*(nearT-farT);
float3 startRay = p+r*nearT;
float3 pigment = max(0.,float3(PigmentR,PigmentG,PigmentB)*Light);
float2 sun = float2(SunX,SunY);
if (FlipY>.5) sun.y = -sun.y;
"""

DUST = """
float f = sqrt(saturate(Life))*63.;
float3 vox = float3(128.,128.,12.);
bool useBed = Grade8<0.;
float slot = clamp(round(-Grade8)-1.,0.,63.);
float2 tileOrigin = 32.*float2(fmod(slot,8.),floor(slot/8.))+.5;
float4 hpair = round(float4(Grade01,Grade23,Grade45,Grade67));
float4 ha = (fmod(hpair,1024.)-512.)*.02;
float4 hb = (floor(hpair/1024.)-512.)*.02;
float3 row0 = float3(ha.x,hb.x,ha.y);
float3 row1 = float3(hb.y,ha.z,hb.z);
float3 row2 = float3(ha.w,hb.w,(round(Grade8)-512.)*.02);
float3 low = min(min(row0,row1),row2), high = max(max(row0,row1),row2);
float base = useBed ? Grade01 : min(low.x,min(low.y,low.z));
float top = useBed ? Grade23 : max(high.x,max(high.y,high.z));
float3 sizeM = float3(24.,24.,2.25+top-base);
"""

JET = """
float f = saturate(Life)*63.;
float3 vox = float3(64.,32.,32.);
float3 sizeM = float3(12.,6.,6.);
"""

MARCH = """
float2 timePair = min(float2(63.,63.),floor(f)+float2(0.,1.));
float2 x = fmod(timePair,4.), y = fmod(floor(timePair*.25),4.), z = floor(timePair/16.);
float3 tileA = float3(x.x,y.x,z.x), tileB = float3(x.y,y.y,z.y);
float lengthM = length(extent*sizeM);
float farView = smoothstep(7000.,16500.,RearDepth);
int count = (int)clamp(ceil(lengthM*lerp(4.5,2.5,farView)),5.,lerp(24.,14.,farView));
float ds = lengthM/count;
float3 delta = extent/count;
float3 rayPos = startRay-.5*delta;
float3 pad = .5/vox;
float remain=1., lit=0.;
[loop]
for (int i=0;i<count;i++) {
    float3 uvw=rayPos;
"""

GRADE = """
    // Bilinear height in physical shot space. Mirroring the dust never mirrors the terrain.
    float h;
    [branch] if (useBed) {
        float2 uv=(tileOrigin+saturate(rayPos.xy)*31.)/256.;
        h=lerp(base,top,Texture2DSampleLevel(Bed,BedSampler,uv,0).r);
    } else {
        float2 q=saturate(rayPos.xy)*2.;
        float3 row=lerp(lerp(row0,row1,saturate(q.y)),row2,saturate(q.y-1.));
        h=lerp(lerp(row.x,row.y,saturate(q.x)),row.z,saturate(q.x-1.));
    }
    uvw.z=(rayPos.z*sizeM.z+base-h)/2.25;
    // Bend and stretch each release slightly, anchored at the muzzle.
    float2 off=uvw.xy-float2(.375,.5);
    uvw.xy += Shear*float2(.054*off.y+.051*off.x,-.08*off.x-.054*off.y);
"""

TAIL = """
    rayPos-=delta;
    uvw.xy -= float2(DriftX,DriftY)/sizeM.xy;
    if (FlipY>.5) uvw.y=1.-uvw.y;
    if (any(uvw<=0.) || any(uvw>=1.)) continue;
    uvw=clamp(uvw,pad,1.-pad);
    float4 m=Field.SampleLevel(FieldSampler,(tileA+uvw)*.25,0);
    float4 n=Field.SampleLevel(FieldSampler,(tileB+uvw)*.25,0);
    float4 v=lerp(m,n,frac(f));
    float extinction=lerp(m.a*m.a,n.a*n.a,frac(f));
    float opacity=1.-exp(-2.4*extinction*ds*saturate(Amount));
    float shade=saturate(v.r+.42*dot(sun,v.gb*2.-1.));
    lit+=remain*opacity*(.27+1.07*shade);
    remain*=1.-opacity;
    if(remain<.008) break;
}
return float4(pigment*(lit/max(1.-remain,1e-6)),1.-remain);
"""

CODE = {'Lift': COMMON+DUST+MARCH+GRADE+TAIL, 'Jet': COMMON+JET+MARCH+TAIL}
