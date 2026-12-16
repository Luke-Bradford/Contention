"""Check that a partial export never displaces the last valid review."""
import base64
import json
import re
import tempfile
import unittest
from pathlib import Path

import gallery


class TestGallery(unittest.TestCase):
    def setUp(self):
        gallery.SAVED.mkdir(parents=True,exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=gallery.SAVED)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.png = self.root/"fixture.png"
        self.png.write_bytes(base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII="))
        self.site = self.root/"gallery"
        self.site.mkdir()

    def test_keep_house_and_shed_variations_together(self):
        names=["Three tractors","Farm tractor","Tractor details","Tractor at height",
               "Yard trailers","Wheels and cargo","Trailers at height",
               "Back gardens","Behind the shop","Nine houses","Cottages and houses",
               "Three barns","Barn roof","Barn timber","Farm wall","Farmyard","Wheel tracks","Spare wheels","Garden sheds","Tool stores","Fences","Roof details"]
        rows=[{"name":names[i]} for i in (6,5,1,7,3,0,4,2,9,8,10,12,11,15,13,14,17,16,18,19,20,21)]
        self.assertEqual(names,[r["name"] for r in gallery.village_order(rows)])
        self.assertEqual(names,[r["name"] for r in gallery.village_order(rows)])
        other=[{"name":"Fences"},{"name":"Tool stores"}]
        self.assertEqual([r["name"] for r in gallery.village_order(other)],["Fences","Tool stores"])

    def test_publish_replaces_data_in_place(self):
        def publish(name):
            gallery.publish({"review":{"city":[{"name":name}]}},self.site)
            return (self.site/"latest.js").read_bytes()
        first=publish("Archived facade")
        self.assertEqual(publish("Archived facade"),first)
        current=publish("New street")
        self.assertNotIn(b"Archived",current)
        self.assertIn(b"New street",current)
        self.assertEqual([p.name for p in self.site.glob("*.html")],["index.html"])
        self.assertFalse((self.site/"history.json").exists())
        doc=json.loads(current[len("window.artNow("):-2])
        html=(self.site/"index.html").read_text(encoding="utf8")
        self.assertIn(doc["template"],html)
        # The model gallery also links the current offline review players.
        self.assertEqual(set(re.findall(r'<a\b[^>]*\bhref="([^"]+)"', html)), {
            '../Court/Organic/MillLane/index.html', '../Court/Combat/Followup/index.html',
            '../Court/Combat/Kills/index.html'})
        self.assertNotRegex(html, r'https?://|history\.json')
        self.assertNotIn("_blank",html)

    @unittest.skipUnless(gallery.shutil.which("node"),"JavaScript parser unavailable")
    def test_script_error_preserves_both_files(self):
        from unittest.mock import patch
        gallery.publish({"name":"current"},self.site)
        original={p:p.read_bytes() for p in (self.site/"index.html",self.site/"latest.js")}
        (self.root/"gallery.html").write_text("<script>const target=0; const target=1;</script>")
        with patch.object(gallery,"HERE",self.root):
            with self.assertRaisesRegex(ValueError,"failed to parse"):
                gallery.publish({"name":"broken"},self.site)
        for path,contents in original.items():
            self.assertEqual(path.read_bytes(),contents)

    def test_bad_image_does_not_replace_review(self):
        from showcase import write_site
        file=self.site/"latest.js"
        file.write_bytes(b"current")
        broken=self.root/"Avenue.png"
        broken.write_bytes(b"partial png")
        row=('Places','avenue','Avenue','City','',broken,None)
        with self.assertRaises(OSError):
            write_site([row],self.site,['avenue'])
        self.assertEqual(file.read_bytes(),b"current")

    def test_windows_require_two_local_changes(self):
        import numpy as np
        original=np.zeros((1080,1920,3),np.uint8)
        after=original.copy()
        after[560:705,511:630]=100
        with self.assertRaises(ValueError):
            gallery.check_windows(original,after)
        after[285:416,1266:1383]=100
        left,right,outside=gallery.check_windows(original,after)
        self.assertGreater(min(left,right),.5)
        self.assertEqual(outside,0)
        after[:200]=100
        with self.assertRaises(ValueError):
            gallery.check_windows(original,after)

    def test_unfinished_street_preserves_current_page(self):
        from showcase import vale_selection
        latest=self.site/"latest.js"
        latest.write_bytes(b"keep")
        root=self.root/"Organic"/"MillLane"
        root.mkdir(parents=True)
        (root/"index.html").write_text("No frames yet")
        with self.assertRaises(FileNotFoundError):
            list(vale_selection(self.root))
        self.assertEqual(latest.read_bytes(),b"keep")

    def test_resolution_check(self):
        self.assertEqual(gallery.valid(self.png),[1,1])
        with self.assertRaises(ValueError):
            gallery.valid(self.png,(1920,1080))
