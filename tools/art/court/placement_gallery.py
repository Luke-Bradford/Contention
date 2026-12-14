"""Replace the existing review entries in place. No extra page, tab or history."""
from patina_gallery import FINISH,STATES,COAT,TITLES,place
from sleeve_check import FIELD as SQUADS

FIELD={"ADC close":"adcNear","EDP close":"edpNear","ADC group":"adcRear","EDP group":"edpPass",**SQUADS}


def pair(image,groups,name,views,key,other,primary,baseline,note):
    def select(m):
        return {title:image(groups[m][k][0]) for title,k in views.items()}
    return dict(name=name,source="Private Battle",note=note,primary=primary,baseline=baseline,
                views=select(key),installed=select(other))


def finishes(image,groups):
    def card(i,views,note):
        return pair(image,groups,TITLES[i],views,"Live","Swap","Map finish","Swapped",note)
    return [
        card(0,FINISH,"Each house gets its finish from its map ID. Compare swaps the two addresses’ paint and wear values. The same mesh and texture maps stay on each plot."),
        card(1,STATES,"Watch the paint below the letterbox in the gate views. The house keeps its finish through five staged models and reset."),
        pair(image,groups,TITLES[2],COAT,"Full","FullOther","Map finish","Alternate",
             "Two baked finishes on the same houses. Look for different repairs, damp and missing plaster around the red door.")]


def outfits(rows,image,groups):
    label="Squad uniforms"
    i,=[i for i,r in enumerate(rows) if r["name"]==label]
    rows[i]=pair(image,groups,label,FIELD,"Personal","Uniform","Individual","Uniform",
                 "Compare the packs in the two group views. Battle varies luggage across both sides and cloth on one role per side. The repeated kneeling pose and pale EDP pack still need work.")


def publish():
    from gallery import refresh_review,valid,SITE
    import pigment_check,wardrobe_check
    walls=pigment_check.review(valid)
    from twill_check import REVIEW
    from twill_gallery import place as current_outfits,review as current_review
    latest=REVIEW.is_file()
    cast=(current_review if latest else wardrobe_check.review)(valid)
    def amend(doc,image):
        place(doc["review"]["village"],finishes(image,walls))
        (current_outfits if latest else outfits)(doc["review"]["units"],image,cast)
    refresh_review(SITE,amend)


if __name__=="__main__":publish()
