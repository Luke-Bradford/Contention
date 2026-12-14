# Collar and belt fitting

The current gallery uses [the glove and helmet refit](GLOVE.md)
on top of this work. The measurements below describe the collar study.

On the private overview choose **Infantry → Collars and belts → Compare**.
The same people carry the same bags on both sides. Check the spot just above
the dry bag and between the shoulders of the EDP character. Each belt has
a full pocket and a narrower one with a folded closure.

**Individual kit** holds the body changes constant while varying the
[appearance per person](MARCH.md). The two front cameras stand outside the
shop so the door frame no longer obscures the group. Both trios are posed
with empty hands. **Pack details** keeps the four close views and two side
views. **Squad uniforms** shows moving ADC and EDP units on the private
Battle map. It compares the refit against the original game bodies from
the [earlier live comparison](SLEEVE.md). The game chooses one kit per
role in this build. Moving people may be in different positions.

## What changed

Three inner layers crossed the fabric on the back of the neck. One ADC
panel reached 79 mm behind the character origin in the bind pose where
the outer fold reached about 68 mm. I tucked in the old panels, removed
a rigid duplicate piece on EDP, built folded collars with a turned edge
and distributed their weights between the neck and upper spine. I replaced
both rear belt pockets with soft shells and separate flaps and rebaked
contact shading for the new parts. The 55 small UV repairs across all
six exports preserve atlas cells. The largest allowed change along either
axis is 0.001. No additional material slots, textures or bones are needed.

| First role | Close triangles | Middle triangles | Far triangles |
|---|---|---|---|
| ADC | 28,902 → 30,570 | 5,547 → 5,899 | 1,500 |
| EDP | 26,510 → 27,660 | 5,318 → 5,612 | 1,507 |

The two nearer levels carry the new cloth. The far geometry stays as it
was. The count increase needs a performance check before extending this
work to other roles.

## Evidence and limits

- In Blender I replayed the existing component-space transforms on the
  four-weight skinning. On **each** of the four meshes with a separate
  collar, the outer centre back intersected underlying clothing in 855
  of 855 original samples and none of 855 refitted samples. These samples
  cover walking, running, idle, kneeling, prone and crawling. The check
  excludes the folded return, the seam at the shoulder and the tucked
  base. Contacts between folded layers are intentional. Animation blends,
  falls and all-around clearance still need a live check.
- The four optional bags passed the fixed support and moving-body checks
  at all three detail levels. I reopened every FBX and checked hierarchy,
  bone transforms, both material slots, UV area under half precision and
  normalized weights. The two private levels and all supporting assets
  retain the source hashes. The commandlet verified the saved cast, clip
  times, materials and attachment transforms after reimport.
- The two 25-camera runs compare the same six poses. The extra return
  shot tests consistency. Four matching old-body cameras isolate the fit.
  Ten live comparisons show both sides including 40 and 90 m with the
  team overlay off and on. These use the pinned private build. This does
  not establish cost or correct selection in the latest shared runtime.
- The rear collar is clearer. Both fronts still show stiff, dark gloves
  and rigid chest pockets. The helmet bands lift away from the sides.
  Some pocket piping disappears and the ADC belt cuts into the tunic
  during movement. Continue with the fit of those pieces. The broader
  [visual review](PRODUCTION.md) remains open.

## Private rebuild

Start with the intact March copies, sources and captures, the two
uniform studies and the matching UE 5.8 build. Use the creation commands
once for fresh trials. The reference launcher reads the existing
March project. All four launches take the shared editor reservation.

```powershell
$art='tools/art/court'
$blender='D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
python "$art/seam_project.py" Control --create
python "$art/seam_project.py" Individual --create
& $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/seam_export.py"
& $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/seam_readback.py"
& "$art/seam.ps1" -Mode Individual
& "$art/seam.ps1" -Mode Control
& "$art/seam_field.ps1" -Mode Individual
& "$art/seam_reference.ps1"
python "$art/seam_bundle.py"
python "$art/gallery.py"
```

`Saved/Court/Field/Seam/tailoring.zip` contains the two replacement
character packages, six source FBXs and a manifest. Apply only to a
closed, disposable copy after the matching Sleeve archive. The optional
March archive supplies the individual kit. Keep shared content untouched.
