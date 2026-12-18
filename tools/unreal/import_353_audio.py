"""Import the combat audio (#353) into /Game/Audio (Perforce, never git).

Run inside the editor under the shared editor lock:
  UnrealEditor-Cmd.exe <worktree>\\Contention.uproject -run=pythonscript -script="tools/unreal/import_353_audio.py <wav dir>" -unattended -nullrhi
<wav dir> is the output of tools/unreal/audio_prep_353.py: <set>/[<layer>/single/]<name>.wav.
Re-runnable: wavs are replaced under the same ids; an existing MS_<set> is kept (the builder cannot overwrite a saved one). Sets in data/audio.json `loop: true` get SoundWave.looping.
"""
import json
import os
import sys

import unreal

ROOT = "/Game/Audio"
WAV_DIR = sys.argv[1] if len(sys.argv) > 1 else None
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
with open(os.path.join(REPO, "data", "audio.json"), encoding="utf-8") as _f:
    CFG = json.load(_f)
LOOPS = {k for k, v in CFG["sets"].items() if v.get("loop")}


def import_waves(wav_dir):
    tasks = []
    for dirpath, _, files in os.walk(wav_dir):
        for f in sorted(files):
            if not f.lower().endswith(".wav"):
                continue
            rel = os.path.relpath(dirpath, wav_dir).replace("\\", "/")
            t = unreal.AssetImportTask()
            t.filename = os.path.join(dirpath, f)
            t.destination_path = f"{ROOT}/{rel}" if rel != "." else ROOT
            t.destination_name = os.path.splitext(f)[0]
            t.replace_existing = True
            t.automated = True
            t.save = True
            tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    done = []
    for t in tasks:
        for p in t.imported_object_paths:
            done.append(p)
    unreal.log(f"Audio import: {len(done)} of {len(tasks)} files imported")
    if len(done) != len(tasks):
        raise RuntimeError(f"Audio import: only {len(done)} of {len(tasks)} files imported")
    return done


def set_loops(paths):
    for p in paths:
        _, sep, tail = p.partition(ROOT + "/")
        if not sep:
            continue  # not under /Game/Audio
        top = tail.split("/")[0]
        w = unreal.load_asset(p)
        if isinstance(w, unreal.SoundWave):
            w.set_editor_property("looping", top in LOOPS)
            unreal.EditorAssetLibrary.save_loaded_asset(w)


if WAV_DIR:
    set_loops(import_waves(WAV_DIR))


# ---- master limiter and MetaSounds -------------------------------------------------------------------------------------------

FAILURES = []


def log(msg):
    unreal.log(f"Audio build: {msg}")


def get_or_create(tools, name, cls, factory):
    path = f"{ROOT}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.load_asset(path)
    return tools.create_asset(name, ROOT, cls, factory)


def make_limiter():
    """/Game/Audio/SM_CombatMaster: a submix (parent: the master) with a limiter on its effect chain; every sound under
    /Game/Audio is routed to it, so the sum of the voices cannot clip however many start at once. Safe to re-run: both
    assets are reused and their settings always re-applied, so a half-built earlier run is repaired."""
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    sub = get_or_create(tools, "SM_CombatMaster", unreal.SoundSubmix, unreal.SoundSubmixFactory())
    factory = getattr(unreal, "SoundEffectSubmixPresetFactory", None)
    pkg = get_or_create(tools, "SE_CombatLimiter", unreal.SubmixEffectDynamicsProcessorPreset, factory() if factory else None)
    s = pkg.get_editor_property("settings")
    s.set_editor_property("dynamics_processor_type", unreal.SubmixEffectDynamicsProcessorType.LIMITER)
    s.set_editor_property("threshold_db", -3.0)
    s.set_editor_property("attack_time_msec", 2.0)
    s.set_editor_property("release_time_msec", 120.0)
    s.set_editor_property("look_ahead_msec", 3.0)
    pkg.set_editor_property("settings", s)
    sub.set_editor_property("submix_effect_chain", [pkg])
    unreal.EditorAssetLibrary.save_loaded_asset(pkg)
    unreal.EditorAssetLibrary.save_loaded_asset(sub)
    log("limiter submix ready")
    return sub


def route_to_submix(sub):
    n = 0
    for p in unreal.EditorAssetLibrary.list_assets(ROOT, recursive=True, include_folder=False):
        a = unreal.load_asset(p)
        if isinstance(a, (unreal.SoundWave, unreal.MetaSoundSource)):
            a.set_editor_property("sound_submix_object", sub)
            unreal.EditorAssetLibrary.save_loaded_asset(a)
            n += 1
    log(f"{n} sounds routed to the limiter submix")


NODE_CANDIDATES = {
    "wave": [("UE", "Wave Player", "Mono")],
    "gain": [("UE", "Multiply", "Audio by Float")],
    "add": [("UE", "Add", "Audio")],
    "lpf": [("UE", "One-Pole Low Pass Filter", "Audio")],
}


def add_first(b, role):
    for ns, name, var in NODE_CANDIDATES[role]:
        try:
            cn = unreal.MetasoundFrontendClassName(namespace=ns, name=name, variant=var)
            node, res = b.add_node_by_class_name(cn, 1)
            if res == unreal.MetaSoundBuilderResult.SUCCEEDED:
                log(f"node {role}: {ns}/{name}/{var}")
                return node
        except Exception as e:  # noqa: BLE001
            log(f"node {role} {ns}/{name}/{var}: {e}")
    return None


