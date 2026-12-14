"""The demo video's shot list (#893): validation, and what each shot turns into. Plain Python, no editor: run_demo_video.ps1 asks
this module for every shot's game command line and schedule, demo_video_edit.py for the encode, and tests run in CI
(test_demo_video_plan.py).

shots.json (tools/unreal/demo_video/shots.json):
  fps, width, height      the video: frames per second and size (the game renders at width x height)
  max_seconds             the video's length may not pass this (the PO's brief: 2:15)
  end_card                {"title": str, "lines": [str, ...], "seconds": float}
  shots[]                 one deterministic run each:
    id            [A-Za-z0-9_]+, unique; names the frame folder
    caption       lower third (printable ASCII)
    map, scenario data/maps/<map>/scenario_<scenario>.json
    seed          the sim world's seed (-ContentionSeed), default 1
    ai            "enemy" (the game's default: the AI plays the side the player does not), "both", "none"
    fog           false (default): both sides drawn
    start         game seconds the frames start at (the run before it is the battle building up, not saved)
    length        game seconds of frames
    hud           true: the HUD is in the frames (the order marks, rings, toasts)
    fade          seconds of fade in and out at the cut, default 0.35 (0: a hard cut)
    note          free text for the maker: what the shot shows and what staging it needs (not read by any tool)
    sky           null | "overcast" | "lowsun" (Contention.LightRig)
    slowmo        1 (default) .. 4: frames are captured at fps x slowmo and played at fps, so the game runs slowed and the caption
                  says so; never frames dropped or repeated
    stage         ["<game seconds>=Contention.<command and arguments>", ...]: orders and spawns that set the fight up, at
                  absolute game seconds, as the other tools/unreal/run_*_shots.ps1 do
    camera        keyframes [{"t": seconds from start, "x", "y" sim metres, "height" m, "yaw", "pitch" or "bands", "track" squad}]:
                  the first is where the shot opens; each next one is reached by a smooth move over the time between the two
                  (Contention.CameraTo). "track": N makes x, y offsets from squad N's drawn position; "track": "off" stops it
"""
import json
import math
import re
import sys

NAME = re.compile(r"[A-Za-z0-9_]+")
MAP_NAME = re.compile(r"[A-Za-z0-9_\-]+")
# One scheduled console command as the game's -ContentionAt reads it: "<seconds>=<command>", entries split on ';' and the
# command on spaces. Only Contention.* commands (no Shot: the frames come from -ContentionCapture), no ';' or quotes.
STAGE = re.compile(r"(\d+(?:\.\d+)?)=(Contention\.[A-Za-z]+(?: [A-Za-z0-9_.\-]+)*)")
CAPTION = re.compile(r"[ -~]{0,90}")
MAX_SHOWN_CAPTION = 80   # characters of the lower third as drawn (with the slow-motion label): about what fits at 36 px on 1920
SKIES = (None, "overcast", "lowsun")
SHOT_KEYS = {"id", "caption", "map", "scenario", "seed", "ai", "fog", "start", "length", "hud", "sky", "slowmo", "stage", "camera",
             "fade", "note"}
AI_MODES = ("enemy", "both", "none")
MAX_FRAMES_PER_SHOT = 1800
CAMERA_LEAD = 1.0       # the camera opens this long before the first frame, so the ground under it has eased in
MIN_START = 2.0
MAX_COORD = 5000.0


class PlanError(ValueError):
    pass


def _num(value, what, lo, hi):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise PlanError(f"{what}: want a finite number, got {value!r}")
    if not lo <= value <= hi:
        raise PlanError(f"{what}: {value} is outside {lo}..{hi}")
    return float(value)


def _int(value, what, lo, hi):
    if isinstance(value, bool) or not isinstance(value, int):
        raise PlanError(f"{what}: want a whole number, got {value!r}")
    if not lo <= value <= hi:
        raise PlanError(f"{what}: {value} is outside {lo}..{hi}")
    return value


def _text(value, what, pattern):
    if not isinstance(value, str) or pattern.fullmatch(value) is None:
        raise PlanError(f"{what}: {value!r} does not match {pattern.pattern}")
    return value


def validate(spec):
    """Checks a whole spec; returns it. Raises PlanError naming the shot and the key."""
    if not isinstance(spec, dict):
        raise PlanError("shots.json: want an object")
    fps = _int(spec.get("fps"), "fps", 10, 60)
    _int(spec.get("width"), "width", 320, 7680)
    _int(spec.get("height"), "height", 180, 4320)
    max_seconds = _num(spec.get("max_seconds"), "max_seconds", 1, 3600)
    card = spec.get("end_card")
    if not isinstance(card, dict):
        raise PlanError("end_card: want an object")
    _text(card.get("title"), "end_card.title", CAPTION)
    lines = card.get("lines")
    if not isinstance(lines, list) or len(lines) > 6:
        raise PlanError("end_card.lines: want a list of at most 6 lines")
    for line in lines:
        _text(line, "end_card.lines", CAPTION)
    _num(card.get("seconds"), "end_card.seconds", 1, 20)
    shots = spec.get("shots")
    if not isinstance(shots, list) or not shots:
        raise PlanError("shots: want a non-empty list")
    seen = set()
    for shot in shots:
        validate_shot(shot, fps)
        if shot["id"] in seen:
            raise PlanError(f"shot {shot['id']}: id used twice")
        seen.add(shot["id"])
    total = video_seconds(spec)
    if total > max_seconds:
        raise PlanError(f"the video is {total:.1f} s, over max_seconds {max_seconds}")
    return spec


