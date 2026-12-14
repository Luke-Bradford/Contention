"""Visual test on the private pad. Switch distance meshes with the camera held."""
import re
from PIL import Image
import numpy as np
from field_check import signature
from motor_project import WORK,COPY,HERE,ASSET,CORE,digest,read

PAD=WORK/"Detail"


def support(mask):
    # At the cab camera, trace the dark silhouette from inside the far mirror
    # through the thin arm. Without a bracket it stops at the housing (x=685).
    queue=[(388-340,664-633)]
    seen=set()
    while queue:
        a,b=queue.pop()
        if not (0<=a<mask.shape[0] and 0<=b<mask.shape[1]) or (a,b) in seen or not mask[a,b]:
            continue
        seen.add((a,b))
        if b+633>=691:
            return True
        queue.extend(((a-1,b),(a+1,b),(a,b-1),(a,b+1)))
    return False


def check(valid):
    for key,path in (("mesh",COPY/ASSET),("runtime",COPY/CORE[3]),("script",HERE/"motor_detail.ps1")):
        if signature(WORK,"Detail",key)!=digest(path):
            raise ValueError("Recapture detail "+key)
    text=(PAD/"Detail.log").read_text(encoding="utf-8-sig")
    if (re.findall(r'\]r\.ForceLOD = "(\d)"',text)!=list("01200120") or
        "look-dev lineup of 24 models" not in text or "Battle view done:" not in text or ": Error:" in text or
        "LogMaterial: Warning" in text or "LogExit: Exiting." not in text or
        text.count("taken with size: 1920 x 1080")!=8):
        raise ValueError("Review forced LOD log")
    for index,pose in enumerate(("cab","high")):
        original=None
        ref=read(PAD/(pose+"0.json"))
        for j,level in enumerate(("0","1","2","0repeat")):
            key=pose+level
            meta=PAD/(key+".json")
            path=PAD/f"Detail_{4*index+j+1:02}_{key}.png"
            valid(path,(1920,1080))
            camera=read(meta)
            if (not camera["frozen"] or camera["screen_percentage"]!=100 or
                path.stat().st_mtime_ns<meta.stat().st_mtime_ns or
                meta.stat().st_mtime_ns<(WORK/"body.json").stat().st_mtime_ns):
                raise ValueError("Recapture "+key)
            for k in ("eye_world_cm","pitch_deg","yaw_deg","fov_h_deg","ev100"):
                np.testing.assert_allclose(ref[k],camera[k],rtol=0,atol=.003)
            with Image.open(path) as im:
                px=np.asarray(im.convert("RGB"),dtype=np.int16)
            if pose=="cab" and not support(px[340:462,633:760,:].mean(axis=2)<115):
                raise ValueError("Missing mirror support in "+key)
            if j==0:
                original=px
                continue
            change=(np.max(abs(original-px),axis=2)>24).mean()
            print(key,f"{change:.3%} changed")
            if j==3 and change>.002 or j<3 and change<.003:
                raise ValueError("Check repeat or LOD selection in "+key)


if __name__=="__main__":
    from gallery import valid
    check(valid)
