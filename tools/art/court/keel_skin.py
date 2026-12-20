"""Carry paint, gathered earth and burnt edges round the top as well as the hull."""

from ardent_skin import FINISH
import spur_skin

# Continue the deck's field paint over fitted armour. Keep the mask,
# soot, scraped steel and folded black rubber of the moving panel.
FITTINGS = FINISH.replace("float2 hit=", """
float sweep=smoothstep(-.18,.16,sin(2.53*along+2.14*p.y+2.11*h+.43*drip)
                         +.63*cos(2.86*p.y+1.9*h)+.8*speckle);
float3 green=lerp(float3(.67,.72,.54),float3(.28,.33,.25),sweep);
float worn=saturate(.14+.37*wear+.49*speckle);
float3 patina=coat*green;
patina=lerp(patina,dust*float3(.47,.38,.28),.48*mud+.24*worn);
float rimDust=smoothstep(1.42,1.71,h+.06*drip+.12*speckle);
coat=lerp(patina,coat,saturate(.54*metal+.29*rimDust));
float2 hit=""")

# Broad paint masses break up the sunlit deck. Scuffed dust is confined to
# the forward glacis, lower side and recesses. Preserve the underlying bake.
DRIVING = spur_skin.DRIVING + """
float patch=smoothstep(.02,.31,.72*sin(2.6*local.x+3.3*local.y+.7*a)
    +.49*cos(4.7*local.y+.5*local.z)+.71*grit);
float top=smoothstep(1.01,1.52,local.z);
finish*=lerp(float3(.72,.82,.67),float3(.39,.45,.37),patch*top);
float dirtEdge=smoothstep(1.55,2.76,local.x+.32*grit)*top;
finish=lerp(finish,deposit*.67,saturate(.48*wash*dirtEdge));
"""
WRECK = spur_skin.WRECK + """
finish*=lerp(float3(.77,.83,.8),float3(.51,.56,.49),upper*(1.-hot));
float crust=1.-smoothstep(.83,1.97,radius+.42*grit+.16*a+.14*trail);
float3 blackened=float3(.011,.009,.007)*(.75+.59*oxide+.51*grit);
finish=lerp(finish,blackened,upper*crust*(.47+.47*scorchAge));
float vents=smoothstep(1.64,2.09,-local.x)*upper;
finish*=1.-.43*vents*scorchAge;
"""

# Run13: forward X from the ring. Detached: forward Y, centred on bounds.
TOP = """
if (OnTurret>.5) {
    float u=sin(3.8*q.x+1.4*q.z+2.4*q.y+.64*a)+.82*cos(4.9*q.y-.13*q.x+.44*b);
    float paintMask=smoothstep(-.155,.21,u+.75*grit);
    float3 cloak=lerp(float3(.72,.81,.66),float3(.285,.332,.254),paintMask);
    float3 painted=Prior*cloak*(.93+.47*grit+.14*stain);
    float seam=(1.-smoothstep(.01,.17,abs(q.z-.23)+.1*grit));
    float jacket=smoothstep(1.51,2.13,q.x);
    float sleeve=smoothstep(.39,.53,cos(6.51*q.x+.04*a));
    painted*=1.-.38*seam;
    painted=lerp(painted,Prior*float3(.48,.49,.39)*(.76+.27*sleeve+.24*grit),jacket);
    float dustFilm=saturate(.33*wash+.23*grit+.09*stain)*(1.-jacket)*smoothstep(.015,.19,Prior.r);
    painted=lerp(painted,deposit*.73,dustFilm);
"""

TURRET = (
    "float3 q=p;\n" + TOP + """
    return painted;
}
""",
    "float3 q=float3(p.y+1.83601,.015-p.x,p.z+.6695);\n" + TOP + """
    float damage=saturate(.25+.47*Seconds+.55*grit-.23*length(q.xy));
    float3 shell=lerp(float3(.058,.072,.039),float3(.024,.029,.019),paintMask);
    float3 surviving=lerp(painted,shell,.59*smoothstep(.015,.082,Prior.r));
    float3 rust=Prior*float3(.84,.67,.53)*(1.+.65*grit);
    return lerp(surviving,rust,damage);
}
""",
)
