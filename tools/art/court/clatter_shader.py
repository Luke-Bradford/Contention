"""Fourteen per-instance floats in Landing::Draw order."""
from muzzle_shader import COMMON, MARCH, TAIL

SLOTS = ('Life', 'Amount', 'FlipY', 'DriftX', 'DriftY', 'PigmentR', 'PigmentG', 'PigmentB',
         'SunX', 'SunY', 'Light', 'SpanX', 'SpanY', 'SpanZ')

CODE = COMMON+"""
float f = saturate(Life)*63.;
float3 vox = float3(48.,32.,16.);
float3 sizeM = float3(SpanX,SpanY,SpanZ);
if (any(sizeM<=0.)) return float4(0,0,0,0);
"""+MARCH+TAIL
