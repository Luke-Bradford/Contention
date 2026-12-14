"""Topology, contacts, rotation, shader inputs and paired captures for the ADC cab."""
import math
import unittest
from collections import Counter
import numpy as np
from rim_form import Wheel,AXLES,ROLL,TRACK,HEIGHT,RUBBER,PAINT
from rim_bake import relief,sculpt,finish


class Wheels(unittest.TestCase):
    def test_closed_and_outward(self):
        for lod in range(3):
            w=Wheel(lod,1690,1).build()
            p,f,uv=w.arrays()
            directed=Counter((a,b) for x,y,z in f for a,b in ((x,y),(y,z),(z,x)))
            self.assertTrue(all(n==directed[b,a]==1 for (a,b),n in directed.items()))
            q=p[f]
            volume=np.sum(q[:,0]*np.cross(q[:,1],q[:,2]),axis=1)
            # Test every individual shell, including the eight nuts.
            adj={}
            for i,face in enumerate(f):
                for k in face:adj.setdefault(k,[]).append(i)
            left=set(range(len(f)))
            while left:
                todo=[min(left)]
                total=0.
                while todo:
                    k=todo.pop()
                    if k not in left:continue
                    left.remove(k)
                    total+=volume[k]
                    for j in f[k]:todo.extend(adj[j])
                self.assertGreater(total,1.e-7)
            chart=uv[0].reshape(-1,3,2)
            self.assertGreater(np.min(abs(np.linalg.det(chart[:,1:]-chart[:,:1]))),1.e-6)

    def test_tyre_and_arch(self):
        # Check ground clearance over the complete cycle, including the
        # relative phases on the front and rear axles at the coarsest level.
        for x in AXLES:
            for side in (-1,1):
                gaps=[]
                for lod in range(3):
                    w=Wheel(lod,x,side).build()
                    p,f,uv=w.arrays()
                    np.testing.assert_allclose(uv[1]*1000,np.broadcast_to([x,HEIGHT],uv[1].shape),atol=1.e-4)
                    np.testing.assert_allclose(uv[2,:,0]*1000,ROLL)
                    self.assertLessEqual(np.max(abs(p[:,1])),1.23)
                    tire=np.unique(f[np.array(w.kinds)==RUBBER])
                    steel=np.unique(f[np.array(w.kinds)==PAINT])
                    self.assertLessEqual(np.min(abs(p[tire,1])),.84)
                    self.assertLessEqual(abs(np.max(abs(p[tire,1]))-1.219),.001)
                    q=p[:,[0,2]]*1000-[x,HEIGHT]
                    radial=np.linalg.norm(q,axis=1)
                    self.assertLessEqual(radial.max(),ROLL+.01)
                    self.assertGreaterEqual(radial[steel].max(),301.)
                    self.assertGreater(570.-radial.max(),40.)
                    angle=np.arange(360)*math.pi/180
                    heights=np.min(q[tire]@np.stack([np.sin(angle),np.cos(angle)]),axis=0)+HEIGHT
                    gaps.append(heights)
                self.assertGreaterEqual(np.min(gaps),-2.01)
                self.assertLess(np.max(gaps),8.3)
                self.assertLess(np.ptp(gaps,axis=0).max(),10.3)

    def test_readable_tread(self):
        u=np.linspace(0,1,257)
        v=np.linspace(.001,.999,len(u))
        np.testing.assert_allclose(relief(u,v),relief(u+1,v),atol=1e-6)
        h=relief(u,.37)
        self.assertGreater(np.ptp(h),10.)
        p,height,n=sculpt(512,128)
        np.testing.assert_allclose(np.linalg.norm(n,axis=2),1.,atol=.00001)
        self.assertGreater(np.min(n[:,:,2]),0.)
        m=finish(height)
        self.assertGreater(m[height>0,0].mean(),m[height<-9,0].mean()+.1)
        self.assertLess(m[height<-9,2].mean(),.1)
        self.assertGreater(np.ptp(m[:,:,1]),.23)


