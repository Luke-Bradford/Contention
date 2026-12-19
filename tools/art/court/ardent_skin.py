"""Surface response on carrier, basket and individual Ardent side plates."""

SLOTS = ("PaintSeed", "Damage", "HitX", "HitZ", "Heat", "Offset")

# The same part-local position follows the plate into free flight. Vertex tint
# identifies the substrate. Damage is 0 intact, 1 scrape, 2 penetrated.
FINISH = """
float3 p=float3(Rest.y,-Rest.x,Rest.z)*.01;
float2 uv=float2(.81*p.x+.56*p.y, .84*p.z-.25*p.x+.48*p.y);
float2 seed=PaintSeed*float2(.729,.486);
float3 fines=Texture2DSample(Soil, SoilSampler,uv*.76+seed).rgb;
float3 dust=Texture2DSample(Soil, SoilSampler,uv*.287+seed.yx).rgb;
float speckle=clamp(3.16*(fines.r-dust.r),-.46,.46);
float wear=saturate(.42+speckle+.26*sin(15.*p.x+7.*p.z+seed.x));
float h=p.z+Lift;
float metal=1.-smoothstep(.067,.108,Tint.r);
float drip=sin(72.*p.x-31.*p.y+1.4*sin(44.*p.x+15.*p.y)+h*1.19);
float along=p.x+Offset;
float disruption=.75*sin(1.14*along+.76*p.y+3.41*h)+.56*cos(2.4*along-1.37*h+.91*p.y)+speckle;
float3 pigment=lerp(float3(.56,.61,.49),float3(1.17,1.04,.93),smoothstep(-.34,.03,disruption));
float3 coat=Tint*(1.+.35*speckle+.086*drip)*lerp(pigment,1.,.74*metal);
float mud=(1.-smoothstep(.84,1.48,h+.19*speckle+.054*drip))*saturate(.55+.87*speckle);
coat=lerp(coat,dust*float3(.52,.44,.32),mud);
float2 hit=float2(p.x,p.z)-float2(HitX,HitZ)*.01;
hit.x*=Damage<1.5?.45:1.;
float d=length(hit*float2(1.,.87))+.064*speckle+.016*sin(52.*hit.x-73.*hit.y);
float rim=(1.-smoothstep(.07,.127,d))*step(.5,Damage);
float hole=(1.-smoothstep(.045,.08,d))*step(1.5,Damage);
float scorch=(1.-smoothstep(.075,.32,d))*step(1.5,Damage);
float ash=smoothstep(.06,.84,Heat+.55*speckle+.12*(wear-.5))*saturate(Heat*4.);
coat=lerp(coat,float3(.033,.021,.014)*(.5+wear),max(ash,.98*scorch));
coat=lerp(coat,float3(.205,.164,.112)*(.31+wear),rim*(1.-ash*.81)*saturate(.65+speckle));
coat=lerp(coat,float3(.004,.003,.002),hole);
float rough=saturate(.69+.17*wear+.12*ash-.19*mud-.34*rim+.29*hole);
return float4(coat,rough);
"""

# Clip both sides in the plate frame. Hits on the carrier are separate.
OPENING = """
float2 v=float2(Rest.y-HitX,Rest.z-HitZ);
float tear=1.16*sin(.8*v.y-.48*v.x)+.82*cos(.69*v.x+.3*v.y);
return Damage<1.5?1.:step(5.9,length(v*float2(1.,.92))+tear);
"""
