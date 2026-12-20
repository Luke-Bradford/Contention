"""Pannier. Per-instance Render data is seed, damage, x, z, heat, y (turret cm)."""

# Use two frequencies of the same local soil as the existing Ardent set.
GRAIN = """
float3 p = float3(Rest.y, -Rest.x, Rest.z)*.01;
float2 uv = float2(.81*p.x+.56*p.y, .84*p.z-.25*p.x+.48*p.y);
float2 seed = PaintSeed*float2(.729,.486);
float3 fines = Texture2DSample(Soil, SoilSampler,uv*.76+seed).rgb;
float3 dust = Texture2DSample(Soil, SoilSampler,uv*.287+seed.yx).rgb;
float grit = clamp(3.16*(fines.r-dust.r),-.46,.46);
float ash = saturate(Heat*(1.28+.8*grit));
"""

CAGE = GRAIN + """
float glass = step(Tint.r*2., Tint.b);
float trim = smoothstep(.21,.26,Tint.r);
float paint = smoothstep(.064,.1,Tint.r)*(1.-trim);
float breakup = smoothstep(-.08,.25,sin(3.7*p.y+2.56*p.x+1.57*p.z)+.67*grit);
float3 base = Tint*lerp(float3(1.05,1.08,1.02),float3(.48,.64,.58),paint*breakup);
float seams = smoothstep(.71,1.02,p.z);
float3 coat = base*(.68+.52*seams+.43*grit);
coat = lerp(coat,float3(.21,.168,.101),saturate(.08+.37*grit)*paint);
coat = lerp(coat,float3(.014,.05,.051),glass);
coat = lerp(coat,float3(.017,.012,.008)*(.86+.65*grit),ash);
float rough = saturate(.63+.19*grit-.32*trim-.50*glass+.32*ash);
return float4(coat,rough);
"""

# The same ragged boundary in both the colour and the opacity pass.
EDGE = """
float3 cm = float3(Rest.y,-Rest.x,Rest.z) - float3(HitX,Offset,HitZ);
float torn = 1.46*sin(.67*cm.y-.32*cm.z)+1.34*cos(.37*cm.x+.78*cm.y+.5*cm.z);
float radius = length(cm*float3(.91,.79,1.04))+torn;
"""
LOAD = GRAIN + EDGE + """
float shade = smoothstep(.57,1.14,p.z+.073*grit);
float3 fabric = Tint*(.61+.48*shade+.36*grit);
float rub = (1.-smoothstep(3.,13.,radius))*step(.5,Damage);
float singe = (1.-smoothstep(11.,35.,radius+grit*9.))*step(1.5,Damage);
float3 soot = float3(.015,.011,.008)*(.88+.82*grit);
fabric = lerp(fabric,float3(.36,.265,.158),rub);
fabric = lerp(fabric,soot,max(singe,ash));
float fringe = step(1.5,Damage)*(1.-smoothstep(9.,10.5,radius));
fabric = lerp(fabric,float3(.204,.127,.052),fringe*(1.-ash));
return float4(fabric,saturate(.88+.14*grit));
"""
CUT = EDGE + """
return Damage<1.5?1.:step(9.,radius);
"""
PINS = ("Rest", "HitX", "HitZ", "Offset", "Damage")
