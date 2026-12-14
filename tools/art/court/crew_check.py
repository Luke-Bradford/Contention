"""Original HUD captures supplied with #812. These are visual references only."""
import hashlib
from pathlib import Path
import re

SOURCE=Path("D:/Contention/work/812/after")
LOG="0fefe1f6061af6b3117a38b57a12ccae9846020f5c91d2f6c863ec27170ab575"
SHOTS={
    "40 m":("crew_07_rifles_40m","c2df3315dc17bb25f31c21744484f5ae1d3fd47e8744a1b9a9c4c9019aa71363"),
    "15 m":("crew_08_rifles_15m","a544472903651f527ca9400cf50c21434eea12773565178dc31620e13c18ca21"),
    "Moving · 40 m":("crew_01_mortar_moving_40m","10bda65624b330bd06361bfda3eb888ce23c972c38420887d1783b87d61ae668"),
    "Selected · 90 m":("crew_06_mortar_fire_90m","ae4231a7c9b83f7f026dadd0425941f65afebe46b2bdb2d03297f3e8de807cd6"),
}


def check_schedule(log):
    if "Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)" not in log or "Battle view done:" not in log:
        raise ValueError("Wrong Battle or incomplete capture")
    events=re.findall(r'-ContentionAt [\d.]+ s: Contention\.(Camera\w+ [\d -]+)|Tracing Screenshot "[^"]+" taken with size: (\d+ x \d+)',log)
    shot="1920 x 1080"
    if [a or b for a,b in events]!=["CameraLook 300 20 -90","CameraHeight 28","CameraPitch -45",
            shot,shot,shot,shot,"CameraHeight 11",shot,"CameraHeight 64",shot,
            "CameraLook 200 60 -90","CameraHeight 28",shot,"CameraHeight 11",shot]:
        raise ValueError("Unexpected camera schedule")


def card(valid,image,root=SOURCE):
    def pin(path,expected):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError(f"Changed game capture {path}")
        return path
    check_schedule(pin(root/"crew.log",LOG).read_text(encoding="utf-8",errors="replace"))
    views={}
    for label,(name,digest) in SHOTS.items():
        path=pin(root/(name+".png"),digest)
        valid(path,(1920,1080))
        views[label]=image(path)
    return dict(name="Squad at distance",source="Unreal · Battle with game interface",
                note="At 40 m the four figures share a kneeling pose. Look at the sleeves against the jackets, then move closer. Moving and Selected show a different group. Distances are approximate, measured along the view.",
                views=views)
