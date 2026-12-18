"""Instance inputs in UE axes. Time comes from the confirmed hit, never the camera."""
from math import isfinite

CUES = ('road', 'verge')
AGES = (*range(32), *range(33, 64, 2))
DIMS = {cue: (512, 512, 48) for cue in CUES}
SECONDS = 63/24
PARAMS = ('AgeS', 'Seed', 'Amount', 'BedAmount', 'Light', 'SunX', 'SunY', 'DriftX', 'DriftY', 'Busy')
BOX = (16., 16., 7.6)
CENTRE = 3.6


def data(age, seed, amount=1., bed=1., light=1., sun=(.6, -.8), drift=(0., 0.), busy=0.):
    """Use a tangent frame at the contact. Keep the first two floats on the fragment instance."""
    sx, sy = sun
    dx, dy = drift
    floats = (age, seed, amount, bed, light, sx, sy, dx, dy, busy)
    if (not all(isfinite(v) for v in floats) or not 0 <= seed < 1 or not 0 <= amount <= 1
            or (busy != 0. and busy != 1.) or not 0 <= bed <= 1 or light < 0 or sx*sx+sy*sy > 1.001 or dx*dx+dy*dy > 4):
        raise ValueError('Invalid surface burst data')
    return floats


# A back-face ray through an instanced unit cube. Clamp the march to the opaque surface.
# Cover the receiver only within a thin slice of the contact tangent plane.
DUST = """
if (Side>0. || RearDepth<=0. || AgeS<=0.) return float4(0,0,0,0);
float3 p = LocalCm*.01+.5;
float3 r = (LocalEyeCm-LocalCm)*.01;
float3 inv = (step(0,r)*2.-1.)/max(abs(r),1e-7);
float3 hi = max(-p*inv,(1.-p)*inv);
float nearT = min(1.,min(hi.x,min(hi.y,hi.z)));
float surfaceT = 1.-OpaqueDepth/RearDepth;
float farT = max(0.,surfaceT);
if (nearT<=farT) return float4(0,0,0,0);
float frame = min(63.,AgeS*24.);
float3 deposit = 0.;
float cover = 0.;
float3 hit = p+r*surfaceT;
float gap = abs(hit.z*7.6-.2);
[branch] if (BedAmount>0. && surfaceT>=0. && gap<.16) {
    float2 groundUV = float2(hit.x,1.-hit.y);
    float3 a = Texture2DSampleLevel(Fallout,FalloutSampler,groundUV,0).rgb;
    float scuff = a.r*smoothstep(0.,8.,frame);
    float pits = a.b*smoothstep(2.,30.,frame);
    float settle = a.g*smoothstep(0.,20.,frame);
    float raw = saturate(.53*scuff+.56*pits+.23*settle);
    cover = raw*BedAmount*(1.-smoothstep(.06,.16,gap));
    deposit = pigment*(.24+.58*settle)*(1.-.63*pits);
}
float remain=1., lit=0.;
[branch] if (frame<63. && Amount>0.) {
    // Early response at 24 Hz. After frame 31, retain only odd frames.
    float key = min(frame,31.)+.5*max(0.,frame-31.);
    float2 f = floor(key)+float2(0.,1.);
    float2 x=fmod(f,4.), y=fmod(floor(f*.25),4.), z=floor(f/16.);
    float3 A=float3(x.x,y.x,z.x), B=float3(x.y,y.y,z.y);
    // Crop empty headroom during the first, fastest expansion.
    float upper = lerp(ceiling,1.,smoothstep(2.,39.,frame));
    if (r.z>1e-6) {
        nearT = min(nearT,(upper-p.z)/r.z);
        farT = max(farT,(.2/7.6-p.z)/r.z);
    }
    float3 extent = r*max(0.,nearT-farT);
    float lengthM = length(extent*float3(16.,16.,7.6));
    float farView = smoothstep(6800.,16800.,RearDepth);
    float quality = Busy>.5 ? .55 : 1.;
    int count = (int)clamp(ceil(lengthM*quality*lerp(3.3,2.2,farView)),4.,ceil(quality*lerp(21.,13.,farView)));
    float ds = lengthM/count;
    float3 delta = extent/count;
    float3 q = p+r*nearT-.5*delta;
    float3 pad = .5/float3(128.,128.,16.);
    float2 wind = float2(DriftX,DriftY)*smoothstep(.08,2.6,AgeS)/16.;
    float2 sun = float2(SunX,SunY);
    [loop] for (int i=0;i<count;i++) {
        float3 uvw = q;
        q -= delta;
        uvw.z=(uvw.z*7.6-.2)/7.2;
        float2 offset = uvw.xy-.5;
        uvw.xy -= wind*smoothstep(0.,.31,uvw.z);
        // Bend the fan with height, keeping its base fixed.
        uvw.xy += float2(-offset.y,offset.x)*(.48*Seed-.24)*uvw.z;
        if (any(uvw<=0.) || any(uvw>=1.)) continue;
        uvw=clamp(uvw,pad,1.-pad);
        float4 m=Field.SampleLevel(FieldSampler,(A+uvw)/float3(4.,4.,3.),0);
        float4 n=Field.SampleLevel(FieldSampler,(B+uvw)/float3(4.,4.,3.),0);
        float extinction=lerp(m.a*m.a,n.a*n.a,frac(key));
        float opacity=1.-exp(-8.888889*extinction*ds*Amount);
        float3 v=lerp(m.rgb,n.rgb,frac(key));
        float shade=saturate(v.r+.44*dot(sun,v.gb*2.-1.));
        lit+=remain*opacity*(.21+1.06*shade);
        remain*=1.-opacity;
        if(remain<.006) break;
    }
}
float alpha=1.-remain*(1.-cover);
return float4((pigment*lit+remain*deposit*cover)*Light/max(alpha,1e-6),alpha);
"""
PIGMENT = {'road': 'float3(.183,.164,.14)', 'verge': 'float3(.156,.093,.048)'}
CEILING = {'road': .49, 'verge': .72}
CODE = {cue: f'float3 pigment = {tone}; float ceiling = {CEILING[cue]};\n'+DUST for cue, tone in PIGMENT.items()}

