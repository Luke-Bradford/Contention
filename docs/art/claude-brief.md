# Art handoff for Brodek Vale

## Terrain request for #916

Keep the five original #915 shots as the baseline. For Vale only, read the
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

## Church junction damage trial for #916

15 December. Please test [west_6 and the two surface responses](../../tools/art/court/STREET_DAMAGE.md)
in a private Vale battle. The delivery is in Saved/Court/Organic/StreetDamage.
The gallery study is a timing reference. Keep the existing intact import
and the gameplay grid unchanged.

- **Unreal** — Check Kit and Motion against the release pins. Use the
  house variants only when the visible event refers to this upper bay or
  the corresponding roof section. Test one other bay as a negative control.
  If the local section is unavailable, record the missing field and leave
  this variant out of general playback. Ground examples in map metres
  are asphalt (503.1, 572) and verge (495, 579.1). Check grade contact.
- **Design and sim** — Confirm what a lost wall or roof means for cover,
  visibility, movement and later fire. The mesh opening and flying debris
  carry no rules. Keep hidden contacts hidden, including sound and marks.
- **Capture** — Centre on (493, 574, 11.8), world yaw −152°, horizontal
  FOV 50°. Camera positions in map metres are (531.9806, 553.2737, 51.8)
  with pitch −42.1778° and (593.5956, 520.5124, 161.8) with pitch −52.7817°.
  Replay both heights from the same seed, no health bars. Include the
  firing source in a second take, audible arrival, contact, debris settling
  and a return to the street after the smoke clears.
- **Budget** — Record a matched control, normal encounter and dense run
  with several streets visible. Report event counts, GPU and game thread
  p50 and p95, draw calls, memory, effects culled and the cost after
  settling. Compare the static swap alone with the optional motion texture.
  Leave battle acceptance open for the PO.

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

## After the first #915 capture

The first run at D:/Contention/work/915/a has 32 named models and
13 fallback plots. Use these additional inputs from Saved/Court/Organic
in the art checkout. Please keep the original capture and shared
import sources for the comparison.

1. Use Homes/SM_village_cottage and Homes/SM_village_barn from #925.
   Each has an FBX, a JSON for the shared importer and two adjacent
   weather masks. Use the original mesh names and bind slots by name
   as described in BUILDINGS.md. Check 9 by 7 m and 12 by 8 m wall
   sockets respectively, with all four cottage and nine barn placements.
   Keep the entrance offsets in the models. Check map 01 as well.
2. For the replacement SM_ValeStreet in #921, use StreetPass as
   CONTENTION_VALE. The church file is unchanged. At the shop the old
   west ramp was dark and grass penetrated it. Exclude grass across the
   entire gravel fan. Retain the game's gravel parking and bus shelter.
3. Check the straight churchyard wall and repeated roof shapes against
   the village photograph at 150 m. Repeat all five #915 poses. The names containing 5m use CameraHeight
   and clamp to the 12 m minimum. Keep those for comparison. If a true
   5 m inspection is needed, add a separate CameraMatch shot. The gallery
   follows the original settings. The Blender lighting differs, especially
   from the low sun. Please return the log, frame times and new captures
   before deciding on the look.
