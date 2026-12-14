"""Publish the model showcase. Keep study comparisons out of the live folder."""
import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageStat

HERE = Path(__file__).resolve().parent
SAVED = HERE.parents[2] / "Saved"
COURT = SAVED / "Court"
SITE = SAVED / "Art"
PROOF = COURT / "Proof"


def valid(path, size=None):
    with Image.open(path) as image:
        if image.format != "PNG" or (size and image.size != size):
            raise ValueError(f"Unexpected capture format or size at {path}")
        image.load()
        if max(ImageStat.Stat(image).mean[:3]) < 8:
            raise ValueError(f"Near-black frame at {path}")
        return list(image.size)


def update(path, data):
    tmp = path.with_suffix(path.suffix+f".{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp,path)



ROOT = HERE.parents[2]
DATA = ROOT/"data"
WORK = Path(r"D:\Contention\work")
SURVEY = COURT/"Survey"
BUILDINGS = ROOT/"Content/Environment/Buildings/Meshes"
UNITS = ROOT/"Content/Units"


def read(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def geography():
    folder=DATA/"maps/greybox_01"
    m=read(folder/"map.json")
    scenario=read(folder/"scenario_slice.json")
    assert scenario["map"]==m["id"]
    footprints=[dict(f,mesh=(BUILDINGS/("SM_"+f["id"]+".uasset")).is_file())
                for f in m["features"] if f["type"]=="building"]
    with (DATA/"units.csv").open(encoding="utf-8-sig") as stream:
        by_id={row["id"]:row for row in csv.DictReader(stream)}
    roster=[]
    counts=Counter(f["unit"] for f in scenario["forces"])
    for key,count in counts.items():
        row=by_id[key]
        roster.append(dict(id=key,name=row["name"],role=row["role"],faction=row["faction"],count=count))
    factions=[]
    for f in read(DATA/"factions.json")["factions"]:
        fid=f["id"]
        people=list((UNITS/"Soldiers").glob(f"SK_Soldier_{fid}_[0-9].uasset"))
        vehicles=list((UNITS/"Vehicles").glob(f"SM_{fid}_*_Hull.uasset"))
        factions.append(dict(id=fid,name=f["name"],colour=f["colour"],people=len(people),vehicles=len(vehicles),
                             roles=[r for r in roster if r["faction"]==fid]))
    return dict(size=m["size_m"],terrain=m["terrain"],trees=m["trees"],features=m["features"],
                relief=m["relief"],footprints=footprints,points=scenario["victory"]["points"],
                factions=factions)



def check_viewer(page):
    """Parse the inline viewer before replacing either half of the live local review."""
    scripts=re.findall(rb"<script>(.*?)</script>",page,re.S|re.I)
    node=shutil.which("node")
    if node and scripts:
        process=subprocess.run([node,"--check","-"],input=b"\n".join(scripts),capture_output=True,timeout=20)
        if process.returncode:
            raise ValueError("Review script failed to parse\n"+process.stderr.decode("utf8",errors="replace"))


def publish(doc, folder=SITE):
    """Commit the complete, validated collection last. Ignore unchanged refreshes."""
    if folder.resolve()==SITE.resolve() and set(doc)!={'items','featured'}:
        raise ValueError('Use showcase.rebuild() for the live gallery')
    template=(HERE/"gallery.html").read_bytes()
    # View order sets the first image, so a reorder is also a publishable change.
    doc_bytes=json.dumps(doc).encode()
    version=hashlib.sha256(template).hexdigest()[:12]
    revision=hashlib.sha256(doc_bytes+template).hexdigest()[:16]
    header=f'window.artNow({{"revision":"{revision}","template":"{version}",'.encode()
    target=folder/"latest.js"
    page=template.replace(b"__VERSION__",version.encode())
    if not (folder/"index.html").exists() or (folder/"index.html").read_bytes()!=page:
        check_viewer(page)
        update(folder/"index.html",page)
    if not target.exists() or not target.read_bytes().startswith(header):
        timestamp=datetime.now(timezone.utc).isoformat()
        update(target,header+b'"date":"'+timestamp.encode()+b'","data":'+doc_bytes+b"});")
    print(folder/"index.html", revision)


def refresh_review(folder,amend):
    if folder.resolve()==SITE.resolve():
        # Individual asset scripts once spliced comparisons into the viewer.
        # Re-select from their current render files instead of retaining history.
        from showcase import rebuild
        return rebuild()
    from hashlib import sha256
    from current_infantry import decode
    current=folder/"latest.js"
    old=current.read_bytes()
    template=(HERE/"gallery.html").read_bytes()
    # Allow one verified layout migration from the earlier, single-page viewer.
    previous=(folder/"index.html").read_bytes()
    token=json.loads(old[len(b"window.artNow("):-2])["template"].encode()
    prior=previous.replace(token,b"__VERSION__")
    doc=decode(old,prior)
    def image(src):
        raw=src.read_bytes()
        link="media/"+sha256(raw).hexdigest()[:24]+".png"
        dest=folder/link
        if not dest.exists():update(dest,raw)
        if dest.read_bytes()!=raw:raise ValueError(link)
        return link
    amend(doc,image)
    if current.read_bytes()!=old or (folder/"index.html").read_bytes()!=previous or (HERE/"gallery.html").read_bytes()!=template:
        raise ValueError("Concurrent review update")
    publish(doc,folder)
    if decode(current.read_bytes(),template)!=json.loads(json.dumps(doc)):raise ValueError("Check publication")


def village_order(rows):
    """Keep the live examples of reused geometry beside the house studies."""
    names=("Three tractors","Farm tractor","Tractor details","Tractor at height",
           "Yard trailers","Wheels and cargo","Trailers at height",
           "Back gardens","Behind the house","Behind the shop","Nine houses","Cottages and houses",
           "Three barns","Barn roof","Barn timber","Farm wall","Farmyard","Wheel tracks","Spare wheels","Garden sheds","Tool stores")
    if any(r["name"]=="Nine houses" for r in rows):
        rows.sort(key=lambda r:names.index(r["name"]) if r["name"] in names else len(names))
    return rows


def cottages(image,pairs):
    from eaves_check import OUT,WORK,card,read,digest
    from fall_check import changed
    result=card(valid,image,pairs)
    low,tall=(OUT/(name+".png") for name in ("Low","Tall"))
    for p,record in ((low,OUT/"checks.json"),(tall,WORK/"scene.json")):
        meta=read(p.with_suffix(".json"))
        if (meta["record"]!=digest(record) or meta["script"]!=digest(HERE/"eaves_street.py")
            or meta["frame"]!=digest(p) or [round(v,3) for v in meta["eye"]]!=[-12.7,23.14,1.74]
            or meta["target"]!=[-.7,16.55,3.62] or meta["lens"]!=24
            or meta["seed"]!=465 or meta["samples"]!=12):
            raise ValueError("Check the cottage entrance camera")
        valid(p,(1920,1080))
    if changed(low,tall)<100000:
        raise ValueError("No clear height change at the porch")
    for key,photo in (("views",low),("installed",tall)):
        old=result[key]
        result[key]={"All nine":old["All nine"],"At the porch":image(photo),**old}
    return result


def check_proof():
    for level in ("BenchmarkCourtProof","BenchmarkCourtProofDamage"):
        log=(PROOF/(level+".log")).read_text(encoding="utf-8",errors="replace")
        if (log.count("CameraMatch: frozen")!=6 or log.count("Contention.CameraGame: ")!=3 or
                re.search(r"LogMaterial: Warning|: Error:",log)):
            raise ValueError(f"Check cameras or materials in {level}.log")
        for key in ("01_game40","02_game90","03_game150","04_street","05_inside",
                    "06_crew","07_block","08_wagon","09_row"):
            valid(PROOF/(level+"_"+key+".png"), (1920,1080))


WORKS_SHOTS=("game40","game90","game150","row","street","door","facade","west",
             "east","roof","foundry","court","avenue")


def check_windows(before,after):
    """At the locked facade camera the two reveals project into disjoint regions."""
    import numpy as np
    delta=np.abs(before.astype(np.int16)-after.astype(np.int16)).max(axis=2)
    outside=np.ones(delta.shape,dtype=bool)
    changes=[]
    for x,y in ((575,635),(1323,357)):
        outside[y-134:y+134,x-171:x+171]=False
        region=delta[y-85:y+85,x-79:x+79]
        changes.append(float((region>25).mean()))
    # Leave room for frame-to-frame noise, shadows and indirect illumination.
    spill=float((delta[outside]>25).mean())
    if min(changes)<.12 or spill>.004:
        raise ValueError(f"Check window placement or unrelated changes {changes}, {spill=}")
    return (*changes,spill)


def check_works():
    root=COURT/"Works"
    build=root/"Import.log"
    log=build.read_text(encoding="utf-8",errors="replace")
    if "Tram works import complete" not in log or re.search(r"LogMaterial: Warning|: Error:",log):
        raise ValueError("Check the tram works import")
    cameras=[]
    walls=[]
    import numpy as np
    for level in ("BenchmarkCourtWorks","BenchmarkCourtWorksLoss"):
        log=(root/(level+".log")).read_text(encoding="utf-8",errors="replace")
        records=re.findall(r"Contention\.Camera(?:Match|Game): [^\n]+",log)
        if (log.count("CameraMatch: frozen")!=len(WORKS_SHOTS)-3 or
            log.count("Contention.CameraGame: ")!=3 or
            log.count("taken with size: 1920 x 1080")!=len(WORKS_SHOTS) or
            re.search(r"LogMaterial: Warning|: Error:",log)):
            raise ValueError(f"Check cameras or materials in {level}.log")
        cameras.append(records)
        for i,key in enumerate(WORKS_SHOTS,1):
            file=root/f"{level}_{i:02}_{key}.png"
            if file.stat().st_mtime<build.stat().st_mtime:
                raise ValueError(f"Outdated capture {file}")
            valid(file,(1920,1080))
            if key=="facade":
                with Image.open(file) as im:
                    walls.append(np.array(im)[:,:,:3])
    if cameras[0]!=cameras[1] or len(cameras[0])!=len(WORKS_SHOTS):
        raise ValueError("Mismatched camera pairs")
    changes=check_windows(*walls)
    print("Pixels changing by over 25 levels at windows 8, 17 and outside",*(f"{v:.3%}" for v in changes))


FOG_SHOTS=("target","game150","game90","game40","panel","brick","road","people")


def check_fog():
    root=COURT/"Fog"
    register=read(HERE/"fog.json")
    study=read(root/"study.json")
    import fog
    if study["blockout"] or set(study["assets"])!=set(fog.PARTS):
        raise ValueError("Incomplete street detail")
    imported=root/"Import.log"
    log=imported.read_text(encoding="utf8",errors="replace")
    if "Fog street saved 18 groups" not in log or re.search(r"LogMaterial: Warning|: Error:",log):
        raise ValueError("Check fog street import")
    for key,count in (("Street",len(FOG_SHOTS)),("Layout",2)):
        log=(root/key/(key+".log")).read_text(encoding="utf8",errors="replace")
        if (re.search(r"LogMaterial: Warning|: Error:",log)
                or log.count("taken with size: 1920 x 1080")!=count
                or (key=="Street" and re.findall(r"Contention\.CameraGame: (\d+) m",log)!=["150","90","40"])
                or (key=="Street" and log.count("CameraMatch: frozen")!=len(FOG_SHOTS)-3)
                or (key=="Layout" and "IdCapture: 18 of 18 registered objects drawn" not in log)):
            raise ValueError(f"Check {key} coverage")
        names=FOG_SHOTS if key=="Street" else ("target","ids")
        for i,name in enumerate(names,1):
            file=root/key/f"{key}_{i:02}_{name}.png"
            valid(file,(1920,1080))
            if file.stat().st_mtime<imported.stat().st_mtime:
                raise ValueError("Stale "+str(file))
    cam=read(root/"Layout"/"camera.json")
    if cam!=read(root/"Street"/"camera.json"):
        raise ValueError("Reference views use different cameras")
    actual=[*cam["eye_sim_m"],cam["eye_z_m"],cam["pitch_deg"],cam["yaw_deg"],cam["fov_h_deg"]]
    if (any(abs(a-b)>.001 for a,b in zip(register["camera"],actual)) or not cam["frozen"]
            or cam["output_size"]!=[1920,1080] or cam["scalability_level"]!=2
            or cam["ev100"]!=11.75 or cam["screen_percentage"]!=100 or cam["dynamic_resolution_mode"]):
        raise ValueError("Street review camera drifted")
    target=WORK/"concept-city"/register["target"]
    valid(target,tuple(register["frame"]))
    return target


def collect(folder=SITE,require_works=False,require_fog=False,require_house=False,require_field=False,
            require_homes=False,require_verge=False,require_grove=False,require_sheds=False,require_saloon=False,
            require_shop=False,require_kit=False,require_loads=False,require_fronts=False,require_daylight=False,
            require_skyline=False,require_motor=False,require_picket=False,require_rose=False,require_panes=False,
            require_lane=False,require_rose_battle=False,require_linden=False,require_gardens=False,
            require_linden_battle=False,require_sills=False,require_reveal=False,require_bloom=False,
            require_frontage=False,require_fabric=False,require_bank=False,require_fall=False):
    if folder.resolve()==SITE.resolve():
        from showcase import rebuild
        checks={k:v for k,v in locals().items() if k.startswith('require_') and v}
        if checks:
            # Explicit development checks can still use the study collector,
            # but their working images must not pollute the showcase.
            from tempfile import TemporaryDirectory
            with TemporaryDirectory(dir=SAVED) as temp:
                collect(Path(temp),**checks)
        return rebuild()
    field=COURT/"Field"
    use_skyline=require_skyline or (COURT/"Skyline/Blocks/script.sha256").is_file()
    use_panes=require_panes or (field/"Rose/Lights/Both_Two.json").is_file()
    use_gardens=require_gardens or (field/"Linden/Gardens/Rails.json").is_file()
    use_fabric=require_fabric or all((field/"Fabric/Shots"/m/"script.sha256").is_file()
                                     for m in ("Control","Repeat","Dyed"))
    use_frontage=require_frontage or use_fabric or (field/"Frontage/Frontage/script.sha256").is_file()
    use_bloom=require_bloom or use_frontage or (field/"Bloom/Bloom/script.sha256").is_file()
    use_reveal=require_reveal or use_bloom or (field/"Reveal/Reveal/script.sha256").is_file()
    use_sills=require_sills or (field/"Rose/Sills/Lane.json").is_file()
    use_linden_battle=require_linden_battle or use_reveal or (field/"Linden/Linden/script.sha256").is_file()
    use_linden=require_linden or use_gardens or use_linden_battle or (field/"Linden/Studio/Landing.json").is_file()
    use_rose_battle=require_rose_battle or use_linden_battle or (field/"Rose/Rose/script.sha256").is_file()
    use_bank=require_bank or (field/"Rose/Row/Bank/Gate_Cycle.json").is_file()
    use_fall=require_fall or (field/"Fall/Mortar/Models/script.sha256").is_file()
    use_lane=require_lane or use_bank or use_linden or (field/"Rose/Row/Tin_Mixed.json").is_file()
    use_rose=require_rose or use_sills or use_rose_battle or use_lane or use_panes or (field/"Rose/Studio/Wing.json").is_file()
    use_picket=require_picket or use_rose or (field/"Picket/Repeat/script.sha256").is_file()
    use_motor=require_motor or use_picket or (COURT/"Field/Motor/Deployment/Motor/script.sha256").is_file()
    use_daylight=require_daylight or use_motor or use_skyline or (COURT/"Daylight/City/script.sha256").is_file()
    use_fronts=require_fronts or use_daylight or (COURT/"Fronts/Loss/script.sha256").is_file()
    if use_fronts:
        from front_check import check as check_fronts,shot as street_image
        check_fronts(valid)
    use_loads=require_loads or use_fabric or (field/"Loads/Cover/report.sha256").is_file()
    use_kit=require_kit or use_loads or (field/"Kit/Deployment/Kit/script.sha256").is_file()
    use_shop=require_shop or use_daylight or use_kit or (field/"Shop/capture.sha256").is_file()
    use_saloon=require_saloon or use_shop or (field/"Saloon/capture.sha256").is_file()
    use_sheds=require_sheds or use_saloon or (field/"Sheds/capture.sha256").is_file()
    use_grove=require_grove or use_sheds or (field/"Grove/capture.sha256").is_file()
    use_verge=require_verge or use_grove or (field/"Verge/capture.sha256").is_file()
    use_homes=require_homes or use_verge or (field/"Homes/capture.sha256").is_file()
    use_field=require_field or use_homes or (field/"Granary/runtime.sha256").is_file()
    if use_loads:
        from loads_check import check as check_loads,shot as load_image
        check_loads(field,valid)
    if use_kit:
        from kit_check import check as check_kit,shot as kit_image
        check_kit(field,valid)
    if use_shop:
        from shop_check import check as check_shop,shot as shop_image,glass as shop_glass
        check_shop(field,valid)
    if use_homes:
        from home_check import check as check_homes,shot as home_image
        check_homes(field,valid)
        if use_verge:
            from verge_check import check as check_verge,shot as home_image
            check_verge(field,valid)
            if use_grove:
                from grove_check import check as check_grove,shot as home_image
                check_grove(field,valid)
                if use_sheds:
                    from shed_check import check as check_sheds,latest as home_image
                    check_sheds(field,valid)
                    if use_saloon:
                        from saloon_check import check as check_saloon,shot as car_image
                        check_saloon(field,valid)
    if use_field:
        from field_check import check as check_field,file as field_image
        from damage_check import check as check_damage,shot as state_image
        check_field(field,valid)
        check_damage(field,valid)
    house=COURT/"Brodek"
    use_house=require_house or (house/"Both").is_dir()
    if use_house:
        from village_check import check,file as house_image
        check(house,valid)
    target=check_fog() if require_fog or (COURT/"Fog"/"Street").is_dir() else None
    if require_works or (COURT/"Works").is_dir():
        check_works()
    if use_daylight:
        from day_check import check as check_daylight,shot as daylight_image
        check_daylight(valid)
    if use_skyline:
        from sky_check import check as check_skyline,shot as skyline_image
        check_skyline(valid)
    driving=use_motor and (COURT/"Field/Drive/review.json").is_file()
    if use_motor and not driving:
        from motor_check import check as check_motor,shot as motor_image
        check_motor(valid)
    if use_picket:
        from picket_check import check as check_picket,shot as fence
        check_picket(valid)
    media=folder/"media"
    media.mkdir(parents=True,exist_ok=True)
    def image(file):
        if not file.is_file():
            return None
        blob=file.read_bytes()
        link="media/"+hashlib.sha256(blob).hexdigest()[:24]+".png"
        if not (folder/link).is_file():
            valid(file)
            update(folder/link,blob)
        return link

    doc=geography()
    if use_homes:
        # home_check validated the draw log for each of these named plots.
        doc["trialBuildings"]=len(doc["footprints"])
        for building in doc["footprints"]:
            building["trialOnly"]=not building["mesh"]
    for faction in doc["factions"]:
        fid=faction["id"]
        faction["cards"]=[]
        for row in faction["roles"]:
            if row["role"] not in ("ltv","apc","ifv","mbt"):
                continue
            src=WORK/"assets-r13-army/evidence/renders/new"/row["id"]
            faction["cards"].append(dict(name=row["name"],kind="Vehicle",source="Blender · vehicle model",
                views={key:image(src/path) for key,path in [("Close","intact/eye.png"),("40 m","intact/drone40.png"),
                       ("150 m","intact/rts150.png"),("Damaged","damaged/eye.png"),("Wreck","knocked_out/eye.png")]}))
        for i in range(faction["people"]):
            base=WORK/"assets-r15-soldiers-b"
            key=f"{fid}_{i}"
            if not (base/"work"/(key+".json")).is_file():
                continue
            role=read(base/"work"/(key+".json"))["role"]
            label={"at":"Anti-armour","leader":"Leader","gunner":"Gunner","rifleman":"Rifleman"}.get(role,role.title())
            faction["cards"].append(dict(name=label,kind="Infantry",source="Blender · character model",
                  views={stance.title():image(base/"evidence/captures"/f"{key}_{stance}_close.png")
                         for stance in ("standing","kneeling","prone")}))
    doc["review"]={}

    def shot(key):
        return SURVEY/(key+".png")
    def proof(key,damage=False):
        return PROOF/(("BenchmarkCourtProofDamage_" if damage else "BenchmarkCourtProof_")+key+".png")

    def works(key,damage=False):
        n=WORKS_SHOTS.index(key)+1
        level="BenchmarkCourtWorksLoss" if damage else "BenchmarkCourtWorks"
        return COURT/"Works"/f"{level}_{n:02}_{key}.png"

    def views(name,note,source,files):
        return dict(name=name,note=note,source=source,
                    views={key:image(file) for key,file in files.items() if file.is_file()})

    def section(key,rows):
        doc["review"][key]=[row for row in rows if row["views"]]

    def weather(scene,title,note,source,poses):
        poses.update({f"{h} m":f"game{h}" for h in (40,90,150)})
        if scene=="City" and use_skyline:
            poses.update({"District":"district150","Balconies":"stair"})
            frame=lambda light,p:skyline_image("Blocks",light,p)
        else:
            frame=lambda light,p:daylight_image(scene,light,p)
        entry=views(title,note,source,{k:frame("sun",p) for k,p in poses.items()})
        entry["overcast"]={k:image(frame("cloud",p)) for k,p in poses.items()}
        return entry

    district=COURT/"District"
    tram="Unreal · tram works test map"
    city=[
        views("Tram works","A wet morning on the tram line. Look along the street, then step up to the entrance.",
              tram,{"Street":works("street"),"Avenue":works("avenue"),"Entrance":works("door"),
                    "Workshop":works("foundry")}),
        views("Building variations",
              "One apartment design, four addresses. Each keeps its own roof, balcony layout, paint, wear and window details.",
              tram,{"Side by side":works("row"),"Rooflines":works("roof"),"Close up":works("facade"),
                    "Back courtyard":works("court")}),
        views("Game cameras","The same four homes and the surrounding neighbourhood at three game camera distances.",
              tram,{f"{h} m":works(f"game{h}") for h in (40,90,150)})]
    city+=[views(title,note,"Blender · city study",{label:district/(filename+".png") for label,filename in files})
          for title,note,files in (
           ("Tram avenue","A new district layout with a wide central boulevard and housing on both sides.",
            [("Aerial","Avenue"),("Crossroads","Quarter"),("Street","Boulevard")]),
           ("Whole district","All 64 blocks in the city study. Brodek is a separate playable map.",[("Overhead","Plan"),("Skyline","Skyline")]),
           ("Housing estate","A mix of perimeter blocks, detached towers and lower brick flats.",[("Court","Estate")]))]
    court="Unreal · test street"
    city.extend([
        views("Brick apartments","Court 12 in the separate street test level.",court,
              {"Front":proof("04_street"),"Street":proof("09_row"),"Block":proof("07_block")}),
        views("Street lighting","The same buildings under two lighting presets.",court,
              {"Street":shot("CourtLight_01_block"),"Overcast":shot("CourtLight_06_cloudBlock")})])
    mist="Unreal · fog street study"
    def fog_shot(key):
        n=FOG_SHOTS.index(key)+1
        return COURT/"Fog"/"Street"/f"Street_{n:02}_{key}.png"
    if target:
        study=views("November street",
                    "An eight-storey panel block faces a brick terrace. Compare the Unreal study with the concept or see it at three game heights. Lighting and layout are still in progress.",
                    mist,{"Street":fog_shot("target"),"40 m":fog_shot("game40"),"90 m":fog_shot("game90"),
                          "150 m":fog_shot("game150"),"Balconies":fog_shot("panel"),"Brickwork":fog_shot("brick")})
        study["reference"]=image(target)
        city.insert(0,study)
    if use_fronts:
        def road(title,note,photos,compare=False):
            row=views(title,note,tram,{label:street_image(mode,pose) for label,mode,pose in photos})
            if compare:
                right,left=list(row["views"])[:2]
                row.update(reference=row["views"][left],leftLabel=left,rightLabel=right)
            return row
        row=road("Building variations",
            "The third building stays in place. From left to right, a five-storey corner bookshop, a two-storey photo shop, the four-storey flats and a six-storey block face the tram line. Compare the same view with four matching buildings.",
            [("Mixed heights","Fronts","row"),("Same height","Even","row"),
             ("Rooflines","Fronts","roof"),("Along the street","Fronts","avenue"),
             ("Back courtyard","Fronts","yard"),("Low sun","Fronts","rowSun"),
             ("Same height in sun","Even","rowSun")],True)
        detail=road("Tram works",
            "Look for the entrance on the angled corner, the village prints behind the shop glass and the mix of open and enclosed balconies. Low sun leaves parts of the street in deep shade.",
            [("Bookshop","Fronts","corner"),("Photo shop","Fronts","shop"),("Flats","Fronts","flats"),
             ("Bookshop in sun","Fronts","cornerSun"),("Photo shop in sun","Fronts","shopSun"),
             ("Flats in sun","Fronts","flatsSun"),("Doorway","Fronts","door"),("Balconies","Fronts","balcony")])
        heights=road("Game cameras",
            "Compare the street at 90 m. Switch to 40 m for the shops or 150 m to see how the rooflines read across the neighbourhood.",
            [(f"{h} m · {name}",mode,f"game{h}") for h in (90,40,150)
             for mode,name in (("Fronts","Mixed"),("Even","Even"))],True)
        city=[row,detail,heights]+[c for c in city if c["name"] not in (row["name"],detail["name"],heights["name"])]
    if use_daylight:
        lighting=weather("City","Street lighting",
            "Follow the shadow across the photo shop and the reflections on the wet road. The buildings stay in place under both skies.",
            tram,{"Tram line":"row","Bookshop":"corner","Photo shop":"shop","Avenue":"avenue"})
        city=[c for c in city if c["name"]!="Street lighting"]
        city.insert(1,lighting)
    if use_skyline:
        plots={"Mixed blocks":"district150","Repeated blocks":"district150","Courtyard · 90 m":"gardens90",
               "Tram line":"row","Stepped wing":"stair","Lift tower":"crown","Brick flats":"mill",
               "Windows":"balcony"}
        yard=views("Courtyard blocks",
            "Five buildings behind the tram line. Compare the same plots from 150 m, then look closer at the enclosed balconies, washing and window repairs.",
            tram,{k:skyline_image("Control" if k=="Repeated blocks" else "Blocks","cloud",p) for k,p in plots.items()})
        yard.update(reference=yard["views"]["Repeated blocks"],leftLabel="Repeated blocks",rightLabel="Mixed blocks")
        city.insert(0,yard)
    section("city",city)
    battle="Unreal · Battle"

    def brodek(title,note,key,sun):
        day=shot("Brodek_"+key)
        evening=shot("Brodek_"+sun)
        return views(title,note,battle,{"Daylight":day,"Low sun":evening})
    village=[
        brodek("Brodek crossroads","The central village on the playable map.","07_town","10_townSun"),
        brodek("Village lane","The same lane under two different skies.","08_lane","09_laneSun"),
        brodek("Western farm","The farmstead and surrounding fields.","06_farm","11_farmSun"),
        brodek("Valley","The landscape around Brodek.","04_valley","12_valleySun"),
        views("Full landscape","A 1,024 m square, with fog of war hidden.",battle,
              {"Overhead":shot("Brodek_03_plain"),"Ridge":shot("Brodek_05_ridge")})]
    house_rows=[]
    if use_house:
        def capture(state,view):
            return house_image(house,state,view)
        test="Unreal · Brodek wall study"
        village.insert(1,views("House variations",
            "One Brodek house with three different sets of fittings. The walls, roof, camera and sun stay in place. These are separate test scenes.",
            test,{title:capture(key,"house") for title,key in (("Green shutters","Sage"),("Workshop","Ochre"),("Bare walls","Intact"))}))
        village.insert(2,views("Street details",
            "The green shutters have angled slats and winter window boxes. The workshop has boarded shutters and a sheet metal canopy.",
            test,{"Green shutters":capture("Sage","wall"),"Workshop":capture("Ochre","wall"),
                  "Bare walls":capture("Intact","wall")}))
        village.insert(3,views("At game height",
            "See how much of each frontage is visible from the three game cameras in the test yard.",
            test,{f"{h} m · {label}":capture(k,"game"+str(h)) for h in (40,90,150)
                  for label,k in (("Green","Sage"),("Workshop","Ochre"))}))
        village.insert(4,views("Window variation",
            "Each room keeps its own blinds, curtains and tint. Switch between the two glass materials on the same rebuilt house.",
            test,{"New glass":capture("Intact","wall"),"Original glass":capture("Matched","wall"),
                  "Whole house":capture("Intact","house"),"Original house":capture("Source","house")}))
        for row in village:
            if row["name"] in ("House variations","Street details","Window variation"):
                left="Original glass" if row["name"]=="Window variation" else "Workshop"
                row.update(reference=row["views"][left],leftLabel=left,rightLabel=next(iter(row["views"])))
        house_rows=[
            views("Brodek wall","One house, two independent wall sections. Change the pier, the window or both. These are fixed test scenes.",
                  test,{"Intact":capture("Intact","wall"),"Chipped render":capture("Chipped","wall"),
                        "Broken glass":capture("Glass","wall"),"Open room":capture("Open","wall"),
                        "Both sections":capture("Both","wall")}),
            views("Inside the opening","Look through the broken window at the room beyond. The last two views expose for the shaded interior.",
                  test,{"Intact":capture("Intact","reveal"),"Glass":capture("Glass","reveal"),
                        "Room":capture("Open","reveal"),"Through the frame":capture("Glass","inside"),
                        "Inside":capture("Open","inside")}),
            views("House silhouette","The installed model and the new sections share the same stepped roof, wing and entrances. The yard is a test setting.",
                  test,{"Game model":capture("Source","house"),"Intact":capture("Intact","house"),
                        "Damaged":capture("Both","house")}),
            views("Village game cameras","These are the test yard and house at the three game heights.",
                  test,{f"{h} m · {label}":capture(k,"game"+str(h)) for h in (40,90,150)
                        for label,k in (("Intact","Intact"),("Damaged","Both"))})]
    workshop=[]
    if use_field:
        # Replace the isolated house and game-height rows with current Battle views.
        trial="Battle · private art test"
        def scene(key,view):
            return field_image(field,key,view)
        def pair(title,note,files):
            row=views(title,note,trial,files)
            right,left=list(row["views"])[:2]
            row.update(reference=row["views"][left],leftLabel=left,rightLabel=right)
            return row
        roofs=pair("House variations",
            "Two alternatives at one address, each in its own Battle run. Compare the roofs and shutters under cloud, then check the same walls in sun or shade.",
            {"Twin dormers":scene("Loft","porch/yard"),"Long dormer":scene("Granary","porch/yard"),
             "Twin in sun":scene("Loft","front/yard"),"Long in sun":scene("Granary","front/yard"),
             "Twin in shade":scene("Loft","yard"),"Long in shade":scene("Granary","yard"),
             "Installed in shade":scene("Yards","yard")})
        finish=pair("Street details",
            "Compare the window boxes and boarded shutters. Look below the sills and beside the drainpipe for streaks, missing plaster and exposed brick.",
            {label:scene(key,"porch/"+pose) for pose,labels in (
                 ("wall",("Green shutters","Workshop")),("drain",("Green · pipe","Workshop · pipe")),
                 ("approach",("Green · corner","Workshop · corner")),("door",("Green · door","Workshop · door")))
             for key,label in zip(("Loft","Granary"),labels)})
        high=pair("At game height",
            "Compare shows both roofs at 40 m in direct sun. Use the shaded 40 m views to match the light at 90 and 150 m.",
            {f"{label} · {style}":scene(k,pose)
             for label,pose in (("40 m","front/40"),("40 m shade","40"),("90 m","90"),("150 m","150"))
             for style,k in (("Twin","Loft"),("Long","Granary"))})
        clay=pair("Roof details",
            "The tiles vary by kiln batch and repair. Switch to the back of each house to see how the wing meets the main roof.",
            {"Twin dormers":scene("Loft","front/ridge"),"Long dormer":scene("Granary","front/ridge"),
             "Twin from behind":scene("Loft","sun"),"Long from behind":scene("Granary","sun")})
        neighbours=pair("Garage variations",
            "Both garages appear in one Battle run. Count the high windows and compare the door braces. The road view shows where each sits.",
            {"East garage":scene("Loft","porch/eaststore"),"West garage":scene("Loft","porch/weststore"),
             "Across the road":scene("Loft","porch/crossing"),"Village street":scene("Loft","porch/street")})
        yards=views("Village yards",
            "Compare the east garage with the map placeholder, or inspect the smaller buildings in nearby yards.",
            trial,{"East garage":scene("Yards","drive"),"West garage":scene("Loft","front/garage"),
                   "Hen house":scene("Loft","run"),"Lean-to":scene("Loft","shed"),"Outhouse":scene("Yards","store")})
        yards.update(reference=image(scene("Stock","drive")),leftLabel="Placeholder",rightLabel="East garage")
        village=[roofs,finish,neighbours,high,clay,yards]+[r for r in village if r["name"] not in ("House variations","At game height","Street details")]
        if use_homes:
            plots=pair("Cottage and barn",
                "Both are in the same private Battle run. The cottage has a tiled roof and a covered entrance. The barn has a sliding gate and timber walls above the brickwork.",
                {label:home_image(field,k) for label,k in (("Cottage","cottage"),("Barn","barn"),
                    ("Cottage in sun","cottageSun"),("Barn in sun","barnSun"),("Porch","porch"),
                    ("Gate","gate"),("Garden","garden"),("Side yard","hay"))})
            distant=pair("Outer plots at height",
                "Compare the roof shapes at 40 m. Choose Both plots to see the cottage west of the road and the barn to the east. All 13 building plots use authored models in this private run.",
                {**{f"{h} m · {label}":home_image(field,label.lower()+str(h))
                    for h in (40,90,150) for label in ("Cottage","Barn")},"Both plots":home_image(field,"plots")})
            village[:0]=[plots,distant]
            if use_verge:
                garden=pair("Winter hedges",
                    "Walk from the thorn hedge to the darker leaves by the fence. The bench and porch show where feet have worn down the grass.",
                    {label:home_image(field,k) for label,k in (("Hedgerow","hedge"),("Field fence","margin"),
                        ("Bench","seat"),("Steps","porch"),("Garden","garden"),("Orchard","orchard"),
                        ("From above","cottage40"))})
                village.insert(1,garden)
                if use_grove:
                    trees=pair("Village pines",
                        "The cottage and north yard use the same forked pine. Compare the direction of the lean and the colour of the needles. The other two yards have different crown shapes.",
                        {label:home_image(field,k) for label,k in (("Cottage pine","eastw3"),("North yard","easte4"),
                            ("South yard","eastw1"),("East yard","easte2"),("Trunk","bole"),("Crown","crown"),
                            ("Crown in sun","crownSun"),("Garden in sun","byCottageSun"))})
                    wood=pair("Western wood",
                        "Look across the tree line, then down through the canopy. The three game cameras follow the same stand of pines.",
                        {label:home_image(field,k) for label,k in (("Tree line","westWood"),("Canopy","overWood"),
                            ("Under the trees","fringe"),("Canopy in sun","overWoodSun"),
                            ("40 m","wood40"),("90 m","wood90"),("150 m","wood150"))})
                    village[1:1]=[trees,wood]
                    if use_sheds:
                        garden_sheds=pair("Garden sheds",
                            "One model in two gardens. Compare the ladder at the cottage with the woodpile and roof vent beside the barn. Each plot keeps its own paint and fittings.",
                            {label:home_image(field,k) for label,k in (("Ladder","south"),("Woodpile","north"),
                                ("Front door","other"),("Cottage roof","southBack"),("Barn roof","side"),
                                ("Beside the barn","paddock"),("Cottage garden","byCottage"))})
                        stores=pair("Tool stores",
                            "The two stores share a frame. Look at the bracing on the doors, the side walls and where the stain has worn away. The fifth garden has a glazed potting shed.",
                            {label:home_image(field,k) for label,k in (("Crates","allotment"),("Boarded wall","mill"),
                                ("Crates · rear","allotmentBack"),("Boards · rear","millBack"),
                                ("Potting shed","potting"),("Potting shed · rear","pottingBack"),
                                ("Potting shed · sun","pottingSun"))})
                        village[:0]=[garden_sheds,stores]
        if use_shop:
            def shop(k,control=False):
                return shop_image(field,k,control)
            frontage=pair("Village shop",
                "The grocer and the installed shop occupy the same plot. Compare the street corner, then look through the windows or follow the awning around to the entrance.",
                {"Grocer":shop("corner"),"Installed":shop("corner",True),"Front":shop("facade"),
                 "Entrance":shop("entrance"),"Window":shop("display"),"Upstairs":shop("upper"),
                 "Low sun":shop("cornerSun")})
            details=pair("Around the shop",
                "Compare the display under cloud and low sun. Follow the lower roof to the delivery yard and find the shop from the red car across the road.",
                {label:shop(k) for label,k in (("Display","aisle"),("In sun","aisleSun"),
                 ("Service door","loading"),("Store","store"),("Roof","roof"),
                 ("Approach","street"),("Driveway","driveway"))})
            heights=pair("Shop at height",
                "The main roof has strips of mineral felt. The single-storey store has a sloping steel roof. Compare both buildings at the three game heights.",
                {f"{h} m · {label}":shop("shop"+str(h),old)
                 for h in (40,90,150) for label,old in (("Grocer",False),("Installed",True))})
            village[:0]=[frontage,details,heights]
        forced="Battle · private test with manually selected damage"
        wall=views("Workshop in Battle",
            "The pier loses plaster and a window breaks. The opening then widens and the canopy comes off. These are fixed model changes selected by hand.",
            forced,{label:state_image(field,k,"wall") for k,label in (("open","Open room"),("whole","Intact"),
                        ("chipped","Chipped"),("back","Back to chipped"),("restore","Restored"))})
        wall.update(reference=wall["views"]["Intact"],leftLabel="Intact",rightLabel="Open room")
        scale=views("Workshop at 40 m",
            "Follow the same changes from the yard and the game camera. The roof, wing and upper windows stay in place.",
            forced,{f"{area} · {label}":state_image(field,k,pose)
                    for area,pose in (("40 m","40"),("Yard","yard"))
                    for k,label in (("open","Open"),("whole","Intact"),("chipped","Chipped"))})
        scale.update(reference=scale["views"]["40 m · Intact"],leftLabel="40 m · Intact",rightLabel="40 m · Open")
        workshop=[wall,scale]
        if use_shop:
            display=views("Shop window",
                "The middle pane is broken. A tipped crate sits behind the glass and fruit lies on the pavement. The other panes stay in place. At 40 m the change is small.",
                forced,{label:shop_glass(field,state,pose) for pose,labels in (
                    ("pane",("Broken","Intact","Restored")),
                    ("pavement",("Pavement","Before")),
                    ("facade",("Front · Broken","Front · Intact")),
                    ("shop40",("40 m · Broken","40 m · Intact")))
                    for state,label in zip(("broken","whole","restored"),labels)})
            display.update(reference=display["views"]["Intact"],leftLabel="Intact",rightLabel="Broken")
            workshop.insert(0,display)
        house_rows=[row for row in house_rows if row["name"] in ("Brodek wall","Inside the opening")]
    if use_daylight:
        village.insert(1,weather("Village","Village lighting",
            "Compare light on the shop awning, then look down the lane. The game cameras centre on the grocer. The village uses the Battle sky.",
            "Unreal · private Battle map",{"Grocer":"corner","Entrance":"entrance","Lane":"street","Driveway":"driveway"}))
    if use_picket:
        street=pair("Village fences",
            "Follow the fences past the grocer. Each run has its own timber profile. Grain, exposed wood and the height of individual boards vary along it. The entrance stays in place.",
            {"Revised":fence("corner"),"Installed":fence("corner",True),"Lane":fence("street"),
             "Other side":fence("lane"),"Low sun":fence("cornerSun"),"Entrance in sun":fence("gateSun")})
        detail=pair("Fence details",
            "Look at the post where two panels meet, then check the edges of the boards and the rails on the back. Other properties use different cuts and finishes.",
            {"Revised":fence("timber"),"Installed":fence("timber",True),
             "Boards":fence("join"),"Back":fence("reverse"),"Across the road":fence("west"),"Yard":fence("yard")})
        height=pair("Fences at height",
            "Compare the same plots at 40 m. The colour and spacing of the fence lines carry further than the individual boards. The shop, roads and parked car stay in place.",
            {f"{h} m · {label}":fence("game"+str(h),old)
             for h in (40,90,150) for label,old in (("Revised",False),("Installed",True))})
        village[:0]=[street,detail,height]
    if use_rose:
        from rose_check import check as rose_views
        village.insert(0,views("House by the car",
            "The house has a faded pink finish, a patched roof and shutters at different angles. For the same model on the map, open House in Battle." if use_rose_battle else "Faded pink walls, a patched roof and shutters at different angles.",
            "Blender · model study",rose_views(valid)))
    if use_lane:
        from rose_row_check import check as lane_views
        lane=views("One house, three plots",
            "All three houses share the same walls and roof. Compare the porches, shutters, planting and weathering, then look along the lane. This street is a model study.",
            "Blender · shared house mesh",lane_views(valid))
        lane.update(reference=lane["views"]["Identical"],leftLabel="Identical",rightLabel="Varied")
        village.insert(0,lane)
    def compare_house(title,description,source,photos):
        row=views(title,description,source,photos)
        right,left=list(row["views"])[:2]
        row.update(reference=row["views"][left],leftLabel=left,rightLabel=right)
        village.insert(0,row)
    def battle_pair(title,note,frames,cameras,baseline="Installed",*,target=None,primary=None):
        row=views(title,note,"Unreal · private Battle map",{k:frames[v][0] for k,v in cameras.items()})
        row["installed"]={k:image(frames[v][1]) for k,v in cameras.items()}
        row["baseline"]=baseline
        if primary:
            row["primary"]=primary
        (village if target is None else target).insert(0,row)
    heights={"40 m":"game40","90 m":"game90","150 m":"game150","40 m in sun":"game40Sun"}
    if use_rose_battle:
        from rose_battle import check as rose_pairs
        rose=rose_pairs(valid)
        battle_pair("House at height",
            "Find the house by the parked car near the centre. Compare the roof and extension at three game camera heights, then in low sun.",
            rose,heights)
        battle_pair("House in Battle",
            "The pink house sits behind the pale fence. Follow the gutter to the lower extension. Only this house changes.",
            rose,{"Front":"front","Lane":"lane","Porch":"porch","Sills":"sills","Wing":"wing","Roof":"roof",
                  "Low sun":"frontSun","Sills in sun":"sillsSun"})
    if use_linden_battle:
        from linden_battle import check as linden_pairs
        linden=linden_pairs(valid)
        battle_pair("Corner house at height",
            "Follow the short ridge to the longer, lower wing. The barn and the house by the car stay in place.",
            linden,heights)
        battle_pair("Corner house in Battle",
            "The house beside the barn stands at an angle to the lane. Compare the corner entrance, balcony and hipped roof on its own plot.",
            linden,{"Front":"west","Door":"entry","Balcony":"rail","Barn side":"barn","Roof":"hip",
                    "Low sun":"frontSun","Balcony in sun":"railSun"})
    if use_linden:
        from linden_check import check as linden_views
        compare_house("Village rooflines",
            "Watch the middle house. The roof slopes on four sides, the windows sit under shallow arches and the path turns to a corner door. The two neighbours stay put.",
            "Blender · street study",linden_views(valid))
    if use_sills:
        from sill_check import check as sill_views
        compare_house("Window planting",
            "Compare the upstairs sills, then try Neighbours. The three houses share the same plant models. Each address picks which windows to leave bare and how much the pots have faded.",
            "Blender · model study",sill_views(valid))
    if use_reveal:
        from reveal_battle import check as reveal_views
        revised=reveal_views(valid)
        battle_pair("Surfaces at height",
            "Both houses keep the same shape and roof. Check how much of the surface work is visible at game height.",
            revised,heights,"Original finish")
        battle_pair("Worn plaster",
            "Check the edges of exposed brick by the red door, then the plaster below the balcony. Both views use the same weather marks and lighting.",
            revised,{"At the door":"entry","Detail":"lime","Balcony":"rail","Low sun":"limeSun",
                     "Balcony in sun":"railSun","Across the lane":"west","Lane in sun":"frontSun"},"Original finish")
        battle_pair("Window depth",
            "Move between three views of a single window. The curtains sit behind the glass. The room effect uses the viewing angle, with no change to the building geometry.",
            revised,{"Straight on":"face","From the north":"north","From the south":"south",
                     "Low sun":"faceSun","Pink house":"gable","Upstairs":"sills","Upstairs in sun":"sillsSun"},
            "Original finish")
    if use_bloom:
        from bloom_battle import check as bloom_views
        planted=bloom_views(valid)
        battle_pair("Planting at height",
            "Check both houses at game height. Look for the gap where the red boxes used to repeat along each wall.",
            planted,{**heights,"Pink house at 40 m":"game40Car","Pink house at 90 m":"game90Car",
                     "Pink house at 150 m":"game150Car","Pink house in sun":"game40CarSun"},"Original boxes")
        battle_pair("Pots by the porch",
            "On the pink house, ivy trails over an upstairs box. The next window has dry grass. Look for a bare sill by the porch and cuttings in a tin further along.",
            planted,{"Upstairs":"sills","Ivy":"ivy","Grass":"grass","Porch":"porch","Cuttings":"tin",
                     "From the lane":"front","Lane in sun":"frontSun","Upstairs in sun":"sillsSun"},"Original boxes")
        battle_pair("Planted windows in Battle",
            "The corner house has a zinc trough of dried sedum, a green pot on the side and one bare sill. Compare the same windows with the earlier red boxes.",
            planted,{"Sedum":"face","From the north":"north","Side window":"side","Doorway":"entry",
                     "Across the lane":"west","Low sun":"faceSun"},"Original boxes")
    if use_gardens:
        from lane_check import check as gardens
        compare_house("Front gardens",
            "The houses stay put. Each address has its own path, boundary and planting. Open One house, three plots to compare copies of the same building.",
            "Blender · street study",gardens(valid))
    if use_frontage:
        from frontage_battle import check as frontage_views
        gardens=frontage_views(valid)
        battle_pair("Gardens at height",
            "The game camera looks over the corner house first. Switch to the pink house to see how much the two gardens differ at each height.",
            gardens,{**heights,"Pink house at 40 m":"game40Car","Pink house at 90 m":"game90Car",
                     "Pink house at 150 m":"game150Car","Pink house in sun":"game40CarSun"},"Bare plots")
        battle_pair("Garden details",
            "Look at the joints where the paving meets each step, then follow the side paths to the bench and towards the barn.",
            gardens,{"Stone flags":"walk","Bench":"returnWall","Side path":"yard","Brick paving":"steps",
                     "Bricks in sun":"stepsSun","North bed":"along","South bed":"side"},"Bare plots")
        battle_pair("Gardens in Battle",
            "A curved brick walk leads to the corner door. The pink house has a straight stone walk and low shrubs. Compare both houses with their existing fences, tracks and windows in place.",
            gardens,{"Corner house":"cornerGarden","Pink house":"pinkGarden","Corner from street":"corner",
                     "Pink from street":"front","Corner in sun":"cornerGardenSun","Pink in sun":"pinkGardenSun",
                     "Street in sun":"frontSun"},"Bare plots")
    if use_bank:
        from bank_check import check as bank_views
        pairs=bank_views(valid)
        bank=views("Nine houses",
            "One house model fills all nine plots. Compare the three repeating finishes with choices made for each address. The gardens stay fixed. Try All nine for the roofline or At the gate for the woodwork.",
            "Blender · shared house mesh",{k:a for k,(a,b) in pairs.items()})
        bank.update(primary="By address",baseline="Three on repeat",
                    installed={k:image(b) for k,(a,b) in pairs.items()})
        from street_check import OUT as plot_photos,card as new_street
        if (plot_photos/"Gate.json").is_file():
            bank=new_street(valid,image,pairs)
        village.insert(0,bank)
        from eaves_check import OUT as cottage_photos
        if (cottage_photos/"Tall.json").is_file():
            village.insert(1,cottages(image,pairs))
    if (field/"Allotment/Allotment/script.sha256").is_file():
        from allotment_check import cards as back_gardens
        village[:0]=back_gardens(valid,image)
    trailers=[]
    if (field/"Trailers/Trailers/script.sha256").is_file():
        from trailer_check import cards as trailer_cards
        trailers=trailer_cards(valid,image)
    tractors=[]
    if (field/"Tractor/Tractor/script.sha256").is_file():
        from tractor_check import cards as tractor_cards
        tractors=tractor_cards(valid,image)
    yard=[]
    if (field/"Apron/Apron/script.sha256").is_file():
        from apron_check import cards as apron_cards
        yard=apron_cards(valid,image)
    if (field/"Boards/Boards/script.sha256").is_file():
        from boards_check import cards as board_cards
        yard.extend(board_cards(valid,image))
    roofs=[]
    if (field/"Pantile/Laid/script.sha256").is_file() and (field/"Pantile/registry.json").is_file():
        if (field/"Tilebed/registry.json").is_file():
            from tilebed_check import cards as roof_cards
        else:
            from pantile_check import cards as roof_cards
        row,barn,loss=roof_cards(valid,image)
        yard.extend((row,barn))
        roofs.append(loss)
    if (field/"Farmwall/registry.json").is_file() and (field/"Farmwall/Wall/script.sha256").is_file():
        from farmwall_check import card as wall_card
        yard.append(wall_card(valid,image))
    village_rows=village_order(tractors+trailers+yard+village)
    if (field/"Pigment/review.json").is_file():
        from placement_gallery import place as set_finishes,finishes as finish_cards
        from pigment_check import review as finish_review
        set_finishes(village_rows,finish_cards(image,finish_review(valid)))
    elif (field/"Patina/review.json").is_file():
        from patina_gallery import place as set_finishes,cards as finish_cards
        from patina_check import review as finish_review
        set_finishes(village_rows,finish_cards(image,finish_review(valid)))
    section("village",village_rows)
    damage=views("Local damage","Compare two windows on different floors. These are fixed test scenes. Live impacts still need engine work.",
              tram,{"Intact":works("facade"),"Damaged":works("facade",True),
                    "Left before":works("west"),"Left after":works("west",True),
                    "Right before":works("east"),"Right after":works("east",True)}) if not use_fronts else road(
            "Local damage","Two window assemblies change on different floors of the third building. These are manually selected states. The homes next door keep their finishes and fittings.",
            [("Damaged","Loss","facade"),("Intact","Fronts","facade"),
             ("Left before","Fronts","west"),("Left after","Loss","west"),
             ("Right before","Fronts","east"),("Right after","Loss","east"),
             ("Street before","Fronts","row"),("Street after","Loss","row")],True)
    panes=[]
    if use_panes:
        from rose_light_check import check as glass_views
        photos=glass_views(valid)
        def glazing(title,note,labels):
            row=views(title,note,"Blender · glass study",{k:photos[v] for k,v in labels.items()})
            row.update(reference=row["views"]["Intact"],leftLabel="Intact",rightLabel=next(iter(labels)))
            panes.append(row)
        glazing("Individual panes",
                "Follow the crack in the lower right pane. The curtain stays in the room and loose glass collects on the sill. These are staged model changes.",
                {"Fractured":"Low_Star","Intact":"Low_Clear","Open":"Low_Lost","Both panes":"Low_Pair","Reset":"Low_Reset"})
        glazing("Two floors",
                "Switch between the shuttered window upstairs and the lower window to its right. The last four views show the blind and a window around the corner.",
                {"Both floors":"Both_Two","Intact":"Both_Clear","Downstairs":"Both_Lost","Upstairs":"Both_High",
                 "Upper detail":"Top_High","Upper intact":"Top_Clear","West window":"West_Corner","West intact":"West_Clear"})
    collapse=[]
    if use_fall:
        from fall_check import cards
        collapse=cards(valid,image)
    section("fighting",[
        *collapse,
        views("Village under fire","In this gameplay recording the original house switches to a generic shell. The private workshop models are tested separately.",battle,
              {"Impact":shot("destruction_b_04_after_house_150"),"Before":shot("destruction_b_02_before_house_150"),
               "40 m before":shot("destruction_b_01_before_house_40"),"40 m after":shot("destruction_b_03_after_house_40"),
               "Close up":shot("destruction_b_05_after_house_close")}),
        *roofs,*panes,*workshop,*house_rows,
        damage,
        views("Churchyard","A skirmish in the Brodek demo, seen from the church wall and the road.",battle,
              {"Church":shot("Street_25_Church1"),"Crossroads":shot("Street_29_Yard1"),
               "Lane":shot("Street_13_Lane1"),"Overhead":shot("Battle_10_action5b")}),
        views("Northern road","A wreck on the road beyond the village in the same scenario.",battle,
              {"Field":shot("Street_05_Field1"),"Close":shot("Street_01_North1")}),
        *[views(title,"Two hand-built states on separate test maps. The opening is fixed in the model.",
                "Unreal · damage study",{"Damaged":proof(key,True),"Intact":proof(key)}) for title,key in
          (("Exposed rooms","05_inside"),("Facade","04_street"),("Game camera","01_game40"))]])
    cars=[]
    enamel=(field/"Enamel/stills.json").is_file() and (field/"Enamel/motion.json").is_file()
    if enamel:
        from enamel_gallery import cards as new_transport
        cars.extend(new_transport(valid,image,folder))
    elif (field/"Rim/review.json").is_file():
        from rim_check import cards as wheel_cards
        cars.extend(wheel_cards(valid,image))
    elif (field/"Nose/review.json").is_file():
        from nose_check import cards as nose_cards
        cars.extend(nose_cards(valid,image))
    elif (field/"Fleet/Shots/Individual/report.sha256").is_file():
        from fleet_check import cards as fleet_cards
        cars.extend(fleet_cards(valid,image))
    if driving and not enamel:
        from drive_gallery import cards as transport_cards
        cars.extend(transport_cards(valid,image,folder))
    elif use_motor and not enamel:
        cars.append(pair("Light transport",
            "The ADC vehicle at its starting position in Battle. Compare the door seams, windows and bonnet. The seats are empty in both versions.",
            {"Revised":motor_image("quarter"),"Installed":motor_image("quarter",True),
             "Doors":motor_image("doors"),"Cabin":motor_image("cabin"),"Windscreen":motor_image("windscreen"),
             "Other side":motor_image("lane"),"Rear":motor_image("field"),"Low sun":motor_image("sun")}))
        cars.append(pair("Transport at height",
            "Check how much of the new cab you can see from the game cameras. The blue line marks the starting area.",
            {f"{h} m · {label}":motor_image(f"game{h}",control)
             for h in (40,90,150) for label,control in (("Revised",False),("Installed",True))}))
    cars.extend(tractors)
    cars.extend(trailers)
    if use_saloon:
        cars.append(pair("Parked cars",
            "One model, three parked cars. Each spot picks the paint, wear and roof load separately. Look across the road in Driveway to see the ivory car beside the red one.",
            {label:shop("driveway") if use_shop and k=="drive" else car_image(field,k)
             for label,k in (("Farm","farm"),("Driveway","drive"),("Street","street"),
                ("Street in sun","streetSun"),("Farm · side","farmSide"),("Driveway · rear","driveRear"),
                ("Cabin","seat"),("Wheel","rim"))}))
        cars.append(pair("Burnt saloon",
            "The wreck rests on bare rims. Compare the empty cabin and the collapsed roof with the parked car. These are two locations in one Battle run. The wreck starts in this condition.",
            {label:car_image(field,k) for label,k in (("Wreck","wreck"),("Parked","street"),
                ("Rear","wreckRear"),("Inside","inside"),("Side","shell"),("In sun","wreckSun"),("Both cars","lane"))}))
        cars.append(pair("Cars at height",
            "The 40 m street view shows both parked cars and the wreck. Follow the road out to 150 m to see which differences are still visible.",
            {f"{h} m · {label}":shop("road"+str(h)) if use_shop and key=="village" else car_image(field,key+str(h))
             for h in (40,90,150) for key,label in (("village","Street"),("south","Wreck"))}))
    clothing=[]
    if use_kit:
        def figure(key,control=False):
            return kit_image(field,key,control)
        def on_map(key,control=False):
            return kit_image(field,key,control,True)
        clothing.append(pair("Field pack",
            "Compare one ADC character from behind. Check the shoulder straps, weight of the bag and two different belt pockets. The head, hands and stance still need work.",
            {"Revised":figure("back"),"Installed":figure("back",True),"Side":figure("quarter"),
             "Front":figure("front"),"Low sun":figure("backSun"),"Sun · side":figure("quarterSun")}))
        clothing.append(pair("Shoulder straps",
            "Check where the pack meets the jacket. The installed bag hangs clear of the padding. The wider views show how much of that change survives at game height.",
            {"Close":figure("close"),"Installed":figure("close",True),"Profile":figure("profile"),
             "Lineup":figure("row"),"40 m":figure("game40"),"150 m":figure("game150")}))
        clothing.append(pair("Moving infantry",
            "The same model in the existing animations. The two walking frames are nearly half a second apart. Compare shows the same camera and action. The clips can be a few frames apart.",
            {"Walking":figure("walk"),"Installed":figure("walk",True),"Next step":figure("walkB"),
             "Running":figure("run"),"Kneeling":figure("kneel"),"Prone":figure("prone")}))
        for card in clothing:
            card["source"]="Unreal · private character lineup"
        field_test=pair("Infantry in Battle",
            "The same replacement appears on several ADC soldiers in the playable map. The first soldier at the centre of the squad still has the old model. Check the group in Field and at game height.",
            {"Revised":on_map("side"),"Installed":on_map("side",True),"Second soldier":on_map("group"),
             "Profile":on_map("pack"),"Other role":on_map("centre"),"Field":on_map("field"),
             "40 m":on_map("game40"),"150 m":on_map("game150")})
        clothing.insert(0,field_test)
        if use_loads:
            def wardrobe(mode,pose):
                return load_image(field,mode,pose)
            group=pair("Pack variations",
                "Three copies of the same ADC character outside the shop. Compare the blanket, rain cover and plain bag against three plain bags in the same poses. The fittings are assigned for this scene. The walking frames show the clip playing in place.",
                {"Varied":wardrobe("Roll","group"),"Repeated":wardrobe("Plain","group"),
                 "Blanket":wardrobe("Roll","roll"),"Rain cover":wardrobe("Roll","cover"),
                 "Low sun":wardrobe("Roll","groupSun"),"Street":wardrobe("Roll","street"),
                 "Walking":wardrobe("Cover","group"),"Next step":wardrobe("Cover","step"),
                 "40 m":wardrobe("Roll","game40"),"150 m":wardrobe("Roll","game150")})
            group["source"]="Unreal · staged on the private Battle map"
            squad=pair("Squad packs",
                "The game places this squad at the start of a battle. Each run gives the same ADC role one load across the squad. Individual choices still need engine work.",
                {label:wardrobe(mode,pose)
                 for pose,prefix in (("kneel",""),("squad","Side · "),("detail","Close · "))
                 for mode,label in (("Roll",prefix+"Blanket"),("Plain",prefix+"Plain"),("Cover",prefix+"Cover"))})
            clothing[:0]=[group,squad]
        else:
            packs=field/"Kit/Packs"
            differences=pair("Pack variations",
                "Three copies with a rolled blanket, a fitted rain cover and a plain bag.",
                {"Varied":packs/"mixed.png","Repeated":packs/"repeat.png"})
            differences["source"]="Blender · clothing study"
            clothing.insert(1,differences)
    if use_fabric:
        from fabric_check import check as cloth_check
        fabrics=cloth_check(valid)
        def uniform(title,note,poses,repeated=False):
            other="Repeat" if repeated else "Control"
            frames={k:(v["Dyed"],v[other]) for k,v in fabrics.items()}
            battle_pair(title,note,frames,poses,"Same print" if repeated else "Original cloth",
                        target=clothing,primary="Varied" if repeated else "New cloth")
        uniform("Uniforms in Battle",
                "The live squad uses one new finish for the ADC 0 role. The other roles keep theirs. Team tint is off except in Team colours. Animation timing can differ.",
                {"Squad":"squad","Side":"detail","Kneeling":"kneel","Squad in sun":"fieldSun",
                 "40 m":"field40","150 m":"field150","Team colours":"tint40Sun"})
        uniform("Cloth and wear",
                "Three figures posed by the shop. Check the creases and topstitching. Pull back from the centre figure to 23 m, then move up to the game cameras. Team tint is off.",
                {"Group":"returnView","Pack":"weave","Sleeve":"sleeve","Boots":"boots","Sleeve in sun":"sleeveSun",
                 "8 m away":"near","14 m away":"middle","23 m away":"away",
                 "40 m":"game40","90 m":"game90","150 m":"game150"})
        uniform("Uniform variations",
                "Three copies of one character in fixed walking poses by the shop. The left figure keeps its cloth. Compare the print and pack colour on the other two. Team tint is off.",
                {"Group":"returnView","From the side":"flank","Sleeve":"sleeve","Low sun":"groupSun",
                 "Side in sun":"flankSun","Street":"street","40 m":"game40","40 m in sun":"game40Sun"},True)
        from crew_check import SOURCE,card as crew_card
        if (SOURCE/"crew.log").is_file():
            clothing.insert(1,crew_card(valid,image))
    if all((field/"Bend"/name/"report.sha256").is_file() for name in
           ("Field/Individual","Shots/Reference","Shots/Kneel","Shots/Control","Shots/Individual")):
        from bend_check import cards as bend_cards
        clothing[:0]=bend_cards(valid,image)
    elif all((field/"Stride"/name/"report.sha256").is_file() for name in
           ("Field/Individual","Fit/Individual","Shots/Control","Shots/Individual")):
        from stride_check import cards as stride_cards
        clothing[:0]=stride_cards(valid,image)
    elif all((field/"Carry"/name/"report.sha256").is_file() for name in
           ("Field/Individual","Field/Reference","Shots/Control","Shots/Individual","Shots/Reference")):
        from carry_check import cards as carry_cards
        clothing[:0]=carry_cards(valid,image)
    elif all((field/"Cuff"/name/"report.sha256").is_file() for name in
           ("Field/Individual","Shots/Control","Shots/Individual")):
        from cuff_check import cards as cuff_cards
        clothing[:0]=cuff_cards(valid,image)
    elif all((field/"Drape"/name/"report.sha256").is_file() for name in
           ("Field/Individual","Fit/Individual","Shots/Control","Shots/Individual")):
        from drape_check import cards as drape_cards
        clothing[:0]=drape_cards(valid,image)
    elif all((field/"Glove"/name/"report.sha256").is_file() for name in
           ("Field/Individual","Fit/Individual","Shots/Control","Shots/Individual")):
        from glove_check import cards as glove_cards
        clothing[:0]=glove_cards(valid,image)
    elif all((field/"Seam"/name/"report.sha256").is_file() for name in
           ("Field/Individual","Fit/Individual","Shots/Control","Shots/Individual")):
        from seam_check import cards as seam_cards
        clothing[:0]=seam_cards(valid,image)
    else:
        if (field/"Sleeve"/"Field"/"Tailored"/"report.sha256").is_file():
            from sleeve_check import cards as sleeve_cards
            clothing[0:0]=sleeve_cards(valid,image)
        if (field/"March"/"Shots"/"Control"/"report.sha256").is_file() and (field/"March"/"Shots"/"Individual"/"report.sha256").is_file():
            from march_check import cards as march_cards
            clothing[0:0]=march_cards(valid,image)
    if (field/"Targets"/"ADC-kit.png").is_file():
        from infantry_targets import card as infantry_target
        clothing.insert(0,infantry_target(image))
    if (field/"Twill/review.json").is_file():
        from twill_gallery import place as set_uniforms,review as check_uniforms
        set_uniforms(clothing,image,check_uniforms(valid))
    elif (field/"Wardrobe/review.json").is_file():
        from placement_gallery import outfits
        from wardrobe_check import review as outfit_review
        outfits(clothing,image,outfit_review(valid))
    if (field/"Crossing/motion.json").is_file():
        from crossing_gallery import current as crossing_cards
        crossing_cards(clothing,image,folder)
    section("units",[
        *clothing,
        *cars,
        *([views("Street patrol","Eight static figures with individual strides and clothing. This is a scale study.",
                  mist,{"Patrol":fog_shot("people"),"Road":fog_shot("road"),"Street":fog_shot("target"),"40 m":fog_shot("game40")})] if target else []),
        views("Infantry","Four ADC character variants on the review pad.","Unreal · lineup",
              {"Lineup":shot("Roster_04_infantry"),"Profile":shot("Roster_05_profile")}),
        views("Vehicles","A vehicle on the village road in the Brodek demo.",battle,
              {"Road":shot("Street_17_Road1"),"Church":shot("Street_21_Gate1")}),
        views("Vehicle lineups","Both sides on the review pad.","Unreal · lineup",
              {"ADC":shot("Roster_02_adc"),"EDP":shot("Roster_03_edp"),"Formation":shot("Roster_01_formation")}),
        views("Deployment","The two starting areas on the playable map.",battle,
              {"South":shot("Brodek_01_south"),"North":shot("Brodek_02_north")}),
        views("Survey team","ADC poses on the test street.",court,{"Street":shot("CourtLight_02_team"),"Overcast":shot("CourtLight_05_cloudTeam")}),
        views("Survey wagon","A utility vehicle made for the street study.",court,
              {"Street":shot("CourtLight_03_wagon"),"Overcast":shot("CourtLight_04_cloudWagon")})])
    for faction in doc["factions"]:
        for card in faction.pop("cards"):
            card["views"]={k:v for k,v in card["views"].items() if v}
            if card["views"]:
                card.update(faction=faction["id"],note=faction["name"]+" · "+card["kind"])
                doc["review"]["units"].append(card)
    if not any(doc["review"].values()):
        raise ValueError("No captures available")
    if (field/"Bracken/Aerial/review.json").is_file():
        from bracken_map import install as aerials
        aerials(doc,image)
    if (field/"Rose/Row/Bank/Plots/Limewash/review.json").is_file():
        from street_show import install as street_finishes
        street_finishes(doc,image)
    if (field/"Prototype/published.json").is_file():
        from prototype_gallery import install as add_prototypes, cards as prototype_cards
        add_prototypes(doc,prototype_cards(image,folder))
    if (field/"Patrol/published.json").is_file():
        from patrol_gallery import install as add_patrol, cards as patrol_cards
        add_patrol(doc,patrol_cards(image,folder))
    if (field/"Column/published.json").is_file():
        from column_gallery import install as add_column, cards as column_cards
        add_column(doc,column_cards(image,folder))
    if (field/"Depot/published.json").is_file():
        from depot_gallery import install as add_depot
        add_depot(doc,image,folder)
    if (field/"BrodekGround/Import/manifest.json").is_file() and folder==SITE:
        from brodek_demo import validate, publish as add_ground
        validate()
        add_ground(doc,image)
    if (field/"BrodekVale/BrodekVale.blend").is_file() and folder==SITE:
        from vale_gallery import publish as add_vale
        add_vale(doc,image)
    publish(doc,folder)
    return doc


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--proof",action="store_true",help="Validate the full test street capture first")
    parser.add_argument("--works",action="store_true",help="Require the complete Unreal tram works capture")
    parser.add_argument("--fog",action="store_true",help="Check the street detail and camera captures")
    parser.add_argument("--house",action="store_true",help="Require the Brodek section captures and material checks")
    parser.add_argument("--field",action="store_true",help="Require the matched Battle house and yard captures")
    parser.add_argument("--homes",action="store_true",help="Require the measured Brodek cottage and barn in Battle")
    parser.add_argument("--verge",action="store_true",help="Require matched Battle views of winter hedges and grass")
    parser.add_argument("--grove",action="store_true",help="Check the pine family at four yards and in the west wood")
    parser.add_argument("--sheds",action="store_true",help="Check five gardens and both repeated shed designs")
    parser.add_argument("--saloon",action="store_true",help="Check parked cars and the burnt shell in Battle")
    parser.add_argument("--shop",action="store_true",help="Check the matched village shop views")
    parser.add_argument("--kit",action="store_true",help="Check character clothing on the pad and in Battle")
    parser.add_argument("--loads",action="store_true",help="Check the shop group and three squad clothing runs")
    parser.add_argument("--fronts",action="store_true",help="Check the matched tram street and two local window changes")
    parser.add_argument("--daylight",action="store_true",help="Check matched daylight and grey cards on both maps")
    parser.add_argument("--skyline",action="store_true",help="Check the five courtyard blocks on the tram map")
    parser.add_argument("--motor",action="store_true",help="Check the light transport in Battle")
    parser.add_argument("--picket",action="store_true",help="Check the village fences and reload views")
    parser.add_argument("--rose",action="store_true",help="Verify the house by the car and its Blender study")
    parser.add_argument("--panes",action="store_true",help="Verify individual glass changes on two floors")
    parser.add_argument("--lane",action="store_true",help="Check the three instances of a single house")
    parser.add_argument("--rose-battle",action="store_true",help="Compare real Battle views of the house by the car")
    parser.add_argument("--linden",action="store_true",help="Compare two roof profiles on the same street")
    parser.add_argument("--gardens",action="store_true",help="Check per-address garden dressing")
    parser.add_argument("--linden-battle",action="store_true",help="Check the corner house in private Battle")
    parser.add_argument("--sills",action="store_true",help="Check the four studio sill treatments")
    parser.add_argument("--reveal",action="store_true",help="Check the two-house interior and plaster comparison")
    parser.add_argument("--bloom",action="store_true",help="Check planted window pairs in private Battle")
    parser.add_argument("--frontage",action="store_true",help="Check both private Battle garden approaches")
    parser.add_argument("--fabric",action="store_true",help="Compare three garment finishes in staged and live shots")
    parser.add_argument("--bank",action="store_true",help="Compare nine linked houses against a three-plot cycle")
    parser.add_argument("--fall",action="store_true",help="Require the five house states and matched Battle comparison")
    args=parser.parse_args()
    if args.proof:
        check_proof()
    collect(require_works=args.works,require_fog=args.fog,require_house=args.house,require_field=args.field,
            require_homes=args.homes,require_verge=args.verge,require_grove=args.grove,require_sheds=args.sheds,
            require_saloon=args.saloon,require_shop=args.shop,require_kit=args.kit,require_loads=args.loads,
            require_fronts=args.fronts,require_daylight=args.daylight,require_skyline=args.skyline,require_motor=args.motor,
            require_picket=args.picket,require_rose=args.rose,require_panes=args.panes,require_lane=args.lane,
            require_rose_battle=args.rose_battle,require_linden=args.linden,require_gardens=args.gardens,
            require_linden_battle=args.linden_battle,require_sills=args.sills,require_reveal=args.reveal,
            require_bloom=args.bloom,require_frontage=args.frontage,require_fabric=args.fabric,require_bank=args.bank,
            require_fall=args.fall)