def validate_shot(shot, fps):
    if not isinstance(shot, dict):
        raise PlanError("a shot: want an object")
    sid = _text(shot.get("id"), "shot id", NAME)
    where = f"shot {sid}"
    try:
        unknown = set(shot) - SHOT_KEYS
        if unknown:
            raise PlanError(f"unknown keys {sorted(unknown)}")
        _num(shot.get("fade", 0.35), "fade", 0, 2)
        _text(shot.get("caption", ""), "caption", CAPTION)
        _text(shot.get("map", "greybox_01"), "map", MAP_NAME)
        _text(shot.get("scenario", "slice"), "scenario", MAP_NAME)
        _int(shot.get("seed", 1), "seed", 0, 2**32 - 1)
        shown = caption(shot, fps)
        if len(shown) > MAX_SHOWN_CAPTION:
            raise PlanError(f"caption as drawn is {len(shown)} characters, over {MAX_SHOWN_CAPTION}: {shown!r}")
        if shot.get("ai", "enemy") not in AI_MODES:
            raise PlanError(f"ai: want one of {AI_MODES}")
        if not isinstance(shot.get("fog", False), bool) or not isinstance(shot.get("hud", False), bool):
            raise PlanError("fog and hud: want true or false")
        if shot.get("sky") not in SKIES:
            raise PlanError(f"sky: want one of {SKIES}")
        slow = _int(shot.get("slowmo", 1), "slowmo", 1, 4)
        start = _num(shot.get("start"), "start", MIN_START, 3600)
        length = _num(shot.get("length"), "length", 1, 60)
        # Frames at fps x slowmo, so the budget is in frames, not seconds.
        if length * fps * slow > MAX_FRAMES_PER_SHOT:
            raise PlanError(f"{length * fps * slow:.0f} frames, over {MAX_FRAMES_PER_SHOT}")
        stage = shot.get("stage", [])
        if not isinstance(stage, list):
            raise PlanError("stage: want a list")
        for entry in stage:
            m = STAGE.fullmatch(entry) if isinstance(entry, str) else None
            if m is None:
                raise PlanError(f"stage entry {entry!r}: want '<seconds>=Contention.<Command> <args>'")
            if float(m.group(1)) > start + length:
                raise PlanError(f"stage entry {entry!r} is after the shot ends ({start + length} s)")
        validate_camera(shot.get("camera"), length)
    except PlanError as e:
        raise PlanError(f"{where}: {e}") from None


def validate_camera(keys, length):
    if not isinstance(keys, list) or not keys:
        raise PlanError("camera: want a non-empty list of keyframes")
    last = -1.0
    for i, key in enumerate(keys):
        if not isinstance(key, dict):
            raise PlanError(f"camera[{i}]: want an object")
        t = _num(key.get("t"), f"camera[{i}].t", 0, length)
        if i == 0 and t != 0:
            raise PlanError("camera[0].t: the first keyframe is at 0")
        if t <= last:
            raise PlanError(f"camera[{i}].t: keyframes go forward in time")
        last = t
        _num(key.get("x"), f"camera[{i}].x", -MAX_COORD, MAX_COORD)
        _num(key.get("y"), f"camera[{i}].y", -MAX_COORD, MAX_COORD)
        _num(key.get("height"), f"camera[{i}].height", 2, 2000)
        if "yaw" in key:
            _num(key["yaw"], f"camera[{i}].yaw", -360, 360)
        if "pitch" in key and key["pitch"] != "bands":
            _num(key["pitch"], f"camera[{i}].pitch", -89, -2)
        if "track" in key and key["track"] != "off":
            _int(key["track"], f"camera[{i}].track", 0, 100000)
    unknown = {k for key in keys for k in key} - {"t", "x", "y", "height", "yaw", "pitch", "track"}
    if unknown:
        raise PlanError(f"camera: unknown keys {sorted(unknown)}")


def capture_fps(shot, fps):
    """The rate the game steps and writes frames at: the video's fps times the slow motion."""
    return fps * shot.get("slowmo", 1)


def frame_count(shot, fps):
    return int(round(shot["length"] * capture_fps(shot, fps)))


def video_seconds(spec):
    total = sum(s["length"] * s.get("slowmo", 1) for s in spec["shots"])
    return total + spec["end_card"]["seconds"]


def _g(value):
    return f"{value:.3f}".rstrip("0").rstrip(".")


