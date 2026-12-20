"""Extend Patina on a stopped Run 13 hull without adding texture reads."""

COAT = """
float4 holes[4] = {Scar0,Scar1,Scar2,Scar3};
float4 normals[4] = {Axis0,Axis1,Axis2,Axis3};
float3 p = Rest*.01;
float plume = 0.;
[unroll] for (int j=0; j<4; ++j) {
    float4 hole = holes[j];
    if (hole.w<=0.) continue;
    float3 q = p - .01*hole.xyz;
    float rise = saturate(q.z*1.22);
    float depth = dot(q,normals[j].xyz);
    float width = clamp(.031*hole.w,.13,.45);
    // Wrap up and over the lip. Stop well before the opposite face.
    float dist = length(float3(q.xy, (q.z-.35*rise)*.85));
    float spread = width*(1.5+1.07*rise);
    float cloud = 1.-smoothstep(.34,1.06,dist/spread);
    plume = max(plume, cloud*(1.-smoothstep(.33,.75,abs(depth))));
}
if (plume<=0.) return Original;
float fleck = sin(dot(p,float3(19.,7.,31.)))*cos(dot(p,float3(14.,38.,9.)));
float edge = .21*fleck+.15*sin(13.*p.x+5.*p.y+sin(11.*p.z));
float3 soot = float3(.009,.006,.004)*(1.+.29*fleck);
float3 dust = float3(.166,.133,.096)*(.87+.21*fleck);
float stain = smoothstep(.04,.88,plume*(1.+edge));
float stripped = smoothstep(.04,.25,plume)*(1.-smoothstep(.27,.73,plume));
return lerp(lerp(Original,dust,.46*stripped),soot,stain);
"""
