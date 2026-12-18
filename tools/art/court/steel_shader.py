"""Analytic hot steel. Clamp the nearest point on the viewing ray to opaque depth."""
SLOTS = ('HeatR', 'HeatG', 'HeatB', 'Tip')
CODE = """
if (Side>0. || RearDepth<=0. || HeatR<=0.) return float4(0,0,0,0);
float3 p = LocalCm*.02;
float3 ray = (LocalEyeCm-LocalCm)*.02;
float cut = saturate(1.-OpaqueDepth/RearDepth);
float t = clamp(-dot(p,ray)/max(dot(ray,ray),1e-9),cut,1.);
float3 q = p+ray*t;
float r2 = dot(q,q);
if (r2>=1.) return float4(0,0,0,0);
float radial = 1.-r2;
float spine = radial*radial*(.22+.78*exp(-5.*r2));
float leading = saturate(.68+q.x*.62);
float core = exp(-10.*r2);
float3 hot = float3(HeatR,HeatG,HeatB);
hot = lerp(hot,HeatR.xxx,core*(1.-Tip)*.52);
return float4(hot,spine*lerp(1.,leading,Tip));
"""
