# Curved knee pads and ankle motion

Open `Saved/Art/index.html`. In **Infantry → Boots and knees → Compare**,
start with **ADC front**. Look for two shallow grooves in a worn oval face
with a sand canvas border. EDP has a darker, slightly pinched shell with
vertical grooves. Compare **ADC shin** and **EDP shin** for the trailing
foot, the trouser bend and the height of the knee above the track.
**Heel** shows the walking pose and **Trio** gives the wider kneeling view.
The right EDP knee still floats. Grass obscures part of the EDP view.

## Keeping variation stable

**Infantry → Individual kit → Compare** keeps six actors, two role-zero
meshes, the pose times and lighting fixed. It changes the clothing and
luggage of each person. [Roster IDs](march_cast.py) give stable choices
for print, tone, soil and load. [The knee material](bend.ush) uses those
same choices to vary dye and grime. The wear follows the cloth as the
leg bends. The [pack comparison](STRIDE.md) still isolates the earlier
bag revision. The Bend trial used its own role-zero bodies. [The current
movement footage](STEPS.md) uses the earlier Cuff models. **Squad uniforms** compares with the Carry
capture before both the boot and pad work. Its ADC close angle shows
one boot in full and only the top of the nearer knee. Use the fixed
shin views to isolate the pad and ankle changes. Individual kit
selection for moving groups is open.

**Village → Nine houses → Compare → All nine** shows the equivalent
[street study](BANK.md) in Blender. A street and permanent parcel number
seed the palette and parts separately. [Neighbour rules](bank_plots.py)
space out the porch types, chimneys and wall colours. The shutters,
boxes, repairs and weather each need an appropriate location.
**Cottages and houses** changes roof height too.

The [repeat tests](test_repeat_variation.py) resolve 4,096 addresses,
clear the lookup cache and load the street again in shuffled order. The
same test suite resolves 4,096 soldier IDs for each faction, serialises
their appearances, reads subsets and adds a recruit. These are tests
of cosmetic records. The checks say nothing about draw cost, visible
distinctness at scale or in-game restoration. Only the review examples
were rendered.

## Team contrast

The [distance check](bend_distance.py) repeats the pack centre samples
from [Stride](STRIDE.md). It subtracts the brightest EDP pack sample
from the dimmest ADC sample for each view. Larger positive values mean
more separation on that small patch. The camera and light are paired.

| Height and light | Repeated kit | Individual kit |
|---|---:|---:|
| 40 m under cloud | 50.98 | 16.59 |
| 40 m in low sun | 26.32 | 8.18 |
| 90 m under cloud | 41.55 | 12.47 |
| 90 m in low sun | 31.44 | 6.22 |

Individual kit narrowed the margin in all four views. At 90 m the
samples can include ground or straps. Check against more terrain and
ask Luke to judge team recognition before broadening the colour ranges.

## Knee and ankle checks

The [pads](bend_pad.py) replace three disconnected pieces per knee on
the close model and two at each lower level. A closed shell blends across
thigh and calf. It has a backing that crosses the cloth on purpose,
a binding, a raised edge and a rounded face. The six finishes share the
existing material slot and UV channels. [Boot weights](bend_boot.py)
gradually transfer the ankle to the shin. All original boot points, sole
weights below 32 mm and toe influences remain in place.

The Blender checks [reopen the FBXs](bend_readback.py), compare 53 bones,
check the six mesh exports and replay the saved joint matrices. Each
model, side and detail level uses 45 Walk, 45 Run, 240 Idle, 239 Prone,
239 Kneel and 47 Crawl samples. The [contact check](bend_contact.py)
found contact between pad and cloth, no cloth through the raised rim
or face, no detached boot parts and contact at the trouser cuff.
[Boot motion](bend_motion.py) found no upper crossing into the sole.
The maximum increase in length of any boot edge is in millimetres.

| Faction and detail | Triangles | Right boot in Kneel before | Right boot in Kneel now | Either boot in any sampled clip now |
|---|---:|---:|---:|---:|
| ADC close | 33,992 | 30.35 | 10.16 | 11.78 |
| ADC middle | 6,204 | 31.42 | 17.60 | 17.60 |
| ADC far | 1,544 | 42.32 | 25.89 | 25.89 |
| EDP close | 30,779 | 29.54 | 10.06 | 11.11 |
| EDP middle | 6,069 | 30.45 | 17.65 | 17.65 |
| EDP far | 1,515 | 41.13 | 25.30 | 25.30 |

The footprint in Walk stayed within 0.002 cm of the previous vertical
samples. The lowest point still dips up to 3.4 cm below the actor origin.
The lowest point on the right pad in Kneel at close detail ranges from
0.46 to 0.65 cm above the origin for ADC and 8.00 to 8.14 cm for EDP.
These are local heights. The actual surface and actor placement matter.
Check the legs together on slopes, during transitions and in falls.
The trousers still need a softer calf outline and convincing compression
at the tucked cuff. No animation or shared project packages changed.

## Private reproduction

Use the matching [Stride projects](STRIDE.md) and their pinned engine.
Create each independent copy once. Keep the offscreen Unreal runs serial.
The two kneeling copies change only the private level. They use the same
six actors and sample frames 199, 45 and 145 for each team.

```powershell
$art='tools/art/court'
$blender='D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
foreach ($mode in 'Reference','Individual','Control') {
    python "$art/bend_project.py" $mode --create
}
foreach ($job in 'export','readback','motion','contact') {
    & $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/bend_$job.py"
}
& "$art/bend_pose.ps1" -Mode Reference
& "$art/bend.ps1" -Mode Individual
python "$art/bend_project.py" Kneel --create
& "$art/bend_pose.ps1" -Mode Kneel
& "$art/bend.ps1" -Mode Control
& "$art/bend_field.ps1" -Mode Individual
python "$art/bend_distance.py"
python "$art/current_infantry.py"
python "$art/bend_bundle.py"
```

The local archive `Saved/Court/Field/Bend/bend.zip` contains the updated
bodies, clothing and luggage materials, six FBXs, shader inserts and a
manifest. Apply over the existing Sleeve and March packages in a closed
disposable copy at the matching build. Preserve paths. The archive omits
the test maps and engine. The two lineups check all 39 camera positions.
The gallery shows eight of the 18 matched leg views.
