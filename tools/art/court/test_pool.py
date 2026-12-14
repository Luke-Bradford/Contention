"""Coverage and gallery safeguards for the private ground range."""
import unittest
from fleet_design import BOARD,TRACK,ROAD,PLATES,STUDIES
from yard_data import PASSENGERS,PIVOTS
from pool_gallery import drawings
from collections import Counter
from depot_data import catalogue,read_csv
from pool_data import FACTIONS,FAMILIES,MARK,TINT,models
from yard_data import views as modes,TANKS,BUSES,TRUCKS
from pool_gallery import index,images,populate,check_motion


class FleetTests(unittest.TestCase):
    def test_coverage(self):
        vehicles=index()
        counts=dict(adc=7,edp=10,psa=9,scu=10,dsa=8,iof=8)
        self.assertEqual(Counter(r['team'] for r in models()),counts)
        self.assertEqual(len(vehicles),len(models()))
        self.assertEqual(set(FAMILIES),{r['family'] for r in models()})
        self.assertEqual(sum(r['wheels'] for r in models()),35)
        self.assertEqual(len(set(MARK.values())),6)
        self.assertEqual(len(set(TINT.values())),6)
        for row in read_csv('units.csv'):
            if row['mobility']=='foot' or row['class']=='drone':
                self.assertNotIn(row['id'],vehicles)
            else:
                self.assertEqual(vehicles[row['id']]['wheels'],row['mobility']=='wheeled')
        self.assertEqual(vehicles['scu_raid_group']['family'],'scout')
        self.assertEqual(vehicles['psa_ifv']['family'],'apc')
        self.assertEqual(vehicles['adc_ifv']['family'],'ifv')
        self.assertFalse(vehicles['iof_company_hq']['wheels'])

    def test_gallery(self):
        doc={'depot':catalogue(),'review':{'units':[{'name':'Battle vehicles'},{'name':'Crew zoom'}]}}
        for _ in range(2):populate(doc,lambda stem:stem+'.png',{'packhorse':'movie.mp4','turn':'turn.mp4'})
        cards=doc['review']['units']
        self.assertEqual(len(cards),12)
        self.assertEqual(cards[8]['views']['Field'],'edp63-render.png')
        self.assertEqual(cards[8]['installed']['Field'],'edp63.png')
        self.assertEqual(next(iter(cards[0]['views'].values())),'adc_logistics-base.png')
        self.assertEqual(cards[0]['views']['Design sheet'],'haul.png')
        self.assertNotIn('haul.png',dict(images()))
        for key in TRUCKS:self.assertEqual(list(modes(key))[:2],['Covered','Empty bed'])
        self.assertEqual(list(cards[2]['views']),[k.upper() for k in FACTIONS])
        self.assertEqual(list(cards[3]['views']),['12 m','40 m','90 m'])
        self.assertEqual(cards[4]['clips'],{'Packhorse':'movie.mp4'})
        self.assertEqual(cards[1]['clips'],{'Full turn':'turn.mp4'})
        self.assertNotIn('Battle vehicles',[c['name'] for c in cards])
        self.assertEqual((len(TANKS),len(BUSES),len(TRUCKS)),(7,2,2))
        views=set()
        for side in doc['depot'].values():
            for row in side['rows']:
                if row['category']=='Vehicles':
                    self.assertEqual(row['vehicleViews'],list(modes(row['id'])))
                    self.assertNotIn('Communications',row['vehicleViews'])
                    self.assertEqual(len(row['photos']),5 if row['id'] in TANKS|TRUCKS else 3 if row['id'] in PASSENGERS else 1)
                    self.assertEqual(row['photos'],[row['id']+'-'+v+'.png' for v in modes(row['id']).values()])
                    views.update(row['photos'])
                else:self.assertNotIn('photos',row)
        self.assertEqual(len(views),112)
        self.assertEqual(len(cards[6]['views']),8)
        self.assertEqual(cards[7]['installed']['ADC'],'FirstPass/adc_mbt-base.png')
        self.assertEqual(set(cards[7]['installed']),set(cards[7]['views']))
        self.assertEqual({key[:3] for key in STUDIES},set(FACTIONS))
        for label,card in zip(['Mesh review','Fleet revisions'],cards[9:11]):
            self.assertEqual(card['name'],label)
            self.assertEqual(list(card['views']),list(card['installed']))
            self.assertEqual(len(card['views']),8)
        for key,(name,*_) in STUDIES.items():
            self.assertEqual(cards[9]['views'][name],key+'-field.png')
            self.assertEqual(cards[9]['installed'][name],key+'-cast.png')
            self.assertEqual(cards[10]['installed'][name],'Fleet01/'+key+'-base.png')
        views.update(cards[9]['views'].values())
        views.update(cards[9]['installed'].values())
        for i in [2,3,5,6,8]:views.update(cards[i]['views'].values())
        self.assertEqual(views,set(dict(images())))
        self.assertEqual(len(dict(images())),149)

    def test_artwork(self):
        self.assertEqual(set(BOARD),set(index()))
        self.assertEqual(set(TRACK)|set(ROAD),set(index())-{'adc_mbt','edp_mbt','adc_logistics'})
        self.assertEqual(len(PASSENGERS),12)
        self.assertEqual(len(PIVOTS),20)
        self.assertEqual(sum(len(g.split()) for g in PLATES.values()),52)
        seen=set()
        for key,(board,x,y,cols,rows,note) in drawings():
            self.assertTrue(0<=x<cols and 0<=y<rows)
            self.assertNotIn((board,x,y),seen)
            seen.add((board,x,y))
            self.assertTrue(note)
            self.assertEqual(BOARD[key],board)
        self.assertEqual(len(seen),52)

    def test_bad_roster(self):
        doc={'depot':catalogue(),'review':{'units':[]}}
        doc['depot']['edp']['rows']=[]
        with self.assertRaises(ValueError):populate(doc,str,'movie.mp4')

    def test_motion(self):
        ok=dict(frames=144,up=1.1,down=-1.35,rest=0,floor_mm=.1,arch_mm=24)
        check_motion(ok)
        for k,v in dict(frames=143,up=0,down=0,rest=.14,floor_mm=3,arch_mm=2).items():
            with self.assertRaises(ValueError):check_motion({**ok,k:v})
