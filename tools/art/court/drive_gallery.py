"""Replace the two starting-vehicle studies in the single local viewer."""
import json, sys
from drive_project import WORK, digest, read
from drive_check import STATIC, records

TITLES=("Light transport","On the move","Transport at height")
CLOSE={"Quarter":"quarter","Tyre":"tyre","Doors":"doors","Cabin":"cabin",
       "Windscreen":"windscreen","Other side":"lane","Rear":"field","Above":"overhead","Low sun":"sun"}
FAR={"40 m":"game40","90 m":"game90","150 m":"game150"}


def install(doc,items):
    rows=doc["review"]["units"]
    names=[r["name"] for r in rows]
    first=names.index(TITLES[0])
    last=names.index(TITLES[-1])+1
    if (tuple(r["name"] for r in items)!=TITLES or
        tuple(names[first:last]) not in (TITLES,TITLES[::2]) or
        any(k in TITLES for k in names[:first]+names[last:])):
        raise ValueError("Check the Battle transport group")
    rows[first:last]=items


def movie_file(folder,clip,expected):
    from gallery import update
    if digest(clip)!=expected:raise ValueError("Changed drive video")
    name="media/"+expected[:24]+".mp4"
    output=folder/name
    if not output.exists():update(output,clip.read_bytes())
    if digest(output)!=expected:raise ValueError(name)
    return name


def cards(valid,image,folder):
    from drive_motion import clips
    old,current=records(valid,False)
    record=read(WORK/"review.json")
    if record["stills"]!=digest(STATIC/"review.json"):
        raise ValueError("Review the stills with the drive")
    return assemble(image,folder,old,current,clips(record))


def assemble(image,folder,old,current,films):
    source="Private Battle · starting ADC transport"
    def pair(i,views,note):
        def pack(data):return {name:image(data[key][0]) for name,key in views.items()}
        return dict(name=TITLES[i],source=source,note=note,views=pack(current),installed=pack(old),
                    primary="Revised",baseline="Installed")
    moving=dict(name=TITLES[1],source="Private Battle · game footage",
                note="Play the drive or drag the time bar to inspect the tyres as the cab crosses the grass. The driver’s seat is still empty.",
                views={label:image(poster) for label,poster,clip,sha in films},
                clips={label:movie_file(folder,clip,sha) for label,poster,clip,sha in films})
    height=pair(2,FAR,"Compare the transport on the starting field. Enlarge keeps both pictures on the vehicle at the same scale.")
    height["enlarge"]=dict(zip(FAR,(3,5,8),strict=True))
    return [pair(0,CLOSE,"The starting vehicle in Battle. Compare the windows, arches, lights and wheels. The revised cab uses the green finish with no luggage."),
            moving,height]


def publish():
    from gallery import SITE, refresh_review, valid
    refresh_review(SITE,lambda doc,image:install(doc,cards(valid,image,SITE)))


if __name__=="__main__":publish()
