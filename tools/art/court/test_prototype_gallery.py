import unittest
from prototype_gallery import install, TITLE


class Group(unittest.TestCase):
    def test_refresh(self):
        rows=[dict(name=name) for name in ("Infantry targets","Moving infantry","Three transports","Roof loads")]
        roster=dict(name="Roster",faction="edp")
        doc={"review":{"units":[*rows,roster]}}
        item=dict(name=TITLE,clips={"ADC":"a","EDP":"b"})
        install(doc,item)
        install(doc,item)
        self.assertEqual(doc["review"]["units"],[*rows[:2],item,*rows[2:],roster])
        with self.assertRaises(ValueError):
            install(doc,dict(name=TITLE,clips={"ADC":"a"}))


if __name__=="__main__":
    unittest.main()
