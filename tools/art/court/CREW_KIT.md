# Support teams · #1031

Private delivery in `Saved/Court/Crew1031`. The hashes of the two manifests
are in [crew_kit.json](crew_kit.json). Models use our own run 15-b authoring
forms and the existing kit atlases. Reuse the respective MI_SoldierKit
instance and its normal and ORM bindings. Each GLB has one Kit slot, UVs
and a placeholder tint. All six shared texture hashes are in
`Props/manifest.json`. No textures are embedded.

| Crew | Carried | Set up | LOD2 triangles in use |
| --- | --- | --- | ---: |
| ADC machine gun | R15-b hand origin | Bipod, tin and draped belt | 320 |
| EDP machine gun | R15-b hand origin | Bipod, tin and draped belt | 312 |
| EDP command launcher | Folded supports, centre of tube | Tripod and optical block | 436 |
| ADC light launcher | Shoulder pad at origin | Same prop on the shoulder | 220 |

Each weapon and state has LOD0, 1 and 2. Keep the folded and open props
mutually exclusive. The bipod is a single rigid mesh with the gun and
ammunition box. At an uneven surface it cannot plant its feet and box
independently. Align the ground pivot to local grade and check the gunner's
hands behind cover. These are static props, with no operator motion.

The manifest bounds and attachment points are in Blender metres, X forward,
Y left, Z up. glTF stores (X, Z, -Y). Convert the manifest coordinates to
Unreal cm as (100 X, -100 Y, 100 Z). Use the weapon's muzzle for the visual
flash. Use the gunner's grip to seat the carried gun and the deployed grip
to check the right hand. The other machine gun anchors are stock and muzzle.
The launchers have muzzle anchors. The sim controls readiness and heading.

## Avoid duplicating the tube

The original AT soldier includes the stowed launcher, cradle and straps.
`Backs/empty.json` identifies replacement skeletal FBXs for variant 3 of
each faction. They use that soldier's AT seed and regular pack equipment.
The export checks the 53 bones, their parents and rest matrices after
round-tripping each pair, checks all vertices have groups, and compares
material slots. Reuse the corresponding Kit and Face materials. Keep the
original slot names and bind skeleton when importing. Check the animated
hands and shoulder during the transition. The fresh FBXs do not include
the separate launcher. The original loaded soldier can remain the fallback
when no separate prop is available.

## Verification

With the private root available, run the following from the repository.

```powershell
$source = 'D:/Contention/work/assets-r15-soldiers-b'
python -B tools/art/court/crew_check.py Saved/Court/Crew1031 $source
python -B -m unittest discover -s tools/art/court -p test_crew_props.py
```

The check reopens the GLB buffers and projects the vertices from 24 headings
at each height. It uses a 1920 × 1080 frame, 50° horizontal field of view
and log interpolation of the 12, 90 and 1500 m pitch bands. The largest
shift of a projected bounding edge across LODs is 0.82 px at 40 m and
0.18 px at 150 m. At 40 m the minimum projected LOD2 width of the deployed
gun is 23.53 px and the command launcher 27.36 px. This measures geometry.
It leaves lighting, actual pose contact and occlusion for the engine check.

Use the original run 15-b sources, its existing MPFB installation and Blender
5.3 for a rebuild. Use fresh output folders. The body pass redirects the
original builder's outputs to scratch and keeps only the six alternate
skeletal meshes and their manifest. New FBX timestamps can change the pins.

```powershell
$flags = @('-b','--factory-startup','--python-exit-code','1','-P')
& $blender @flags tools/art/court/crew_export.py -- $source Saved/Court/Rebuild1031/Props
& $blender @flags tools/art/court/crew_back.py -- $source Saved/Court/Rebuild1031/Backs
```
