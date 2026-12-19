"""One front-to-back integration through the fire and its windblown column."""
from hearth_shader import OPEN_RAY
from hull_fire import DROP, HEIGHT, NAME, SIZE, WIDTH

# OPEN_RAY clips the whole instance at opaque scene depth. The last smoke
# continues to move with Heat at zero. Both signals at zero are free to cull.
START = 'float Fire = max(Heat,Oil);\n' + OPEN_RAY + f"""
const float width = {WIDTH};
const float height = {HEIGHT};
const float3 grid = float3{SIZE};
const float base = {DROP};
"""

PREPARE = """
float2 lean = float2(LeanX, LeanY);
float3 box = float3(width+abs(lean)*height,height);
// p0, travel are in the unsheared field. Measure distances for absorption
// along the physical view ray before undoing wind displacement.
float3 p0 = (startRay-float3(.5,.5,0.))*box;
p0.xy += lean*(height*.5-p0.z);
float3 travel = span*box;
float lengthM = max(1.e-6,length(travel));
travel.xy -= lean*travel.z;
float3 ray = travel/lengthM;
float3 invRay = (step(0.,ray)*2.-1.)/max(abs(ray),1.e-7);
float load = saturate(Heat);
float rise = lerp(.42,1.,sqrt(load));
float3 extent = grid*float3(.068,.068,.085*rise);
float cap = load>0. ? extent.z : 0.;
// Spend fine steps only on rays that actually intersect the flame box.
float3 nearGas = (p0-float3(-.5*extent.xy,0.))*invRay;
float3 farGas = (p0-float3(.5*extent.xy,cap))*invRay;
float3 enterGas = min(nearGas,farGas), leaveGas = max(nearGas,farGas);
float firstGas = max(0.,max(enterGas.x,max(enterGas.y,enterGas.z)));
float lastGas = min(lengthM,min(leaveGas.x,min(leaveGas.y,leaveGas.z)));
if (lastGas<=firstGas) cap = 0.;
float limit = max(Bottom,base+.9*rise);
float sky = saturate(Sky);
float2 sun = float2(SunX,SunY);
float lod = smoothstep(6500.,15500.,RearDepth);
float2 phase = frac(float2(Cycle,Drift))*64.;
float2 pair = float2(floor(phase.x),fmod(floor(phase.x)+1.,64.));
float2 next = float2(floor(phase.y),fmod(floor(phase.y)+1.,64.));
float3 frameA = float3(fmod(pair.x,4.),fmod(floor(pair.x*.25),4.),floor(pair.x/16.));
float3 frameB = float3(fmod(pair.y,4.),fmod(floor(pair.y*.25),4.),floor(pair.y/16.));
float3 frameC = float3(fmod(next.x,4.),fmod(floor(next.x*.25),4.),floor(next.x/16.));
float3 frameD = float3(fmod(next.y,4.),fmod(floor(next.y*.25),4.),floor(next.y/16.));
float3 light = 0.;
float through = 1.;
// Integrate two disjoint height ranges in view order. The dense foot
// uses shorter steps. In the overlap combine the two extinction rates.
[unroll] for (int part=0;part<2;part++) {
    bool low = (part==0)==(ray.z<0.);
"""

BOUNDS = """    float floorZ = low ? 0. : max(cap,limit);
    float roofZ = low ? cap : min(Top,height);
    if (roofZ<=floorZ || through<.005 || (!low && (Oil<=0. || Top<=Bottom))) continue;
    float2 bounds = low && Oil<=0. ? extent.xy : float2(width,width);
"""

INTERSECT = """    float3 a = (p0-float3(-.5*bounds,floorZ))*invRay;
    float3 b = (p0-float3(.5*bounds,roofZ))*invRay;
    float3 loM = min(a,b), hiM = max(a,b);
    float first = max(0.,max(loM.x,max(loM.y,loM.z)));
    float last = min(lengthM,min(hiM.x,min(hiM.y,hiM.z)));
    if(last<=first) continue;
"""

SAMPLES = """    float samples = low ? lerp(8.,4.5,lod) : lerp(2.5,1.65,lod);
"""

def gas(foot="", roll="", scatter=""):
    """Optional changes to sampling and lighting shared across the handover."""
    return """    float strideM = 1./(samples*max(.8,length(ray)));
    // Keep the sampling lattice attached to the sheet when an opaque
    // obstacle clips the back of the ray. Only trim the two end steps.
    float centreM = dot(p0-float3(0.,0.,low ? .5*cap : .5*height),ray)/max(.01,dot(ray,ray));
    float startM = first-strideM*frac((first-centreM)/strideM);
    int steps = (int)ceil((last-startM)/strideM);
    [loop] for(int i=0;i<steps;++i) {
        float edge = startM+i*strideM;
        float beginM = max(first,edge);
        float ds = max(0.,min(last,edge+strideM)-beginM);
        float3 pos = p0-ray*(beginM+.5*ds);
        float sigma = 0.;
        float3 emission = 0.;
        if (low) {
            float up = pos.z/extent.z;
            float aperture = lerp(.44,1.,smoothstep(.015,.33,up))*lerp(.72,1.,load);
""" + foot + """            float3 uv = float3(pos.xy/(extent.xy*aperture)+.5,up);
            if (all(uv>0.) && all(uv<1.)) {
                uv = clamp(uv,.5/grid,1.-.5/grid);
                float4 f = Field.SampleLevel(FieldSampler,(frameA+uv)*.25,0);
                float4 g = Field.SampleLevel(FieldSampler,(frameB+uv)*.25,0);
                float4 gas = lerp(f*f,g*g,frac(phase.x));
                float3 mix = saturate(gas.rgb/max(.0001,gas.a));
                float3 ash = float3(.009,.007,.006)+mix.b*float3(.115,.104,.097)*sky;
                float3 heat = mix.r*float3(2.55,.215,.013)+mix.g*float3(2.8,2.35,.54);
                sigma = gas.a*10.5*load;
                emission = sigma*(ash+heat*lerp(.21,1.,load));
            }
        }
        if (Oil>0. && pos.z>limit && pos.z<Top) {
            float3 uv = float3(pos.xy/width+.5,pos.z/height);
""" + roll + """            float3 pad = .5/float3(48.,48.,64.);
            uv = clamp(uv,pad,1.-pad);
            float4 f = Fallout.SampleLevel(FalloutSampler,(frameC+uv)*.25,0);
            float4 g = Fallout.SampleLevel(FalloutSampler,(frameD+uv)*.25,0);
            float4 soot = lerp(f,g,frac(phase.y));
            float ends = smoothstep(limit,limit+.95,pos.z)*saturate((Top-pos.z)/1.2);
            float density = 2.65*soot.a*soot.a*ends*saturate(Oil);
            float lit = saturate(soot.r+.46*dot(sun,2.*soot.gb-1.));
            float3 haze = float3(.076,.069,.063)*(.12+1.3*lit)*sky;
            float3 warm = float3(.39,.062,.007)*load*exp2(-pos.z*1.35)*(1.25-lit);
""" + scatter + """            emission += density*(haze+warm);
            sigma += density;
        }
"""

def compose(gain=""):
    return """        float opacity = 1.-exp2(-sigma*ds);
        light += through*opacity*emission/max(.0001,sigma);
        through *= 1.-opacity;
        if (through < .005) break;
    }
}
return float4(light""" + gain + """/max(.0001,1.-through),1.-through);
"""


GAS = gas()
COMPOSE = compose()
MARCH = PREPARE+BOUNDS+INTERSECT+SAMPLES+GAS+COMPOSE
SHADERS = {NAME: START+MARCH}