class Review(unittest.TestCase):
    def test_missed_timing_marker(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from rim_perf import reviewed,compare
        markers=[(f"2026.12.14-02.00.0{2*i}:000",str(120*i),f"game40_2_{i}") for i in range(4)]
        self.assertEqual(reviewed(markers),60)
        markers[1]=("2026.12.14-02.00.01:832","120","game40_2_1")
        output=StringIO()
        with redirect_stdout(output):
            self.assertIsNone(reviewed(markers))
            compare({"game40":[61,None,59]},{"game40":[60]*3})
        self.assertIn("no comparison",output.getvalue())
        self.assertNotIn("median",output.getvalue())

    def test_timing_order(self):
        from rim_perf import check_sequence
        def log(hour,count=48):
            return "\n".join(f"[2026.12.14-{hour:02}.00.{t:02}:123][ 11]LogContention: Display: "
                             f"Contention.CameraWrite: C:/Test/photo_{t}.json ok"
                             for t in range(count))
        check_sequence([log(i) for i in range(4)])
        for logs in ([log(0),log(0)],[log(1),log(0)],[log(0,47)]):
            with self.assertRaises(ValueError):check_sequence(logs)

    def test_distance_checks(self):
        from rim_distance import evaluate,areas,camera_result
        cam=dict(eye_world_cm=[42454.6457,-56470.9719,15010.0],pitch_deg=-52.781742,
                 yaw_deg=34.,fov_h_deg=50.)
        boxes=areas(cam)
        self.assertEqual(len(boxes),6)
        self.assertEqual(len(set(boxes)),6)
        frame=lambda n:[np.full((6,6,3),n,dtype=float)]*6
        _,picks=evaluate([frame(n) for n in [0,0,2,4,0]])
        self.assertEqual(picks,["near"]*6)
        result=camera_result([frame(n) for n in [70,60,62,69,71]])
        self.assertEqual(result["closest"],["far"]*6)
        self.assertEqual(result["absoluteError"],[10,8,1,1])
        self.assertEqual(result["meanRGB"],[70,60,62,69,71])
        varied=[frame(60) for _ in range(5)]
        for group in varied:group[0]=np.zeros((12,12,3))
        weighted=camera_result(varied)
        self.assertEqual(weighted["meanRGB"][0],50)
        self.assertEqual(weighted["pooledRGB"][0],33.3333)
        for levels in ([1,1,1,4,1],[1,1,3,7,3],[1,3,5,8,1]):
            _,picks=evaluate([frame(n) for n in levels])
            self.assertEqual(picks,["unclear"]*6)

    def test_wheel_card(self):
        from rim_check import install,TITLES,CAB,WHEELS,NEAR,FAR,DETAILS,VIEWS
        from test_current_infantry import rows
        units=("Infantry targets","Pack shapes")
        tail=("Light transport","Three tractors")
        doc=dict(review=dict(units=rows(units+CAB+tail)))
        for i in range(2):install(doc,rows(TITLES))
        self.assertEqual(doc["review"]["units"],rows(units+TITLES+tail))
        with self.assertRaises(ValueError):install(doc,rows(TITLES[::-1]))
        doc["review"]["units"].append(rows(TITLES[:1])[0])
        with self.assertRaises(ValueError):install(doc,rows(TITLES))
        shown=set()
        for group in (NEAR,FAR,WHEELS,DETAILS):shown.update(group.values())
        self.assertEqual(shown,set(VIEWS)-{"close0","close1","close2","repeat"})

    def test_light_and_dark_regions(self):
        from rim_check import contrast,materials
        before=[99.,44.,87.]
        after=[78.,12.,98.]
        contrast(before,after)
        for sample in (before,[78.,43.,98.],[78.,12.,54.],[104.,12.,98.],[78.,0.,98.]):
            with self.assertRaises(ValueError):contrast(before,sample)
        frame=np.full((1080,1920,4),78,dtype=np.uint8)
        y,x=np.ogrid[:1080,:1920]
        radius=(x-966)**2+(y-550)**2
        frame[(radius>149**2)&(radius<196**2)]=98
        frame[(radius>149**2)&(radius<196**2)&(x<966)]=12
        frame[:,:,3]=255
        self.assertEqual(materials(frame),after)

    def test_far_disc_coordinates(self):
        for x in AXLES:
            for side in (-1,1):
                wheel=Wheel(2,x,side).build()
                _,faces,uv=wheel.arrays()
                face=np.repeat(np.array(wheel.kinds)==PAINT,3)
                # Angular coverage for the eight openings is continuous at
                # the texture seam. The eight cycles must never cross a
                # non-rim triangle or reach the next finish code.
                np.testing.assert_allclose((uv[4,face,0]-5.)*32.,uv[0,face,0]*8.)
                self.assertTrue((np.rint(uv[4,face,0])==5).all())
                self.assertTrue((uv[4,~face,0]==RUBBER).all())
                self.assertLessEqual(np.max(np.ptp(uv[0,face,0].reshape(-1,3),axis=1)),.084)

    def test_rim_openings(self):
        # The first two distance meshes have a sealed annular dish with
        # eight extra through holes. The far mesh closes around a hub.
        for lod in range(3):
            wheel=Wheel(lod,1690,1).build()
            p,f,uv=wheel.arrays()
            shell=f[np.array(wheel.kinds)==PAINT]
            edges={tuple(sorted([a,b])) for face in shell for a,b in zip(face,np.roll(face,1))}
            self.assertEqual(len(set(shell.ravel()))-len(edges)+len(shell),-16 if lod<2 else 2)
            self.assertLessEqual(len(f),[6700,2100,320][lod])


if __name__=="__main__":unittest.main()
