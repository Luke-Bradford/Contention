# Art handoff for Brodek Vale

## Next combat review for #916

Please follow the [combat roadmap](combat-roadmap.md) for #904 and #907.
Unreal to repeat the #957 volley with the smoke and firing dust together,
then capture one continuous engagement at the Vale churchyard junction at
40 m and 150 m. Include sound, the event trace, the quiet aftermath and
a separate frame profile. Start the trace before the first impact. The
[earlier windows](combat-roadmap.md#what-the-15-december-load-tests-missed)
missed the burst frame. Include the first hitch if any, Niagara counts
and GPU cost for the same replay with effects on and off.

For the four flashes in #997 keep the trace running at least through
the four-second take. The staged [smoke coverage](combat-roadmap.md#how-long-to-profile-a-volley)
peaks nearly a second after the light. Check the #957 control before
experimenting with the four-clip sheet. Preserve the earlier package.

The local **Latest → Volley** review is available. For the lead, #971
inherits a failing validation job through the old #757 gallery branch.
The remaining 416 Pyflakes diagnostics span 208 older art files, including
an editor importer. Please coordinate that separate cleanup and the
import test with Unreal before merging the gallery chain. Keep the
current checks enabled.

Before testing wreck attachments, please confirm
a successful vehicle import and re-import after #968 / #969. Art will
check contact, light and damage against the same events at both heights
before expanding the asset set.

Lead to scope the three open questions in the roadmap with design, sim
and Unreal. Can we follow a hit on a moving model, retain its scars after
a camera change and distinguish cosmetic fire from ongoing damage?
Keep the existing art paths and hashes for this test.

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
