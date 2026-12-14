"""Private study. Exercise independent planting, door fit and the distance comparison."""
from math import hypot
import re
from unittest import TestCase
from unittest.mock import patch
import numpy as np
from frontage_form import border,garden,route,sub
from frontage_distance import compact
from frontage_battle import HERE,POSES
from frontage_report import SUN,metrics


def plots():
    # Fixtures retain the measured angles, path and gate offsets of the private survey.
    return [
        dict(address="greybox_01/village_house_4",gate=(523,471),step_width=1.52,
             toe=(525.05,471),normal=(-1,0)),
        dict(address="greybox_01/village_house_5",gate=(523,531),step_width=1.178,
             toe=(527.175133,531.984536),normal=(-.91914499,.39391929))]


class Frontage(TestCase):
    def test_rotated_stone_approach(self):
        for rec in plots():
            at,turn=route(rec)
            self.assertEqual(turn,rec["address"].endswith("_5"))
            np.testing.assert_allclose(at(1),sub(rec["toe"],rec["gate"]),atol=1.e-6)
            width=rec["step_width"]
            delta=sub(at(1,.5*width),at(1,-.5*width))
            self.assertAlmostEqual(hypot(*delta),width)
            self.assertAlmostEqual(delta@np.array(rec["normal"]),0.,places=6)
            points=np.array([at(i/80) for i in range(81)])
            self.assertTrue((np.diff(points[:,0])>0).all())
            self.assertLess(abs(points[np.abs(points[:,0]).argmin(),1]),.74)

    def test_different_plans_same_gate(self):
        for rec in plots():
            near=garden(rec)
            far=compact(rec)
            self.assertEqual(near.slots,far.slots)
            self.assertEqual(set(near.tags),set(far.tags))
            self.assertLess(sum(far.tags.values()),sum(near.tags.values())*.2)
            self.assertEqual("seat" in near.tags,rec["address"].endswith("_4"))
            at,_=route(rec)
            for mesh in (near,far):
                points=np.array(mesh.points)
                self.assertTrue(np.isfinite(points).all())
                tall=points[points[:,2]>.14,:2]
                for t in np.linspace(0,1,27):
                    self.assertGreater(np.linalg.norm(tall-at(t),axis=1).min(),.55)

    def test_address_repeat(self):
        rec=plots()[1]
        a=compact(rec)
        b=compact(dict(rec))
        self.assertTrue(a.points==b.points and a.faces==b.faces)
        c=compact(dict(rec,address="test/next-door"))
        self.assertTrue(a.points!=c.points)

    def test_removing_one_bed_preserves_every_other_surface(self):
        def surfaces(mesh,skip=None):
            # Renumbering vertices and material slots is fine. Match the actual
            # face positions, winding, materials and colour for every section.
            faces=iter(mesh.faces)
            for name,count in mesh.tags.items():
                while count>0:
                    ids,slot,colour,*_=next(faces)
                    if name!=skip:
                        yield name,tuple(mesh.points[i] for i in ids),mesh.slots[slot],colour
                    count-=len(ids)-2
                self.assertEqual(count,0)
            self.assertIsNone(next(faces,None))
        for rec,omit in zip(plots(),("gate","north"),strict=True):
            def partial(m,plot,feature,*args):
                if feature!=omit:
                    border(m,plot,feature,*args)
            for build in (garden,compact):
                with self.subTest(address=rec["address"],detail=build.__name__):
                    before=build(rec)
                    with patch("frontage_form.border",partial):
                        after=build(rec)
                    self.assertIn(omit,before.tags)
                    self.assertNotIn(omit,after.tags)
                    for a,b in zip(surfaces(before,omit),surfaces(after),strict=True):
                        self.assertEqual(a,b)

    def test_distance_schedule(self):
        rows=[]
        for file in ("frontage.ps1","frontage_far.ps1"):
            block=(HERE/file).read_text().split("$poses=[ordered]@{")[1].split("}")[0]
            cameras=dict(re.findall(r'(\w+)="([-\d. ]+)"',block))
            self.assertEqual(tuple(cameras),POSES)
            self.assertEqual(cameras["repeat"],cameras["steps"])
            for k in cameras:
                if k.endswith("Sun"):
                    self.assertEqual(cameras[k],cameras[k[:-3]])
            rows.append(cameras)
        self.assertEqual(*rows)
        block=(HERE/"frontage_sun.ps1").read_text().split("$poses=[ordered]@{")[1].split("}")[0]
        sun=dict(re.findall(r'(\w+)="([-\d. ]+)"',block))
        self.assertEqual(tuple(sun),SUN)
        for k,value in sun.items():
            self.assertEqual(value,rows[0][k.replace("Return","").removesuffix("Sun")])

    def test_changed_pixels_only(self):
        ground=np.zeros((40,60,3),np.uint8)
        a,b=ground.copy(),ground.copy()
        a[:20,:10,0]=68
        b[:20,5:15,0]=72
        report=metrics(a,b,ground)
        self.assertEqual(report["support"],300)
        self.assertEqual(report["over_22_percent"],66.67)
        self.assertEqual(metrics(a,a,ground)["mean"],0)
        with self.assertRaises(ValueError):
            metrics(a,ground,ground)
