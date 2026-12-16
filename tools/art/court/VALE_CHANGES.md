# Brodek Vale change viewer

Open `Saved/Art/index.html` on the art machine. **Changes** shows the
40 m village and 150 m valley captures from the battle first. Before uses
the #934 baseline, after uses the #935 capture with ground and planting.
The cottage, barn and eastern field row are separate Blender studies.
Each opens on After. Press Play to
alternate the two frames every 1.45 seconds. Select 2× to hold a central
crop through the comparison. Full PNG opens the displayed original.
Left and right arrow keys move between locations.

The 15 December comparison records an art review checkpoint. The earlier
study is the unmodified ValeOrganic scene. The updated study substitutes
the Farmsteads FBXs and their individual weather maps, uses the original
Homes 2K ambientCG colour, roughness and normal maps and adds the Copse
placements. The staging material uses the Homes tint and vertex colours.
The final Unreal shaders, damage swaps and lighting remain to be checked
in battle. The status describes the saved checkpoint.

## Produce a fresh set

For the battle set, run `node tools/art/court/vale_battle_pairs.cjs <934-before> <935-after> <new-folder>`
with Playwright and Edge installed. The exporter compares seed, scenario,
data hash and the 15 camera controls in both vale.log files. Inspect the
two pairs, keep views.json in vale_battle_release.json and place the new
folder at Saved/Court/Organic/BattlePairs. The gallery checks the entire
record and each individual frame against the release. Neither pair
depends on the Blender package being installed.

Use Blender 5.3 with CONTENTION_CC0 set to the existing ambientCG library.
Keep the original ValeOrganic.blend beside Homes, Farmsteads and Copse.
Run from the repository root. The #953 building and #954 tree tools
share the gallery script directory on main.

```powershell
$art = 'tools/art/court'
$out = 'Saved/Court/Organic/ReviewPairsTrial'
blender -b --factory-startup --disable-autoexec Saved/Court/Organic/ValeOrganic.blend --python-exit-code 1 -P "$art/vale_changes_render.py" -- $out $art $art
```

The renderer checks pose equality and writes a lossless PNG and a WebP
from each render result. The gallery opens one WebP and fetches the paired
frame on demand. No new Unreal asset or runtime dependency is involved.

Inspect all pairs, then publish the checked folder as
`Saved/Court/Organic/ReviewPairs` and record views.json in
`vale_changes_release.json`. Update the date, status and captions
when publishing another checkpoint. Run `python tools/art/court/showcase.py`
from the repository root. Without the private views.json the original
catalogue opens. A partial or mixed published set fails validation.