def schedule(shot):
    """The -ContentionAt entries of a shot: the HUD off, the light, the staging, the camera path."""
    start = shot["start"]
    out = []
    if not shot.get("hud", False):
        out.append("0.5=showhud")  # the engine's toggle: the HUD starts shown, and a frame without it is the scene alone
    if shot.get("sky"):
        out.append(f"1.0=Contention.LightRig {shot['sky']}")
    out.extend(shot.get("stage", []))
    keys = shot["camera"]
    for i, key in enumerate(keys):
        # Key 0 opens the camera CAMERA_LEAD before the first frame; each later key is reached from the one before it, the
        # move starting when that one was reached.
        at = start - CAMERA_LEAD if i == 0 else start + keys[i - 1]["t"]
        seconds = 0.0 if i == 0 else key["t"] - keys[i - 1]["t"]
        if "track" in key:
            if key["track"] == "off":
                out.append(f"{_g(at)}=Contention.CameraTrack off")
            else:
                out.append(f"{_g(at)}=Contention.CameraTrack {key['track']}")
        move = f"{_g(at)}=Contention.CameraTo {_g(seconds)} {_g(key['x'])} {_g(key['y'])} {_g(key['height'])}"
        if "yaw" in key or "pitch" in key:
            # CameraTo takes a yaw before a pitch: an omitted yaw is the one the camera has now, written back as the key's own
            # (the previous key's), so a pitch-only key still parses.
            move += f" {_g(key['yaw'] if 'yaw' in key else _yaw_before(keys, i))}"
            if "pitch" in key:
                move += f" {key['pitch'] if key['pitch'] == 'bands' else _g(key['pitch'])}"
        out.append(move)
    times = [float(e.split("=", 1)[0]) for e in out]
    # Stable by time: the engine sorts by time too, and keeps the file's order among equal times.
    return [e for _, e in sorted(zip(times, out), key=lambda p: p[0])]


def _yaw_before(keys, i):
    for key in reversed(keys[:i]):
        if "yaw" in key:
            return key["yaw"]
    return -90.0


def game_args(shot, fps, frames_dir):
    """The game's own switches for a shot (the launcher adds -game, the map, the schedule and -ContentionSeconds)."""
    if not re.fullmatch(r"[A-Za-z0-9_:/.\-]+", frames_dir):
        raise PlanError(f"frames dir {frames_dir!r}: letters, digits and : / . _ - only (it goes on the game's command line)")
    args = [
        "-UseFixedTimeStep", f"-FPS={capture_fps(shot, fps)}",
        f"-ContentionMap={shot.get('map', 'greybox_01')}", f"-ContentionScenario={shot.get('scenario', 'slice')}",
        f"-ContentionSeed={shot.get('seed', 1)}",
        f"-ContentionCapture={frames_dir}", f"-ContentionCaptureFrom={_g(shot['start'])}",
    ]
    ai = shot.get("ai", "enemy")
    if ai == "both":
        args.append("-ContentionAI=0,1")
    elif ai == "none":
        args.append("-ContentionNoAI")
    if not shot.get("fog", False):
        args.append("-ContentionNoFog")
    if shot.get("hud", False):
        args.append("-ContentionCaptureUI")
    return args


def run_seconds(shot):
    """Game seconds the run lasts: through the last frame, and a moment more so it is written."""
    return int(math.ceil(shot["start"] + shot["length"] + 1.0))


def caption(shot, fps):
    text = shot.get("caption", "")
    slow = shot.get("slowmo", 1)
    if slow > 1:
        text += f" (slow motion {slow}x, captured at {capture_fps(shot, fps)} fps)"
    return text


def load(path):
    with open(path, encoding="utf-8") as f:
        return validate(json.load(f))


def main(argv):
    if len(argv) < 2 or argv[0] not in ("check", "shot"):
        print("usage: demo_video_plan.py check <shots.json> | shot <shots.json> <id> <frames dir>", file=sys.stderr)
        return 2
    try:
        spec = load(argv[1])
    except (PlanError, OSError, json.JSONDecodeError) as e:
        print(f"demo video plan: {e}", file=sys.stderr)
        return 1
    if argv[0] == "check":
        for shot in spec["shots"]:
            print(f"{shot['id']:<24} start {shot['start']:>6.1f} s  {shot['length']:>5.1f} s x{shot.get('slowmo', 1)}  "
                  f"{frame_count(shot, spec['fps']):>4} frames  hud {int(shot.get('hud', False))}  {shot.get('caption', '')}")
        print(f"video {video_seconds(spec):.1f} s of {spec['max_seconds']} s")
        return 0
    if len(argv) != 4:
        print("usage: demo_video_plan.py shot <shots.json> <id> <frames dir>", file=sys.stderr)
        return 2
    shots = [s for s in spec["shots"] if s["id"] == argv[2]]
    if not shots:
        print(f"demo video plan: no shot {argv[2]!r}", file=sys.stderr)
        return 1
    try:
        shot = shots[0]
        info = {
            "id": shot["id"], "args": game_args(shot, spec["fps"], argv[3]), "schedule": schedule(shot),
            "seconds": run_seconds(shot), "frames": frame_count(shot, spec["fps"]), "sky": shot.get("sky"),
        }
    except PlanError as e:
        print(f"demo video plan: {e}", file=sys.stderr)
        return 1
    print(json.dumps(info))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
