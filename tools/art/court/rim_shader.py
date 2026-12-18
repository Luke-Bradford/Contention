"""Shared FInstance data and surface expressions. Render in world cm with zero actor yaw."""
SLOTS = ('Slot', 'Diameter', 'HitX', 'HitY', 'AxisX', 'AxisY', 'Cut', 'RangeCm', 'Damp', 'Stretch')
GRADE = 'RimGround'

# LocalCm is pre-skinned, before the small instance's half scale.
CHART = """
float2 p = LocalCm.xy*(Diameter>250.?1.:.5)-float2(HitX,HitY);
float2 d = float2(dot(p,float2(AxisX,AxisY)),dot(p,float2(-AxisY,AxisX)));
float aspect = max(.9,Stretch);
d *= float2(1./aspect,aspect);
float2 tile = float2(fmod(Cut,2.),floor(Cut*.5));
float2 uv = d/(1.60*max(1.,Diameter))+.5;
return float4((tile+clamp(uv,.011,.989))*.5,Diameter>0.,saturate(Damp));
"""

# Tile address from the static vertex, never from the randomized texture coordinates.
DISPLACE = """
if (Diameter<=0.) return 0.;
float2 tile = float2(fmod(Slot,64.),floor(Slot/64.));
float2 vertex = round(LocalCm.xy/25.)+14.;
float2 uv = (32.*tile+vertex+.5)/float2(2048.,1024.);
float h = Bed.SampleLevel(BedSampler,uv,0.).r;
float lip = Skin.SampleLevel(SkinSampler,Chart.xy,4.).b;
float clearance = .50+RangeCm/510.;
return float3(0.,0.,(h-.5)*RangeCm+clearance+.09*Diameter*lip);
"""

FACE = """
float4 coal = Texture2DSample(Face,FaceSampler,Chart.xy);
float wet = Chart.w;
return float4(coal.rgb*coal.rgb*(1.-.43*wet),lerp(coal.a,max(.29,coal.a-.34),wet));
"""

# Keep the true triangle slope after world-position offset. Reorient
# the detail normal into its tangent frame, including the chart stretch.
NORMAL = """
float3 n = cross(ddx(P),ddy(P));
n = normalize(n.z<0. ? -n : n);
float2 xy = 2.*Texture2DSample(Skin,SkinSampler,Chart.xy).rg-1.;
float f = max(.9,Pose.z);
float2 slope = xy*float2(1./f,f);
float3 local = float3(Pose.x*slope.x-Pose.y*slope.y,Pose.y*slope.x+Pose.x*slope.y,
                      sqrt(max(.015,1.-dot(xy,xy))));
float3 t = normalize(float3(n.z,0.,-n.x));
return normalize(t*local.x+cross(n,t)*local.y+n*local.z);
"""

MASK = """
return Chart.z*Texture2DSample(Skin,SkinSampler,Chart.xy).a;
"""