def lit(x):
    """The builder's literal makers return the literal, or (literal, result) in some builds."""
    return x[0] if isinstance(x, tuple) else x


def pin(b, node, kind, name):
    """The named input/output handle of `node` (the builder returns (handle, result))."""
    h, res = (b.find_node_input_by_name(node, name) if kind == "in" else b.find_node_output_by_name(node, name))
    if res != unreal.MetaSoundBuilderResult.SUCCEEDED:
        raise RuntimeError(f"no {kind} pin {name!r}")
    return h


def build_metasound(set_name, layers, name=None, folder=None):
    """MS_<set>: one wave player per layer -> gain (GainClose/Mid/Far/Distant) -> sum -> low-pass (LowpassHz) -> out.
    Variants of a layer are not chosen inside the graph: the first file (by name) plays; the folders keep the others for
    the file-per-voice fallback and later work. name / folder: another MetaSound of the same graph (setup_mg_burst.py, #1075:
    one per sound edit)."""
    name = name or f"MS_{set_name}"
    folder = folder or f"{ROOT}/{set_name}"
    target = f"{folder}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(target):
        # The builder cannot overwrite a saved MetaSound: a re-run keeps it. To rebuild, delete the asset (revert/delete in
        # Perforce) and run again.
        log(f"{name} exists: kept")
        return unreal.load_asset(target)
    sub = unreal.get_engine_subsystem(unreal.MetaSoundBuilderSubsystem)
    out = sub.create_source_builder(name, unreal.MetaSoundOutputAudioFormat.MONO, True)
    b, on_play, on_finished, audio_out = out[0], out[1], out[2], out[3]
    chain = None
    # One-shot MetaSounds end when On Finished fires: take it from the longest layer so no tail is cut.
    longest = max(layers, key=lambda k: unreal.load_asset(layers[k]).get_editor_property("duration"))
    for layer, wave_path in layers.items():
        wave = unreal.load_asset(wave_path)
        wp = add_first(b, "wave")
        gain = add_first(b, "gain")
        if wp is None or gain is None:
            raise RuntimeError("wave player or gain node not found")
        b.set_node_input_default(pin(b, wp, "in", "Wave Asset"), lit(sub.create_object_meta_sound_literal(wave)))
        gin = b.add_graph_input_node("Gain" + layer.capitalize(), "Float", lit(sub.create_float_meta_sound_literal(0.0)))[0]
        b.connect_nodes(on_play, pin(b, wp, "in", "Play"))
        b.connect_nodes(pin(b, wp, "out", "Out Mono"), pin(b, gain, "in", "PrimaryOperand"))
        b.connect_nodes(gin, pin(b, gain, "in", "AdditionalOperands"))
        g_out = pin(b, gain, "out", "Out")
        if chain is None:
            chain = g_out
        else:
            add = add_first(b, "add")
            b.connect_nodes(chain, pin(b, add, "in", "PrimaryOperand"))
            b.connect_nodes(g_out, pin(b, add, "in", "AdditionalOperands"))
            chain = pin(b, add, "out", "Out")
        if layer == longest:
            b.connect_nodes(pin(b, wp, "out", "On Finished"), on_finished)
    lpf = add_first(b, "lpf")
    cut = b.add_graph_input_node("LowpassHz", "Float", lit(sub.create_float_meta_sound_literal(20000.0)))[0]
    b.connect_nodes(chain, pin(b, lpf, "in", "In"))
    b.connect_nodes(cut, pin(b, lpf, "in", "Cutoff Frequency"))
    b.connect_nodes(pin(b, lpf, "out", "Out"), audio_out[0])
    ed = unreal.get_editor_subsystem(unreal.MetaSoundEditorSubsystem)
    ms = lit(ed.build_to_asset(b, "Contention", name, folder))
    if ms is None or not unreal.EditorAssetLibrary.save_loaded_asset(ms):
        raise RuntimeError(f"{name} was not built or saved")
    log(f"{name} built -> {ms}")
    return ms


def build_all_metasounds():
    layered = [k for k, v in CFG["sets"].items() if v.get("layered")]
    for s in layered:
        layers = {}
        for layer in ("close", "mid", "far", "distant"):
            d = f"{ROOT}/{s}/{layer}/single"
            if unreal.EditorAssetLibrary.does_directory_exist(d):
                found = [p for p in unreal.EditorAssetLibrary.list_assets(d, recursive=False, include_folder=False)]
                if found:
                    layers[layer] = sorted(found)[0]
        if not layers:
            continue
        try:
            build_metasound(s, layers)
        except Exception as e:  # noqa: BLE001
            log(f"MS_{s} FAILED: {e}")
            FAILURES.append(s)


if WAV_DIR:
    build_all_metasounds()
    try:
        route_to_submix(make_limiter())
    except Exception as e:  # noqa: BLE001
        log(f"limiter FAILED: {e}")
        FAILURES.append("limiter")
    if FAILURES:
        raise RuntimeError(f"Audio build failed for: {', '.join(FAILURES)}")  # the commandlet then exits non-zero
