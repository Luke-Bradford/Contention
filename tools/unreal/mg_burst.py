"""Rules for binding Codex's crew MG burst (#1075, Part of #904): plain Python, no editor, tested by test_mg_burst.py.

Codex's private pack (tools/art/court/MG_BURST.md, read-only to this lane) is Saved/Court/Burst904:
  mg_burst.png        2048 px, 8 x 8 tiles of 256 px, straight alpha, linear emissive: five takes of a firing MG as six 10 ms
                      exposures seen from the side (cells 12 t .. 12 t + 5) and from the front (12 t + 6 .. 12 t + 11), then
                      three tracer streak masks (60 core, 61 halo, 62 afterglow) and an end-on dot (63)
  burst.json          that layout, with the atlas's sha256
  shot_mg/cuts.json   twelve 820 ms mono edits of the #353 MG recording, three per distance layer, with their sha256: each has
                      three attacks 70 ms apart, matching the three visual rounds of one Shot
tools/art/court/mg_release.json (in git) pins burst.json and cuts.json. setup_mg_burst.py imports the pack by the names made
here; ContentionVfxComponent and ContentionAudioComponent load them by the same names.
"""
import hashlib
import json
import re

# The C++ contract: ContentionVfx::MgBurstMaterialPath (ContentionVfxTests.cpp checks the same string).
FX_ROOT = "/Game/Fx"
TEXTURE = "T_FxMgBurst"
MATERIAL = "M_FxMgBurst"
# The C++ contract: ContentionAudio::BurstFolder and BurstMetaSoundName.
AUDIO_ROOT = "/Game/Audio"
SET = "shot_mg"
BURST_FOLDER = "burst"
LAYERS = ("close", "mid", "far", "distant")
TAKES = 3   # sound edits per layer; edit k of every layer is one MetaSound
ATLAS = {"texture": "mg_burst.png", "tile_px": 256, "grid": [8, 8], "alpha": "straight", "colour": "linear emissive",
         "frame_s": 0.01, "duration_s": 0.06}
VISUAL_TAKES = 5
EXPOSURES = 6
STREAK_CELLS = {"core": 60, "halo": 61, "afterglow": 62, "end_on": 63}
FOOT_V = 0.9609375   # the side view's and the streaks' pivot (ContentionVfxComponent FlipFootDrop + 0.5)
WAV = re.compile(r"(close|mid|far|distant)/single/mg_(close|mid|far|distant)_([0-9])\.wav")
SHA = re.compile(r"[0-9a-f]{64}")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def material_path():
    return f"{FX_ROOT}/{MATERIAL}"


def texture_path():
    return f"{FX_ROOT}/Textures/{TEXTURE}"


def burst_dir():
    return f"{AUDIO_ROOT}/{SET}/{BURST_FOLDER}"


def metasound_name(take):
    """MS_shot_mg_burst_<k>: one edit, its four distance layers mixed by the voice's gains like MS_shot_mg."""
    return f"MS_{SET}_{BURST_FOLDER}_{take}"


def check_release(release, read):
    """release: mg_release.json. read(rel) -> bytes of a file in the pack. Raises ValueError unless burst.json and
    shot_mg/cuts.json are the released ones. Returns (burst, cuts) parsed."""
    hashes = release.get("sha256", {})
    out = []
    for rel in ("burst.json", "shot_mg/cuts.json"):
        want = hashes.get(rel)
        if not isinstance(want, str) or not SHA.fullmatch(want):
            raise ValueError(f"mg_release.json has no sha256 for {rel}")
        data = read(rel)
        if sha256(data) != want:
            raise ValueError(f"{rel}: sha256 {sha256(data)} is not the release's {want}")
        out.append(json.loads(data.decode("utf-8")))
    return out[0], out[1]


