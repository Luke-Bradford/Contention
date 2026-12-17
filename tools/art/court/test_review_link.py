"""The live site only links the matching private diagnostic, including after a refresh."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import gallery


class BattleLink(TestCase):
    def fixture(self, media):
        names = ['truck.mp4']+[f'{z}-{f}.webp' for z in (40, 150) for f in (1, 22, 42, 58, 75, 120)]
        for name in names:
            (media/name).write_bytes(b'clip')
        files = {name: hashlib.sha256(b'clip').hexdigest() for name in names}
        return ('const media='+json.dumps(files)+';').encode()

    def test_take_needs_both_cameras_all_lighting_and_original_page(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            site = root/'Art'
            site.mkdir()
            def media(group, names):
                base = root/'Court/Organic'/group/'review'
                base.mkdir(parents=True)
                pins = {}
                for name in names:
                    data = (group+name).encode()
                    (base/name).write_bytes(data)
                    pins[name] = hashlib.sha256(data).hexdigest()
                return pins
            new = media('ValeTake',gallery.TAKE_MEDIA)
            old = media('Junction',gallery.JUNCTION_MEDIA)
            prior = {key:old[key] for key in ('40.mp4','150.mp4')}
            control = ('const junctionMedia='+json.dumps(old)+';').encode()
            page = ('const takeMedia='+json.dumps(new)+';\nconst earlierMedia='+json.dumps(prior)+';').encode()
            (site/gallery.JUNCTION).write_bytes(control)
            (site/gallery.TAKE).write_bytes(page)
            def published():
                doc = {'reviews':[gallery.TAKE,gallery.JUNCTION,gallery.TAKE]}
                return gallery.with_battle_review(doc,site)['reviews']
            with patch.object(gallery,'TAKE_SHA256',hashlib.sha256(page).hexdigest()), \
                    patch.object(gallery,'JUNCTION_SHA256',hashlib.sha256(control).hexdigest()):
                self.assertEqual(published(),[gallery.JUNCTION,gallery.TAKE])
                final = media('Aftermath',gallery.AFTER_MEDIA)
                self.assertEqual(len(final),50)
                detail = ('const afterMedia='+json.dumps(final)+';').encode()
                (site/gallery.AFTER).write_bytes(detail)
                with patch.object(gallery,'AFTER_SHA256',hashlib.sha256(detail).hexdigest()):
                    self.assertEqual(published(),[gallery.JUNCTION,gallery.TAKE,gallery.AFTER])
                    latest = media('Shear',gallery.SHEAR_MEDIA)
                    controls = {name:final[name] for name in gallery.SHEAR_CONTROLS}
                    self.assertEqual((len(latest),len(controls)),(18,38))
                    compare = ('const shearMedia='+json.dumps(latest)+';\nconst afterMedia='+json.dumps(controls)+';').encode()
                    (site/gallery.SHEAR).write_bytes(compare)
                    with patch.object(gallery,'SHEAR_SHA256',hashlib.sha256(compare).hexdigest()):
                        self.assertEqual(published(),[gallery.JUNCTION,gallery.TAKE,gallery.AFTER,gallery.SHEAR])
                        films = media('Cooling',gallery.COOLING_MEDIA)
                        self.assertEqual({n for n in films if n.endswith('.mp4')},{'40.mp4','150.mp4'})
                        player = ('const coolingMedia='+json.dumps(films)+';').encode()
                        (site/gallery.COOLING).write_bytes(player)
                        def refresh():
                            gallery.publish({'reviews':[gallery.COOLING]},site)
                            raw = (site/'latest.js').read_bytes()
                            return json.loads(raw[len(b'window.artNow('):-2])['data']['reviews']
                        with patch.object(gallery,'COOLING_SHA256',hashlib.sha256(player).hexdigest()):
                            base = [gallery.JUNCTION,gallery.TAKE,gallery.AFTER]
                            self.assertEqual(refresh(),base+[gallery.SHEAR,gallery.COOLING])
                            stills = media('Cinders',gallery.CINDERS_MEDIA)
                            cold_page = ('const cindersMedia='+json.dumps(stills)+';').encode()
                            (site/gallery.CINDERS).write_bytes(cold_page)
                            with patch.object(gallery,'CINDERS_SHA256',hashlib.sha256(cold_page).hexdigest()):
                                ready = base+[gallery.SHEAR,gallery.COOLING]
                                self.assertEqual(refresh(),ready+[gallery.CINDERS])
                                for clip in sorted(stills):
                                    changed = root/'Court/Organic/Cinders/review'/clip
                                    changed.write_bytes(b'wrong')
                                    with self.assertWarnsRegex(UserWarning,'Skipping unverified review cinders[.]html'):
                                        self.assertEqual(refresh(),ready)
                                    changed.write_bytes(('Cinders'+clip).encode())
                                (site/gallery.COOLING).unlink()
                                with self.assertWarnsRegex(UserWarning,'Skipping cinders[.]html because cooling[.]html is unavailable'):
                                    self.assertEqual(refresh(),ready[:-1])
                                (site/gallery.COOLING).write_bytes(player)
                            (site/gallery.CINDERS).unlink()
                            volley = media('Volley',gallery.VOLLEY_MEDIA)
                            volley_page = ('const volleyMedia='+json.dumps(volley)+';').encode()
                            selected = base+[gallery.SHEAR,gallery.COOLING]
                            (site/gallery.VOLLEY).write_bytes(volley_page)
                            with patch.object(gallery,'VOLLEY_SHA256',hashlib.sha256(volley_page).hexdigest()):
                                self.assertEqual(refresh(),selected+[gallery.VOLLEY])
                                for clip in sorted(volley):
                                    changed = root/'Court/Organic/Volley/review'/clip
                                    changed.write_bytes(b'wrong')
                                    with self.assertWarnsRegex(UserWarning,'Skipping unverified review volley[.]html'):
                                        self.assertEqual(refresh(),selected)
                                    changed.write_bytes(('Volley'+clip).encode())
                                (site/gallery.COOLING).unlink()
                                with self.assertWarnsRegex(UserWarning,'Skipping volley[.]html because cooling[.]html is unavailable'):
                                    self.assertEqual(refresh(),selected[:-1])
                                (site/gallery.COOLING).write_bytes(player)
                            (site/gallery.VOLLEY).unlink()
                            for height in (40,150):
                                name = f'{height}.mp4'
                                path = root/'Court/Organic/Cooling/review'/name
                                path.write_bytes(b'unselected')
                                with self.assertWarnsRegex(UserWarning,'Skipping unverified review cooling[.]html'):
                                    self.assertEqual(refresh(),base+[gallery.SHEAR])
                                path.write_bytes(('Cooling'+name).encode())
                            (site/gallery.SHEAR).unlink()
                            with self.assertWarnsRegex(UserWarning,'Skipping cooling[.]html because shear[.]html is unavailable'):
                                self.assertEqual(refresh(),base)
                            (site/gallery.SHEAR).write_bytes(compare)
                            self.assertEqual(refresh(),base+[gallery.SHEAR,gallery.COOLING])
                        (site/gallery.COOLING).unlink()
                        for folder,names in [('Shear',latest),('Aftermath',controls)]:
                            for name in names:
                                file = root/'Court/Organic'/folder/'review'/name
                                original = file.read_bytes()
                                file.write_bytes(b'changed')
                                self.assertFalse(gallery.shear_ready(compare,site),name)
                                file.write_bytes(original)
                        (site/gallery.AFTER).unlink()
                        with self.assertWarnsRegex(UserWarning,'Skipping shear[.]html because aftermath[.]html is unavailable'):
                            self.assertEqual(published(),[gallery.JUNCTION,gallery.TAKE])
                        (site/gallery.AFTER).write_bytes(detail)
                        (site/gallery.SHEAR).write_bytes(compare+b'!')
                        self.assertEqual(published(),[gallery.JUNCTION,gallery.TAKE,gallery.AFTER])
                    (site/gallery.SHEAR).unlink()
                    for name in gallery.AFTER_MEDIA:
                        file = root/'Court/Organic/Aftermath/review'/name
                        original = file.read_bytes()
                        file.write_bytes(b'changed')
                        self.assertFalse(gallery.after_ready(detail,site),name)
                        file.write_bytes(original)
                    for damaged in (True,False):
                        if damaged:
                            (site/gallery.TAKE).write_bytes(page+b'!')
                        else:
                            (site/gallery.TAKE).unlink()
                        with self.assertWarnsRegex(UserWarning,'Skipping aftermath[.]html because vale[.]html is unavailable'):
                            self.assertEqual(published(),[gallery.JUNCTION])
                    (site/gallery.TAKE).write_bytes(page)
                    (site/gallery.AFTER).write_bytes(detail+b'!')
                    self.assertEqual(published(),[gallery.JUNCTION,gallery.TAKE])
                    (site/gallery.AFTER).unlink()
                    self.assertEqual(published(),[gallery.JUNCTION,gallery.TAKE])
                for name in gallery.TAKE_MEDIA:
                    file = root/'Court/Organic/ValeTake/review'/name
                    original = file.read_bytes()
                    file.write_bytes(b'changed')
                    self.assertFalse(gallery.take_ready(page,site),name)
                    file.write_bytes(original)
                (site/gallery.TAKE).write_bytes(page+b'!')
                self.assertEqual(published(),[gallery.JUNCTION])
                (site/gallery.TAKE).write_bytes(page)
                (site/gallery.JUNCTION).unlink()
                self.assertEqual(published(),[])
                (site/gallery.JUNCTION).write_bytes(control)
                for name in prior:
                    file = root/'Court/Organic/Junction/review'/name
                    original = file.read_bytes()
                    file.write_bytes(b'changed')
                    self.assertFalse(gallery.take_ready(page,site))
                    self.assertEqual(published(),[])
                    file.write_bytes(original)
                (root/'Court/Organic/Junction/review/150.mp4').unlink()
                self.assertFalse(gallery.take_ready(page,site))
                self.assertEqual(published(),[])

    def test_street_material_player_requires_both_controls_and_all_new_views(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            site = root/'Art'
            site.mkdir()
            lines, files = [], []
            for key, group, names in (('gritMedia','Grit',gallery.GRIT_MEDIA),
                                      ('streetMedia','StreetDamage',{'40.mp4','150.mp4'})):
                media = root/'Court/Organic'/group/'review'
                media.mkdir(parents=True)
                pins = {}
                for name in names:
                    raw = (group+name).encode()
                    (media/name).write_bytes(raw)
                    files.append((media/name,raw))
                    pins[name] = hashlib.sha256(raw).hexdigest()
                lines.append('const '+key+'='+json.dumps(pins)+';')
            self.assertEqual(len(files),6)
            html = '\n'.join(lines).encode()
            (site/gallery.GRIT).write_bytes(html)
            doc = {'reviews':[gallery.GRIT,gallery.GRIT]}
            with patch.object(gallery,'GRIT_SHA256',hashlib.sha256(html).hexdigest()):
                self.assertEqual(gallery.with_battle_review(doc,site)['reviews'],[gallery.GRIT])
                for path, raw in files:
                    path.write_bytes(raw+b'?')
                    with self.assertWarnsRegex(UserWarning,'Skipping unverified'):
                        self.assertFalse(gallery.with_battle_review(doc,site)['reviews'])
                    path.unlink()
                    self.assertFalse(gallery.grit_ready(html,site))
                    path.write_bytes(raw)

    def test_roof_review_has_both_movies_and_all_comparison_stills(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            site = root/'Art'
            site.mkdir()
            media = root/'Court/Organic/Slate/review'
            media.mkdir(parents=True)
            pins = {}
            for name in gallery.SLATE_MEDIA:
                raw = name.encode()
                (media/name).write_bytes(raw)
                pins[name] = hashlib.sha256(raw).hexdigest()
            self.assertEqual(len(pins), 9)
            html = ('const slateMedia='+json.dumps(pins)+';').encode()
            for invalid in (b'', b'const slateMedia=invalid;', b'const slateMedia={};'):
                self.assertFalse(gallery.slate_ready(invalid,site))
            # Exercise linked media even on Windows without symlink privileges.
            with patch.object(Path,'is_symlink',lambda p:p==media/'150.mp4'):
                self.assertFalse(gallery.slate_ready(html,site))
            doc = {'reviews':[gallery.SLATE, gallery.SLATE]}
            with patch.object(gallery,'SLATE_SHA256',hashlib.sha256(html).hexdigest()):
                (site/gallery.SLATE).write_bytes(html)
                self.assertEqual(gallery.with_battle_review(doc,site)['reviews'],[gallery.SLATE])
                for name in ('150.mp4','previous40.webp','cold150.webp','cover.webp'):
                    (media/name).unlink()
                    with self.assertWarnsRegex(UserWarning,'Skipping unverified'):
                        self.assertFalse(gallery.with_battle_review(doc,site)['reviews'])
                    (media/name).write_bytes(name.encode())
                (site/gallery.SLATE).write_bytes(html+b' ')
                with self.assertWarnsRegex(UserWarning,'Skipping unverified'):
                    self.assertFalse(gallery.with_battle_review(doc,site)['reviews'])

    def test_smoke_comparison_needs_all_sets_and_falls_back_in_order(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            site = root/'Art'
            site.mkdir()
            def fixture(directory, variable):
                media = root/'Court/Organic'/directory/'review'
                media.mkdir(parents=True)
                pins = {}
                for name in gallery.RUNOFF_MEDIA:
                    raw = (directory+name).encode()
                    (media/name).write_bytes(raw)
                    pins[name] = hashlib.sha256(raw).hexdigest()
                return ('const '+variable+'='+json.dumps(pins)+';').encode(), media
            old, previous = fixture('Runoff','runoffMedia')
            new, revised = fixture('Volume','volumeMedia')
            html = old+b'\n'+new
            smoke, latest = fixture('Drift','driftMedia')
            trio = html+b'\n'+smoke
            (site/gallery.RUNOFF).write_bytes(old)
            (site/gallery.VOLUME).write_bytes(html)
            def announced():
                doc = {'reviews':[gallery.DRIFT,gallery.RUNOFF,gallery.VOLUME,gallery.DRIFT]}
                return gallery.with_battle_review(doc, site)['reviews']
            with patch.object(gallery,'DRIFT_SHA256',hashlib.sha256(trio).hexdigest()), \
                 patch.object(gallery,'VOLUME_SHA256',hashlib.sha256(html).hexdigest()), \
                 patch.object(gallery,'RUNOFF_SHA256',hashlib.sha256(old).hexdigest()):
                self.assertEqual(announced(),[gallery.VOLUME])
                (site/gallery.DRIFT).write_bytes(trio)
                self.assertEqual(announced(),[gallery.DRIFT])
                for directory, expected in [(latest,[gallery.VOLUME]),(revised,[gallery.RUNOFF]),(previous,[])]:
                    for name in gallery.RUNOFF_MEDIA:
                        file = directory/name
                        raw = file.read_bytes()
                        file.write_bytes(b'bad')
                        with self.assertWarns(UserWarning):
                            self.assertEqual(announced(),expected)
                        file.unlink()
                        with self.assertWarns(UserWarning):
                            self.assertEqual(announced(),expected)
                        file.write_bytes(raw)
                self.assertEqual(announced(),[gallery.DRIFT])
                (site/gallery.DRIFT).write_bytes(trio+b' ')
                with self.assertWarns(UserWarning):
                    self.assertEqual(announced(),[gallery.VOLUME])
                (site/gallery.VOLUME).write_bytes(html+b' ')
                with self.assertWarns(UserWarning):
                    self.assertEqual(announced(),[gallery.RUNOFF])

    def test_runoff_release_keeps_only_the_complete_pinned_comparison(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            site = root/'Art'
            site.mkdir()
            media = root/'Court/Organic/Runoff/review'
            media.mkdir(parents=True)
            names = {f'{stage}{height}.mp4' for height in (40, 150)
                     for stage in ('dry', 'spill')} | {'impact.webp'}
            self.assertEqual(gallery.RUNOFF_MEDIA, names)
            pins = {name: hashlib.sha256(name.encode()).hexdigest() for name in names}
            for name in names:
                (media/name).write_bytes(name.encode())
            html = ('const runoffMedia='+json.dumps(pins)+';').encode()
            page = site/gallery.RUNOFF
            original = {'reviews':['other',gallery.RUNOFF,gallery.RUNOFF]}
            def published():
                return gallery.with_battle_review(original,site)['reviews']
            with patch.object(gallery,'RUNOFF_SHA256',hashlib.sha256(html).hexdigest()):
                self.assertEqual(published(),['other'])
                page.write_bytes(html)
                self.assertEqual(published(),['other',gallery.RUNOFF])
                for name in names:
                    (media/name).write_bytes(b'not the selected clip')
                    with self.assertWarns(UserWarning):
                        self.assertEqual(published(),['other'])
                    (media/name).write_bytes(name.encode())
                (media/'dry150.mp4').unlink()
                with self.assertWarns(UserWarning):
                    self.assertEqual(published(),['other'])
                (media/'dry150.mp4').write_bytes(b'dry150.mp4')
                self.assertEqual(published(),['other',gallery.RUNOFF])
                page.write_bytes(html+b' ')
                with self.assertWarns(UserWarning):
                    self.assertEqual(published(),['other'])

    def test_wreck_release_keeps_only_the_complete_pinned_comparison(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            site = root/'Art'
            site.mkdir()
            media = root/'Court/Organic/WreckFire/review'
            media.mkdir(parents=True)
            names = {f'{sky}{height}_{stage}.mp4' for sky in ('day', 'dusk') for height in (40, 150)
                     for stage in ('old', 'new')} | {'impact.webp'}
            self.assertEqual(gallery.WRECK_MEDIA, names)
            pins = {name: hashlib.sha256(name.encode()).hexdigest() for name in names}
            for name in names:
                (media/name).write_bytes(name.encode())
            html = ('const wreckMedia='+json.dumps(pins)+';').encode()
            page = site/gallery.WRECK
            original = {'reviews':['other',gallery.WRECK,gallery.WRECK]}
            def published():
                return gallery.with_battle_review(original,site)['reviews']
            with patch.object(gallery,'WRECK_SHA256',hashlib.sha256(html).hexdigest()):
                self.assertEqual(published(),['other'])
                page.write_bytes(html)
                self.assertEqual(published(),['other',gallery.WRECK])
                for name in names:
                    (media/name).write_bytes(b'not the selected clip')
                    with self.assertWarns(UserWarning):
                        self.assertEqual(published(),['other'])
                    (media/name).write_bytes(name.encode())
                page.write_bytes(html+b' ')
                with self.assertWarns(UserWarning):
                    self.assertEqual(published(),['other'])

    def test_outcomes_require_the_complete_pair_of_films_and_full_exchange(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            site = root/'Art'
            site.mkdir()
            media = root/'Court/Organic/Mobility/review'
            media.mkdir(parents=True)
            pins = {}
            for name in gallery.MOBILITY_MEDIA:
                (media/name).write_bytes(name.encode())
                pins[name] = hashlib.sha256(name.encode()).hexdigest()
            html = ('const mobilityMedia='+json.dumps(pins)+';').encode()
            (site/gallery.MOBILITY).write_bytes(html)
            original = {'reviews':['other', gallery.MOBILITY, gallery.JUNCTION, gallery.MOBILITY]}
            def published():
                return gallery.with_battle_review(original,site)['reviews']
            with patch.object(gallery,'MOBILITY_SHA256',hashlib.sha256(html).hexdigest()), \
                    patch.object(gallery,'JUNCTION_SHA256',hashlib.sha256(b'film').hexdigest()), \
                    patch.object(gallery,'junction_ready',return_value=True):
                self.assertEqual(published(),['other'])
                (site/gallery.JUNCTION).write_bytes(b'film')
                self.assertEqual(published(),['other',gallery.JUNCTION,gallery.MOBILITY])
                for name in pins:
                    (media/name).unlink()
                    with self.assertWarns(UserWarning):
                        self.assertEqual(published(),['other',gallery.JUNCTION])
                    (media/name).write_bytes(name.encode())
                (media/'roll150.mp4').write_bytes(b'wrong')
                with self.assertWarns(UserWarning):
                    self.assertEqual(published(),['other',gallery.JUNCTION])

    def test_junction_is_independent_and_requires_both_cameras_and_skies(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            site = root/'Art'
            site.mkdir()
            media = root/'Court/Organic/Junction/review'
            media.mkdir(parents=True)
            pins = {}
            for name in gallery.JUNCTION_MEDIA:
                raw = name.encode()
                (media/name).write_bytes(raw)
                pins[name] = hashlib.sha256(raw).hexdigest()
            html = ('const junctionMedia='+json.dumps(pins)+';').encode()
            page = site/gallery.JUNCTION
            page.write_bytes(html)
            original = {'reviews':['other', gallery.JUNCTION, gallery.JUNCTION]}
            def published():
                return gallery.with_battle_review(original, site)['reviews']
            with patch.object(gallery,'JUNCTION_SHA256',hashlib.sha256(html).hexdigest()):
                self.assertEqual(published(), ['other',gallery.JUNCTION])
                for key in ['40.mp4','150.mp4','sun40-fire.webp','cloud150-later.webp']:
                    (media/key).write_bytes(b'old')
                    with self.assertWarns(UserWarning):
                        self.assertEqual(published(), ['other'])
                    (media/key).write_bytes(key.encode())
                page.write_bytes(b'old')
                with self.assertWarns(UserWarning):
                    self.assertEqual(published(), ['other'])
            self.assertEqual(len(original['reviews']), 3)

    def test_exchange_requires_all_views_and_detail_link(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            site = root/'Art'
            site.mkdir()
            films = root/'Court/Organic/Exchange/review'
            films.mkdir(parents=True)
            names = {f'{take}{h}.mp4' for take in ('moving', 'stopped') for h in (40, 150)}
            media = {name: hashlib.sha256(name.encode()).hexdigest() for name in names}
            page = ('const exchangeMedia='+json.dumps(media)+';').encode()
            (site/gallery.EXCHANGE).write_bytes(page)
            cold = root/'Court/Organic/Bodywork/review'
            hot = root/'Court/Organic/CabFire/review'
            cold.mkdir(parents=True)
            hot.mkdir(parents=True)
            detail = self.fixture(cold)
            assets = [f'{v}.{ext}' for v in ('40', '150', 'close') for ext in ('mp4', 'webp')]
            for name in assets:
                (hot/name).write_bytes(name.encode())
            pins = {name: hashlib.sha256(name.encode()).hexdigest() for name in assets}
            detail += b'\nconst fireMedia='+json.dumps(pins).encode()+b';'
            prior = {'reviews': [gallery.CAB]}
            new = {'reviews': [gallery.CAB, gallery.EXCHANGE]}
            with (patch.object(gallery, 'EXCHANGE_SHA256', hashlib.sha256(page).hexdigest()),
                  patch.object(gallery, 'CAB_SHA256', hashlib.sha256(detail).hexdigest())):
                (site/gallery.CAB).write_bytes(detail)
                self.assertEqual(gallery.with_battle_review(new, site), prior)
                for name in names:
                    (films/name).write_bytes(name.encode())
                self.assertEqual(gallery.with_battle_review(prior, site), new)
                self.assertEqual(gallery.with_battle_review(new, site), new)
                for name in names:
                    (films/name).write_bytes(b'old')
                    self.assertEqual(gallery.with_battle_review(new, site), prior)
                    (films/name).write_bytes(name.encode())
                heavy = root/'Court/Organic/Armour/review'
                heavy.mkdir(parents=True)
                armour = {}
                for name in ('armour40.mp4', 'armour150.mp4', 'armourdetail.mp4'):
                    (heavy/name).write_bytes(name.encode())
                    armour[name] = hashlib.sha256(name.encode()).hexdigest()
                combined = page+b'\nconst armourMedia='+json.dumps(armour).encode()+b';'
                (site/gallery.VEHICLES).write_bytes(combined)
                # Keep every media file available. Neither manifest alone qualifies.
                trucks_only, armour_only = combined.split(b'\n', 1)
                self.assertTrue(gallery.vehicles_ready(combined, site))
                self.assertFalse(gallery.vehicles_ready(armour_only, site))
                self.assertFalse(gallery.vehicles_ready(trucks_only, site))
                full = {'reviews': [gallery.CAB, gallery.EXCHANGE, gallery.VEHICLES]}
                with patch.object(gallery, 'VEHICLES_SHA256', hashlib.sha256(combined).hexdigest()):
                    self.assertEqual(gallery.with_battle_review(new, site), full)
                    for path in [heavy/name for name in armour]+[site/gallery.VEHICLES]:
                        original = path.read_bytes()
                        path.write_bytes(b'old')
                        self.assertEqual(gallery.with_battle_review(full, site), new)
                        path.write_bytes(original)
                    (films/'moving40.mp4').unlink()
                    self.assertEqual(gallery.with_battle_review(full, site), prior)
                    (films/'moving40.mp4').write_bytes(b'moving40.mp4')
                    (site/gallery.CAB).unlink()
                    with self.assertWarnsRegex(UserWarning, 'cab detail is unavailable'):
                        self.assertEqual(gallery.with_battle_review(full, site), {'reviews': []})
                    (site/gallery.CAB).write_bytes(detail)
                (site/gallery.VEHICLES).unlink()
                for path in (hot/'40.mp4', cold/'truck.mp4', site/gallery.CAB):
                    original = path.read_bytes()
                    path.unlink()
                    with self.assertWarnsRegex(UserWarning, 'cab detail is unavailable'):
                        self.assertEqual(gallery.with_battle_review(new, site), {'reviews': []})
                    path.write_bytes(original)

    def test_street_requires_both_films_and_leaves_other_links_alone(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            site = root/'Art'
            site.mkdir()
            films = root/'Court/Organic/StreetDamage/review'
            films.mkdir(parents=True)
            media = {name: hashlib.sha256(name.encode()).hexdigest() for name in ('40.mp4', '150.mp4')}
            page = ('const streetMedia='+json.dumps(media)+';').encode()
            (site/gallery.STREET).write_bytes(page)
            keep = {'reviews': ['effects']}
            linked = {'reviews': ['effects', gallery.STREET]}
            with patch.object(gallery, 'STREET_SHA256', hashlib.sha256(page).hexdigest()):
                self.assertEqual(gallery.with_battle_review(linked, site), keep)
                for name in media:
                    (films/name).write_bytes(name.encode())
                self.assertEqual(gallery.with_battle_review(keep, site), linked)
                self.assertEqual(gallery.with_battle_review(linked, site), linked)
                for name in media:
                    (films/name).write_bytes(b'wrong version')
                    self.assertEqual(gallery.with_battle_review(linked, site), keep)
                    (films/name).write_bytes(name.encode())
                (site/gallery.STREET).write_bytes(page+b' ')
                self.assertEqual(gallery.with_battle_review(linked, site), keep)

    def test_house_requires_both_chapters_and_all_burnt_views(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            site = root/'Art'
            site.mkdir()
            def fixture(group, variable, names):
                media = root/'Court/Organic'/group/'review'
                media.mkdir(parents=True)
                pins = {}
                for name in names:
                    data = (group+name).encode()
                    (media/name).write_bytes(data)
                    pins[name] = hashlib.sha256(data).hexdigest()
                return ('const '+variable+'='+json.dumps(pins)+';').encode()
            street = fixture('StreetDamage', 'streetMedia', ('40.mp4', '150.mp4'))
            fire = fixture('HouseFire', 'houseMedia',
                [f'{k}.{ext}' for k in ('40', '150', 'close') for ext in ('mp4', 'webp')])
            house = street+b'\n'+fire
            (site/gallery.STREET).write_bytes(street)
            (site/gallery.HOUSE).write_bytes(house)
            old = {'reviews': ['effects', gallery.STREET]}
            current = {'reviews': ['effects', gallery.HOUSE]}
            with patch.multiple(gallery, STREET_SHA256=hashlib.sha256(street).hexdigest(),
                                HOUSE_SHA256=hashlib.sha256(house).hexdigest()):
                self.assertEqual(gallery.with_battle_review(old, site), current)
                self.assertEqual(gallery.with_battle_review(current, site), current)
                for half in (fire, street):
                    with self.subTest(half=half[:20]), patch.object(
                            gallery, 'HOUSE_SHA256', hashlib.sha256(half).hexdigest()):
                        (site/gallery.HOUSE).write_bytes(half)
                        self.assertFalse(gallery.house_ready(half, site))
                        self.assertEqual(gallery.with_battle_review(current, site), old)
                (site/gallery.HOUSE).write_bytes(house)
                for item in (root/'Court/Organic/HouseFire/review').iterdir():
                    saved = item.read_bytes()
                    item.write_bytes(b'wrong version')
                    self.assertEqual(gallery.with_battle_review(current, site), old)
                    item.write_bytes(saved)
                (site/gallery.HOUSE).write_bytes(house+b' ')
                self.assertEqual(gallery.with_battle_review(current, site), old)
                (site/gallery.HOUSE).write_bytes(house)
                (root/'Court/Organic/StreetDamage/review/40.mp4').unlink()
                self.assertEqual(gallery.with_battle_review(current, site), {'reviews': ['effects']})

    def test_prefer_complete_cab_and_fall_back_to_bodywork(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            site = root/'Art'
            site.mkdir()
            cold = root/'Court/Organic/Bodywork/review'
            hot = root/'Court/Organic/CabFire/review'
            cold.mkdir(parents=True)
            hot.mkdir(parents=True)
            original = self.fixture(cold)
            (site/gallery.BODYWORK).write_bytes(original)
            names = [f'{v}.{ext}' for v in ('40', '150', 'close') for ext in ('mp4', 'webp')]
            for name in names:
                (hot/name).write_bytes(name.encode())
            pins = {name: hashlib.sha256(name.encode()).hexdigest() for name in names}
            page = original+b'\nconst fireMedia='+json.dumps(pins).encode()+b';'
            self.assertFalse(gallery.cab_ready(page.split(b'\n', 1)[1], site))
            self.assertFalse(gallery.cab_ready(original, site))
            (site/gallery.CAB).write_bytes(page)
            doc = {'reviews': ['effects', gallery.BODYWORK, gallery.CAB]}
            with (patch.object(gallery, 'CAB_SHA256', hashlib.sha256(page).hexdigest()),
                  patch.object(gallery, 'BODYWORK_SHA256', hashlib.sha256(original).hexdigest())):
                gallery.publish(doc, site)
                data = json.loads((site/'latest.js').read_bytes()[len(b'window.artNow('):-2])['data']
                self.assertEqual(data['reviews'], ['effects', gallery.CAB])
                self.assertEqual(gallery.with_battle_review(data, site), data)
                for name in names:
                    (hot/name).unlink()
                    with self.assertWarnsRegex(UserWarning, 'unverified'):
                        self.assertEqual(gallery.with_battle_review(data, site)['reviews'],
                                         ['effects', gallery.BODYWORK])
                    (hot/name).write_bytes(name.encode())
                (hot/'close.mp4').write_bytes(b'wrong')
                with self.assertWarnsRegex(UserWarning, 'unverified'):
                    self.assertEqual(gallery.with_battle_review(data, site)['reviews'],
                                     ['effects', gallery.BODYWORK])
                (hot/'close.mp4').write_bytes(b'close.mp4')
                (cold/'truck.mp4').unlink()
                with self.assertWarnsRegex(UserWarning, 'unverified'):
                    self.assertEqual(gallery.with_battle_review(data, site)['reviews'], ['effects'])

    def test_invalid_media(self):
        with TemporaryDirectory() as folder:
            site = Path(folder).resolve()
            for value in (b'{bad}', b'[]', b'null', b'{}', b'{"../escape":"a"}'):
                raw = b'const media='+value+b';'
                (site/gallery.BODYWORK).write_bytes(raw)
                with patch.object(gallery, 'BODYWORK_SHA256', hashlib.sha256(raw).hexdigest()):
                    with self.assertWarnsRegex(UserWarning, 'unverified'):
                        self.assertEqual(gallery.with_battle_review({}, site), {})

    def test_media_file_and_middle_links(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            site = root/'Art'
            site.mkdir()
            actual = root/'Court/Organic/Bodywork/review'
            actual.mkdir(parents=True)
            raw = self.fixture(actual)
            link = actual/'truck.mp4'
            link.rename(root/'original.mp4')
            try:
                link.symlink_to(root/'original.mp4')
                (root/'alias').symlink_to(root/'Court', target_is_directory=True)
            except (NotImplementedError, OSError) as exc:
                self.skipTest(str(exc))
            self.assertFalse(gallery.bodywork_ready(raw, site))
            self.assertTrue(gallery.linked(root/'alias/Organic/Bodywork/review'))
            link.unlink()
            (root/'original.mp4').rename(link)
            self.assertTrue(gallery.bodywork_ready(raw, site))
            (root/'Court/Organic/Bodywork').rename(root/'actual')
            (root/'Court/Organic/Bodywork').symlink_to(root/'actual', target_is_directory=True)
            self.assertFalse(gallery.bodywork_ready(raw, site))

    def test_missing_media_removes_bodywork_only(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            site = root/'Art'
            site.mkdir()
            media = root/'Court/Organic/Bodywork/review'
            media.mkdir(parents=True)
            raw = self.fixture(media)
            (site/gallery.BODYWORK).write_bytes(raw)
            with patch.object(gallery, 'BODYWORK_SHA256', hashlib.sha256(raw).hexdigest()):
                doc = {'reviews': ['effects']}
                result = gallery.with_battle_review(doc, site)
                self.assertEqual(result['reviews'], ['effects', gallery.BODYWORK])
                (site/'sub').mkdir()
                self.assertEqual(gallery.with_battle_review(result, site/'sub'/'..'), result)
                (media/'truck.mp4').write_bytes(b'wrong')
                with self.assertWarnsRegex(UserWarning, 'unverified'):
                    self.assertEqual(gallery.with_battle_review(result, site), doc)
                (media/'truck.mp4').unlink()
                with self.assertWarnsRegex(UserWarning, 'unverified'):
                    self.assertEqual(gallery.with_battle_review(result, site), doc)

    def test_link_and_linked_folder(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            site = root/'real'
            site.mkdir()
            source = root/'diagnostic'
            source.write_bytes(b'review')
            link = site/gallery.BATTLE
            alias = root/'alias'
            try:
                link.symlink_to(source)
                alias.symlink_to(site, target_is_directory=True)
            except (NotImplementedError, OSError) as exc:
                self.skipTest(str(exc))
            with patch.object(gallery, 'BATTLE_SHA256', hashlib.sha256(source.read_bytes()).hexdigest()):
                with self.assertWarnsRegex(UserWarning, 'linked'):
                    self.assertEqual(gallery.with_battle_review({}, site), {})
                link.unlink()
                link.write_bytes(source.read_bytes())
                with self.assertWarnsRegex(UserWarning, 'linked'):
                    self.assertEqual(gallery.with_battle_review({}, alias), {})

    def test_absent_verified_duplicate_changed_and_removed(self):
        with TemporaryDirectory() as folder:
            site = Path(folder).resolve()
            page = site/gallery.BATTLE
            doc = {'reviews': ['effects']}
            self.assertEqual(gallery.with_battle_review(doc, site), doc)
            page.write_bytes(b'review')
            with patch.object(gallery, 'BATTLE_SHA256', hashlib.sha256(page.read_bytes()).hexdigest()):
                linked = gallery.with_battle_review(doc, site)
                self.assertEqual(linked['reviews'], ['effects', page.name])
                self.assertEqual(gallery.with_battle_review(linked, site), linked)
                (site/'sub').mkdir()
                self.assertEqual(gallery.with_battle_review(doc, site/'sub'/'..'), linked)
                page.write_bytes(b'incomplete')
                with self.assertWarnsRegex(UserWarning, 'unverified'):
                    gallery.publish(linked, site)
                raw = (site/'latest.js').read_bytes()
                self.assertEqual(json.loads(raw[len(b'window.artNow('):-2])['data'], doc)
                with patch.object(Path, 'is_symlink', return_value=True):
                    with self.assertWarnsRegex(UserWarning, 'linked'):
                        self.assertEqual(gallery.with_battle_review(linked, site), doc)
                page.unlink()
                self.assertEqual(gallery.with_battle_review(linked, site), doc)
            self.assertEqual(doc, {'reviews': ['effects']})
