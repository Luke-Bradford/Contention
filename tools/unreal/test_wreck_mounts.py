import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wreck_mounts  # noqa: E402  (this folder)


def body(unit, at):
    return {"state": "turret_off", "unit": unit, "separation_m": at}


def turret(unit, at):
    return {"state": "detached", "unit": unit, "mount_m": at}


class WreckMountsTest(unittest.TestCase):
    def test_pair_becomes_unreal_cm(self):
        recs = {"SM_adc_mbt_turret_off.json": body("adc_mbt", [0.001, -1.3315, 2.0517]),
                "SM_adc_mbt_detached.json": turret("adc_mbt", [0.001, -1.3315, 2.0517]),
                "SM_adc_mbt_burnt.json": {"state": "burnt", "unit": "adc_mbt"}}
        self.assertEqual(wreck_mounts.mounts(recs), {"adc_mbt": (0.1, 133.15, 205.17)})

    def test_body_without_turret_is_skipped(self):
        self.assertEqual(wreck_mounts.mounts({"SM_x_turret_off.json": body("x", [0, 0, 1])}), {})

    def test_disagreeing_mounts_fail(self):
        recs = {"SM_x_turret_off.json": body("x", [0, 0, 1]), "SM_x_detached.json": turret("x", [0, 0.5, 1])}
        with self.assertRaises(ValueError):
            wreck_mounts.mounts(recs)

    def test_bad_values_fail(self):
        for bad in (None, [0, 0], [0, float("nan"), 1], [0, True, 1], "1,2,3"):
            recs = {"SM_x_turret_off.json": body("x", bad), "SM_x_detached.json": turret("x", [0, 0, 1])}
            with self.assertRaises(ValueError):
                wreck_mounts.mounts(recs)

    def test_bad_unit_id_fails(self):
        with self.assertRaises(ValueError):
            wreck_mounts.mounts({"SM_x_turret_off.json": body('x"); evil(', [0, 0, 1])})

    def test_render_is_sorted_cpp(self):
        text = wreck_mounts.render({"b": (1, 2, 3), "a": (-1.5, 0, 2)})
        rows = [line for line in text.splitlines() if line.startswith("{")]
        self.assertEqual(rows, ['{TEXT("a"), FVector(-1.50, 0.00, 2.00)},', '{TEXT("b"), FVector(1.00, 2.00, 3.00)},'])


if __name__ == "__main__":
    unittest.main()
