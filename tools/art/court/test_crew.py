import unittest
from crew_check import check_schedule


class CrewReview(unittest.TestCase):
    def test_schedule(self):
        capture='Tracing Screenshot "ScreenShot00022" taken with size: 1920 x 1080'
        events=["Look 300 20 -90","Height 28","Pitch -45",None,None,None,None,
                "Height 11",None,"Height 64",None,"Look 200 60 -90",
                "Height 28",None,"Height 11",None]
        lines=[f"-ContentionAt {i}.0 s: Contention.Camera{x}" if x else capture
               for i,x in enumerate(events)]
        log="\n".join(["Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)",
                       *lines,"Battle view done:"])
        check_schedule(log)
        for k,v in (("Height 28","Height 18"),("1080","720"),(capture,""),
                    ("seed 1","seed 2"),("Battle view done:","")):
            with self.subTest(k=k),self.assertRaises(ValueError):
                check_schedule(log.replace(k,v,1))
