"""Publish matched lighting and overlay takes as controls on the existing film."""
from gallery import SITE,refresh_review
from drive_gallery import movie_file
from crossing_gallery import PEOPLE
from squad_light import clips,FPS,COUNT,CASES,c
from squad_read import inspect


def apply(rows,image,folder=SITE):
    files=clips()
    aim=inspect()
    film,=[r for r in rows if r["name"]=="Moving infantry"]
    def series(case):
        return dict(views={name:image(files[case,k][0][60]) for name,k in PEOPLE.items()},
            clips={name:movie_file(folder,*files[case,k][1:]) for name,k in PEOPLE.items()})
    film.update(series("Cloud"))
    film.update(lighting={k:series(k) for k in CASES if k!="Cloud"},fps=FPS,frames=COUNT,
        tracks={name:dict(radius=52 if k.endswith("40") else 27,points=aim[k])
                for name,k in PEOPLE.items() if k in c.FOCUS},
        note="Pause and change the light or team colour to see the same step. At 40 or 90 m, Follow enlarges one person. At ground level the overlay fades out. EDP → Foot plant shows the boot sinking into the road.",
        source="Private Battle · 30 fps · four seconds")
    import step_gallery
    if step_gallery.RECORD.is_file():
        step_gallery.apply(rows,image)


def publish():
    refresh_review(SITE,lambda doc,image:apply(doc["review"]["units"],image))


if __name__=="__main__":publish()
