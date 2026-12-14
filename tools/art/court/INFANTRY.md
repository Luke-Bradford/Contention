# Infantry design targets

**Current 3D work** is in [Squad equipment](COLUMN.md), building on [Field uniforms](PATROL.md). This page records the earlier concepts and anatomical study.

Open `Saved/Art/index.html` and choose **Infantry → Infantry targets**. **Field** puts both
proposals in a village setting. **Uniform** has front, side and back.
Choose **ADC**, **EDP** or **Compare**. **At distance** places the two
groups on three patches of Battle ground at each of two screen sizes.
ADC is on the top row. [EDP uniform](SATCHEL.md) compares cloth and
pack changes on two existing models in private Battle. **Squad uniforms**
compares live individual looks. **Individual kit** shows the posed trial.

Luke rejected the earlier figures and the ring-built replacement. The
sheets here remain concepts. The new models use a separate set of original
registered views.

## Restart from anatomy

The notes below record the initial sculpt proposal. The subsequent [Patrol build](PATROL.md) reconstructs the clothed surface directly.

The new [Blender workspace](anatomy_reference.py) is at
`Saved/Court/Field/Anatomy/Reference.blend`. Three local field photos
are viewport references. Each has a credit and a study question in
Custom Properties. Their display scales differ. The original sculpt
collection is empty. Photographs stay out of game assets.

The discarded generator built rings around joint lines. Sleeve volume
continued through the elbow and the thigh ran straight into the hip.
Repeated ridges on both sides of a bend hid where the cloth pulled taut.
The chest had little room to turn above the pelvis. A portrait projected
over a head could change its colour while leaving the jaw and neck profile
unchanged. The source is parked under
`Saved/Court/Field/Prototype/RejectedUniformSource`. The interrupted
Stride folder mixes two takes. Keep both off the production path.

1. **Build one person.** Sculpt an original adult in a close-fitting
   base layer. Use one neutral material. Inspect front, side, back and
   three-quarter views. Follow the transition from neck to collarbone,
   shoulder to arm, rib cage to pelvis, thigh to kneecap and calf to heel.
   Establish a resting pose with the weight over one foot and a second
   pose stepping uphill. Keep the hands visible.
2. **Check against the photos.** The two uphill figures in
   `field20246.jpg` carry their heads ahead of their hips to different
   degrees. Compare the planted sole, knee and hip in profile. In
   `field20240.jpg` compare the compressed side of each knee with the
   long taut area above it. In `field20243.jpg` trace the collar and
   shoulder slopes down to the unequal elbows. A kit silhouette cannot
   give measurements of the anatomy underneath.
