"""Runtime art contracts independent of the Unreal editor and Blender."""
import unittest

import numpy as np

import masonry
from test_proof import parts
import variation
import works


class TestWindows(unittest.TestCase):
    def setUp(self):
        self.profile=variation.address("works/id30")

    def test_reassembly(self):
        intact=parts(lambda m:works.render_home(m,self.profile))
        shell=parts(lambda m:works.render_home(m,self.profile,True))
        # The test removes exactly two inserts. It cannot drop or randomise
        # any other piece of the model while substituting the damaged windows.
        for number in works.SITES:
            pieces=parts(lambda m:works.insert(m,self.profile,number))
            shell.extend(("Limewash",*p[1:]) for p in pieces)
        self.assertCountEqual(map(repr,intact),map(repr,shell))

    def test_each_piece_is_local(self):
        for n in works.SITES:
            x,z,w,h=works.location(n)
            self.assertEqual(works.opening(x,z+h*.5),n)
            damaged=parts(lambda m:works.insert(m,self.profile,n,True))
            wall=[pt for group,side,offset,kind,mat,points in damaged for pt in points if pt[2]>.38]
            self.assertTrue(wall)
            self.assertTrue(all(abs(u-x)<=w*.5+.9 and z-.2<=v<=z+h+.9 for u,_,v in wall))
            self.assertTrue(all(p[4] not in works.GLASS for p in damaged))
        self.assertRaises(ValueError,works.location,4)

    def test_rooms_are_open_behind_the_frame(self):
        shell=parts(lambda m:works.render_home(m,self.profile,True))
        for n in works.SITES:
            x,z,w,h=works.location(n)
            # Nothing blocks a line of sight from the street to the furniture.
            for group,side,offset,kind,material,points in shell:
                if side==0 and kind=="box":
                    (a,b,c),(u,v,t)=points
                    if a<x<u and c<z+h/2<t:
                        self.assertGreater(b,1.1,(n,group,material))
            self.assertTrue(any(group=="Interior"+str(n) for group,*_ in shell))

    def test_road_clearance(self):
        for key,x,y,yaw in works.PLOTS:
            width,depth=works.NEIGHBOURS["SM_"+key][:2]
            radius=(width if yaw%180 else depth)/2+.22
            lateral=(depth if yaw%180 else width)/2+.22
            if x-lateral<174:
                self.assertTrue(y+radius<-32 or y-radius>-3.38,(key,x,y))
        for group,_,_,kind,mat,points in parts(works.tramway):
            if mat=="Grass" and kind=="box":
                a,b=points
                self.assertTrue(b[1]<=-32 or a[1]>=-23 or b[2]<-.118)

    def test_tram_reservation(self):
        rail=parts(works.tramway)
        self.assertEqual(rail,parts(works.tramway))
        self.assertEqual(sum(1 for g,_,_,_,m,_ in rail if g=="Tram reservation" and m=="Tin"),4)

    def test_address_does_not_need_shared_rng(self):
        settings=works.placements()
        self.assertEqual(settings,works.placements())
        for row in settings:
            self.assertEqual(row["settings"],vars(variation.address(row["settings"]["key"])))
            for site in works.SITES:
                self.assertNotEqual((site-1)%6,3)


class TestProjection(unittest.TestCase):
    def test_depth_keeps_nearer_surface(self):
        a=np.array([[-4,0,5],[4,0,5],[0,0,12]],np.float32)
        b=a.copy()
        b[:,1]-=.45
        depth=masonry.project(np.array([a,b]),100)
        self.assertAlmostEqual(float(depth[38,50]),.45)
        self.assertEqual(depth[0,0],-4)
        np.testing.assert_array_equal(depth,masonry.project(np.array([b,a]),100))

    def test_exposed_ridge_and_recess(self):
        depth=np.zeros((256,256),np.float32)
        depth[:,128:]=.16
        ao,curve=masonry.relief(depth)
        self.assertLess(ao[120,127],ao[120,128])
        self.assertLess(curve[120,127],.5)
        self.assertGreater(curve[120,128],.5)

    def test_maps(self):
        flat=np.zeros((256,256),np.float32)
        maps=masonry.signals(256,np.random.default_rng(44),flat,1.14)
        wear,relief,normals=maps
        self.assertTrue(all(np.isfinite(m).all() and m.min()>=0 and m.max()<=1 for m in maps))
        self.assertTrue((wear[:,:,2]<=wear[:,:,1]).all())
        np.testing.assert_allclose(np.linalg.norm(normals*2-1,axis=2),1,atol=.00001)
        self.assertGreater(wear[7:14,:,0].mean(),wear[72:94,:,0].mean())
        self.assertGreater(wear[:,234:236,0].mean(),wear[:,204:206,0].mean())
        self.assertTrue((relief[:,:,0]==1).all())
