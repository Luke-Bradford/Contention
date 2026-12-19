"""Integrate ignition, deck flame and column in one scene-depth-clipped ray."""
from brew import FRAMES, NAME, SIDE
from hull_shader import START, PREPARE, INTERSECT, GAS, COMPOSE

BASIS = f"""
const float burstLast = {FRAMES-1}.;
const float burstPad = .5/{SIDE}.;
float slice = clamp(BurstFrame,0.,burstLast);
float2 ids = min(burstLast,floor(slice)+float2(0.,1.));
float3 tile0 = float3(fmod(ids.x,4.),fmod(floor(ids.x*.25),4.),floor(ids.x/16.));
float3 tile1 = float3(fmod(ids.y,4.),fmod(floor(ids.y*.25),4.),floor(ids.y/16.));
float sn,cs;
sincos(BurstAngle,sn,cs);
float breadth = abs(BurstScale);
bool ignited = breadth>0. && slice<burstLast;
float radius = width*max(.01,breadth);
float depth = width*lerp(.55,1.,saturate(breadth));
"""

BOUNDS = """
    float baseZ = ignited ? cap : max(cap,limit);
    float floorZ = low ? 0. : baseZ;
    float roofZ = low ? cap : min(height,max(Top,ignited ? depth : 0.));
    if (roofZ<=floorZ || through<.005 || (!low && !ignited && (Oil<=0. || Top<=Bottom))) continue;
    float2 bounds = low && !ignited && Oil<=0. ? extent.xy : float2(width,width);
"""

SAMPLES = """
    float samples = low ? lerp(8.,4.5,lod) : lerp(2.5,1.65,lod);
    if (ignited && !low && floorZ<depth)
        samples += lerp(3.6,1.4,lod)*(1.-smoothstep(31.,46.,slice));
"""

IGNITE = """
        if (ignited && pos.z<depth && dot(pos.xy,pos.xy)<.25*radius*radius) {
            float2 v = float2(dot(pos.xy,float2(cs,sn)),dot(pos.xy,float2(-sn,cs))*sign(BurstScale));
            float3 uv = clamp(float3(v/radius+.5,pos.z/depth),burstPad,1.-burstPad);
            float4 a0 = Ignition.SampleLevel(IgnitionSampler,(tile0+uv)/float3(4.,4.,3.),0);
            float4 a1 = Ignition.SampleLevel(IgnitionSampler,(tile1+uv)/float3(4.,4.,3.),0);
            float4 cloud = lerp(a0*a0,a1*a1,frac(slice));
            float3 hue = saturate(cloud.rgb/max(.0001,cloud.a));
            float3 red = hue.r*float3(5.5,.59,.039);
            float3 core = hue.g*float3(4.5,4.75,1.36);
            float3 soot = float3(.009,.007,.006)+hue.b*sky*float3(.085,.073,.062);
            float absorption = cloud.a*4.4;
            sigma += absorption;
            emission += absorption*(red+core+soot);
        }
"""

SHADERS = {NAME: START+BASIS+PREPARE+BOUNDS+INTERSECT+SAMPLES+GAS+IGNITE+COMPOSE}
