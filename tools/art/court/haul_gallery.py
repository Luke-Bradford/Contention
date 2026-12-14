"""Keep the same transport menu, with an extra row for like-for-like luggage comparisons."""
from haul_check import records,VIEWS

TITLE="Roof loads"
ANGLES={"Shop":"group","Street":"road","Side":"quarter","Low sun":"groupSun"}
FAR={"40 m":"game40","90 m":"game90","150 m":"game150","40 m · Sun":"game40Sun","90 m · Sun":"game90Sun"}


def card(groups,image):
    labels={"Row":"group","Row in sun":"groupSun","40 m":"game40","90 m":"game90","150 m":"game150"}
    sheets={}
    for face,key,suffix in (("All three","roof",""),("From the end","end"," end"),("In sun","roof"," in sun")):
        columns={}
        for i,label in enumerate(("Cases","Bedroll","Cover")):
            label+=suffix
            columns[("Left","Middle","Right")[i]]=label
            labels[label]=key+str(i)+("Sun" if face=="In sun" else "")
        sheets[face]=columns
    def pack(mode):return {label:image(groups[mode][k][0]) for label,k in labels.items()}
    return dict(name=TITLE,source="Private Battle · three parked cabs",primary="Individual",baseline="Repeated",
                views=pack("Packed"),installed=pack("Repeat"),sheets=sheets,
                enlarge={"40 m":3,"90 m":5,"150 m":8},
                note="The same three ochre cabs carry different loads. Choose All three and Compare, then select a roof. Look for the two handles, rolled bedding and patched cover.")


def update(rows,groups,image):
    if rows[0]["name"]!="Three transports" or rows[3]["name"]!="Group at 40–150 m":raise ValueError("Group order")
    for row,shots in ((rows[0],ANGLES),(rows[3],FAR)):
        for angle,key in shots.items():
            if angle not in row["views"]:raise ValueError(angle)
            row["views"][angle]=image(groups["Mixed"][key][0])
    rows[0]["note"]="Shop varies paint and luggage. Roof loads isolates the bags. Same paint holds the bags and colour fixed. Choose Three doors to compare the mud and numbers."
    rows.insert(1,card(groups,image))
    return rows


def install(doc,items):
    # Rebuild the same comparison using the current reviewed vehicles.
    from enamel_gallery import install as apply
    rows=doc["review"]["units"]
    roofs=[i for i in items if i["name"]==TITLE]
    if len(roofs)!=1:raise ValueError("One current roof comparison")
    rows[:]=[r for r in rows if r["name"]!=TITLE]
    apply(doc,[r for r in items if r["name"]!=TITLE])
    first=next(i for i,row in enumerate(rows) if row["name"]=="Three transports")
    rows.insert(first+1,roofs[0])


def publish_pair():
    """Publish all the matched Battle angles without waiting for the mixed colour layout."""
    from haul_check import WORK
    from gallery import SITE,refresh_review
    if (WORK/"review.json").exists():raise ValueError("Use the full publisher")
    groups=records(full=True,pair=True)
    def amend(doc,image):
        rows=doc["review"]["units"]
        rows[:]=[i for i in rows if i["name"]!=TITLE]
        index=next(i for i,r in enumerate(rows) if r["name"]=="Three transports")
        rows.insert(index+1,card(groups,image))
    refresh_review(SITE,amend)


if __name__=="__main__":
    import sys
    if sys.argv[1:]==["--pair"]:publish_pair()
    elif not sys.argv[1:]:
        from footboard_gallery import publish
        publish()
    else:raise ValueError("Use --pair for the matching cabs only")
