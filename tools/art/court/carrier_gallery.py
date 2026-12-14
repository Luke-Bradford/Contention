"""Keep the working cab, isolated comparisons and matching footage on one page."""
from carrier_check import review,pairs
from carrier_track import reviewed
from drive_gallery import CLOSE,FAR,movie_file

REAR={"Tailgate":"hatch","Spare":"carrier","Bag":"basket","Mud flaps":"flap","Rear in sun":"hatchSun"}


def update(light,drive,height,table,image,folder):
    now=table["Current"]
    before=table["Control"]
    for card,names in ((light,CLOSE),(height,FAR)):
        for title,key in names.items():
            card["views"][title]=image(now[key][0])
    for slot,group in (("views",now),("installed",before)):
        card={name:image(group[key][0]) for name,key in REAR.items()}
        if set(card)&set(light[slot]):raise ValueError("Duplicate rear comparison")
        light[slot]={**card,**light[slot]}
    light["note"]="Compare the first five views to see what the spare and bag add to No. 87. Step and Stencil isolate the door trim. Other views compare with the installed cab."
    drive["note"]="Watch No. 87 pull away. Look for the matching door and rear numbers. The luggage, flaps and driver hold a fixed pose."
    height["note"]="Compare No. 87 with the installed transport. Enlarge to check how much of the spare still shows."
    films=reviewed()
    drive["views"]={label:image(poster) for label,poster,_,_ in films}
    drive["clips"]={label:movie_file(folder,clip,sha) for label,_,clip,sha in films}


def revise(light,drive,height,previous,image,folder):
    table=review()
    for key in (*CLOSE.values(),*FAR.values()):
        pairs(previous[key][1],table["Current"][key][1])
    update(light,drive,height,table,image,folder)


if __name__=="__main__":
    from footboard_gallery import publish
    publish()
