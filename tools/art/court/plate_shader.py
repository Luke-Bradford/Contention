"""Common sheet tolerance and vertex expression. Also read by the Blender fit check."""

# Keep an unsuffixed decimal literal here and in plate_scars.h. The
# expression takes the exact digits, including any precision below .01 cm.
PLANE_CM_TEXT = '.10'
PLANE_CM = float(PLANE_CM_TEXT)

# The two faces bend about the AC diagonal. Solve once per vertex in the
# FBX's own frame. The coarse LOD extends slightly beyond the rolled edges.
CHART = """
float3 e = C - A, v = PositionCm - A;
float3 t = cross(e,v);
bool lower = dot(t,cross(e,B-A)) >= 0.;
float3 f = lower ? B-A : D-A;
float3 n = cross(e,f);
float inv = rcp(max(1.,dot(n,n)));
float diag = dot(cross(v,f),n)*inv;
float side = dot(t,n)*inv;
float2 uv = diag + (lower ? float2(side,0.) : float2(0.,side));
float outside = max(abs(uv.x-.5),abs(uv.y-.5))-.5;
float height = abs(dot(v,n))*sqrt(inv);
bool sheet = outside < .035 && (height < @PLANE_CM@ || (outside > .01 && height < .55));
return float3(uv, sheet ? 1. : 0.);
""".replace('@PLANE_CM@', PLANE_CM_TEXT)
