"""Keep the two live comparisons next to the current designs on the single page."""
from placement_gallery import FIELD,pair as comparison
from twill_check import review as original_review


def review(valid):
    from satchel_check import REVIEW,review as paired_review
    return (paired_review if REVIEW.is_file() else original_review)(valid)

TITLE="EDP uniform"
GROUP="Squad uniforms"
OPEN="Infantry targets"
# These limited trials have been replaced by live individual selection and the shared group comparison.
OLDER={"Uniforms in Battle","Infantry in Battle","Squad packs","Pack variations","Uniform variations"}
VIEWS={"Canvas":("Close","edpPass"),"Group":("Cloud","edpPass"),
       "Canvas in sun":("CloseSun","edpPass"),"Group in sun":("Sun","edpPass"),
       "40 m":("PlainCloud","edp40Plain"),"90 m":("PlainCloud","edp90Plain"),
       "40 m in sun":("PlainSun","edp40Plain"),"90 m in sun":("PlainSun","edp90Plain"),
       "Tint 40 m":("Cloud","edp40Tint"),"Tint 90 m":("Cloud","edp90Tint"),
       "Tint 40 m in sun":("Sun","edp40Tint"),"Tint 90 m in sun":("Sun","edp90Tint")}


def place(rows,image,groups):
    names=[r["name"] for r in rows]
    if names.count(OPEN)!=1 or names.count(GROUP)!=1 or names.count(TITLE)>1:
        raise ValueError("Check the infantry menu")
    paired="Follow" in groups["Dyed"]
    extra={"Rear":("Follow","back"),"Seam":("Follow","seam"),
           "Rear in sun":("FollowSun","back"),"Seam in sun":("FollowSun","seam")} if paired else {}
    views={**extra,**VIEWS}
    shots={m:{label:groups[m][take][key] for label,(take,key) in views.items()} for m in ("Dyed","Reference")}
    cloth=comparison(image,shots,TITLE,{k:k for k in views},"Dyed","Reference","Revised","Original",
        "Compare the pack and jacket on the soldier in front. Use Enlarge in the group and game views to find him in both pictures.")
    cloth["subject"]="soldier"
    cloth["enlarge"]={}
    cloth["focus"]={}
    # Pixel centres in both skies, measured on the matched 1920 by 1080 images.
    targets={"edp40":(5,1520,935),"edp90":(10,1107,639),"edpPass":(2.5,1394,536)}
    for label,(take,key) in VIEWS.items():
        if take.startswith("Close"):continue
        scale,x,y=targets[key.removesuffix("Tint").removesuffix("Plain")]
        cloth["enlarge"][label]=scale
        cloth["focus"][label]=[round(x/19.2,3),round(y/10.8,3)]
    if paired:
        cloth["note"]="Rear and Seam show the high pack. Canvas shows the low pack. At 40 or 90 m choose Enlarge, then High pack to switch soldiers."
        cloth["otherFocus"]={label:([30.156,36.204] if "40" in key else [30.938,40.093])
                             for label,(_,key) in VIEWS.items() if key!="edpPass"}
    people=comparison(image,groups["Dyed"],GROUP,FIELD,"Cloud","Uniform","Individual","Uniform",
        "Compare personal gear on and off. ADC group and EDP group show the different bags. The kneeling poses still repeat.")
    rows[:]=[r for r in rows if r["name"] not in OLDER|{TITLE,GROUP}]
    i=next(i for i,r in enumerate(rows) if r["name"]==OPEN)+1
    rows[i:i]=[cloth,people]


def publish():
    from gallery import refresh_review,valid,SITE
    groups=review(valid)
    refresh_review(SITE,lambda doc,image:place(doc["review"]["units"],image,groups))


if __name__=="__main__":publish()
