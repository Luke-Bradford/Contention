"""Local topcoat for the Ardent field test. All positions in actor metres."""

# The same soil layers stay attached across the hull swap. Run13 has
# forward X. The spent hull has forward Y after its yaw correction.
DIRT = """
float2 uv = float2(.64*local.x+.27*local.y-.06*local.z,
                   .52*local.y-.31*local.x+.97*local.z);
float3 fines = Texture2DSample(Soot,SootSampler,uv*.78).rgb;
float3 sediment = Texture2DSample(Soot,SootSampler,uv*.264+float2(.15,.48)).rgb;
float grit = clamp(2.41*(fines.r-sediment.r),-.51,.51);
float fleck = saturate(.53+grit+.18*a);
float3 chalk = lerp(float3(.093,.071,.042),float3(.265,.205,.135),fleck);
float sides = smoothstep(1.18,1.46,abs(local.y));
float dirtLine = local.z + .137*a + .12*b - .41*grit;
float skirt = sides*(1.-smoothstep(.65,1.13,dirtLine));
float wash = saturate(.37+grit+.23*stain+.11*b);
float3 deposit = chalk*(.59+.57*wash);
"""

DRIVING = "float3 local = p;\n" + DIRT + """
// Dry soil picks out the outer lips of the road wheels. Keep tread slots dark.
float relief = smoothstep(.016,.12,Prior.r);
float lifted = saturate(.073+.85*relief+.34*grit);
finish=lerp(finish,deposit,skirt*lifted*(.43+.38*wash));
float cloth=smoothstep(.67,1.31,local.z);
float3 enamel=finish*float3(.74,.83,.78);
finish=lerp(finish,enamel,cloth*(.48+.47*wash));
finish*=1.+.31*grit;
"""

WRECK = "float3 local = float3(p.y,-p.x,p.z);\n" + DIRT + """
// Soot is concentrated by the opening. Broken paint spreads along
// the deck, leaving cooler islands separate from dry soil on the wheels.
float scorchAge = smoothstep(.08,.98,Seconds);
float radius = length(r.xy);
float2 ray = r.xy / max(.15,radius);
float trail = sin(16.*ray.x+8.*ray.y+.76*a) + .57*sin(21.*ray.y+.24*b);
float reach = radius + .33*trail + .44*grit;
float bare = smoothstep(.61,1.07,reach)*(1.-smoothstep(1.24,2.75,reach));
float hot = smoothstep(.13,1.21,spread+.58-heatDistance);
float oxide = smoothstep(.25,.65,.34+grit+.19*trail+.36*sediment.r);
float3 chipsOut=lerp(float3(.067,.047,.033),float3(.174,.143,.105),oxide);
finish=lerp(finish,chipsOut*(.63+.55*fleck),scorchAge*hot*upper*bare*(.19+.45*oxide));
float soot = (1.-smoothstep(.51,1.66,radius+.14*trail+.51*grit))*upper;
finish*=1.-.86*soot*scorchAge;
float rimDust = smoothstep(.008,.044,Prior.r)*skirt;
finish=lerp(finish,deposit,rimDust*(.34+.39*wash)*(1.-.65*hot));
finish*=1.+.39*grit;
"""
