# Chest pockets and waist fit

Open `Saved/Art/index.html` and choose **Infantry → Chest pockets → Compare**.
The two close and two angled views keep the poses, light, camera, clothes
and luggage assignments fixed. The latest side also includes the
[new sleeves and helmet profile](CUFF.md). Look at the edges of the three small flaps
and the gap between the upper pocket and the moving hand.

**Individual kit** uses the same refit on both sides of the divider. It
shows how the print, wear and luggage vary between the six posed people.
**Pack details** includes side views of the waist belt. **Squad uniforms**
shows moving infantry in a private Battle copy. These captures use one
revised role per side and the original live squad selection. Individual
luggage is still exclusive to the posed example. All the posed figures
have empty hands.

## Fit

Each old chest had three equally tall boxes, a wide upper pocket and
36 tiny blocks standing in for stitches. [The inspection](front_trim.py)
found 24 of the 36 floating clear of the fabric on each close mesh.
I removed all 72 blocks. The thread now follows the cloth around a fold
and stops at the end panels.

[The new forms](drape_cloth.py) have tapered backing, unequal gussets,
turned flap edges, narrow fabric tabs and a smaller upper pocket offset
to clear the right hand. The folds hold their shape on the upper spine.
The woven rows use the existing second UV channel. A person's saved
cloth choices affect the colour and wear of the front panels. There
are no additional texture files, bones or material slots.

The first refit revealed two separate problems. The inner strap crossed
the front of the vest and the jacket hid part of the belt as the pelvis
turned. I tucked the inner strap behind the vest and shaped the jacket
under the belt. The hem follows the pelvis. Its original influences
return progressively towards the ribs. The trouser weights stay intact.

| First role | Close triangles | Middle triangles | Far triangles |
|---|---|---|---|
| ADC | 31,834 → 32,540 | 6,021 → 6,139 | 1,500 |
| EDP | 28,922 → 29,616 | 5,716 → 5,884 | 1,507 |

## Measurements and limits

Each row below uses **855 frames** of saved transforms for walking, running,
idle, kneeling, prone and crawling. A frame counts once if one or more
surfaces cross. The checks use the same six clips that informed the fit.

| Model | Outer pocket crossings before → after | Belt and jacket crossings before → after |
|---|---|---|
| ADC close | 569 → 0 | 855 → 0 |
| ADC middle | 566 → 0 | 855 → 0 |
| EDP close | 569 → 0 | 855 → 0 |
| EDP middle | 565 → 0 | 855 → 0 |

- [Pocket replay](drape_motion.py) uses the reopened FBX pocket geometry
  in upper spine space and the changing body surfaces in the corresponding
  Blender source. It excludes the backing panel and other surfaces that
  move rigidly with the same joint. It also checks all four pockets against
  one another. Contact between parts of the same pocket is intentional.
- [Belt replay](drape_waist.py) compares the hip belt with the two layers
  of the jacket near the waist in pelvis space. It excludes contact with
  trousers, legs, pocket hardware and other equipment.
- [The strap test](vest_clearance.py) compares the depth of two layers on
  the upper spine in the bind pose. At 2 mm spacing the inner strap cleared
  all 4,830 sampled points on ADC and 5,405 on EDP at each detail level.
  The strap was pulled inward 9 mm at close range and 19 mm at middle
  detail in the central area. The check excludes the sides and rear.
- [FBX readback](drape_readback.py) checks connectivity, the 53-bone
  hierarchy, the two material slots, normalized weights and both UV sets.
  The far model retains the simpler outline. These checks cannot show
  all possible cloth contact during animation blends, falls or changes
  in detail. Test the moving silhouettes and frame cost before wider use.

## Private rebuild

Keep the matching Glove trial projects, source meshes, poses, supporting
captures and UE 5.8 build. Use the two creation commands once. The four
quiet launches use the shared editor reservation. The reference launcher
reads the intact Glove lineup. Rebuild [the current fit](CUFF.md)
before refreshing the review. Use `gallery.py` for a full gallery rebuild.

```powershell
$art='tools/art/court'
$blender='D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
python "$art/drape_project.py" Control --create
python "$art/drape_project.py" Individual --create
& $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/drape_export.py"
& $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/drape_readback.py"
& $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/drape_motion.py"
& "$art/drape.ps1" -Mode Individual
& "$art/drape.ps1" -Mode Control
& "$art/drape_field.ps1" -Mode Individual
& "$art/drape_reference.ps1"
python "$art/drape_bundle.py"
```

If the review reports `Revisit changed`, compare the first group image
with the return to that camera, including the background. In one Control
run the upper background changed while the middle of all six uniforms
stayed within two levels of their mean colour on a 0–255 scale. Re-run
the affected lineup and check both frames again. After recapturing
Individual, also refresh its moving squad views to match the new import.

The local package `Saved/Court/Field/Drape/pockets.zip` contains two
skeletal mesh packages, four cloth parents, six FBXs, both shader inserts
and a manifest. Apply it over the matching Sleeve and March archives, in
that order, in a closed disposable project with the original paths.
The collar and glove changes are already included. Keep shared content
untouched.
