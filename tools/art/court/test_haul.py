"""Variation must change the silhouette, keep its mount and survive the distance swap."""
import unittest
from collections import Counter
from math import sin,cos,radians
from functools import lru_cache
import numpy as np

from haul_bind import build
from haul_project import KINDS,ids
from haul_check import VIEWS,PARK,aim,variation
from haul_gallery import card,update,TITLE,install
import rim_check,driver_gallery


@lru_cache(maxsize=9)
def model(name,lod):
    return build(name,lod)


def outline(m):
    p=np.array(m.points)
    # Intersect the surface with vertical planes, including long triangles
    # that cross a sample with neither endpoint in the slice.
    f=np.asarray([v for v,_,_ in m.faces])
    a=p[f.ravel(),:2]
    b=p[np.roll(f,-1,axis=1).ravel(),:2]
    use=a[:,0]<b[:,0]
    a,b=a[use],b[use]
    step=(b[:,1]-a[:,1])/(b[:,0]-a[:,0])
    samples=[]
    for x in np.arange(-633,634,10):
        keep=(a[:,0]<=x)&(b[:,0]>=x)
        samples.append((a[keep,1]+step[keep]*(x-a[keep,0])).max(initial=2420))
    return np.array(samples)


class Haul(unittest.TestCase):
    def test_loads_differ_in_black_and_white(self):
        for lod in range(3):
            profiles=[outline(model(k,lod)) for k in KINDS.values()]
            for i,p in enumerate(profiles):
                for q in profiles[:i]:
                    self.assertGreater(np.mean(abs(p-q)),30.)

    def test_rack_and_step_down(self):
        for k in KINDS.values():
            count=20000
            for lod,limit in enumerate((17000,4000,1200)):
                m=model(k,lod)
                p=np.array(m.points)
                self.assertLess(len(m.faces),min(limit,count))
                self.assertEqual(len(m.faces),len(m.swatches))
                self.assertEqual(len(m.labels),len(m.points))
                count=len(m.faces)
                self.assertTrue(np.all(p>[-780,2330,-780]))
                self.assertTrue(np.all(p<[780,2920,50]))
                legs=p[np.array(m.labels)=="foot"]
                self.assertEqual(set(zip(np.sign(legs[:,0]),np.sign(legs[:,2]+350))),
                                 {(-1,-1),(-1,1),(1,-1),(1,1)})
                self.assertEqual(min(legs[:,1]),2334)
                self.assertIn("webbing",m.labels)
                self.assertEqual("returned end" in m.labels,lod==0)
                if lod==0:
                    self.assertEqual("carry loop" in m.labels,k!="Storm")
                    self.assertEqual("spiral" in m.labels,k=="Canvas")

    def test_strap_clearance(self):
        from haul_fit import gaps
        for name in KINDS.values():
            for lod in range(3):
                section=gaps(name,lod,build)
                self.assertEqual(section.shape,(3 if name=="Storm" else 4,93,2))
                self.assertGreater(section[:,:,1].min(),3.5 if not lod else 4.)
                self.assertLess(section[:,:,0].max(),19.)
        self.assertLess(gaps("Storm",2)[:,:,1].min(),-16.)

    def test_solid_pieces(self):
        for key in KINDS.values():
            for lod in range(3):
                m=model(key,lod)
                e=Counter((a,b) for f,_,_ in m.faces for a,b in zip(f,f[1:]+f[:1]))
                self.assertTrue(all(cnt==1 and e[b,a]==1 for (a,b),cnt in e.items()))
                p=np.array(m.points)
                a,b,c=p[[f for f,_,_ in m.faces]].transpose(1,0,2)
                self.assertTrue(np.isfinite(a).all())
                self.assertGreater(np.min(np.linalg.norm(np.cross(b-a,c-a),axis=1)),.00005)
                uv=np.array([t for _,t,_ in m.faces],np.float16).astype(float)
                self.assertGreater(abs(np.linalg.det(uv[:,1:]-uv[:,:1])).min(),1.e-9)

    def test_per_vehicle_camera(self):
        for k,(x,y,z,rot) in enumerate(PARK):
            for face,u,v,h in (("roof",1.4,2.12,1.39),("end",.22,2.,.31)):
                row=VIEWS[face+str(k)]
                if face=="roof":self.assertEqual(row,VIEWS[face+str(k)+"Sun"])
                a,b,c,pitch,yaw,fov=map(float,row.split())
                r=radians(rot)
                actual=np.array([[cos(r),sin(r)],[-sin(r),cos(r)]])@[a-x*.01,-b-y*.01]
                np.testing.assert_allclose(actual,[u-.37,v],atol=.00001)
                self.assertAlmostEqual(c-z*.01,2.6+h)
                ray=-cos(radians(yaw-rot))*u-sin(radians(yaw-rot))*v
                self.assertAlmostEqual(ray,np.hypot(u,v),places=4)
                self.assertAlmostEqual(np.tan(-radians(pitch))*ray,h,places=4)
                cam=dict(eye_world_cm=[100*a,-100*b,100*c],yaw_deg=yaw,pitch_deg=pitch,fov_h_deg=fov)
                aim(face+str(k),cam)
                cam["yaw_deg"]=2*rot-180-yaw
                with self.assertRaises(ValueError):aim(face+str(k),cam)

    def test_projected_area(self):
        from haul_screen import audit
        cam=dict(eye_world_cm=[48239.946,-52568.737,4010.],pitch_deg=-42.1778,yaw_deg=34.,fov_h_deg=50.)
        table=audit(cam,2)
        self.assertTrue(np.all((table[:,0]>40)&(table[:,0]<50)))
        self.assertTrue(np.all((table[:,3]>90)&(table[:,3]<240)))
        self.assertLess(table[1,3],table[0,3]*.6)

    def test_copy_gate(self):
        variation({"a":["hash",0,1]},{"a":["hash",1,2]})
        with self.assertRaises(ValueError):variation({"a":["hash"]},{"a":["different"]})
        with self.assertRaises(ValueError):variation({"a":["hash"]},{"b":["hash"]})
        self.assertEqual(ids("Packed"),["11","22","32"])
        self.assertEqual(ids("Mixed"),["22","32"])

    def test_keep_one_gallery_entry(self):
        groups={m:{k:(m+"/"+k,None) for k in VIEWS} for m in ("Repeat","Packed","Mixed")}
        art=card(groups,str)
        self.assertEqual(list(art["views"]),list(art["installed"]))
        for group in art["sheets"].values():
            self.assertEqual(len(group),3)
            for view in group.values():
                self.assertEqual(art["views"][view].replace("Packed","Repeat"),art["installed"][view])
        stock={k:("Base/"+k,None) for k in rim_check.VIEWS}
        def rows():
            entries=rim_check.assemble(str,stock,stock,stock,stock)
            return update(entries,groups,str)+[dict(name=k) for k in driver_gallery.TITLES]
        current=[dict(name=k) for k in (*rim_check.TITLES,*driver_gallery.TITLES)]
        doc=dict(review=dict(units=current))
        for _ in range(2):install(doc,rows())
        self.assertEqual([r["name"] for r in current].count(TITLE),1)
        self.assertEqual(current[1]["name"],TITLE)
        self.assertEqual(current[0]["views"]["Shop"],"Mixed/group")
        self.assertEqual(current[4]["views"]["40 m"],"Mixed/game40")


