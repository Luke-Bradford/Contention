# ADC and EDP uniforms in Battle

For the latest uniforms open **Saved/Art/index.html → Infantry** and use
[Collars and belts](SEAM.md). This earlier comparison used two private
copies of the playable Battle map. The main checkout still has the original
characters. The first role for each of ADC and EDP is the scope of this study.
The six factions are defined in [factions.json](../../../data/factions.json).

- **Squad uniforms** shows live groups and individuals, including the
  original team overlay at 40 and 90 m of camera height. Select an untinted
  view and its matching tint view for the same camera and overcast light.
  Squads move while the game runs. Poses and positions can differ. The EDP
  group moves away from its starting point, so these use the early cameras.
- The archived **Two uniforms** capture shows the same point in each faction's walk, at 41% of
  the clip. These are two posed character models outside the shop. Their
  hands are empty. Use the backs and close views to inspect the collar,
  elbow and shoulder, then pull back to the 40 and 90 m game cameras.
  The two lights are overcast and low sun.
- **Uniform variations** and **Pack variations** are separate tests with
  multiple copies of one body. [The cloth study](FABRIC.md) uses a stable
  garment cut. [The pack study](LOADS.md) keeps an individual choice
  through changes to a test roster. Neither choice is wired to a live
  soldier ID yet. The new characters use one default per role.

## What changed

The ADC source is the [Kit](KIT.md) character based on the original Run 15B
MPFB delivery. The EDP source is that delivery's own EDP 0 character. Both
retain their bodies, bone lengths, face, animations and physics assignments.
The source and credits remain under D:/Contention/work/assets-r15-soldiers-b.
ADC starts from its private Kit baseline. EDP starts from its installed
material and mesh. The paired runs include geometry and material changes.

A seam under the arm had abrupt changes in skin weights. Some adjacent
points followed different bones almost completely. [The fitting step](sleeve_skin.py)
distributes the transition along connected jacket edges. It keeps the
existing elbow bends on the coarse meshes. [The export](sleeve_export.py)
rounds the sleeves, reshapes the knee pieces and gathers the cloth above
the boots. It replaces the protruding rigid elbow ovals with reinforcement
on the sleeve. The collars use different rises and profiles in the two
nearer levels. The ADC bag uses the previous 35 mm lift at its lower edge.

[The role settings](sleeve_roles.json) specify the current kit texture sets
and collar dimensions. The [material](sleeve_import.py) reads the palette
and organic or digital print style for each faction. ADC is sand and olive.
EDP is a smaller grey-green print. The [cloth](sleeve.ush) uses the existing
kit textures, scuffs, knit neck panels and wear. The first revision covered
the EDP bands because they share the main fabric texture. The revised
material extracts the dyed regions from that texture before replacing the
surrounding print. The blue square has a separate area of the ADC atlas.

## What the checks measure

| Model | Near triangles | Middle | Far | Maximum extra length near | Middle | Far |
|---|---:|---:|---:|---:|---:|---:|
| ADC 0 | 28,902 | 5,547 | 1,500 | 245.5 → 63.9 mm | 201.8 → 93.7 mm | 175.0 → 153.0 mm |
| EDP 0 | 26,510 | 5,318 | 1,507 | 237.3 → 63.9 mm | 202.6 → 110.6 mm | 185.1 → 157.7 mm |

The measurement is the largest increase in length of an edge on a selected
jacket region relative to its own rest length. Edges on coarse meshes
span more cloth. Compare within each column. The [pose reader](sleeve_pose.py)
records each rig's walk, run, idle, kneel, prone and crawl clips, 855 frames
each across those six clips. The offline comparison uses linear skinning.
No motion blend, active LOD choice or runtime frame time is established here.

[FBX readback](sleeve_readback.py) checks all six exports against their
respective originals, including 53 bone names, parent order, transforms,
weights, material slots, two UV channels and the new collar UVs at half
precision. The first Blender save reported a denied optional thumbnail
in the Windows profile. The actual project files and exports were saved
under Saved and hashed. Unreal logged a deprecation warning for creating
the skeletal mesh editor subsystem. Review before upgrading the editor.

The [gallery check](sleeve_check.py) checks both project trees, material
bindings, fixed poses, frame times, camera metadata, the game data hash
and the long-run hash at tick 1200. It compares the areas and overlap
of the blue patch and two red bands on the posed originals and revised
uniforms. It excludes cameras where the live squad has already moved on.
The cameras with tint use the same lighting as the untinted comparison.

## Remaining work

The neck cloth can intersect the underlying ADC collar. The trouser legs
still catch bright highlights. EDP's pack has a simple box outline. Review
hands, helmet band clearance, head angle and boot contact on moving figures.
At 90 m the colour overlay matters more than small changes to the clothing.
Check moving LOD transitions, shading cost, joints during animation blends
and several independent appearances in one squad with Claude. Luke's
visual review remains open. The other roles and four more factions remain
in [production](PRODUCTION.md).

## Rebuild privately

Start with the intact [Tilebed](TILEBED.md) project and matching UE 5.8
runtime. The two copy steps are for fresh trials. Use the shared editor
reservation in the launch scripts. Keep all generated assets private.

```powershell
$art='tools/art/court'
$blender='D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
python "$art/sleeve_project.py" Control --create
python "$art/sleeve_project.py" Tailored --create
& "$art/sleeve_pose.ps1"
& $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/sleeve_export.py"
& $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/sleeve_readback.py"
foreach ($mode in 'Control','Tailored') {
    & "$art/sleeve.ps1" -Mode $mode
    & "$art/sleeve_field.ps1" -Mode $mode
}
python "$art/sleeve_bundle.py"
python "$art/gallery.py"
```

The local archive contains the two character packages, two material parents,
six FBXs and cloth sources. It relies on the matching project for the rigs,
animations, physics assets, faces and existing kit textures. The staged level
is excluded. Do not install it over the main checkout.
