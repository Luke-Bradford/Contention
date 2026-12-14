"""Keep the two matching side views, seated crew, existing comparisons and new drive together."""
import rim_check,drive_gallery,driver_gallery
from drive_check import stills,pairs
from footboard_check import WORK,SCRIPT,HERE,read,digest,review,movie,SHOTS,fleet
from gallery import SITE,refresh_review,valid
from enamel_gallery import install

DOORS={"No. 87":"door0","No. 46":"door1","No. 30":"door2"}


def comparison(row,label,key,table,image):
    row["views"][label]=image(table["Ochre"][key][0])
    row["installed"][label]=image(table["Identical"][key][0])


def parked(table,image):
    # Keep original geometry for the wheel and trim comparisons.
    data=rim_check.assemble(image,table["Control"],table["Tyre"],table["Identical"],table["Stock"])
    for i,label,key in ((0,"Same paint","group"),(0,"Same paint up close","quarter"),
                        (0,"Same paint in sun","groupSun"),(3,"Same paint · 40 m","game40")):
        comparison(data[i],label,key,table,image)
        if i==3:data[i]["enlarge"][label]=3
    data[0]["sheets"]={}
    for label,suffix,tail in (("Three doors","",""),("Doors in sun"," in sun","Sun")):
        data[0]["sheets"][label]={side:name+suffix for side,name in zip(("Left","Middle","Right"),DOORS,strict=True)}
        for title,key in DOORS.items():comparison(data[0],title+suffix,key+tail,table,image)
    data[0]["note"]="Same paint keeps the ochre finish and bags. Choose Three doors and Compare to see the wear and numbers together. Select a door for a closer look."
    data[1]["note"]="Choose Both wheels to see the full step. Look for dirt inside the openings and rust along the steel rim."
    data[2]["note"]="Compare the lamps, mirrors and arches. Quarter shows the new running board and door number."
    data[3]["note"]="Look outside the shop. Same paint keeps the same colour and bags at 40 m. The door numbers fade at distance."
    return data


def originals():
    out={}
    for key in ("Stock","Control"):
        out[key]=fleet.parked_frames(fleet.WORK,key,valid,fleet.SCRIPT,"rim_views.json",SHOTS,fleet.SCENARIO)
        if {k:digest(v[0]) for k,v in out[key].items()}!=read(fleet.WORK/"stills.json")["images"][key]:
            raise ValueError("Check installed controls")
    return out


def cards(check,image,folder):
    table=review()
    old=stills("Original",check)
    for k,v in old.items():pairs(v[1],table["Current"][k][1])
    table.update(originals())
    for k in SHOTS:
        for group in ("Stock","Control"):pairs(table[group][k][1],table["Tyre"][k][1])
    record=read(WORK/"motion.json")
    evidence=read(WORK/"tracking.json")
    if (evidence["motion"]!=digest(WORK/"motion.json") or evidence["script"]!=digest(HERE/"footboard_track.py")
        or record["cab"]!=digest(WORK/"Current/model.json")):raise ValueError("Recheck movement")
    clips=movie.clips(record,WORK,SCRIPT)
    light,drive,height=drive_gallery.assemble(image,folder,old,table["Current"],clips)
    light["baseline"]="Original"
    for label,key,centre,factor in (("Step","doors",[64.5,51.5],2.8),("Stencil","cabin",[77,82],2.35)):
        for slot,src in (("views","Current"),("installed","Plain")):
            light[slot][label]=image(table[src][key][0])
        light.setdefault("enlarge",{})[label]=factor
        light.setdefault("focus",{})[label]=centre
    light["note"]="Step and Stencil keep the driver and paint fixed. Choose Compare and Enlarge for a closer look. Other angles compare with the installed model."
    drive["note"]="Watch No. 87 cross the field. The door paint travels with the cab. The driver holds a fixed pose."
    def driver(mode):
        return {label:image(table[mode][key][0]) for label,key in driver_gallery.VIEWS.items()}
    crew=dict(name=driver_gallery.DRIVERS,source="Private Battle · same vehicle",primary="Peaked cap",baseline="Wool hat",
              note="Compare headwear, gaze and jacket in the same seat. The ear and jaw still look angular up close.",
              views=driver("Current"),installed=driver("Other"))
    items=parked(table,image)
    if (WORK.parent/"Haul/review.json").exists():
        from haul_gallery import update,records,ANGLES,FAR
        from fleet_check import same_camera
        groups=records()
        for k in (*ANGLES.values(),*FAR.values()):
            if not same_camera(groups["Mixed"][k][1],table["Identical"][k][1]):
                raise ValueError("Cab comparison camera "+k)
        update(items,groups,image)
    elif (WORK.parent/"Haul/pair.json").is_file():
        from haul_gallery import card,records
        items.insert(1,card(records(pair=True),image))
    elif (WORK.parent/"Haul/Cloth/look.json").is_file():
        from haul_look import insert,card
        insert(items,card(image))
    if (WORK.parent/"Carrier/tracking.json").is_file():
        from carrier_gallery import revise
        revise(light,drive,height,table["Current"],image,folder)
    return items+[light,crew,drive,height]


def publish():
    refresh_review(SITE,lambda doc,image:install(doc,cards(valid,image,SITE)))


if __name__=="__main__":publish()
