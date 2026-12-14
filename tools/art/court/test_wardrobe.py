"""Reject missing attachments, unbalanced assignments and stale Battle restarts."""
import unittest
from wardrobe_check import assignment,counts,PACKS,SCENARIO,EARLY,inspect

KITS="adc: bedroll 14 drybag 14 plain 13 edp: pannier 12 plain 13 wrap 12"
LOG=SCENARIO+"\nBattle view: looks 78 (78 new), fingerprint 1234567890abcdef, kits "+KITS+"\n"
PATHS="".join(f"Battle view: kit model /Game/Units/Kits/SM_{k}.SM_{k} loaded\n" for k in PACKS)


def report(value):
    return (LOG+PATHS+"-ContentionAt 1.00 s: Contention.SoldierLooks "+str(value)+
            "\n-ContentionAt 3.00 s: Contention.Battle greybox_01 slice\n"+LOG+(PATHS if value else ""))


class Wardrobe(unittest.TestCase):
    def test_balanced(self):
        self.assertEqual(counts(KITS)["edp"]["plain"],13)
        for text in (KITS.replace("bedroll","wrap"),KITS.replace("14","18"),
                     KITS.replace("plain 13","plain 13 plain 13"),""):
            with self.assertRaises(ValueError):counts(text)

    def test_reload(self):
        a=assignment(report(0),"Uniform")
        self.assertEqual(a,assignment(report(1),"Personal"))
        self.assertEqual(a,assignment(report(1),"Repeat"))
        for log in (report(0),report(1).replace("123456","789012",1),report(1).replace(" loaded"," not imported (plain)",1),
                    report(1).replace("78 new","0 new"),report(1).replace("Battle greybox_01","Battle plain")):
            with self.assertRaises(ValueError):assignment(log,"Personal")

    def test_relaunch_difference(self):
        d={key:{k:dict(over22=n) for k in EARLY} for key,n in (("on",100),("repeat",3))}
        inspect(d)
        d["repeat"]["edp90Tint"]["over22"]=55
        with self.assertRaises(ValueError):inspect(d)
