"""Sample intervals for the rising column, in metres along the ray towards the eye."""
from string import Template

NEAR = .9
DISTANT = 1.25
MIN_RATE = .67
# A voxel is .375 m across and .5 m high. Express XYZ distances in units of the XY pitch.
METRIC = (18., 18., 24.)

MARCH = Template("""\
// In the wind-sheared field, measure travel in multiples of the same voxel pitch.
// Keep a finite maximum stride even when looking almost straight down a bent column.
float3 metric = float3($axes);
float3 travel = ray*metric;
float rate2 = dot(travel,travel);
float strideM = lerp($close,$distant,lod)*rsqrt(max($floor2,rate2));
strideM = min(strideM,max(.5,span*.25));
// Anchor the lattice to the closest approach to the field centre. Varying the
// height limits can then trim the ends without moving every interior sample.
float centreM = dot((.5-p)*metric,travel)/max(1e-6,rate2);
float biasM = strideM*frac((centreM-nearM)/strideM);
int count = (int)ceil((span+biasM)/strideM);
float3 colour = 0;
float remain = 1;
[loop]
for(int i=0;i<count;i++) {
    float offsetM = i*strideM-biasM;
    float beginM = max(0.,offsetM);
    float ds = max(0.,min(span,offsetM+strideM)-beginM);
    float3 marchPos = p + ray*(nearM-beginM-.5*ds);
""").substitute(axes=','.join(map(str, METRIC)), close=NEAR, distant=DISTANT, floor2=f'{MIN_RATE**2:.8f}')

STOP = """\
    if (remain < .008) break;
}
"""