3. **Make real garments.** Cut front and back panels, sleeves, collar
   and trouser pieces. Sew and drape over the sculpt offline, check the
   ease under the arm and at the seat, then refine the folds in a bend.
   Compare a plain jacket and trousers in motion before adding a vest.
   Use the [anatomy and silhouette study](https://80.lv/articles/manual-sculpting-of-anatomy-and-clothing-details-007gai)
   and [soldier garment workflow](https://80.lv/articles/designing-soviet-era-inspired-characters-and-clothes)
   as technique references. Preserve the project's own-work rule.
4. **Make a game mesh.** Build lighter geometry with enough loops to
   bend cleanly. Bake surface relief from the detailed sculpt and fit
   the animation rig. Inspect a full stride, kneel and turn in Unreal
   before making ADC and EDP clothing variants. Check the character
   close and at normal game heights. Keep the two existing outfits
   and all other roles out of the new source.

## What the references change

| Source inspected | Observation | Direction for the figure |
|---|---|---|
| [Woodland field training, Dylan Myers](https://www.dvidshub.net/image/9194989/2-asos-airmen-conduct-field-training-exercise) | Shadows under the equipment separate the torso from the hips. Cloth pulls across the thigh and stacks above the knee. | Keep a visible waist and vary the fold direction with load and movement. |
| [Saber Junction, Shawn Pierce](https://www.dvidshub.net/image/5772703/us-army-spc-matthew-roca-conducts-patrol-during-saber-junction-19) | The face, chin and neck remain distinct under a covered helmet. Overlapping kit creates several planes between the elbows. | Check face size against the full shoulder span. Preserve the shadow at the jaw and an asymmetric chest silhouette. |
| [Forest movement, Zachary Bouvier](https://www.dvidshub.net/image/6597014/patroling-forest) | The two profiles show different pack bulges, hip bags and amounts of forward lean. The shin and boot form a continuous line. | Place weight over the supporting leg and vary the stride and load together. Check both feet against the slope. |
| [Group in long grass, Hohenfels](https://www.dvidshub.net/news/78172/full-spectrum-training-underway-us-army-europe-soldiers-multinational-partners) | Lower legs disappear before the top of the body does. | Check helmet, pack and shoulder shape with the lower legs hidden. |
| [Broken Arrow infantry diary](https://forum.slitherine.com/viewtopic.php?t=107011) | The early promotional frame varies stance, facing and height in one group. Grass obscures several joints. | Carry the pose into the shoulder line, including on the smaller models. This is close framing. |
| [Call to Arms group view](https://images.steamusercontent.com/ugc/43454214484114156/C5EFED6048C4939E1604B24AFD7F7FA3C7FDFC5A/) | Against the dark ground, gaps between arms, boots and packs do more work than fabric detail. Closely overlapping figures merge. | Check individuals in groups and in silhouette. |
| [WARNO overview](https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/1611600/ss_02c2e9a85772cd372e17949abb7bd22e34b98d80.1920x1080.jpg) | At strategic scale the interface carries most identification. | Judge the model without tint first, then check the separate team overlay in play. |

The private research folder `Saved/Court/Field/Targets/Study` has the
source files. Its sibling `sources.json` records each URL and file hash.
The selected references were used for study only. The new review
card contains original concepts and the project's Battle backgrounds. The built-in imagegen tool made the original
concepts. Only those generated designs were inputs to later images.
[Prompts and image dependencies](infantry_prompts.json) and
[local file hashes](infantry_sources.json) identify each version.

## Costume and body

The palette and physical markings come from [the faction data](../../../data/factions.json).
Use one lean adult body reference with a continuous shoulder, hip, knee
and ankle line. Keep the weight of the vest high enough to show a bend
at the waist. Webbing sits under load with flat straps and crisp folds.
Bag weight changes posture. The carried prop needs believable contact
and a clear silhouette. Its continuity is unresolved in these images.

| Layer | ADC | EDP |
|---|---|---|
| Helmet | Fitted high cut, visible dark ear cups, small blue square | Rounder, lower rim, gathered cover and goggles above the brow |
| Torso | Narrow coyote carrier, short pouches and visible waist | Wide dark vest, raised collar and offset flap pockets |
| Back | Vertical narrow hydration pack, low-profile belt bags | Squarer canvas bag with side pockets and optional horizontal roll |
| Lower body | Sand and olive organic print, inset knees, suede brown boots | Grey-green digital cloth, external knee straps, dark boots, faded red arm and shin bands |
| Variation | Different faces, loads and fabric wear, subdued blue fabric marks | Different loads and gait with the same muted collar and tape treatment |

Approximate image measurements on the front views are useful for
comparing the proposed outline. In the ADC sheet the helmet top to
sole spans about 950 px and the widest elbow span about 305 px.
EDP spans about 970 and 360 px respectively. This puts the elbow
envelope near 32% and 37% of height, including clothing and pose.
These measurements apply to the pictures. They do not define joint
positions or human anatomy.

## Distance and limits

[The viewer](infantry_targets.py) reads the overcast camera records
from [Bend](BEND.md). For horizontal field of view F, slant range d
and absolute pitch p, a vertical 1.80 m line near the centre spans
approximately `1920 × 1.80 × cos(p) / (2 × d × tan(F/2))` pixels.

| Height | Pitch | Horizontal field of view | Reference height |
|---|---:|---:|---:|
| 40 m | −42.18° | 50° | 46 px |
| 90 m | −50.00° | 50° | 20 px |

The browser sizes each transparent sheet against the median height
of six silhouettes. At normal zoom these are CSS pixels. Device scale
and browser zoom change the physical size. The background is an
unscaled region of the real frame. The generated viewpoints are
approximate. The lighting, shadows and contact in the engine have
yet to be tested. At 90 m the two pack values are easier to compare
than the small patches. Some faces and strides still repeat. The
side stride is exaggerated in the elevated study. These images
are unsuitable as animation, UV or geometry sources.

## Files and next review

All concept PNGs are private under `Saved/Court/Field/Targets/`.
The selected sheets are `ADC-kit.png` and `EDP.png`. `ADC-field.png`
and `EDP-field.png` show the groups. `Rise40.png` and `Rise90.png`
provide the elevated views. Run `python tools/art/court/infantry_targets.py`
to update the existing page. A full [gallery build](gallery.py) also
includes the targets when present.

Keep the inherited third-party base out of exports.
Match the agreed silhouettes at front, side and rear. Check the
body in motion against the reference and the supporting foot on
real ground with Claude on #861. Check persistent identities on #862.
Test both skies, grass and road, three heights including 150 m, with
and without tint. Verify hand-off, material response, timing, overlap,
motion and distance changes before requesting acceptance of an engine
result. No rollout follows from concept approval alone.