# The resting vertices are the actual mesh. A displacement of zero is the terminal state.
MOVE = """
float2 land = (Landing-.5)*1600.;
float3 pivot = float3(land,0.);
float3 v = LocalCm-pivot;
float spin = frac(dot(Landing,float2(117.63,43.17))+Seed);
float travel = max(.01,Flight.y*2.5)*lerp(.94,1.04,spin);
float dt = AgeS-Flight.x;
float bounce = .095+.08*spin;
if (dt<=0.) return -LocalCm;
if (dt>=travel+bounce) return float3(0,0,0);
float t = saturate(dt/travel);
float u = saturate((dt-travel)/bounce);
// Short skips cannot clear a full turn. Long flights rotate only once clear of the bed.
float phase = saturate((t-.12)/.76);
float roll = travel>.5 ? (1.-phase)*(1.+floor(3.*spin))*6.283185 : 0.;
float sn, cs;
sincos(roll,sn,cs);
float2 axis = land/max(.001,length(land));
float2 across = float2(-axis.y,axis.x);
float forward = dot(v.xy,axis);
float lift = 490.5*(dt<travel ? dt*(travel-dt) : bounce*bounce*u*(1.-u));
float drift = (1.-exp(-3.71*t))/(1.-exp(-3.71));
float2 centre = lerp(axis*32.,land*.954,drift)+land*.046*(2.-u)*u;
centre += across*(spin-.5)*82.*t*(1.-t);
float3 rotated = float3(axis*(forward*cs-v.z*sn)+across*dot(v.xy,across),forward*sn+v.z*cs);
return float3(centre,lift)+rotated*saturate(dt*90.)-LocalCm;
"""
