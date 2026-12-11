# Sources

Read this only to check where a value comes from. The 2026-12-11 research notes are committed under
`docs/research/art-2026-12/`: `audit.md` (what the pipeline does), `audit-verify.md` (its independent check; it wins
where they differ), `unreal.md`, `blender.md`, `engine-inventory.md`, `community.md`, `outside-review-plan.md` (the
outside reviewer's gap ranking, town-edge build breakdown and skill faults), and `skill-critique.md` (the independent
critique of this skill's first draft). Older notes: `docs/research/art/01-04`.

## Project files ([disk])

- Camera bands, FOV, soldier tint settings: `Config/DefaultGame.ini`; pitch blend:
  `Source/Contention/Private/ContentionCameraSettings.cpp`; `Contention.SoldierTint`:
  `Source/Contention/Private/ContentionBattleView.cpp`; capture size: `tools/unreal/ContentionCapture.ps1`; look-shot
  pitch: `tools/unreal/run_village_look_shots.ps1`.
- Render settings and the #609 frame times: `Config/DefaultEngine.ini`. Plugins: `Contention.uproject`.
- Pipeline: `tools/art/pipeline/` (`assetlib.py`, `kitrun.py`, `kitbatch.py`, `handoff.py`, `compare_sheet.py`,
  `street_preview.py`), tests `tools/art/test_pipeline.py`; import: `tools/unreal/import_street_assets.py`,
  `tools/unreal/street_manifest.py`, `tools/unreal/setup_buildings_r20.py`.
- Construction data: `data/constructions.json`, `data/maps/*/map.json`; destruction decision:
  `docs/research/37-destruction.md`.
- Current faults (terrain, light, materials, vegetation, vehicles, soldiers): `docs/research/art-2026-12/audit.md` and
  `audit-verify.md`.
- Engine: `D:/UE/5.8/Engine` (plugin descriptors, `Config/BaseScalability.ini`, `Config/BaseEngine.ini`, renderer
  source, Interchange pipeline headers); Blender 5.3 RNA read headless for this skill.

## Official documentation ([doc])

- Exposure, local exposure: https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine ;
  physical units: https://dev.epicgames.com/documentation/en-us/unreal-engine/using-physical-lighting-units-in-unreal-engine
- EV100 table and incident-light meter equation: https://en.wikipedia.org/wiki/Exposure_value
- Sky atmosphere, aerial perspective, height fog: https://dev.epicgames.com/documentation/unreal-engine/sky-atmosphere-component-in-unreal-engine
- Volumetric fog limits, Local Fog Volume for top-down: https://dev.epicgames.com/documentation/unreal-engine/volumetric-fog-in-unreal-engine
- Lumen: https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine ,
  https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-performance-guide-for-unreal-engine ,
  https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-global-illumination-and-reflections-in-unreal-engine
- Virtual shadow maps: https://dev.epicgames.com/documentation/en-us/unreal-engine/virtual-shadow-maps-in-unreal-engine
- Filmic tonemapper: https://dev.epicgames.com/documentation/en-us/unreal-engine/color-grading-and-the-filmic-tonemapper-in-unreal-engine
- Nanite: https://dev.epicgames.com/documentation/en-us/unreal-engine/nanite-virtualized-geometry-in-unreal-engine ,
  https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-naniteenabled-content ,
  https://dev.epicgames.com/documentation/en-us/unreal-engine/nanite-foliage
- RVT: https://dev.epicgames.com/documentation/en-us/unreal-engine/runtime-virtual-texturing-in-unreal-engine ;
  decals: https://dev.epicgames.com/documentation/en-us/unreal-engine/decal-materials-in-unreal-engine
- Physically based base colours, metallic 0 or 1: https://dev.epicgames.com/documentation/en-us/unreal-engine/physically-based-materials-in-unreal-engine ;
  albedo validator ranges: https://docs.unity.com/en-us/engine/current/manual/materials-and-shaders/materials/troubleshooting/material-validator-validate
- Python: https://dev.epicgames.com/documentation/en-us/unreal-engine/scripting-the-unreal-editor-using-python ,
  https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PostProcessSettings ,
  https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MaterialEditingLibrary ;
  custom data: https://dev.epicgames.com/documentation/en-us/unreal-engine/storing-custom-data-in-unreal-engine-materials-per-primitive
- Impostor Baker: https://dev.epicgames.com/documentation/en-us/unreal-engine/impostor-baker-plugin-in-unreal-engine ;
  PVE and Fab: https://dev.epicgames.com/documentation/unreal-engine/procedural-vegetation-editor-in-unreal-engine
- Screenshot comparison: https://dev.epicgames.com/documentation/en-us/unreal-engine/screenshot-comparison-tool-in-unreal-engine ;
  warm-up frames: https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MovieGraphWarmUpSettingNode
- Geometry collections: https://dev.epicgames.com/documentation/en-us/unreal-engine/geometry-collections-user-guide
- Blender bevel shader highlight: https://docs.blender.org/manual/en/latest/render/shader_nodes/input/bevel.html

## Practitioners, studios, forums ([practice])

- Lighting with photography principles (Magnopus): https://www.magnopus.com/blog/lighting-in-unreal-with-photography-principles
- Landscape tiling techniques (Mason Stevenson): https://masonstevenson-dev.github.io/posts/2024-09-20-LandscapeTilingTechniques
- Ghost Recon Wildlands terrain and vegetation: https://80.lv/articles/landscape-and-material-pipeline-of-ghost-recon-wildlands/ ,
  https://80.lv/articles/vegetation-generation-in-ghost-recon-wildlands
- The Division clutter: https://80.lv/articles/optimisation-of-content-and-levels-in-the-division
- THE FINALS buildings: https://www.sidefx.com/community/making-the-procedural-buildings-of-the-finals-using-houdini/
- Realistic real-time scenes: https://80.lv/articles/secrets-of-realistic-look-in-real-time-scene/ ,
  https://80.lv/articles/achieving-realism-in-open-world-environments/
- Vehicle paint stacks: https://80.lv/articles/creating-game-ready-fictional-military-vehicle-in-3d ,
  https://80.lv/articles/graphite-from-world-of-tanks-breakdown/
- CoH3 dirt: https://gamingbolt.com/company-of-heroes-3-developer-diary-discusses-art-and-authenticity-including-realistic-dirt ;
  Oxide: https://80.lv/articles/how-oxide-games-is-making-a-next-gen-rts-with-ashes-of-singularity-ii
- Building physics of streaks: https://www.buildingscience.com/documents/published-articles/pa-1904-how-look-house-building-scientist-part-4-water ;
  rising damp: https://www.designingbuildings.co.uk/wiki/Rising_damp
- Texel density (CryEngine): https://www.cryengine.com/docs/static/engines/cryengine-5/categories/23756816/pages/25535458
- Forums (single or several users): hardware Lumen (Epic staff) https://forums.unrealengine.com/t/lumen-performance-less-relies-on-hwrt-in-5-7/2731297 ;
  canopy over-occlusion https://forums.unrealengine.com/t/foliage-shading-issue-with-lumen-and-distance-fields/1501931 ;
  WPO and shadows https://forums.unrealengine.com/t/vsm-with-nanite-foliage-wpo/776406 ;
  Interchange normals (Epic staff) https://forums.unrealengine.com/t/ue-5-5-interchange-throws-away-imported-mesh-normals-really-bad-default/2313203 ;
  vertex colour encoding https://forums.unrealengine.com/t/vertex-colors-are-interpreted-as-srgb-instead-of-linear-when-building-a-static-mesh-from-mesh-description/2729016 ;
  one shot per tick https://forums.unrealengine.com/t/how-to-wait-for-take-high-res-screenshot/139285 ;
  PCG from Python https://forums.unrealengine.com/t/generate-pcg-through-python-script/2053107/1 ;
  mesh decals https://forums.unrealengine.com/t/mesh-decals-never-culling/1170670 ;
  root proxy destruction https://forums.unrealengine.com/t/ue-5-5-chaos-destruction/2062915

## Starting values ([estimate]) and provisional gates

Most come from `docs/research/art-2026-12/outside-review-plan.md` sections 2-5, `blender.md` sections 1-8 and
`unreal.md` sections 1-8 (the authors' judgement), and from the previous version of this skill. Provisional gate
numbers were set by the lead from those sources; changes go through the lead.
