"""Run in normal Python. Check the proposed variant independently of the live slice."""
import unittest,csv,json
import jsonschema
from vale_plan import DATA,ID,MAIN,WEST,MILL,WATER,RIDGES,build,checks,height,read,pairs
from vale_gallery import profile,check_draws
from vale_views import VIEWS,ORDER,match

class Vale(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m,cls.d,cls.s,cls.art=build()
        cls.foot={r['class']:float(r['mult_foot']) for r in csv.DictReader((DATA/'terrain.csv').read_text().splitlines())}

    def test_data(self):
        for key,obj in [('map',self.m),('scenario',self.s),('dressing',self.d)]:
            jsonschema.validate(json.loads(json.dumps(obj)),read(DATA/'schema'/(key+'.schema.json')))
        self.assertEqual(checks.map_errors(self.m,ID),[])
        self.assertEqual(checks.dressing_errors(self.d,ID,self.m,self.foot),[])
        self.assertEqual(checks.tree_map_errors(self.m,ID,self.d),[])
        self.assertEqual(checks.garrison_map_errors(self.m,ID,read(DATA/'combat_rules.json')['garrison'],self.foot),[])
        self.assertEqual(checks.construction_map_errors(self.m,ID,read(DATA/'constructions.json')),[])
        self.assertEqual(checks.construction_dressing_errors(self.d,ID,read(DATA/'constructions.json')),[])
        teams={r['id'] for r in read(DATA/'factions.json')['factions']}
        units={r['id']:r['faction'] for r in csv.DictReader((DATA/'units.csv').read_text().splitlines())}
        self.assertEqual(checks.scenario_errors(self.s,'valley',ID,self.m,teams,units),[])
        self.assertEqual(checks.props_map_errors(self.m,ID,read(DATA/'props.json')),[])
        self.assertEqual(checks.props_asset_errors(self.m,ID,self.d),[])
        cells=list(checks.feature_cells(self.m,checks.terrain_lookup(self.m)))
        self.assertEqual(checks.spawn_feature_errors(self.s,'valley',ID,cells),[])

    def test_building_survey(self):
        src=DATA/'maps/greybox_01'
        shapes={f['id']:f for f in read(src/'map.json')['features'] if f['type']=='building'}
        plans={p['id']:p for p in read(src/'dressing.json')['buildings']}
        models=self.art['models']
        self.assertEqual(len(models),45)
        self.assertEqual({p['source'] for p in models.values()},set(shapes))
        self.assertEqual(models['church']['source'],'village_church')
        for f,p in zip((f for f in self.m['features'] if f['type']=='building'),self.d['buildings'],strict=True):
            self.assertEqual(f['id'],p['id'])
            row=models[f['id']]
            source=row['source']
            dx,dy=row['offset']
            self.assertEqual((dx%2,dy%2),(0,0))
            def translate(points):return [[x+dx,y+dy] for x,y in points]
            self.assertEqual(f['polygon'],translate(shapes[source]['polygon']))
            expected=plans[source]
            self.assertEqual(p['parts'],[dict(a,polygon=translate(a['polygon'])) for a in expected['parts']])
            self.assertEqual(p['entrances'],[dict(a,cell=[a['cell'][0]+dx//2,a['cell'][1]+dy//2])
                                             for a in expected['entrances']])

    def test_refuse_substitute(self):
        line='Map view: building church (church, 3 floors, state 0): '
        check_draws(line+'run-20 model',['church'])
        with self.assertRaises(ValueError):
            check_draws(line+'40 windows, 4 entrances',['church'])

    def test_two_starts(self):
        self.assertNotIn('victory',self.s)
        self.assertEqual({f['player'] for f in self.s['forces']},{0,1})
        terrain=checks.terrain_lookup(self.m)
        for force in self.s['forces']:
            x,y=force['at']
            self.assertNotIn(terrain((x//2,y//2)),('forest','water','marsh'))
        for b in self.d['buildings']:
            self.assertIn(b['front'],[e['side'] for e in b['entrances']],b['id'])

    def test_roads(self):
        # Use the same discrete lane raster as the game. Every court must connect.
        points=set()
        for item in self.m['terrain']:
            if 'line' in item:
                points.update(checks.line_cells(item['line'],item['half_width_cells'],512))
        start=(MAIN[0][0]//2,0)
        todo=[start]
        seen={start}
        while todo:
            x,y=todo.pop()
            for i in (-1,0,1):
                for j in (-1,0,1):
                    pt=(x+i,y+j)
                    if pt in points and pt not in seen:seen.add(pt);todo.append(pt)
        self.assertFalse(points-seen,sorted(points-seen)[:5])
        self.assertIn(WEST[0],MAIN)
        self.assertIn(WEST[-1],MAIN)
        self.assertIn(MILL[0],WEST)
        self.assertIn(MILL[-1],MAIN)
        for y0,y1 in ((120,250),(750,870),(415,593)):
            self.assertGreaterEqual(sum(y0<=b['polygon'][0][1]<=y1 for b in self.m['features'] if b['type']=='building'),4)

    def test_driveways_end_off_the_asphalt(self):
        road=set(checks.line_cells(MAIN,1,512))
        for lane in self.m['terrain']:
            if lane['class']!='track':continue
            track=set(checks.line_cells(lane['line'],lane['half_width_cells'],512))
            self.assertFalse(road & track,lane['id'])
            if lane['id'] in ('orchard_drive','mill_drive'):continue
            ends=[lane['line'][0],lane['line'][-1]]
            adjacent=sum(any((x//2+i,y//2+j) in road for i,j in ((1,0),(-1,0),(0,1),(0,-1))) for x,y in ends)
            self.assertEqual(adjacent,2 if lane['id']=='west_lane' else 1,lane['id'])

    def test_no_planted_verge_on_street(self):
        terrain=checks.terrain_lookup(self.m)
        path=[(x//2*2+1,y//2*2+1) for x,y in MAIN]
        for y in range(321,659,2):
            x=next(a+(u-a)*(y-b)/(v-b) for (a,b),(u,v) in pairs(path) if b<=y<=v)
            for i in range(int(x//2)-2,int(x//2)+5):
                if -4.1<=2*i+1-x<=6.06:
                    self.assertIn(terrain((i,y//2)),('road','urban','track'),(i,y))

    def test_churchyard_walk(self):
        terrain=checks.terrain_lookup(self.m)
        for x,y in [(503,533),(495,533),(493,527),(491,523),(475,523),(475,527)]:
            self.assertEqual(terrain((x//2,y//2)),'urban',(x,y))
        self.assertFalse(any(item['asset']=='gravestone' for area in self.d['areas'] for item in area['items']))

    def test_terrain(self):
        self.assertEqual({height(x,y) for x,y in WATER},{0.})
        self.assertGreater(max(height(x,y) for x in range(0,1024,16) for y in range(0,1024,16)),30)
        for f in self.m['features']:
            if f['type']!='building':continue
            z=[height(*p) for p in f['polygon']]
            self.assertLess(max(z)-min(z),2.,f['id'])
        self.assertEqual(self.m['relief'],[dict(id=k,height_m=h,half_width_m=w,crest=c) for k,h,w,c in RIDGES])

    def test_profiles(self):
        valley=profile([[0,532],[1023,532]])
        self.assertAlmostEqual(max(p[2] for p in valley),34,places=1)
        self.assertEqual(min(p[2] for p in valley),0)
        self.assertGreater(height(320,536),height(481,532))
        for road,limit in [(MAIN,.10),(WEST,.13)]:
            samples=profile(road)
            self.assertEqual(samples[0][:2],road[0])
            self.assertEqual(samples[-1][:2],road[-1])
            for a,b in pairs(samples):
                length=b[3]-a[3]
                self.assertGreater(length,0)
                self.assertLess(abs(b[2]-a[2])/length,limit)

    def test_cameras(self):
        self.assertCountEqual(ORDER,VIEWS)
        for key in ORDER:
            x,y,z,pitch,yaw,fov=map(float,match(key).split())
            self.assertGreater(z,height(x,y))
            self.assertTrue(-90<=pitch<=90 and -180<=yaw<=180 and 10<=fov<=120)

if __name__=='__main__':unittest.main()
