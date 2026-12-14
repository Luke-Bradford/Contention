"""Show the two house finishes and the same surviving plaster after damage."""
from patina_check import review

FINISH={"By the car":"whole_corner","Gate":"whole_street","Porch":"whole_porch",
        "Sills":"whole_sills","By the barn":"whole_west","Red door":"whole_entry",
        "Brickwork":"whole_detail","Balcony":"whole_rail","Low sun":"whole_cornerSun",
        "By the barn in sun":"whole_westSun","40 m":"whole_game40","90 m":"whole_game90","150 m":"whole_game150"}
STATES={"Structural":"open_corner","Intact":"whole_corner","Light":"light_corner",
        "Partial collapse":"partial_corner","Ruin":"ruin_corner","Return":"back_corner",
        "Reset":"reset_corner","Gate":"whole_street","Gate after damage":"open_street","Gate reset":"reset_street"}
COAT={"Red door":"whole_entry","Plaster":"whole_detail","Plaster in sun":"whole_detailSun",
      "Across the lane":"whole_west","Lane in sun":"whole_westSun","Green door":"whole_porch","Gate":"whole_street"}
TITLES=("House finishes","Wear after damage","Worn plaster")


def cards(image,groups):
    def card(i,views,note,alternate="Other"):
        def pack(mode):return {label:image(groups[mode][key][0]) for label,key in views.items()}
        return dict(name=TITLES[i],source="Private Battle · same buildings",note=note,
                    views=pack("Current"),installed=pack(alternate),primary="Map finish",
                    baseline="Alternate" if alternate=="Other" else "Original")
    return [
        card(0,FINISH,"Compare the same two houses with different paint, runoff and repairs. Try Brickwork for the exposed patch by the red door."),
        card(1,STATES,"Follow the wear below the letterbox in the three gate views. These are staged changes between five building models."),
        card(2,COAT,"Compare the new finish with the original plaster on both houses. Look for the older coat showing through at ground level.","Original")]


def place(rows,items):
    if tuple(k["name"] for k in items)!=TITLES:raise ValueError("Check house choices")
    names=[r["name"] for r in rows]
    if names.count("Nine houses")!=1 or any(names.count(k)>1 for k in TITLES):
        raise ValueError("Check the village menu")
    rows[:]=[r for r in rows if r["name"] not in TITLES]
    i=next(i for i,r in enumerate(rows) if r["name"]=="Nine houses")
    rows[i+1:i+1]=items


def publish():
    from gallery import refresh_review,valid,SITE
    from pigment_project import WORK
    if (WORK/"review.json").is_file():
        from placement_gallery import publish as current
        return current()
    groups=review(valid)
    refresh_review(SITE,lambda doc,image:place(doc["review"]["village"],cards(image,groups)))


if __name__=="__main__":publish()
