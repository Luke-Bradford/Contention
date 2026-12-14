"""Review the studio lighting before Battle is available, in the same roof comparison."""
from haul_project import WORK,HERE,read,digest,PLAN,BUILD,prior,independent
from haul_gallery import TITLE
from gallery import SITE,refresh_review,valid

DETAILS={"Cases":"Camp","Bedroll":"Canvas","Cover":"Storm"}


def card(image):
    root=WORK/"Cloth"
    record=read(root/"look.json")
    if set(record["frames"])!={"Rolls",*DETAILS.values()}:raise ValueError("Missing studio shots")
    inputs={HERE/"haul_cloth.py",prior.BUILD/read(prior.PLAN)["models"]["Park"][0]["fbx"],
            WORK.parent/"Fleet/Build/SM_Fleet_rolls.fbx"}
    inputs.update(BUILD/read(PLAN)["models"][v][0]["fbx"] for v in DETAILS.values())
    if {str(p):digest(p) for p in inputs}!=record["inputs"]:raise ValueError("Changed model")
    def frame(name):
        p=independent(root/(name+".png"),root)
        if digest(p)!=record["frames"][name]:raise ValueError("Inspect "+name)
        valid(p,(1920,1080))
        return image(p)
    same=frame("Rolls")
    return dict(name=TITLE,source="Blender · cloth and fittings on one cab",primary="Individual",baseline="Repeated",
                views={label:frame(k) for label,k in DETAILS.items()},installed=dict.fromkeys(DETAILS,same),
                sheets={"All three":dict(zip(("Left","Middle","Right"),DETAILS,strict=True))},
                note="Choose All three and Compare to see how a different load changes the outline. Select a roof to inspect the cloth. These are studio renders on the same transport.")


def insert(rows,item):
    if not rows or rows[0]["name"]!="Three transports":raise ValueError("Check transport order")
    if any(i["name"]==TITLE and not i["source"].startswith("Blender") for i in rows):
        raise ValueError("Keep the Battle views")
    rows[:]=[i for i in rows if i["name"]!=TITLE]
    rows.insert(1,item)


def preview(doc,image):
    if any((WORK/n).exists() for n in ("pair.json","review.json")):raise ValueError("Use haul_gallery.py")
    rows=doc["review"]["units"]
    i=next(i for i,r in enumerate(rows) if r["name"]=="Three transports")
    parts=rows[i:]
    insert(parts,card(image))
    rows[i:]=parts


if __name__=="__main__":refresh_review(SITE,preview)