class Layout(unittest.TestCase):
    def test_keep_loaded_choices(self):
        from haul_layout import fit,AVAILABLE,PACKED,MIXED
        import json
        ids=[*PACKED,"a","b","c","d"]
        all_choices={k:AVAILABLE for k in ids}
        lines=[ids,["c","a",ids[0]]]
        for parked in [PACKED,MIXED]:
            saved=json.loads(json.dumps(parked))
            group=fit(all_choices,lines,saved)
            self.assertEqual(saved,parked)
            self.assertEqual(group,fit(dict(reversed(all_choices.items())),
                                       [row[::-1] for row in lines[::-1]],saved))
            self.assertEqual(group,fit({"b":AVAILABLE},[],group))
            bigger=fit({**all_choices,"next":AVAILABLE},[ids+["next"]],group)
            self.assertEqual({k:bigger[k] for k in ids},group)
            self.assertEqual({k:group[k] for k in parked},parked)

    def test_constrained_choices(self):
        from haul_layout import fit
        options={"a":["Bare"],"b":["Bare","Storm"],"c":["Storm","Canvas"]}
        self.assertEqual(fit(options,["abc"]),{"a":"Bare","b":"Storm","c":"Canvas"})
        self.assertEqual(fit(options,["abc"],{"b":"Bare"})["a"],"Bare")
        for wrong in [({},["ac"]),({"a":[]},[]),({"a":["Other"]},[]),
                      (options,["aca"]),(options,[],{"a":"Storm"}),(options,[],{"d":"Unknown"})]:
            with self.assertRaises(ValueError):fit(*wrong)

    def test_paired_and_alternating(self):
        from haul_layout import experiment,AVAILABLE
        n,(solo,placed),counts=experiment()
        self.assertEqual(n,[3800,2800])
        self.assertEqual(set(counts),AVAILABLE)
        self.assertEqual(sum(counts.values()),2400)
        self.assertLess(max(counts.values())-min(counts.values()),60)
        for a,b in zip(solo,placed):
            self.assertLess(b,a//10)

    def test_latest_overwrites_studio_only(self):
        from haul_look import insert
        items=[dict(name=k) for k in (*rim_check.TITLES,*driver_gallery.TITLES)]
        shown=dict(name=TITLE,source="Blender · cloth")
        for _ in range(2):insert(items,shown)
        self.assertEqual(items.count(shown),1)
        self.assertEqual(items[1],shown)
        shots={m:{k:(m+"/"+k,None) for k in VIEWS} for m in ("Repeat","Packed","Mixed")}
        doc=dict(review=dict(units=items))
        latest=card(shots,str)
        new=[dict(name=k) for k in (*rim_check.TITLES,*driver_gallery.TITLES)]
        new.insert(1,latest)
        install(doc,new)
        self.assertEqual(items[1],latest)
        self.assertNotIn(shown,items)
        with self.assertRaises(ValueError):insert(items,shown)
