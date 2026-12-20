# Partial collapse on two Vale houses

Part of #1196 and #916. The battle already resolves the fallen side and looks up these exact meshes. The art does not decide where a hit landed. Each side is a distinct authored result. Repeating the same side on the same model repeats that result. This delivery supplies no moving fragments, forces, new cover, sound or fire.

| Vale feature | Source | South down | North down |
|---|---|---|---|
| west_2 | village_house_1 | SM_village_house_1_s3_low | SM_village_house_1_s3_high |
| orchard_farm_home, dairy_home, mill_home | farmhouse | SM_farmhouse_s3_low | SM_farmhouse_s3_high |

Both plans are wider east to west. Low is smaller simulation Y, hence positive Unreal Y. The split bisects the bounding box. The pivot is the area centroid. For the L-shaped farmhouse this leaves very different floor areas standing in the two outcomes. Do not centre the meshes on their bounds or scale them down to include the spilled bricks. The footprint sockets mark the original extents. Outlying chips are cosmetic and expect the usual 10 cm plinth sink.

## Local handoff to Unreal

Use `Saved/Court/Course916Kit` on the art machine. Keep binary files out of git. Verify the five top-level files against `course_release.json` and the four prebuilt packages against `course_install.json`, all SHA-256 relative to that folder. The Unreal lane owns promotion of only those four files below `Install/Content/Environment/Buildings/Meshes` to the same folder below project Content. They require the installed run-20 `MI_B_<model>_<set>` instances in `/Game/Environment/Buildings/Materials`. No new material, staging folder, config or loader is required.

| Asset suffix | Source triangles | Surviving window sockets |
|---|---:|---:|
| village_house_1_s3_low | 17,783 | 7 |
| village_house_1_s3_high | 16,455 | 8 |
| farmhouse_s3_low | 15,863 | 8 |
| farmhouse_s3_high | 19,891 | 8 |

Each has six slots and two footprint sockets. The sockets retain complete standing ground-floor openings. Broken glazing, roof and sheet metal are omitted. Tile strips, joists, partitions, piers and loose masonry are static. Upper surfaces can catch dynamic light and smoke. There is no baked flame. Some plaster and window frames still read too clean. The split remains unusually straight at 150 m.

## Reproduction

From the repository root, use a new output folder and the original private run-20 source. The exporter checks both original GLB hashes and the matching map outlines.

```powershell
python -B tools/art/court/course_export.py D:/Contention/work/assets-r20-map01-buildings Saved/Court/CheckCourse
python -B -m unittest discover -s tools/art/court -p test_course.py
```

Use a physical, disposable UE 5.8 Reload project directly under a study directory in `Saved/Court`. Use Python, Interchange, ProceduralMeshComponent and EditorScriptingUtilities. Stage a copy of the two intact house meshes with their materials and textures. Use the shared editor lock and leave 60 seconds free between commandlets. Do not run inside the game project.

With `tools/art/court` and `tools/unreal` on the Unreal Python path, pass absolute pathlib paths to `course_import.run(study_directory, export_directory)`. The importer requires empty target names. Close the editor. Copy only the four saved mesh packages into another clean project with the same intact dependencies. Run `course_import.run(study_directory, export_directory, reopen=True)` there to check paths, bounds, Nanite, materials and socket transforms without reimporting. The install hashes identify this specific build. Unreal can assign fresh package IDs on a new import.

For the optional study, include the Vale ground material and its textures and the Vale Bough meshes with both materials. Run `course_study.record(study_directory, export_directory, new_image_directory)` on a fresh launch in place of the reopen call. It also verifies the saved mesh packages before using full-detail geometry in memory. The farm lane, plants, lights and fog are a controlled comparison. They do not replace the battle map. Compare the two alternative outcomes from one heading at a time.

## Still open

Run `tools/unreal/run_destruction_b2_shots.ps1 -Out <folder> -HoledS 60 -LowS 94 -HighS 200 -FireS 150` through the Unreal lane. Confirm the log names the expected side for the village house and farmhouse. Check the visible and occupied openings, fire origin, cover, ground contact on a slope, fog-of-war return and height switches. Check for a change in marks when the authored mesh wins over the ruin kit. Compare cost with the procedural fallback in the same fight, including multiple simultaneous collapses. Hold the other nine families for PO review of the first two in battle.
