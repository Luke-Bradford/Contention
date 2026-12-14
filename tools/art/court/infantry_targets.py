"""Original costume concepts and two camera-scale previews on the private art page."""
from hashlib import sha256
from math import radians,cos,sin,tan,isclose
from statistics import median
import json
from PIL import Image
from gallery import COURT,HERE,SITE,read,valid

ROOT=COURT/"Field/Targets"
TITLE="Infantry targets"
# Native pixel centres on empty ground in Bend's two overcast captures.
CROPS={40:{"Grass":(288,618),"Road":(905,795),"Gravel":(426,408)},
       90:{"Grass":(542,548),"Road":(949,677),"Gravel":(660,434)}}


def footprint(height,m):
    """Centre-frame projected vertical extent of an upright 1.80 m adult."""
    if (m["output_size"]!=[1920,1080] or m["screen_percentage"]!=100 or m["dynamic_resolution_mode"]!=0
        or m["fov_axis"]!="horizontal" or m["fov_h_deg"]!=50 or m["light_preset"]!="overcast"
        or not isclose(m["height_above_ground_m"],height,abs_tol=.001)
        or not isclose(m["pitch_deg"],{40:-42.1778,90:-50.}[height],abs_tol=.001)):
        raise ValueError("Unexpected Battle camera")
    pitch=radians(-m["pitch_deg"])
    slant=height/sin(pitch)
    if "slant_to_centre_m" in m and not isclose(m["slant_to_centre_m"],slant,abs_tol=.01):
        raise ValueError("Check camera distance")
    px=1920/(2*slant*tan(radians(m["fov_h_deg"]/2)))
    return 1.8*cos(pitch)*px


def heights(path):
    """Check the six silhouettes independently. Source images stay intact."""
    with Image.open(path) as im:
        if im.mode!="RGBA" or im.size!=(1536,1024):
            raise ValueError("Check the two rows of cutouts")
        alpha=im.getchannel("A")
        result=[]
        for j in range(2):
            for i in range(3):
                x,y=i*512,j*512
                # Ignore faint antialiasing and up to three stray edge pixels.
                region=alpha.crop((x,y+3,x+512,y+509))
                box=region.point(lambda p:255 if p>160 else 0).getbbox()
                if not box or box[0]<16 or box[2]>496 or not 450<box[3]-box[1]<=506:
                    raise ValueError("Expected one complete figure per cell")
                result.append(box[3]-box[1])
        return result


def card(image):
    hashes=read(HERE/"infantry_sources.json")
    def asset(name):
        path=HERE/"infantry_prompts.json" if name=="prompts" else ROOT/name
        if sha256(path.read_bytes()).hexdigest()!=hashes[name]:
            raise ValueError("Changed target input "+name)
        return path
    asset("prompts")
    def add(file,size):
        p=asset(file)
        valid(p,size)
        return image(p)
    def sheet(team):
        return {"Field":add(team+"-field.png",(1672,941)),
                "Uniform":add("ADC-kit.png" if team=="ADC" else "EDP.png",(1536,1024))}
    scale=[]
    for i,h in enumerate((40,90),31):
        folder="../Bend/Shots/Individual/"
        m=read(asset(folder+f"game{h}.json"))
        pixels=footprint(h,m)
        cutout=f"Rise{h}.png"
        extents=heights(asset(cutout))
        display=round(1024*pixels/median(extents))
        if any(abs(n*display/1024-pixels)>1 for n in extents):
            raise ValueError("Uneven concept scale")
        scale.append(dict(m=h,px=round(pixels),height=display,rows=add(cutout,(1536,1024)),
                          ground=add(folder+f"Individual_{i}_game{h}.png",(1920,1080)),patches=CROPS[h]))
    return dict(name=TITLE,source="Infantry concept · for review",views=sheet("ADC"),installed=sheet("EDP"),
                primary="ADC",baseline="EDP",scale=scale,
                note="Look at the posture, helmet, waist and pack. ADC wears a narrow tan carrier. EDP has a high collar and a broad pack. Individual kit shows the current Unreal models.")


def install(doc,item):
    units=doc["review"]["units"]
    if item.get("name")!=TITLE or any(r["name"]==TITLE for r in units[1:]):
        raise ValueError("Check infantry order")
    if units and units[0]["name"]==TITLE:units[0]=item
    else:units.insert(0,item)


def refresh(folder=SITE):
    from gallery import refresh_review
    refresh_review(folder,lambda doc,image:install(doc,card(image)))


if __name__=="__main__":refresh()
