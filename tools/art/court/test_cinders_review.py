"""The public record fixes the player, the views and the complete private media set."""

import json
from hashlib import sha256
import unittest

import numpy as np

import cinders_review as review


class WreckReview(unittest.TestCase):
    def test_player_and_pages(self):
        pins = json.loads((review.HERE / "cinders_review.json").read_bytes())
        content = review.page(pins["media"])
        self.assertEqual(len(pins["media"]), 12)
        self.assertEqual(sha256(content).hexdigest(), pins["html"])
        self.assertIn(b"Watch the truck fire", content)
        self.assertIn(b"Back to Latest", content)
        pins["media"].pop("street_film150.webp")
        with self.assertRaises(ValueError):
            review.page(pins["media"])

    def test_cab_camera(self):
        h = 150
        aim = np.array([504.25, 564.1, 11.897])
        rot = np.array([np.cos(0.36), np.sin(0.36), 0])
        right = np.array([-np.sin(0.36), np.cos(0.36), 0])
        eye = aim + review.BACK[h] * rot + [0, 0, h]
        back = (eye - aim) / np.linalg.norm(eye - aim)
        m = np.eye(4)
        m[:3, :] = np.column_stack((right, np.cross(back, right), back, eye))
        rec = dict(
            height=h,
            lens=review.LENS,
            loose={"Break door": [], "Break arch": [], "Break mirror": []},
            matrix=m,
        )
        np.testing.assert_array_equal(review.camera(rec, h, "side"), [640, 360])
        with self.assertRaises(ValueError):
            review.camera(rec, h, "street")
        m[2, 3] += 0.1
        with self.assertRaises(ValueError):
            review.camera(rec, h, "side")

    def test_changed_truck_and_fixed_background(self):
        mask = np.zeros((720, 1280), bool)
        mask[346:367, 613:654] = True
        grey = mask.astype(float) * 15
        self.assertEqual(review.local(mask, grey, 640, 360, 150), 21 * 41)
        with self.assertRaises(ValueError):
            review.local(mask, grey * 0.05, 640, 360, 150)
        mask[5, 15] = True
        with self.assertRaises(ValueError):
            review.local(mask, grey, 640, 360, 150)
