"""Refresh only the current infantry views on the single local review page."""
import hashlib
import json
from bend_check import cards
from gallery import HERE,SITE,publish,update,valid

OLD=("Individual kit","Pack shapes","Sleeves and helmets","Chest pockets","Collars and belts","Pack details","Squad uniforms")
CURRENT=(OLD[0],"Boots and knees",*OLD[1:])


def decode(raw,template):
    head=b"window.artNow("
    if not raw.startswith(head) or not raw.endswith(b");"):
        raise ValueError("Use the full gallery build")
    page=json.loads(raw[len(head):-2])
    revision=hashlib.sha256(json.dumps(page["data"]).encode()+template).hexdigest()[:16]
    if page["revision"]!=revision or page["template"]!=hashlib.sha256(template).hexdigest()[:12]:
        raise ValueError("Rebuild after a template or data change")
    return page["data"]


def replace(data,items):
    rows=data["review"]["units"]
    from infantry_targets import TITLE
    start=int(bool(rows) and rows[0]["name"]==TITLE)
    labels=tuple(r["name"] for r in rows[start:])
    expected=OLD if labels[:len(OLD)]==OLD else CURRENT
    if labels[:len(expected)]!=expected or set(OLD+CURRENT).intersection(labels[len(expected):]):
        raise ValueError("Check the current order of infantry views")
    if tuple(r["name"] for r in items)!=CURRENT:
        raise ValueError("Incomplete review")
    for row in items:
        if not row["views"] or list(row["installed"])!=list(row["views"]):
            raise ValueError("Incomplete comparison")
    rows[start:start+len(expected)]=items


def refresh(folder=SITE,review=cards):
    if folder.resolve()==SITE.resolve():
        from showcase import rebuild
        return rebuild()
    path=folder/"latest.js"
    template=(HERE/"gallery.html").read_bytes()
    original=path.read_bytes()
    data=decode(original,template)
    media=folder/"media"
    def image(src):
        blob=src.read_bytes()
        target=media/(hashlib.sha256(blob).hexdigest()[:24]+".png")
        if not target.exists():
            update(target,blob)
        if target.read_bytes()!=blob:
            raise ValueError("Damaged review image "+target.name)
        return "media/"+target.name
    replace(data,review(valid,image))
    if path.read_bytes()!=original or template!=(HERE/"gallery.html").read_bytes():
        raise ValueError("The review changed during capture validation")
    publish(data,folder)
    if json.dumps(decode(path.read_bytes(),template))!=json.dumps(data):
        raise ValueError("Check published page")


if __name__=="__main__":
    refresh()
