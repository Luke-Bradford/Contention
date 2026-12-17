# Wreck fire and ground contact · #1040

Use the original big flame and oil plume from [Wreck fire](WRECK_FIRE.md).
The second flame comes from a side projection through the nearer bank of
inlets in the same 3D gas solve. It has an independent clock and an
uneven low lip. Both use straight alpha with a ground pivot and clear
gutters. Keep the new low flame on the deck when the turret leaves.

## Private files under Saved/Court

| Path | Use |
| --- | --- |
| Organic/WreckFire/Kit/Textures/wreck_flame.png | Main socket, 2.5 s, linear emissive |
| Wreck1040/Deck/wreck_low.png | Second socket, 1.925 s, linear emissive |
| Organic/WreckFire/Kit/Textures/wreck_plume.png | 5 s column, sRGB, with linear _rlt and _bbf sheets |
| Wreck1040/Burn/wreck_scorch.png | sRGB ground mark, straight alpha |
| Wreck1040/Burn/wreck_grass.png | Linear R, white suppresses grass |

The two deck textures live in separate directories. The combined pins
and timing are in [wreck_deck.json](wreck_deck.json). Keep the existing
plume lighting pins in [wreck_fire.json](wreck_fire.json). The older
Combat exports and building fire stay unchanged.

The ground uses the existing seeded decal orientation, with length down V
and width across U. Leave the engine margin at 2.5 m. The part of the
new burn with alpha above 0.05 spans 72.17% across U and 84.86% along V.
When foliage and ground can share decal coordinates, a smoothstep from
0.08 to 0.89 on the scorch alpha gives the mask within quantisation
error. Sample the linear R file only if a separate mask is needed.
Apply that suppression only to local cosmetic grass. The sim keeps
its own cover, fire and visibility rules.

## Recheck

```powershell
python -B tools/art/court/deck_verify.py Saved/Court
python -B -m unittest discover -s tools/art/court -p test_deck_low.py
```

The verifier checks the private files against the release pins, the
flame borders, straight edges at the foot, continuity, the low flame at
16 px, plume lighting registration and the burn against its grass mask.
Across 64 tiles the median share of active columns ending at the same
height was 11.82% on the low flame. The peak was 29.03%. The comparable
values are 13.45% and 30.19% on the main flame and 34.73% and 58.45% on
building_fire. These are alpha measurements before engine compression,
lighting and depth testing. Live terrain response and fire integration
still require the Unreal lane.

To regenerate into unused directories, point the Blender script at
the original WreckFire solve with its Kit directory. The additional
outputs take no new simulation inputs.

```powershell
& $blender -b --factory-startup --python-exit-code 1 -P tools/art/court/deck_low.py -- Saved/Court/Organic/WreckFire Saved/Court/Rebuild/Deck
python -B tools/art/court/wreck_burn.py Saved/Court/Rebuild/Burn
```
