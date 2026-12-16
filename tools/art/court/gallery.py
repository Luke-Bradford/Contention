"""Publish the model showcase. Keep study comparisons out of the live folder."""
import hashlib
import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageStat

HERE = Path(__file__).resolve().parent
SAVED = HERE.parents[2] / "Saved"
COURT = SAVED / "Court"
SITE = SAVED / "Art"


def valid(path, size=None):
    with Image.open(path) as image:
        if image.format != "PNG" or (size and image.size != size):
            raise ValueError(f"Unexpected capture format or size at {path}")
        image.load()
        if max(ImageStat.Stat(image).mean[:3]) < 8:
            raise ValueError(f"Near-black frame at {path}")
        return list(image.size)


def update(path, data):
    tmp = path.with_suffix(path.suffix+f".{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp,path)



def read(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def check_viewer(page):
    """Parse the inline viewer before replacing either half of the live local review."""
    scripts=re.findall(rb"<script>(.*?)</script>",page,re.S|re.I)
    node=shutil.which("node")
    if node and scripts:
        process=subprocess.run([node,"--check","-"],input=b"\n".join(scripts),capture_output=True,timeout=20)
        if process.returncode:
            raise ValueError("Review script failed to parse\n"+process.stderr.decode("utf8",errors="replace"))


def publish(doc, folder=SITE):
    """Commit the complete, validated collection last. Ignore unchanged refreshes."""
    if folder.resolve()==SITE.resolve() and set(doc)-{'reviews','changes'}!={'items','featured'}:
        raise ValueError('Use showcase.rebuild() for the live gallery')
    template=(HERE/"gallery.html").read_bytes()
    # View order sets the first image, so a reorder is also a publishable change.
    doc_bytes=json.dumps(doc).encode()
    version=hashlib.sha256(template).hexdigest()[:12]
    revision=hashlib.sha256(doc_bytes+template).hexdigest()[:16]
    header=f'window.artNow({{"revision":"{revision}","template":"{version}",'.encode()
    target=folder/"latest.js"
    page=template.replace(b"__VERSION__",version.encode())
    if not (folder/"index.html").exists() or (folder/"index.html").read_bytes()!=page:
        check_viewer(page)
        update(folder/"index.html",page)
    if not target.exists() or not target.read_bytes().startswith(header):
        timestamp=datetime.now(timezone.utc).isoformat()
        update(target,header+b'"date":"'+timestamp.encode()+b'","data":'+doc_bytes+b"});")
    print(folder/"index.html", revision)


def decode(raw,template):
    head=b"window.artNow("
    if not raw.startswith(head) or not raw.endswith(b");"):
        raise ValueError("Use the full gallery build")
    page=json.loads(raw[len(head):-2])
    revision=hashlib.sha256(json.dumps(page["data"]).encode()+template).hexdigest()[:16]
    if page["revision"]!=revision or page["template"]!=hashlib.sha256(template).hexdigest()[:12]:
        raise ValueError("Rebuild after a template or data change")
    return page["data"]


def refresh_review(folder,amend):
    if folder.resolve()==SITE.resolve():
        # Individual asset scripts once spliced comparisons into the viewer.
        # Re-select from their current render files instead of retaining history.
        from showcase import rebuild
        return rebuild()
    from hashlib import sha256
    current=folder/"latest.js"
    old=current.read_bytes()
    template=(HERE/"gallery.html").read_bytes()
    # Allow one verified layout migration from the earlier, single-page viewer.
    previous=(folder/"index.html").read_bytes()
    token=json.loads(old[len(b"window.artNow("):-2])["template"].encode()
    prior=previous.replace(token,b"__VERSION__")
    doc=decode(old,prior)
    def image(src):
        raw=src.read_bytes()
        link="media/"+sha256(raw).hexdigest()[:24]+".png"
        dest=folder/link
        if not dest.exists():update(dest,raw)
        if dest.read_bytes()!=raw:raise ValueError(link)
        return link
    amend(doc,image)
    if current.read_bytes()!=old or (folder/"index.html").read_bytes()!=previous or (HERE/"gallery.html").read_bytes()!=template:
        raise ValueError("Concurrent review update")
    publish(doc,folder)
    if decode(current.read_bytes(),template)!=json.loads(json.dumps(doc)):raise ValueError("Check publication")


def village_order(rows):
    """Keep the live examples of reused geometry beside the house studies."""
    names=("Three tractors","Farm tractor","Tractor details","Tractor at height",
           "Yard trailers","Wheels and cargo","Trailers at height",
           "Back gardens","Behind the house","Behind the shop","Nine houses","Cottages and houses",
           "Three barns","Barn roof","Barn timber","Farm wall","Farmyard","Wheel tracks","Spare wheels","Garden sheds","Tool stores")
    if any(r["name"]=="Nine houses" for r in rows):
        rows.sort(key=lambda r:names.index(r["name"]) if r["name"] in names else len(names))
    return rows


def check_windows(before,after):
    """At the locked facade camera the two reveals project into disjoint regions."""
    import numpy as np
    delta=np.abs(before.astype(np.int16)-after.astype(np.int16)).max(axis=2)
    outside=np.ones(delta.shape,dtype=bool)
    changes=[]
    for x,y in ((575,635),(1323,357)):
        outside[y-134:y+134,x-171:x+171]=False
        region=delta[y-85:y+85,x-79:x+79]
        changes.append(float((region>25).mean()))
    # Leave room for frame-to-frame noise, shadows and indirect illumination.
    spill=float((delta[outside]>25).mean())
    if min(changes)<.12 or spill>.004:
        raise ValueError(f"Check window placement or unrelated changes {changes}, {spill=}")
    return (*changes,spill)


if __name__ == "__main__":
    from showcase import rebuild
    rebuild()
