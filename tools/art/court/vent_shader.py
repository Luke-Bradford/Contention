"""Depth-clipped smoke through six parcels, from the newest to the oldest."""
from hearth_shader import OPEN_RAY
from vent_bake import NAME

# 17 custom floats, as for Lift. Pair adjacent coordinates per axis.
PAIRS = ('X01', 'Y01', 'Z01', 'X23', 'Y23', 'Z23', 'X45', 'Y45', 'Z45')
SLOTS = {NAME: PAIRS+('SizeX', 'SizeY', 'SizeZ', 'Young', 'Old', 'Phase', 'Strength', 'Sky')}

PATH = """
float3 box = float3(SizeX,SizeY,SizeZ);
float3 path[6];
""" + ''.join(f"""
float3 pair{i} = float3({','.join(PAIRS[3*i:3*i+3])});
path[{2*i}] = (fmod(pair{i},2048.)/2047.-.5)*box;
path[{2*i+1}] = (floor(pair{i}/2048.)/2047.-.5)*box;
""" for i in range(3))

MARCH = """
float3 startM = (startRay-.5)*box;
float3 chord = span*box;
float distM = length(chord);
float3 ray = chord/max(distM,1.e-6);
float3 along[5];
float denom[5];
float ageStep = (Old-Young)*.2;
float first = distM, last = 0.;
[unroll] for(int j=0;j<5;j++) {
    float3 edge = path[j+1]-path[j];
    float d2 = dot(edge,edge);
    along[j] = edge;
    denom[j] = rcp(max(d2,1.e-8));
    // Enclose each tapered section in a sphere before marching.
    float radius = .20+.55*(Young+(j+1)*ageStep)+.5*sqrt(d2);
    float3 v = startM-(path[j]+edge*.5);
    float t = dot(v,ray);
    float h2 = radius*radius-dot(v,v)+t*t;
    if(h2>0.) {
        first=min(first,t-sqrt(h2));
        last=max(last,t+sqrt(h2));
    }
}
first=max(0.,first);
last=min(last,distM);
if(last<=first) return float4(0,0,0,0);
float stride = lerp(.069,.119,smoothstep(6200.,16000.,RearDepth));
int steps = min(48,(int)ceil((last-first)/stride));
float ds = (last-first)/max(1,steps);
float through = 1.;
float3 light = 0.;
[loop] for(int i=0;i<steps;i++) {
    float3 pM = startM-ray*(first+(i+.5)*ds);
    float metric = 1.;
    float3 q = 0.;
    float age = 0.;
    float ventSpeed = 0.;
    [unroll] for(int k=0;k<5;k++) {
        float3 offset = pM-path[k];
        float f = saturate(dot(offset,along[k])*denom[k]);
        float seconds = Young+(k+f)*ageStep;
        float radiusM = .20+.55*seconds;
        float3 d = (offset-f*along[k])/radiusM;
        float d2 = dot(d,d);
        if(d2<metric) {
            metric = d2;
            q = d;
            age = seconds;
            ventSpeed = length(along[k])/max(.001,ageStep);
        }
    }
    if(metric>=1.) continue;
    // Advect fine structure with emission time. Two periodic samples
    // roll the outer filaments without changing the contact point.
    float born = Phase-age;
    float3 uv = q*.23 + born*float3(.17,.11,-.38)+age*float3(.04,-.07,.13);
    float3 curl = Field.SampleLevel(FieldSampler,frac(uv),0.).rgb*2.-1.;
    float4 tex = Field.SampleLevel(FieldSampler,frac(uv*1.83+.07*curl),0.);
    float3 displaced = q+(.15+.17*saturate(age))*curl+.09*(tex.rgb*2.-1.);
    float density = 1.-smoothstep(.12,.84,length(displaced)+.37*(.5-tex.a));
    density *= 1.-smoothstep(.53,1.,metric);
    float life = 1.-smoothstep(.22,1.5,age);
    float dilution = rsqrt(max(1.,ventSpeed*.27));
    float sigma = Strength*6.1*density*life*dilution/(1.+age*2.8);
    float lit = saturate(.47+.38*q.z+.29*curl.z+.35*(tex.a-.5));
    float3 colour = float3(.108,.099,.087)*(.18+1.45*lit)*(.35+.65*saturate(age*1.9))*Sky;
    float opacity = 1.-exp2(-sigma*ds);
    light += through*opacity*colour;
    through *= 1.-opacity;
    if(through<.006) break;
}
return float4(light/max(.0001,1.-through),1.-through);
"""
SHADERS = {NAME: 'float Fire = Strength;\n'+OPEN_RAY+PATH+MARCH}
