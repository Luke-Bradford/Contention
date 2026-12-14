"""Fixed movement order, camera geometry, projected motion and one-page review."""
import unittest
import numpy as np
from drive_check import camera, pairs
from drive_motion import validate_run,COUNT
from drive_track import door,angles,statistics,rim
from drive_gallery import install,TITLES,CLOSE,FAR


class Transport(unittest.TestCase):
    def test_camera(self):
        meta=dict(output_size=[1920,1080],screen_percentage=100,scalability_level=2,
                  dynamic_resolution_mode=0,fov_axis="horizontal",frozen=True,
                  light_preset="overcast",ev100=11.45,eye_world_cm=[27800,-10400,165],
                  eye_sim_m=[278,104],eye_z_m=1.65,pitch_deg=0.,yaw_deg=180,roll_deg=0.,fov_h_deg=63.,
                  height_above_ground_m=1.3)
        views={"Side":"278 104 1.65 0 180 63"}
        camera("Side",meta,views)
        pairs(meta,meta)
        for key,val in (("ev100",10),("eye_world_cm",[0,0,0]),("yaw_deg",179),("fov_h_deg",61)):
            other={**meta,key:val}
            with self.assertRaises((AssertionError,ValueError)):camera("Side",other,views)
            with self.assertRaises(AssertionError):pairs(meta,other)
        game={**meta,"eye_world_cm":[28673.8016,-6215.7587,4036.468],
              "eye_sim_m":[286.738,62.15759],"eye_z_m":40.36468,"pitch_deg":-42.1777954,
              "yaw_deg":-121,"fov_h_deg":50.,"frozen":False}
        camera("game40",game)
        with self.assertRaises(AssertionError):camera("game90",game)

    def test_order(self):
        lines=[f'[{434+i}]LogCore: Display: Tracing Screenshot "frame_{i:02}" taken with size: 1920 x 1080'
               for i in range(COUNT)]
        for n,cmd in ((419,"Select 9"),(434,f"CaptureBurst {COUNT} Take"),(449,"Move 264 108"),(454,"Select")):
            lines.append(f"[{n}]LogContention: Display: -ContentionAt 1.0 s: Contention.{cmd}")
        lines.extend(["Selection: squads [9]","Orders: move squads [9] to (264.0, 108.0) m at normal pace on tick 301","Selection: squads []"])
        log="\n".join(lines)
        validate_run(log,"Take")
        for old,new in (("frame_07","frame_08"),("tick 301","tick 302"),("Select 9","Select 8"),
                        ("Selection: squads []",""),("Take","Other"),("[436]","[441]")):
            with self.assertRaises(ValueError):validate_run(log.replace(old,new),"Take")

    def test_marker(self):
        rgb=np.zeros((660,1750,3),dtype=np.uint8)
        rgb[570:602,:]=[68,123,190]
        with self.assertRaises(ValueError):door(rgb)
        rgb[514:540,680:708]=[68,123,190]
        np.testing.assert_allclose(door(rgb),[693.5,526.5],atol=.5)

    def test_wheel_phase(self):
        y,x=np.mgrid[:180,:240]
        r=np.hypot(x-119,y-90)
        theta=np.arctan2(y-90,x-119)
        for shift in (0,.15,.31):
            cut=(np.abs(r-29)<3)&(np.cos((theta-shift)*8)>.2)
            cx,cy,_,_,phase,energy=rim(np.where(cut,15,92),121,92)
            np.testing.assert_allclose([cx,cy],[119,90],atol=2)
            self.assertAlmostEqual(phase,shift,delta=.02)
            self.assertGreater(energy,10)

    def test_direction_and_stop(self):
        for n in (30,60):
            t=np.arange(n*4)/n
            turn=np.pi*(1-np.cos(np.clip(t-1,0,2)*np.pi/2))
            a=np.zeros((len(t),14))
            a[:,0]=460+turn*60
            for k,phase in ((6,.16),(12,-.2)):
                a[:,k]=np.angle(np.exp(8j*(turn+phase)))/8
                a[:,k+1]=6
            report=statistics(a,n)
            self.assertEqual(report["degrees"],360)
            self.assertEqual(report["correlation"],1)
            self.assertEqual(report["resting"],[0,0])
            a[:,[6,12]]*=-1
            self.assertEqual(statistics(a,n)["correlation"],-1)
            a[:,:]=0
            with self.assertRaises(ValueError):angles(a)

    def test_single_gallery(self):
        def rows(keys):return [dict(name=k) for k in keys]
        doc=dict(review=dict(units=rows(("Group",*TITLES[::2],"Farm"))))
        for _ in range(2):install(doc,rows(TITLES))
        self.assertEqual(doc["review"]["units"],rows(("Group",*TITLES,"Farm")))
        self.assertEqual(len(CLOSE)+len(FAR),12)
        with self.assertRaises(ValueError):install(doc,rows(TITLES[::-1]))
        doc["review"]["units"].append(rows(["On the move"])[0])
        with self.assertRaises(ValueError):install(doc,rows(TITLES))


if __name__=="__main__":unittest.main()
