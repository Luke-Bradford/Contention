"""Geometry, projected motion and private review checks for the occupied cab."""
import unittest
from unittest.mock import patch
import numpy as np
import carrier_form as cab
import carrier_track as track
import carrier_gallery as page


class Carrier(unittest.TestCase):
    def test_levels(self):
        size=20000
        for i in range(3):
            p,f,t,uv,occlusion=cab.assembly(i)
            self.assertLess(len(f),size)
            size=len(f)
            self.assertEqual((size,3,2),uv.shape)
            self.assertEqual((size,3),occlusion.shape)
            self.assertTrue(np.isfinite(uv).all())
            self.assertTrue(((0<=occlusion)&(occlusion<=1)).all())
            self.assertTrue(set((cab.MARK,cab.FLAP,cab.RED,cab.AMBER,cab.RUBBER,cab.STRIP))<=set(t))
            self.assertTrue(np.any(t>=cab.CLOTH))
            self.assertTrue(np.all((p[:,0]<-2100)&(p[:,2]>130)&(p[:,2]<1719.5)))
            a,b,c=p[f].transpose(1,0,2)
            self.assertGreater(np.linalg.norm(np.cross(b-a,c-a),axis=1).min(),.1)
            self.assertEqual(len(np.unique(np.sort(f,axis=1),axis=0)),size)
        self.assertLess(size,1500)

    def test_spare(self):
        for i in range(3):
            p,_,_,_,_=cab.spare(i)
            np.testing.assert_allclose(np.ptp(p[:,1:],axis=0),[1050,1050],atol=.15)
            np.testing.assert_allclose((p.min(0)+p.max(0))[1:]/2,[cab.OFFSET,cab.HUB])
            self.assertLess(p[:,1].max(),min(cab.LAMP))
            self.assertGreater(p[:,1].min(),cab.BAG+220)

    def test_plate_and_lamp(self):
        a=np.zeros((550,1800,3),np.uint8)
        a[462:490,667:722]=[12,42,62]
        with self.assertRaises(ValueError):track.rear(a)
        a[405:417,745:757]=[102,29,22]
        self.assertEqual(track.rear(a),[694.,55,750.5,410.5])
        a[462:490]=0
        with self.assertRaises(ValueError):track.rear(a)

    def test_rear_slip(self):
        x=np.minimum(np.arange(144)*8,972)
        samples=np.column_stack((x,x*0+52,x+51,394+x/25))
        self.assertEqual(track.sweep(samples)["travel"],972)
        for col in (0,2,3):
            bad=samples.copy()
            bad[16,col]+=50
            with self.assertRaises(ValueError):track.sweep(bad)

    def test_side_disappears(self):
        t=[[0,60,300]]*66+[[0,9240,350]]*78
        self.assertEqual(track.side(t)["maxShift"],0)
        for row in ([0,80,350],[0,9250,380],[5,9230,350]):
            t[95]=row
            with self.assertRaises(ValueError):track.side(t)

    def test_comparisons(self):
        light=dict(views={"Step":"step"},installed={"Step":"plain"})
        height=dict(views={})
        drive={}
        table={group:{k:(group+k,) for k in (*page.CLOSE.values(),*page.FAR.values(),*page.REAR.values())}
               for group in ("Control","Current")}
        with patch.object(page,"reviewed",return_value=[("Rear","poster","clip","digest")]), \
             patch.object(page,"movie_file",return_value="film"):
            page.update(light,drive,height,table,str,None)
        self.assertEqual(next(iter(light["views"])),"Tailgate")
        self.assertEqual(light["installed"]["Spare"],"Controlcarrier")
        self.assertEqual(light["views"]["Step"],"step")
        self.assertEqual(height["views"]["90 m"],"Currentgame90")
        self.assertEqual(drive["clips"],{"Rear":"film"})
