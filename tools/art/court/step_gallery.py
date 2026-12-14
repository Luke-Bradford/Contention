"""Add the two existing ADC kit trials to Road crossing on the current page."""
from gallery import SITE,refresh_review
from step_check import RECORD,evidence,read

CHOICES={"ADC landing":(60,[42.6,65.9]),"ADC stride":(68,[49.4,65.9])}


def insert(rows,image,films,delta):
    road,=[row for row in rows if row["name"]=="Road crossing"]
    if not all(k in road["enlarge"] for k in ("Landing","Planted")):
        raise ValueError("Restore the EDP comparison first")
    for label,(i,centre) in CHOICES.items():
        checks=delta["heel"][str(i)]
        if checks["boot"]<=2000 or checks["ankle"]>10:
            raise ValueError("Check the camera and kit change")
        for group,source in (("installed","Current"),("views","Fitted")):
            road[group][label]=image(films[source]["heel"][i])
        road["enlarge"][label]=4
        road["focus"][label]=list(centre)
    road.update(source="Private Battle · road and boot comparisons",
        note="Choose Compare and Enlarge for the boots. ADC landing and ADC stride change the outfit on the same road. Landing and Planted keep the EDP model and change the road. The foot sinks in both.")


def apply(rows,image):
    films,report=evidence(True)
    if report!=read(RECORD):raise ValueError("Check the recorded comparisons")
    insert(rows,image,films,report["delta"])


if __name__=="__main__":
    refresh_review(SITE,lambda doc,image:apply(doc["review"]["units"],image))
