"""Appearance must survive reordered casts and a change to another person's wardrobe."""
import unittest,re
from unittest.mock import patch
import numpy as np
import fabric_cut
from fabric_cut import STAGE,cut
from fabric_check import HERE,POSES,reference,verify_cast,difference,DEST,check_changes
from fabric_pack import fitted,SPINE
from kit_cloth import build
from fabric_skin import alignment,matrix,pose


class Fabric(unittest.TestCase):
    def test_cut_follows_a_person(self):
        people=[name for name,*_ in STAGE]+["another/"+str(i) for i in range(180)]
        old={k:cut(k) for k in people}
        now={k:cut(k) for k in ["new",*reversed(people)]}
        self.assertEqual(old,{k:now[k] for k in people})
        self.assertEqual(len(set(old.values())),len(people))
        for pos,tint,bleach in old.values():
            self.assertTrue(8<=pos<=72 and 0<=tint<=1 and 0<=bleach<=1)
        # Changing the canvas must not move the print or alter its degree of fading.
        seed=fabric_cut.seed
        def reroll(person,channel):
            return seed(person,channel+"/test" if channel=="bolt/canvas" else channel)
        with patch("fabric_cut.seed",reroll):
            for k in people:
                p,t,b=cut(k)
                self.assertEqual((p,b),old[k][::2])
                self.assertNotEqual(t,old[k][1])

    def test_geometry_and_animation_match(self):
        actors=[]
        files={}
        for person,x,y,yaw,phase in STAGE:
            name="MI_Fabric_"+person.replace("/","_")
            loc="/Game/"+DEST.removeprefix("Content/")+"/"+name+"."+name
            files[DEST+"/"+name+".uasset"]="hash"
            actors.append(dict(person=person,cut=list(cut(person)),pose=[100*x,-100*y,10],
                phase=phase,yaw=yaw,time=1.5*phase,material="base" if not actors else loc))
        record=dict(mode="Dyed",actors=actors,files=files,clip="walk",model={"slots":{"Kit":"base"}})
        self.assertEqual(len(verify_cast(record,"Dyed")),3)
        for field,val in (("cut",actors[1]["cut"]),("material","base"),("yaw",0),("phase",.1)):
            with self.subTest(field=field),patch.dict(actors[2],{field:val}):
                with self.assertRaises(ValueError):
                    verify_cast(record,"Dyed")

    def test_cast_and_field_cameras(self):
        text=(HERE/"fabric.ps1").read_text()
        poses=dict(re.findall(r'(\w+)="([-\d. ]+)"',text.split("$poses=[ordered]@{")[1].split("}")[0]))
        self.assertEqual(tuple(poses),POSES)
        for a,b in (("group","returnView"),("group","groupSun"),("flank","flankSun"),
                    ("squad","fieldSun"),("field40","tint40Sun"),("sleeve","sleeveSun")):
            self.assertEqual(poses[a],poses[b])
        self.assertEqual(reference("field40"),"game40")
        self.assertEqual(reference("fieldSun"),"fieldSun")
        self.assertEqual(reference("tint40Sun"),"game40Sun")

    def test_channel_threshold(self):
        a=np.zeros((10,10,3),dtype=np.int16)
        b=a.copy()
        b[2,3,0]=22
        b[3,2,:]=23
        self.assertEqual(difference(a,b),dict(mean=.45,above22=1))
        self.assertEqual(difference(a,b),difference(b,a))

    def test_visible_change_only_on_selected_people(self):
        row={k:{"above22":count} for k,count in
             (("first",2),("centre",43533),("right",30258),("material",240226))}
        row["returns"]={"Dyed":{"mean":.8}}
        data={k:row for k in ("group","returnView","boots","sleeve","flank","groupSun")}
        check_changes(data)
        for key,count in (("first",30000),("right",20),("centre",2),("material",500)):
            with self.subTest(key=key),patch.dict(row[key],above22=count),self.assertRaises(ValueError):
                check_changes(data)
        with patch.dict(row["returns"]["Dyed"],mean=18.),self.assertRaises(ValueError):
            check_changes(data)


class Motion(unittest.TestCase):
    def test_shortened_load_preserves_fittings(self):
        def normals(m):
            t=np.asarray(m.points)[np.asarray([ids for ids,_,_ in m.faces])]
            return np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        for i in range(3):
            old=build(i)
            m=fitted(i,3.5)
            self.assertEqual((m.faces,m.bones,m.labels),(old.faces,old.bones,old.labels))
            self.assertEqual(fitted(i,0).points,old.points)
            for (x,y,z),(a,b,c),joint in zip(old.points,m.points,m.bones):
                self.assertEqual((a,b),(x,y))
                self.assertTrue(0<=c-z<=35.00001)
                if z>=1270 or joint!=SPINE:
                    self.assertEqual(z,c)
            n,p=normals(old),normals(m)
            self.assertTrue(((n*p).sum(1)>0).all())
            self.assertGreater((np.linalg.norm(p,axis=1)/np.linalg.norm(n,axis=1)).min(),.73)
        for bad in (-1.,float("nan"),10.):
            with self.assertRaises(ValueError):
                fitted(0,bad)

    def test_hand_change_without_unit_rescale(self):
        points=np.array([[0.,0.,0.],[50.,0.,0.],[0.,70.,0.],[0.,0.,110.]])
        target=points[:,[1,0,2]]+[1.,-9.,3.]
        rotation,delta,error=alignment(points,target)
        self.assertAlmostEqual(error,0.)
        self.assertAlmostEqual(np.linalg.det(rotation),-1.)
        np.testing.assert_allclose(points@rotation+delta,target,atol=1.e-7)
        with self.assertRaises(ValueError):
            alignment(points,.01*target)

    def test_bind_inverse_and_weight_blend(self):
        w=np.sqrt(.5)
        initial=[2.,0.,0.,0.,0.,0.,1.,1.,1.,1.]
        bent=[2.,2.,0.,0.,0.,w,w,1.,1.,1.]
        ref=matrix([initial,initial])
        current=matrix([initial,bent])
        skin=current@np.linalg.inv(ref)
        points=np.array([[3.,0.,0.],[3.,0.,0.],[3.,0.,0.]])
        joint_ids=np.array([[0,1],[0,1],[0,1]])
        weights=np.array([[1.,0.],[0.,1.],[.25,.75]])
        np.testing.assert_allclose(pose(points,joint_ids,weights,skin),[[3.,0.,0.],[2.,3.,0.],[2.25,2.25,0.]])
        with self.assertRaises(ValueError):
            pose(points,joint_ids,weights*.85,skin)
        with self.assertRaises(ValueError):
            matrix([[0.]*10])
