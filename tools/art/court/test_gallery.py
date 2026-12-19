"""Check that a partial export never displaces the last valid review."""
import base64
import hashlib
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
            '../Court/Combat/Kills/index.html',
            'roof.html', 'grit.html', 'mobility.html', 'junction.html',
            'vale.html', 'wreck-fire.html', gallery.SNAPSHOT, 'index.html?battle',
            "${shear?'shear':'aftermath'}.html",
            "${drift?'drift.html':volume?'volume.html':'runoff.html'}"})
        self.assertNotRegex(html, r'https?://|history\.json')
        self.assertNotIn("_blank",html)

    def test_retire_replaced_game_views_on_refresh(self):
        old = ['battle-ab2415083c88e1db.png', 'battle-df88fac6e3106050.png', 'playback/ClimbSide2.mp4',
               'battle-e879ba572a560fa9.png', 'playback/Crossing40.mp4', 'playback/Crossing150.mp4',
               'battle-ff966945e54d417f.png', 'playback/Pace40.mp4', 'playback/Pace150.mp4',
               'playback/After.mp4', 'playback/Clear.mp4', 'battle-01fcbb27ebfe42e0.png', 'battle-df9e78b4b50ba738.png',
               'playback/Gap40.mp4', 'playback/Gap150.mp4',
               'battle-5fa6bb71db624e38.png', 'playback/Brush40.mp4', 'playback/Cross40.mp4',
               'playback/Rush40.mp4', 'playback/Rush150.mp4',
               'battle-fadc3db72f7fa1eb.png', 'playback/Teams40.mp4',
               'battle-b00b2099aa2d8ca0.png', 'battle-74ae15f58bd66d2f.png', 'playback/04_bounding.mp4',
               'battle-f6922c33d7ef0a41.png', 'playback/04_hedge.mp4', 'battle-f1fa9218d6bd6e59.png']
        missing = [gallery.SNAPSHOT, *(path for path, _ in gallery.PLAYBACK)]
        doc = {'reviews': ['local.html', *old, *missing]}
        self.assertEqual(gallery.with_battle_review(doc, self.site)['reviews'], ['local.html'])
        (self.site/'playback').mkdir()
        for path in missing:
            (self.site/path).write_bytes(b'truncated')
        with self.assertWarnsRegex(UserWarning, 'Skipping unverified review'):
            self.assertEqual(gallery.with_battle_review(doc, self.site)['reviews'], ['local.html'])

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

    def test_decode_published_document(self):
        document = {"items": [{"name": "Village"}], "featured": ["village"]}
        gallery.publish(document, self.site)
        template = (gallery.HERE / "gallery.html").read_bytes()
        self.assertEqual(gallery.decode((self.site / "latest.js").read_bytes(), template), document)

    def test_decode_rejects_unpaired_or_modified_data(self):
        gallery.publish({"name": "Village"}, self.site)
        template = (gallery.HERE / "gallery.html").read_bytes()
        raw = (self.site / "latest.js").read_bytes()
        for content, viewer in ((raw[:-2], template), (raw, template + b" "),
                                (raw.replace(b"Village", b"Wrong"), template)):
            with self.subTest(content=content[:15], viewer_size=len(viewer)):
                with self.assertRaises(ValueError):
                    gallery.decode(content, viewer)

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

    def test_cooling_requires_both_films_and_four_matching_stills(self):
        site = self.root/'Art'
        media = self.root/'Court/Organic/Cooling/review'
        site.mkdir()
        media.mkdir(parents=True)
        pins = {}
        for name in gallery.COOLING_MEDIA:
            raw = name.encode()
            pins[name] = hashlib.sha256(raw).hexdigest()
            (media/name).write_bytes(raw)
        self.assertEqual(len(pins), 6)
        source = ('const coolingMedia='+json.dumps(pins)+';').encode()
        self.assertTrue(gallery.cooling_ready(source, site))
        (media/'150_cold.webp').write_bytes(b'stale')
        self.assertFalse(gallery.cooling_ready(source, site))
        (media/'150_cold.webp').write_bytes(b'150_cold.webp')
        (media/'40.mp4').unlink()
        self.assertFalse(gallery.cooling_ready(source, site))

    def test_resolution_check(self):
        self.assertEqual(gallery.valid(self.png),[1,1])
        with self.assertRaises(ValueError):
            gallery.valid(self.png,(1920,1080))
