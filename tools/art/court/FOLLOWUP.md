# Supplementary effects art

Run `python tools/art/court/combat_followup.py` with NumPy and Pillow installed.
Open `Saved/Court/Combat/Followup/index.html` to scrub the colour fallbacks.
The browser shows the stored bytes without the game's emissive response.
Use followup.json for the playback times and hashes of the files in Textures.
Keep the original combat package and live effects untouched.

All thirteen clips follow [COMBAT.md](COMBAT.md). Each sheet is 2048 square,
with 64 frames at 256 square, row-major from top left and straight alpha.
The pivot is (0.5, 0.9609375). Rotate the local upward direction in the
presenter. The three flash variants, cookoff_jet and building_fire are
linear emissive. The five surface puffs, collapse_dust and the two smoke
fallbacks are sRGB. The oil_column and building_smoke loops each have two
linear light-response sheets with the same alpha, right/left/top and
bottom/back/front. Only those two columns and building_fire loop. Replay
the jet from events as needed.

Use puff_dust for dry tracks and light soil, puff_dirt for darker earth.
The five puffs have an eight-pixel clear gutter even after fragment
compositing. Reimport those and building_fire. The material edge mask
can be evaluated with and without the fallback. The combat importer now
sets instanced static mesh usage on M_Loam including existing materials.

These are authored visual durations for review. Inspect mip bleed, motion
and emissive exposure at both game heights. The local review does not
exercise Niagara, the building states or vehicle events.
