import unittest
from unittest.mock import patch
from fall_check import switched,STEPS,SITES,POSES,cards,evidence
from fall_sheets import battens,weather
from fall_roof import RANGES,level
from fall_walls import remains
from home_mesh import Mesh
from fall_family import sequence,SITE


class RoofTests(unittest.TestCase):
    def test_battens_under_lowest_trough(self):
        for i,(a,b,y,half,_,_) in enumerate(RANGES):
            for sign in (-1,1):
                def point(x,q,z):
                    return x,y+q*sign,level(i,x,q)+z
                m=Mesh(None)
                rows=8 if i==0 else 6
                for j in range(rows+1):
                    battens(m,i,sign,(half+.329)*j/rows,a,b,point)
                for x,t,z in m.points:
                    # A trough at the start of a sheet is 1 mm above
                    # the reference plane once sheet thickness is removed.
                    q=abs(t-y)
                    h=level(i,x,q)
                    if q<.075:
                        # The batten at the apex crosses the centre line.
                        # Both slopes terminate under the 114 mm ridge cap.
                        # Use a radius inside its twelve-sided section.
                        cap=level(i,x,0)+.047+(.109**2-q**2)**.5
                        self.assertLess(z,cap)
                    else:
                        self.assertLess(z,h+.001)
                    self.assertGreater(z,h-.108)

    def test_roof_staining(self):
        tint=(.3,.3,.3)
        def at(x,y):
            return weather("None/cover/0/1",(x,y,1.),tint)
        self.assertEqual(at(9.842,6.),at(9.842,6.))
        self.assertLess(sum(at(9.842,6.)),sum(at(9.842,2.)))
        self.assertNotEqual(at(6.,6.),at(6.5,6.))

    def test_masonry_never_grows_back(self):
        for i,d in enumerate((12,8,12,8,8,6,8)):
            for x in range(0,d*100,7):
                heights=[remains(j,i,x/100) for j in range(5)]
                self.assertEqual(heights,sorted(heights,reverse=True))

    def test_room_identity(self):
        data=[]
        for i,count in enumerate((29,27,22,15,0)):
            data.append(dict(name=SITES[i],state=i,building_id=SITE,pivot_m=[],units="metres",front="-Y",
                polygon_map_m=[],centroid_map_m=[],source_sha256="",construction={},walls_cm=[],triangles=22,
                openings={str(j):{"seed":j} for j in range(count)},planting={},
                render_area_m2={str(j):10-(i if j<4 or i==4 else 0) for j in range(7)},
                roof_area_m2=[10,10-i,5,5] if i<4 else []))
        sequence(data)
        data[3]["openings"]["3"]["seed"]=1
        with self.assertRaisesRegex(ValueError,"Opening"):
            sequence(data)
        data[3]["openings"]["3"]["seed"]=3
        data[2]["walls_cm"]=[0]
        with self.assertRaisesRegex(ValueError,"moved"):
            sequence(data)


class StateTests(unittest.TestCase):
    def log(self):
        def record(n):
            label="authored model "+SITES[n] if n else "run-20 model"
            return f"Map view: building village_house_4 (house_rendered, 2 floors, state {n}): {label}\n"
        result=record(0)
        for name,n in STEPS.items():
            result+=f"-ContentionAt 22.0 s: Contention.BuildingState 7 {n}\n"
            if n:
                result+=record(max(n,0))
            for k in POSES:
                if k.startswith(name+"_"):
                    result+="CameraWrite: private/"+k+".json (camera)\n"
        return result

    def test_wrong_address_or_unexpected_fallback(self):
        ok=self.log()
        switched(ok,True)
        for bad in (ok.replace("7 -1","8 -1"),ok.replace(SITES[2],SITES[1],1),
                    ok.replace("whole_game40.","other."),ok.replace("back_game40.","whole_game40.")):
            with self.assertRaises(ValueError):
                switched(bad,True)
        with self.assertRaises(ValueError):
            switched(ok,False)

    def test_missing_visual_change(self):
        evidence("whole_game150",50,[])
        evidence("back_game40",95000,[15,31])
        for stage,count,replay in (("whole",8200,[]),("ruin",120,[]),("reset",40,[20,700]),("back",9876,[])):
            with self.assertRaises(ValueError):
                evidence(stage+"_game40",count,replay)

    def test_page(self):
        with patch("fall_check.check",return_value={k:("new/"+k,"old/"+k) for k in POSES}):
            rows=cards(None,str)
        self.assertEqual(len(rows),4)
        self.assertEqual(next(iter(rows[0]["views"].values())),"new/open_game40")
        self.assertEqual(rows[0]["installed"]["Reset"],"old/reset_game40")
        for row in rows:
            self.assertEqual(list(row["views"]),list(row["installed"]))
            for key,new in row["views"].items():
                self.assertEqual(new[4:],row["installed"][key][4:])