def check_atlas(burst, atlas_bytes):
    """The layout the C++ cell maths assumes (ContentionVfx::MgBurstCell), and the atlas's own hash."""
    for key, want in ATLAS.items():
        if burst.get(key) != want:
            raise ValueError(f"burst.json {key} is {burst.get(key)!r}, the binding assumes {want!r}")
    if sha256(atlas_bytes) != burst.get("sha256"):
        raise ValueError(f"{ATLAS['texture']}: sha256 {sha256(atlas_bytes)} is not burst.json's {burst.get('sha256')}")
    clips = {(c.get("take"), c.get("view")): c for c in burst.get("clips", [])}
    for take in range(VISUAL_TAKES):
        for view, offset, pivot in (("side", 0, [0.5, FOOT_V]), ("front", EXPOSURES, [0.5, 0.5])):
            c = clips.get((take, view))
            want = {"start": 12 * take + offset, "count": EXPOSURES, "pivot_uv": pivot}
            if c is None or any(c.get(k) != v for k, v in want.items()):
                raise ValueError(f"burst.json take {take} {view}: {c!r}, the binding assumes {want}")
    if len(clips) != 2 * VISUAL_TAKES:
        raise ValueError(f"burst.json has {len(clips)} clips, the binding assumes {2 * VISUAL_TAKES}")
    streaks = burst.get("streaks", {})
    for name, cell in STREAK_CELLS.items():
        pivot = [0.5, 0.5] if name == "end_on" else [0.5, FOOT_V]
        s = streaks.get(name)
        if not s or s.get("cell") != cell or s.get("pivot_uv") != pivot:
            raise ValueError(f"burst.json streak {name}: {s!r}, the binding assumes cell {cell} pivot {pivot}")


def wav_plan(cuts):
    """[(rel, sha, layer, take, folder, name)]: each of the twelve edits, where it is imported. Raises ValueError unless there
    are exactly TAKES edits per layer, numbered 0..TAKES-1, with sane names and hashes."""
    files = cuts.get("files")
    if not isinstance(files, dict):
        raise ValueError("cuts.json has no files")
    plan = []
    seen = set()
    for rel in sorted(files):
        m = WAV.fullmatch(rel)
        if not m or m.group(1) != m.group(2):
            raise ValueError(f"cuts.json file {rel!r}: not <layer>/single/mg_<layer>_<k>.wav")
        layer, take = m.group(1), int(m.group(3))
        if take >= TAKES:
            raise ValueError(f"cuts.json file {rel!r}: edit {take}, the binding plays 0..{TAKES - 1}")
        sha = files[rel].get("sha256") if isinstance(files[rel], dict) else None
        if not isinstance(sha, str) or not SHA.fullmatch(sha):
            raise ValueError(f"cuts.json file {rel!r}: no sha256")
        seen.add((layer, take))
        plan.append((rel, sha, layer, take, f"{burst_dir()}/{layer}", f"mg_{layer}_{take}"))
    want = {(layer, take) for layer in LAYERS for take in range(TAKES)}
    if seen != want:
        raise ValueError(f"cuts.json edits {sorted(seen)}: the binding needs {sorted(want)}")
    return plan


def metasound_layers(plan):
    """{take: {layer: asset path}}: the waves of each burst MetaSound, every layer present."""
    out = {}
    for _, _, layer, take, folder, name in plan:
        out.setdefault(take, {})[layer] = f"{folder}/{name}"
    return {take: {layer: out[take][layer] for layer in LAYERS} for take in sorted(out)}


# Codex's sampler (tools/art/court/mg_import.py, the GPU-checked staging material): Pick = (cell + 0.5) / 64 picks the tile;
# both trilinear taps are kept inside it (the margin grows with the mip level), so a 7 px flash never draws its neighbours.
SAMPLE_HLSL = """
float cell = floor(saturate(Pick) * 63.99);
float2 tile = float2(fmod(cell,8.0),floor(cell/8.0));
float2 dx = ddx(LocalUV * 256.0);
float2 dy = ddy(LocalUV * 256.0);
float level = min(5.0, 0.5 * log2(max(1.0,max(dot(dx,dx),dot(dy,dy)))));
float margin = 0.501 * exp2(ceil(level)) / 256.0;
float2 uv = (tile + clamp(LocalUV, margin, 1.0-margin)) * 0.125;
float4 sampleRGBA = Texture2DSampleLevel(Sheet, SheetSampler, uv, level);
return sampleRGBA * float4(GainR, GainG, GainB, Strength);
"""
CUSTOM_DATA = ("GainR", "GainG", "GainB", "Strength", "Pick")   # the five per-instance floats, in order
