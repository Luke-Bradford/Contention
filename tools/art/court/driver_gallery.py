"""Keep the current three vehicle studies and the two seated appearances together."""
import drive_gallery
from drive_check import stills,pairs
from driver_check import WORK,read,review,movie,SCRIPT,digest

DRIVERS="Two drivers"
TITLES=(drive_gallery.TITLES[0],DRIVERS,*drive_gallery.TITLES[1:])
VIEWS={"At the wheel":"close0","Through the door":"seat","Profile":"profile","Front":"face",
       "Low sun":"profileSun","Front in sun":"faceSun"}


def install(doc,items):
    rows=doc["review"]["units"]
    names=[r["name"] for r in rows]
    first=names.index(TITLES[0])
    last=names.index(TITLES[-1])+1
    if (tuple(r["name"] for r in items)!=TITLES or
        tuple(names[first:last]) not in (TITLES,drive_gallery.TITLES) or
        any(k in TITLES for k in names[:first]+names[last:])):
        raise ValueError("Check transport group")
    rows[first:last]=items


def cards(valid,image,folder):
    groups=review(valid)
    active=groups["Current"]
    old=stills("Original",valid)
    for key in old:pairs(old[key][1],active[key][1])
    if read(WORK/"tracking.json")["occupied"]!=digest(WORK/"motion.json"):
        raise ValueError("Review the moving window before publishing")
    clips=movie.clips(read(WORK/"motion.json"),WORK,SCRIPT)
    light,drive,height=drive_gallery.assemble(image,folder,old,active,clips)
    light["note"]="Compare the starting transport in Battle. Choose Cabin or Windscreen to see the driver. Doors shows the worn paint and dried mud."
    drive["note"]="The driver rides with the cab in a fixed pose. Play the side view or drag the time bar to follow the wheels."
    def show(data):
        return {label:image(data[key][0]) for label,key in VIEWS.items()}
    people=dict(name=DRIVERS,source="Private Battle · same vehicle",primary="Peaked cap",baseline="Wool hat",
                note="Compare the headwear, gaze and jacket on two drivers in the same seat. The ear and jaw still look angular up close.",
                views=show(active),installed=show(groups["Other"]))
    return [light,people,drive,height]


def publish():
    from gallery import SITE,refresh_review,valid
    refresh_review(SITE,lambda doc,image:install(doc,cards(valid,image,SITE)))


if __name__=="__main__":publish()
