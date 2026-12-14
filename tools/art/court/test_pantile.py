"""Geometry, weather, GLB round trips and independent local losses without Unreal."""
import unittest
from unittest.mock import patch
import numpy as np
from pantile_export import Surface,sites,replace,unpack,pack,ranges,KEYS
from pantile_kit import (NORTH,SOUTH,course,pieces,lining,cover,ridge,point,CREST,HALF,SPAN,
                         FOOT,RUN,WIDTH,GAUGE,repair_centre)
from pantile_weather import uv,growth,SIZE
import pantile_check as check


def generated(p,lod,state):
    mesh=Surface()
    cover(mesh,p,lod,state)
    return mesh.vertices


class TestPantile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cells=list(pieces())

    def test_survey(self):
        self.assertAlmostEqual(2*HALF,110*WIDTH)
        self.assertAlmostEqual(28*GAUGE,RUN)
        for side in (NORTH,SOUTH):
            np.testing.assert_allclose(point(side,0,RUN),(0,FOOT,side*SPAN),atol=.0001)
            np.testing.assert_allclose(point(side,0,0),(0,CREST,0),atol=.0001)
            mesh=Surface()
            cover(mesh,course(side,35,21),0,"Laid")
            n=mesh.arrays()["NORMAL"][0]
            self.assertGreater(n[1],.5)
            self.assertGreater(side*n[2],.2)

    def test_variety_locked_to_copy_and_address(self):
        self.assertEqual(len(self.cells),6160)
        self.assertEqual(len({(p.side,p.i,p.row) for p in self.cells}),len(self.cells))
        for p in self.cells[::-37]:
            self.assertEqual(course(p.side,p.i,p.row),p)
            other=course(p.side,p.i,p.row,2)
            self.assertEqual((p.site,p.x,p.s),(other.site,other.x,other.s))
            self.assertNotEqual(other.colour,p.colour)
            self.assertEqual(other.condition("Both"),p.condition("Both"))
        for side in (NORTH,SOUTH):
            self.assertEqual(3,len({repair_centre(side,i) for i in [0,2,6]}))

    def test_lost_tiles_keep_their_addresses(self):
        lost={key:sites(self.cells,key) for key in check.STATES}
        self.assertEqual([len(lost[key]) for key in check.STATES],[0,37,87,124])
        self.assertCountEqual(lost["Both"],lost["Slip"]+lost["Tear"])
        for p in self.cells:
            if p.condition("Both")=="set":
                continue
            self.assertEqual(p.side,NORTH)
            for i in range(3):
                new=generated(p,i,p.site)
                self.assertEqual(new,generated(p,i,"Both"))
                self.assertEqual(not new,p.condition(p.site)=="lost")
                other="Tear" if p.site=="Slip" else "Slip"
                old=generated(p,i,"Laid")
                self.assertNotEqual(new,old)
                self.assertEqual(old,generated(p,i,other))

    def test_weather_is_continuous_and_backing_stays_in_dry_strip(self):
        for side in (NORTH,SOUTH):
            wet=uv(side,0,0)
            self.assertGreater(wet[1]*SIZE,80)
            mesh=Surface()
            lining(mesh,side,"Both",0)
            self.assertLess(mesh.arrays()["TEXCOORD_0"][:,1].max()*SIZE,74)
        x=np.linspace(-HALF,HALF,215,dtype=np.float32)[None,:]
        s=np.linspace(0,RUN,47,dtype=np.float32)[:,None]
        a=growth(NORTH,x,s)
        np.testing.assert_array_equal(a[9:],growth(NORTH,x,s[9:]))
        self.assertTrue(np.all((a>=0)&(a<=1)))
        self.assertGreater(a[:,:,1].mean(),growth(SOUTH,x,s)[:,:,1].mean())
        self.assertGreater(np.mean(abs(a-growth(NORTH,x,s,6))),.05)

    def test_finite_lods_and_positive_area(self):
        for level in range(3):
            mesh=Surface()
            for p in self.cells:
                if p.i%10==1 or p.condition("Both")!="set":
                    cover(mesh,p,level,"Both")
            ridge(mesh,level)
            arrays=mesh.arrays()
            ids=arrays["indices"].reshape(-1,3)
            for attr in ("TEXCOORD_0","TEXCOORD_1"):
                tri=arrays[attr][ids]
                u,v=tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]
                self.assertTrue(np.all(abs(u[:,0]*v[:,1]-v[:,0]*u[:,1])>0))

    def test_packed_buffer_preserves_non_clay(self):
        mesh=Surface()
        cover(mesh,course(NORTH,10,12),0,"Laid")
        attrs=mesh.arrays()
        views=[dict(byteOffset=i*12,byteLength=12,buffer=0) for i in range(7)]
        access=[dict(bufferView=i,componentType=5126 if i<5 else 5125,count=3) for i in range(7)]
        prim=dict(attributes={k:i for i,k in enumerate(KEYS[:-1])},mode=4,material=0,indices=5)
        meta=dict(materials=[dict(name="ClayTile"),dict(name="Boards")],bufferViews=views,accessors=access,
                  images=[dict(uri="unused.png")],meshes=[dict(primitives=[prim,dict(material=1,indices=6)])])
        src=pack(meta,bytes(range(84)))
        output,report=replace(src,attrs)
        other,raw=unpack(output)
        self.assertNotIn("images",other)
        self.assertEqual(report["clay"]+1,report["triangles"])
        self.assertEqual(raw[ranges(other)[-1]],bytes(range(72,84)))
        for i,key in enumerate(KEYS):
            self.assertEqual(raw[ranges(other)[i]],attrs[key].tobytes())
        with self.assertRaises(ValueError):
            unpack(src[:-4])

    def test_far_patch_requires_a_darker_core(self):
        areas={"Slip":np.s_[:40,:40],"Tear":np.s_[40:,40:]}
        with patch.object(check,"spot",side_effect=lambda s,c:areas[s]),patch("builtins.print"):
            f={name:np.full((80,80,3),134,np.int16) for name in check.STATES}
            for site,region in areas.items():
                for key in ("Both",site):
                    f[key][region][:12,:10]-=58
            f["Slip"][areas["Tear"]][:18,:,0]-=52
            check.compare("game150",{},f)
            f["Slip"][areas["Tear"]][:14,:10]-=58
            with self.assertRaises(ValueError):
                check.compare("game150",{},f)

    def test_catch_missing_swapped_and_coupled_damage(self):
        regions={"Slip":np.s_[:40,:40],"Tear":np.s_[50:,50:]}
        with patch.object(check,"spot",side_effect=lambda s,c:regions[s]):
            frames={key:np.zeros((90,90,3),np.int16) for key in check.STATES}
            for site,r in regions.items():
                frames[site][r]=92
                frames["Both"][r]=92
            check.compare("test",{},frames)
            for state,site,val in [("Both","Slip",0),("Tear","Slip",92),("Slip","Slip",0),("Both","Tear",127)]:
                changed=frames[state].copy()
                changed[regions[site]]=val
                with self.assertRaises(ValueError):
                    check.compare("test",{},dict(frames,**{state:changed}))


if __name__=="__main__":
    unittest.main()
