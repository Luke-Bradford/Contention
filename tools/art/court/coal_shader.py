"""Wreck volumetrics under the game camera. Both phases share one response."""

import brew
import brew_shader as burst
import eject
import hull_fire
import hull_shader as body

# Open out from the vent. Keep the hot foot inside the original gas box.
FOOT = """            aperture = lerp(aperture,1.,.41*load*(1.-smoothstep(.15,.71,up)));
"""

# Perturb only the sampling position inside the column. Coordinates are
# unsheared metres. Integral turns keep both scales continuous over Drift.
ROLL = """            float ageAngle = phase.y*(6.28318530718/64.);
            float3 fold = sin(float3(2.7,3.2,2.45)*pos.yzx + pos.zxy*1.31
                              - float3(2.,5.,3.)*ageAngle);
            float3 curl = sin(pos.zxy*5.2 + pos.yzx*3.15 + 1.7*fold.yzx
                              - float3(8.,4.,6.)*ageAngle);
            float flank = smoothstep(1.35,3.8,pos.z)*(1.-smoothstep(2.85,3.97,max(abs(pos.x),abs(pos.y))));
            uv += flank*(.205*fold+.118*curl*(1.-lod))/float3(width,width,height);
"""

# R is hemispherical fill, GB signed lateral visibility. Dense soot
# self-shadows. The less dense, sunward folds catch light from the sky.
SCATTER = """            float face = saturate(lit*1.43-.23);
            float charcoal = smoothstep(.15,.56,soot.a)*smoothstep(.11,.89,load);
            haze *= (.51 + 1.42*face)*(1.-.76*charcoal);
            warm *= .73+.4*face;
"""

# UE pre-exposes the unlit RGB. Undo that scale on the integrated
# radiance once. Optical depth and transmitted scene colour stay untouched.
GAIN = "*View.OneOverPreExposure"
FINISH = body.compose(GAIN)
GAS = body.gas(FOOT, ROLL, SCATTER)
SHADERS = {
    "verge": eject.shaders(eject.dust(GAIN))["verge"],
    hull_fire.NAME: body.START + body.PREPARE + body.BOUNDS + body.INTERSECT + body.SAMPLES + GAS + FINISH,
    brew.NAME: (body.START + burst.BASIS + body.PREPARE + burst.BOUNDS + body.INTERSECT
                + burst.SAMPLES + GAS + burst.IGNITE + FINISH),
}
