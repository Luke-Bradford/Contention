# Art handoff for Brodek Vale

## Terrain request for #916

Please capture #915 unchanged first. For Vale only, read the
[grade study](../../tools/art/court/LANDFORM.md) after confirming the plan
and payload hashes. The local art handoff is under Saved/Court/Organic.
Sample the two floats at all four corners of each 0.5 m square, mix the
existing rendered grade in metres toward target_m by weight at each vertex,
then interpolate on the SW to NE diagonal. Target heights include the final
surface elevation. Apply no additional terrain noise or lift to the target.
World centimetres are (100x, -100y, 100z). Draw level pond water at z=0
over its bounding rectangle plus 4 m, with the bed below. Keep this out of
the gameplay grid. Use one visual surface for ground, roads, foliage, actors,
feet, markers and effects. Keep the fixed street and building pivots.
Check tile seams and profile before choosing the runtime tessellation.

Please file a sim follow-up for the sunken approaches if they should screen
sight. At x=286 on Mill Lane, y=492 is about 1 m below the south bank at
y=486. Also check the folds west of the water meadow around (630, 500).
A low observer may be hidden by the picture while the sim sees over it.
Keep the current LOS rules until that decision. Compare the same live 40 m,
low-sun 150 m, street and churchyard views and add the cut and pond poses
from vale_proof.py. Report any floating entrances or occluded markers.

## Additional fixed views

These supplement the #915 baseline. The values below use the
`Contention.CameraMatch` convention, with position in map metres and
pitch, world yaw and horizontal field of view in degrees. Keep the same
coordinates between versions, including the original height at the focus.

| View | X | Y | Z | Pitch | Yaw | FOV |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Mill Lane, 40 m | 326.9335 | 475.4618 | 62.0946 | -42.1778 | -158 | 50 |
| Pond, 150 m | 859.5180 | 487.5962 | 150 | -52.7817 | -164 | 50 |
| Street front, 40 m | 519.3533 | 412.3198 | 51.7967 | -42.1778 | -116 | 50 |
| Village, 150 m | 406.2903 | 365.5465 | 161.9999 | -52.7817 | -56 | 50 |

## Other art inputs

The local review page and editable scene are index.html and
ValeOrganic.blend in Saved/Court/Organic. The five PRs can be assessed
separately. For a cumulative comparison please use this order.

1. Take grade.json and grade.rg32f from grade.zip. The private art map
   uses CRLF. The #914 map uses LF. The normalized files agree at
   b291787. Use the two verified hashes in vale_study.json from #925.
2. Use edges.json from #921 for the hedge anchors and the matching
   parcel and traffic masks. Hide the old ribbons and hedge boxes in this
   treatment. Keep each hedge associated with its source feature.
3. Use ground.json from #923 for albedo and the roughness, soil and
   moisture channels. Check the same field at adjacent mip levels.
4. Use plants.json from #924 for cosmetic scatter. Profile by habitat
   and range before enabling all instances. Keep simulated trees distinct.
5. Use wear.json and the study scene from #925 for intact building
   controls. Compare mesh bounds before applying local offsets. Retire
   added roof details with the intact exterior on damage.

The separate #922 player and followup.json are under
Saved/Court/Combat/Followup. Textures contains the twelve colour
atlases and two directional pairs. This leaves the #906 package and
live effects untouched.
