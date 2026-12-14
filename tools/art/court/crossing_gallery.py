"""Update the infantry clips, road and team comparisons in the one current page."""
from gallery import SITE,refresh_review
from drive_gallery import movie_file
from crossing_check import FOCUS,review
from crossing_motion import process

TITLES=("Moving infantry","Team colours","Road crossing")
PEOPLE={"ADC":"heel","EDP":"path","ADC 40 m":"adc40","EDP 40 m":"edp40","ADC 90 m":"adc90","EDP 90 m":"edp90"}
ROAD={"North":("Sun","north"),"South":("Cloud","south"),"ADC":("Cloud","heel"),"EDP":("Cloud","path"),
      "ADC in sun":("Sun","heel"),"EDP in sun":("Sun","path"),"From behind":("Sun","rear"),
      "Sunlit verge":("Sun","south"),"South 40 m":("Cloud","adc40"),"North 40 m":("Cloud","edp40"),
      "South 90 m":("Sun","adc90"),"North 90 m":("Sun","edp90")}


def place(rows,items):
    if [i["name"] for i in items]!=list(TITLES):raise ValueError("Check infantry studies")
    keep=[r for r in rows if r["name"] not in TITLES]
    i=[r["name"] for r in keep].index("Squad uniforms")+1
    rows[:]=keep[:i]+items+keep[i:]


WOODLAND={"Bracken":("Sun","fronds"),"On the bank":("Sun","bank"),"Under the trees":("Cloud","roots")}


def match_pose(a,b):
    # Fixed rectangles include the newly replaced forest. Match both red uniform bands instead.
    import numpy as np
    for y in (260,410):
        def tape(frame):
            rgb=frame[y:y+100,780:1170].astype(np.int16)
            return (rgb[:,:,0]>120)&(rgb[:,:,0]-rgb[:,:,1]>60)&(rgb[:,:,1]<115)
        x,z=tape(a),tape(b)
        if min(x.sum(),z.sum())<100 or (x&z).sum() < .95*(x|z).sum():
            raise ValueError("Check alignment of the lead soldier")


def studies():
    from crossing_contact import ROOT,results,FRAMES
    from bracken_motion import MOTION,current as movies
    original=review()
    contact=results(original) if (ROOT/"Original/Boots/plan.sha256").is_file() else {}
    if not MOTION.is_file():return original,process(original),contact,{}
    from bracken_check import review as check_wood
    from crossing_check import camera,photo
    updated=check_wood()
    takes=movies(updated)
    for label,(prior,_) in contact.items():
        revised=takes["path"][0][FRAMES[label]]
        match_pose(photo((prior,)),photo((revised,)))
        contact[label]=(prior,revised)
    files={key:(frames[60],clip,sha) for key,(frames,clip,sha) in takes.items()}
    for sky in ("Sun","Cloud","Tint"):
        original["Tar",sky]=updated["Edge",sky]
        if sky!="Tint":
            for key,(_,ref) in original["Base",sky].items():
                camera(key,updated["Edge",sky][key][1],sky,ref)
    woodland={label:(updated["Tar",sky][key][0],updated["Edge",sky][key][0])
              for label,(sky,key) in WOODLAND.items()}
    return original,files,contact,woodland


def current(rows,image,folder):
    groups,files,contact,woodland=studies()
    def infantry(sky):
        return {label:image(groups["Tar",sky][key][0]) for label,key in PEOPLE.items() if key in FOCUS}
    def road(mode):
        return {label:image(groups[mode,sky][key][0]) for label,(sky,key) in ROAD.items()}
    moving=dict(name=TITLES[0],source="Private Battle · game footage",
        note="Play or scrub four seconds of each squad crossing the road. Both use the current bodies and movement. Team colour is off.",
        views={label:image(files[key][0]) for label,key in PEOPLE.items()},
        clips={label:movie_file(folder,*files[key][1:]) for label,key in PEOPLE.items()})
    team=dict(name=TITLES[1],source="Private Battle · overcast",
        note="Compare the same step with team colour off and on. At 40 or 90 m, Enlarge follows one soldier in both pictures.",
        views=infantry("Tint"),installed=infantry("Cloud"),primary="Colour on",baseline="Colour off",subject="soldier",
        enlarge={"ADC 40 m":4,"EDP 40 m":4,"ADC 90 m":8,"EDP 90 m":8},
        focus={label:[round(FOCUS[k][0]/19.2,3),round(FOCUS[k][1]/10.8,3)] for label,k in PEOPLE.items() if k in FOCUS})
    ground=dict(name=TITLES[2],source="Private Battle · two stretches of the same road",
        note="Compare the repairs, wheel marks and broken edges. Each stretch keeps its own pattern in both skies. The low sun still washes out the southern verge.",
        views=road("Tar"),installed=road("Base"),primary="Worn",baseline="Original")
    if woodland:
        ground["primary"]="Revised"
        for slot,n in (("installed",0),("views",1)):
            ground[slot]={label:image(pair[n]) for label,pair in woodland.items()}|ground[slot]
    if contact:
        ground.update(subject="soldier",enlarge={label:5 for label in contact},
                      focus={label:[54.8,55.6] for label in contact})
        for label,(original,revised) in contact.items():
            ground["installed"][label]=image(original)
            ground["views"][label]=image(revised)
        ground["note"]="Compare repairs, cracks and wheel marks. For the EDP boot choose Landing, Enlarge, then Planted. The boot sinks into both surfaces."
        moving["note"]="Each clip shows four seconds of Battle with team colour off. Watch the EDP boot at 2.13 seconds. Road crossing shows the same step on both surfaces."
    if woodland:
        ground["note"]="Compare the woodland behind EDP. Choose Sunlit verge for the grass. To check the boot, choose Landing, Enlarge, then Planted."
    place(rows,[moving,team,ground])
    if woodland:
        from squad_read import REPORT
        if REPORT.is_file():
            from squad_gallery import apply
            apply(rows,image,folder)


if __name__=="__main__":
    refresh_review(SITE,lambda doc,image:current(doc["review"]["units"],image,SITE))
