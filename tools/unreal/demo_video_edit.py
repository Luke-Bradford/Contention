"""The demo video's edit (#893): frames of every shot -> one MP4 with a plain lower-third caption per shot, short fades between
shots and an end card, and a contact sheet (the middle frame of each shot). ffmpeg does the work; this module builds its command
lines (pure, tested in test_demo_video_edit.py) and runs them.

Run: python tools/unreal/demo_video_edit.py <shots.json> <frames root> <out dir> [--ffmpeg <ffmpeg.exe>] [--only id,id]
  frames root   holds <shot id>/frame_00000.png ... (what -ContentionCapture wrote)
  out dir       gets contention-map01-demo.mp4, contact_sheet.png and the clips it was cut from (clips/)
No audio in v1: the capture runs off screen with no sound device. Later, a sound track could be mixed from the sim's event log
(shots, impacts, blasts with their ticks, as the game's own audio component reads them) and muxed with `-i track.wav`.
"""
import glob
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import demo_video_plan as plan  # noqa: E402

FFMPEG_GLOB = "D:/Contention/tools/ffmpeg/*/bin/ffmpeg.exe"
FONT = "C:/Windows/Fonts/arial.ttf"
FADE_SECONDS = 0.35
OUT_NAME = "contention-map01-demo.mp4"
ENCODE = ["-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-an"]


def find_ffmpeg(explicit=None):
    if explicit:
        if not os.path.isfile(explicit):
            raise plan.PlanError(f"ffmpeg: {explicit} does not exist")
        return explicit
    found = sorted(glob.glob(FFMPEG_GLOB))
    if not found:
        raise plan.PlanError(f"ffmpeg: none under {FFMPEG_GLOB}; fetch it through the throttle proxy into D:/Contention/tools/ffmpeg")
    return found[-1]


FONT_COPY = "font.ttf"  # the font beside the clips: ffmpeg runs there, so the filter names it without a drive colon to escape


def font_path():
    return FONT_COPY


def frame_files(frames_dir):
    """The numbered frames of a shot, in order; raises when the numbering has a gap (a missing frame would shift the clip)."""
    names = sorted(n for n in os.listdir(frames_dir) if re.fullmatch(r"frame_\d{5}\.png", n))
    for i, name in enumerate(names):
        if name != f"frame_{i:05d}.png":
            raise plan.PlanError(f"{frames_dir}: expected frame_{i:05d}.png, found {name}")
    return names


def clip_filter(width, height, seconds, fade, caption_file):
    """The filter chain of one shot's clip: scale to the video size, the lower third, then fades in and out."""
    parts = [f"scale={width}:{height}:flags=lanczos", "drawbox=x=0:y=ih-140:w=iw:h=80:color=black@0.55:t=fill"]
    if caption_file:
        # expansion=none: a caption is text, never a % or \ sequence the filter would read.
        parts.append(f"drawtext=fontfile={font_path()}:textfile={caption_file}:expansion=none:fontcolor=white:fontsize=36:x=48:y=h-118")
    if fade > 0:
        parts.append(f"fade=t=in:st=0:d={fade}")
        parts.append(f"fade=t=out:st={max(seconds - fade, 0):.3f}:d={fade}")
    return ",".join(parts)


def clip_command(ffmpeg, frames_dir, count, fps, filter_chain, out):
    seconds = count / fps
    return [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-framerate", str(fps), "-start_number", "0",
            "-i", os.path.join(frames_dir, "frame_%05d.png").replace("\\", "/"), "-frames:v", str(count),
            "-vf", filter_chain, "-r", str(fps), "-t", f"{seconds:.3f}", *ENCODE, out]


def end_card_command(ffmpeg, spec, card_files, out):
    fps = spec["fps"]
    seconds = spec["end_card"]["seconds"]
    w, h = spec["width"], spec["height"]
    chain = []
    for i, name in enumerate(card_files):
        size = 72 if i == 0 else 38
        y = "h/2-120" if i == 0 else f"h/2+{(i - 1) * 56}"
        chain.append(f"drawtext=fontfile={font_path()}:textfile={name}:expansion=none:fontcolor=white:fontsize={size}:x=(w-text_w)/2:y={y}")
    chain.append(f"fade=t=in:st=0:d={FADE_SECONDS}")
    chain.append(f"fade=t=out:st={seconds - FADE_SECONDS:.3f}:d={FADE_SECONDS}")
    return [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=0x101418:s={w}x{h}:r={fps}:d={seconds}",
            "-vf", ",".join(chain), "-r", str(fps), *ENCODE, out]


def concat_command(ffmpeg, list_file, out):
    return [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", list_file, "-c", "copy",
            "-movflags", "+faststart", out]


def run(cmd, cwd=None):
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        raise plan.PlanError(f"ffmpeg failed ({result.returncode}): {' '.join(cmd[:4])} ...\n{result.stderr[-1500:]}")


