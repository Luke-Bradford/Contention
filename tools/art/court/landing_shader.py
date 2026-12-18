"""World-aligned fragment flight, skipping and rest. Shared crater UV chart."""
from rim_shader import CHART, SLOTS as RIM_SLOTS

SLOTS = ('AgeS', 'Seed', 'YawX', 'YawY', 'SpanCm', 'LaunchZ', 'RimZ', *RIM_SLOTS)
GROUND = 'LandingGround'
SKIN = 'LandingRelief'
REST = 3.5

# The three samples follow the actual diagonal of each draw cell.
# Pin the centre of the rigid base to the triangle. Face tilt and roll
# are applied to the whole piece, never to each corner independently.
MOVE = """
struct LandingPatch
{
    float2 offset;
    float span;
    float origin;
    float diameter;
    float rangeCm;
    float2 impact;
    float2 axis;
    float cut;
    float stretch;

    float4 chart(float2 pos)
    {
        float Diameter = diameter;
        float3 LocalCm = float3(pos*25.,0.);
        float HitX = impact.x, HitY = impact.y;
        float AxisX = axis.x, AxisY = axis.y;
        float Stretch = stretch, Cut = cut, Damp = 0.;
""" + CHART + """
    }

    float readZ(float2 node, bool onRim, float2 uv, Texture2D fieldTex, SamplerState fieldState,
                Texture2D reliefTex, SamplerState reliefState)
    {
        float2 addr = node+34.;
        if (onRim)
        {
            float index = (node.y+14.)*29.+node.x+14.;
            addr = float2(fmod(index,80.),69.+floor(index/80.));
        }
        float2 st = (offset+addr+.5)/float2(2560.,5120.);
        float h = fieldTex.SampleLevel(fieldState,st,0.).r-.5;
        if (!onRim) return span*h;
        float lip = reliefTex.SampleLevel(reliefState,uv,4.).b;
        return origin+rangeCm*h+.50+rangeCm/510.+.09*diameter*lip;
    }

    // xyz = (support Z, dZ/dX, dZ/dY), all in world axes.
    float3 support(float2 xy, Texture2D fieldTex, SamplerState fieldState,
                   Texture2D reliefTex, SamplerState reliefState)
    {
        float unit = diameter>250. ? 25. : 12.5;
        bool onRim = diameter>0. && all(abs(xy)<13.99*unit);
        float2 A, B, C, uvA=0., uvB=0., uvC=0.;
        float2 f;
        float side;
        [unroll] for (int passIndex=0;passIndex<2;++passIndex)
        {
            if (!onRim) unit = 25.;
            float2 q = clamp(xy/unit,-33.99,33.99);
            f = frac(q);
            side = f.x+f.y<=1. ? 1. : -1.;
            A = floor(q);
            if (side<0.) { A += 1.; f = 1.-f; }
            B = A+float2(side,0.);
            C = A+float2(0.,side);
            if (!onRim) break;
            uvA = chart(A).xy;
            uvB = chart(B).xy;
            uvC = chart(C).xy;
            float2 uv = uvA+(uvB-uvA)*f.x+(uvC-uvA)*f.y;
            if (reliefTex.SampleLevel(reliefState,uv,1.).a>=.43) break;
            onRim = false;
        }
        float z = readZ(A,onRim,uvA,fieldTex,fieldState,reliefTex,reliefState);
        float dx = readZ(B,onRim,uvB,fieldTex,fieldState,reliefTex,reliefState)-z;
        float dy = readZ(C,onRim,uvC,fieldTex,fieldState,reliefTex,reliefState)-z;
        return float3(z+dx*f.x+dy*f.y,float2(dx,dy)*(side/unit));
    }
};
float dt = AgeS-Flight.x;
if (dt<=0.) return -LocalCm;
LandingPatch patch;
patch.offset = 80.*float2(fmod(Slot,32.),floor(Slot/32.));
if (LandingGround.SampleLevel(LandingGroundSampler,(patch.offset+79.5)/float2(2560.,5120.),0.).r<.5)
    return -LocalCm;
patch.span = SpanCm;
patch.origin = RimZ;
patch.diameter = Diameter;
patch.rangeCm = RangeCm;
patch.impact = float2(HitX,HitY);
patch.axis = float2(AxisX,AxisY);
patch.cut = Cut;
patch.stretch = Stretch;
float2 land = (Landing-.5)*1600.;
float3 v = LocalCm-float3(land,0.);
float2 axis = land/max(.001,length(land));
float along = dot(v.xy,axis);
float lateral = dot(v.xy,float2(-axis.y,axis.x));
float2 bearing = float2(YawX,YawY);
float2 right = float2(-YawY,YawX);
// Hash the actual imported UV pivot and the persistent event seed.
// Each chip gets its own reach and bearing, even if the salvo shares a yaw.
uint2 id = (uint2)floor(Landing*8192.+.5);
uint value = (id.x | (id.y<<14)) ^ ((uint)(Seed*65536.)*0x9e3779b9u);
value ^= value>>16;
value *= 0x7feb352du;
value ^= value>>15;
value *= 0x846ca68bu;
value ^= value>>16;
float reach = length(land);
reach += min(.17*reach,800.-reach)*((value & 65535u)/32767.5-1.);
float sweep = ((value>>16)/32767.5-1.)*.19;
float2 dir = normalize(axis+sweep*float2(-axis.y,axis.x));
axis = bearing*dir.x+right*dir.y;
float2 across = float2(-axis.y,axis.x);
land = axis*reach;
float2 centre = patch.impact+land;
float3 endBed = patch.support(centre,LandingGround,LandingGroundSampler,LandingRelief,LandingReliefSampler);
float3 contact = endBed;
float roll = 0., tilt = 1., size = 1.;
[branch] if (AgeS<""" + str(REST) + """)
{
    float spin = frac(dot(Landing,float2(117.63,43.17))+Seed);
    float3 firstBed = patch.support(patch.impact+land*.954,LandingGround,LandingGroundSampler,
                                   LandingRelief,LandingReliefSampler);
    // Adjust flight time for different take-off and first-contact elevations.
    float nominal = max(.01,Flight.y*2.5)*lerp(.94,1.04,spin);
    float delta = firstBed.x-LaunchZ;
    float halfT = .5*nominal;
    float travel = halfT+sqrt(max(0.,halfT*halfT-delta/490.5));
    travel = clamp(max(travel,sqrt(abs(delta)/490.5)+.06),.12,2.75);
    float bounce = min(.58,max(.095+.08*spin,sqrt(abs(endBed.x-firstBed.x)/490.5)+.02));
    [branch] if (dt<travel+bounce)
    {
        float t = saturate(dt/travel);
        float u = saturate((dt-travel)/bounce);
        float phase = saturate((t-.12)/.76);
        roll = travel>.5 ? (1.-phase)*(1.+floor(3.*spin))*6.283185 : 0.;
        float drift = (1.-exp(-3.71*t))/(1.-exp(-3.71));
        centre = patch.impact+lerp(axis*32.,land*.954,drift)+land*.046*(2.-u)*u;
        centre += across*(spin-.5)*82.*t*(1.-t);
        contact = patch.support(centre,LandingGround,LandingGroundSampler,LandingRelief,LandingReliefSampler);
        float z = dt<travel ? lerp(LaunchZ,firstBed.x,t)+490.5*dt*(travel-dt)
                            : lerp(firstBed.x,endBed.x,u)+490.5*bounce*bounce*u*(1.-u);
        tilt = 1.-smoothstep(.15,9.,z-contact.x);
        contact.x = max(z,contact.x);
        size = saturate(dt*90.);
    }
}
float sn, cs;
sincos(roll,sn,cs);
float3 rotated = float3(axis*(along*cs-v.z*sn)+across*lateral,along*sn+v.z*cs)*size;
float2 slope = contact.yz*tilt;
float3 up = normalize(float3(-slope,1.));
float3 east = normalize(float3(1.,0.,slope.x));
float3 target = float3(centre,contact.x)+rotated.x*east+rotated.y*cross(up,east)+rotated.z*up;
return target-LocalCm;
"""
