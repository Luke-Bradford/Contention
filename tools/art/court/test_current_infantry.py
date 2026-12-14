"""The one-page update keeps all unrelated choices and rejects a stale review."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from current_infantry import CURRENT,OLD,HERE,decode,replace,refresh
from gallery import publish


def rows(names):
    return [dict(name=n,views={"Close":"a"},installed={"Close":"b"}) for n in names]


class InfantryReview(unittest.TestCase):
    def test_order(self):
        data=dict(review=dict(units=rows(OLD+("Transport",)),village=["Stone walls"]))
        for _ in range(2):
            replace(data,rows(CURRENT))
            self.assertEqual(data,dict(review=dict(units=rows(CURRENT+("Transport",)),village=["Stone walls"])))
        for bad in (CURRENT[1:],CURRENT+CURRENT,OLD+("Chest pockets",)):
            with self.assertRaises(ValueError):
                replace(dict(review=dict(units=rows(bad))),rows(CURRENT))

    def test_missing_view(self):
        data=dict(review=dict(units=rows(OLD)))
        incomplete=rows(CURRENT)
        incomplete[1]["views"]["Angle"]="missing"
        with self.assertRaises(ValueError):
            replace(data,incomplete)
        self.assertEqual(data["review"]["units"],rows(OLD))

    def test_recheck(self):
        with TemporaryDirectory() as temp:
            folder=Path(temp)
            publish(dict(review=dict(units=rows(OLD))),folder)
            def conflict(valid,image):
                publish(dict(review=dict(units=rows(OLD)),city="new"),folder)
                return rows(CURRENT)
            with self.assertRaises(ValueError):
                refresh(folder,conflict)
            path=folder/"latest.js"
            self.assertEqual(decode(path.read_bytes(),(HERE/"gallery.html").read_bytes())["city"],"new")
            refresh(folder,lambda valid,image:rows(CURRENT))
            with self.assertRaises(ValueError):
                decode(path.read_bytes().replace(b'"new"',b'"stale"'),(HERE/"gallery.html").read_bytes())