def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def encode(spec, frames_root, out_dir, ffmpeg, only=None):
    """Cuts every shot with frames, joins them, makes the contact sheet. Returns (mp4 path, sheet path, shots used)."""
    fps, w, h = spec["fps"], spec["width"], spec["height"]
    clips_dir = os.path.join(out_dir, "clips")
    os.makedirs(clips_dir, exist_ok=True)
    if not os.path.isfile(FONT):
        raise plan.PlanError(f"font {FONT} not found (captions need it)")
    shutil.copyfile(FONT, os.path.join(clips_dir, FONT_COPY))
    used, clip_paths, middles = [], [], []
    for shot in spec["shots"]:
        sid = shot["id"]
        if only and sid not in only:
            continue
        frames_dir = os.path.join(frames_root, sid)
        if not os.path.isdir(frames_dir):
            print(f"demo video edit: no frames for {sid}, left out", file=sys.stderr)
            continue
        names = frame_files(frames_dir)
        want = plan.frame_count(shot, fps)
        if len(names) < want:
            raise plan.PlanError(f"{sid}: {len(names)} frames, the shot list asks for {want}")
        # The frames beyond the shot's length (the run writes until it quits) are not used.
        count = want
        cap_name = f"caption_{sid}.txt"
        write_text(os.path.join(clips_dir, cap_name), plan.caption(shot, fps))
        out = os.path.join(clips_dir, f"{sid}.mp4")
        fade = float(shot.get("fade", FADE_SECONDS))
        run(clip_command(ffmpeg, frames_dir, count, fps, clip_filter(w, h, count / fps, fade, cap_name), out), cwd=clips_dir)
        clip_paths.append(out)
        used.append(sid)
        middles.append(os.path.join(frames_dir, names[count // 2]))
    if not clip_paths:
        raise plan.PlanError("no shot has frames")
    card_files = ["card_0.txt"] + [f"card_{i + 1}.txt" for i in range(len(spec["end_card"]["lines"]))]
    for name, text in zip(card_files, [spec["end_card"]["title"]] + spec["end_card"]["lines"]):
        write_text(os.path.join(clips_dir, name), text)
    card = os.path.join(clips_dir, "end_card.mp4")
    run(end_card_command(ffmpeg, spec, card_files, card), cwd=clips_dir)
    list_file = os.path.join(clips_dir, "list.txt")
    write_text(list_file, "".join(f"file '{os.path.basename(p)}'\n" for p in clip_paths + [card]))
    mp4 = os.path.join(out_dir, OUT_NAME)
    run(concat_command(ffmpeg, list_file, mp4), cwd=clips_dir)
    sheet = contact_sheet(ffmpeg, middles, out_dir, w, h)
    return mp4, sheet, used


def contact_sheet(ffmpeg, frames, out_dir, w, h):
    """One picture, four across: the middle frame of each shot in order."""
    tmp = os.path.join(out_dir, "contact")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    for i, src in enumerate(frames):
        shutil.copyfile(src, os.path.join(tmp, f"{i:02d}.png"))
    cols = 4
    rows = -(-len(frames) // cols)
    sheet = os.path.join(out_dir, "contact_sheet.png")
    run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-framerate", "1", "-start_number", "0", "-i", "%02d.png",
         "-vf", f"scale=480:{480 * h // w},tile={cols}x{rows}:padding=6:color=0x101418", "-frames:v", "1", os.path.abspath(sheet)], cwd=tmp)
    shutil.rmtree(tmp, ignore_errors=True)
    return sheet


def probe_seconds(ffmpeg, mp4):
    ffprobe = os.path.join(os.path.dirname(ffmpeg), "ffprobe.exe")
    result = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", mp4],
                            capture_output=True, text=True)
    if result.returncode != 0:
        raise plan.PlanError(f"ffprobe failed: {result.stderr[-500:]}")
    try:
        return float(result.stdout.strip())
    except ValueError:
        raise plan.PlanError(f"ffprobe gave {result.stdout!r}, not a duration") from None


def main(argv):
    ffmpeg_arg, only, rest = None, None, []
    it = iter(argv)
    for a in it:
        if a == "--ffmpeg":
            ffmpeg_arg = next(it, None)
        elif a == "--only":
            only = set((next(it, "") or "").split(","))
        else:
            rest.append(a)
    if len(rest) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        spec = plan.load(rest[0])
        ffmpeg = find_ffmpeg(ffmpeg_arg)
        os.makedirs(rest[2], exist_ok=True)
        mp4, sheet, used = encode(spec, rest[1], rest[2], ffmpeg, only)
        seconds = probe_seconds(ffmpeg, mp4)
        if seconds > spec["max_seconds"]:
            raise plan.PlanError(f"{mp4} is {seconds:.1f} s, over max_seconds {spec['max_seconds']}")
    except (plan.PlanError, OSError) as e:
        print(f"demo video edit: {e}", file=sys.stderr)
        return 1
    print(f"{mp4}: {seconds:.1f} s, {len(used)} shots ({', '.join(used)}); contact sheet {sheet}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
