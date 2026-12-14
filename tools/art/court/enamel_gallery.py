"""Keep one transport group with new material comparisons and the current drive."""
import drive_gallery
import rim_check
from enamel_check import WORK,read,review,movie,SCRIPT


def cards(valid,image,folder):
    boards=WORK.parent/"Footboard"
    if all((boards/key).is_file() for key in ("stills.json","motion.json","tracking.json")):
        from footboard_gallery import cards as latest
        return latest(valid,image,folder)
    groups,field=review(valid)
    parked=rim_check.assemble(image,*(groups[m] for m in ("Control","Tyre","Identical","Stock")))
    # Compare the mixed and uniform finishes with the identical group from the same cameras.
    for idx,label,key in ((0,"Same paint","group"),(0,"Same paint up close","quarter"),
                          (0,"Same paint in sun","groupSun"),(3,"Same paint · 40 m","game40")):
        row=parked[idx]
        row["views"][label]=image(groups["Ochre"][key][0])
        row["installed"][label]=image(groups["Identical"][key][0])
        if idx==3:row["enlarge"][label]=3
    parked[0]["note"]="The middle cab stays the same. Choose Same paint to keep all three ochre with identical roof bags. Compare the pattern and mud on the outer two."
    parked[1]["note"]="Look at the tread, wheel openings and dirt under the doors. The revised model also has a new paint finish."
    parked[2]["note"]="Compare the lamps, mirrors, arches and finish. Look for mud behind the front wheel and wear along the edges."
    parked[3]["note"]="Compare the three transports outside the shop. Same paint keeps the same colour and roof bags at 40 m."
    driver=WORK.parent/"Driver"
    if (driver/"stills.json").is_file() and (driver/"motion.json").is_file():
        from driver_gallery import cards as seated
        return parked+seated(valid,image,folder)
    clips=movie.clips(read(WORK/"motion.json"),WORK,SCRIPT)
    active=drive_gallery.assemble(image,folder,field["installed"],field["current"],clips)
    active[0]["note"]="Compare the starting vehicle in Battle. Choose Doors or Cabin for chipped edges, rain marks and dried mud. The cab is empty."
    return parked+active


def install(doc,items):
    if any(row["name"]=="Roof loads" for row in items):
        from haul_gallery import install as insert
        return insert(doc,items)
    rim_check.install(doc,items[:4])
    from driver_gallery import DRIVERS,install as seated
    place=seated if any(row["name"]==DRIVERS for row in items) else drive_gallery.install
    place(doc,items[4:])


def publish():
    from gallery import SITE,refresh_review,valid
    refresh_review(SITE,lambda doc,image:install(doc,cards(valid,image,SITE)))


if __name__=="__main__":publish()
