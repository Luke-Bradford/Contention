# Brodek Vale cottages and barns

Use `Saved/Court/Organic/Farmsteads/farmsteads.json`. The listing
in `vale_farmsteads_release.json` should match it. For each of the
four cottages and nine barns, verify sha256 against mesh.fbx, record
against mesh.json and texture against the weather PNG. The original
Homes pair and the other 32 Intact buildings stay available separately.

Bind the intact model by map plot ID using the shared importer with
vertex colours. The origin is the polygon centre at ground level.
Use centre_m once, zero additional yaw, scale 1 and the footprint_m
sockets. Keep the surveyed doors and switch the entire model out at
the first damage swap. The open lean-tos are cosmetic and sit outside
the service gable, opposite the principal door. Check their posts
against movement and the visible ground. They add no occupancy or cover.

Use the existing Homes recipes for the source family, including its
Rain and Coat masks. Preserve UV0 to UV2. Zinc is linear RGB
(0.051, 0.049, 0.035) with roughness 0.54. For the listed weather.slots
only, multiply base colour once by 1.5 times the linear RGB sampled
from weather.file on zero-based UV3, with clamped addressing and mips.
The fitted wear, chimney positions and roof sag are included. The
package does not depend on importing the rest of the Intact trial.

## Regenerate in background Blender 5.3

Pass the pinned private Intact release as the first path. The second
path is a fresh output directory under an existing parent. In the
delivery the two folders are siblings under Saved/Court/Organic.
The listing uses weather for the PNG filename. The FBX sidecar uses
weather.file for that same name and also records the UV and slots. FBX timestamps can change the digest.
The export reads every output back into a fresh scene before publishing.
The second command generates the staging views, using the private scene
materials. Inspect silhouettes at both heights alongside the Nagodzice
aerial in the local reference set. Final acceptance needs battle shots.

```powershell
$out = 'Saved/Court/Organic/FarmCheck'
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tools/art/court/vale_farmsteads_stage.py -- Saved/Court/Organic/Intact $out
blender -b --factory-startup --disable-autoexec Saved/Court/Organic/ValeOrganic.blend --python-exit-code 1 -P tools/art/court/vale_farmsteads_proof.py -- $out
```
