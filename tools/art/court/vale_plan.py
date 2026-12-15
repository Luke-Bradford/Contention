"""A second Brodek layout. Generate an isolated map folder for the existing sim loader."""
from pathlib import Path
import json,sys
from copy import deepcopy
from collections import Counter
from math import hypot
from random import Random
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
DATA=REPO/'data'
OUT=REPO/'Saved/Court/Field/BrodekVale'
ID='brodek_vale'
MAP=OUT/'maps'/ID
sys.path.insert(0,str(REPO/'tools/data'))
import map_checks as checks

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def pairs(line):
    return zip(line,line[1:])

def road_x(y):
    for (x0,y0),(x1,y1) in pairs(MAIN):
        if y0<=y<=y1:return round(x0+(x1-x0)*(y-y0)/(y1-y0))
    raise ValueError(y)

MAIN=[[469,0],[480,84],[504,178],[521,283],[522,353],[517,431],[512,500],
      [505,563],[495,612],[480,671],[463,736],[457,804],[465,864],[496,950],[515,1023]]
PATH=[(x//2*2+1,y//2*2+1) for x,y in MAIN]
def centre(y):
    for (x1,y1),(x2,y2) in pairs(PATH):
        if y1<=y<=y2:return x1+(y-y1)*(x2-x1)/(y2-y1)
    raise ValueError(y)

WEST=[[504,178],[392,191],[319,212],[249,257],[217,321],[206,384],[218,449],[193,516],
      [205,581],[233,628],[243,684],[276,739],[349,784],[457,804]]
MILL=[[193,516],[267,494],[338,485],[392,491],[457,502],[512,500]]
EAST=[[505,563],[617,587],[698,618],[820,641],[919,623],[1023,587]]
RIDGES=[
 ('mill_terrace',21,165,[(254,560),(324,535)]),
 ('dairy_terrace',19,229,[(471,828),(564,817)]),
 ('western_heights',34,385,[(32,247),(69,378),(50,557),(94,712),(71,806)]),
 ('north_spur',23,315,[(242,1019),(309,912),(344,843)]),
 ('south_rise',19,326,[(143,33),(301,57),(386,76)]),
 ('church_bank',12,237,[(441,224),(469,430),(470,575),(459,742)]),
 ('high_pasture',17,282,[(702,925),(797,915),(918,848)]),
 ('beech_rise',25,326,[(827,114),(962,208),(1023,234)]),
 ('orchard_slope',12,180,[(231,383),(212,466)]),
 ('east_bank',9,195,[(1019,532),(996,441)])]
# Terrain is cut to the curving road verges, farm lanes and wood edges.
WOODS=[
 [(0,0),(132,0),(132,66),(114,119),(148,190),(194,221),(193,273),(169,337),
  (184,382),(193,415),(162,486),(136,500),(160,546),(161,584),(179,605),(198,659),
  (203,705),(226,735),(162,775),(122,817),(138,918),(192,969),(222,1023),(0,1023)],
 [(729,0),(1023,0),(1023,305),(956,321),(898,311),(870,273),(815,259),(792,226),
  (775,170),(786,138),(741,105)],
 [(780,1023),(800,968),(846,934),(891,913),(901,860),(926,813),(995,774),(1023,778),(1023,1023)],
 [(595,1023),(581,959),(567,936),(605,903),(670,891),(731,966),(719,1023)],
 [(75,859),(144,828),(190,846),(205,873),(171,918),(115,916)]]
PARCELS=[
 ('wheat',[(151,0),(360,0),(381,175),(312,199),(244,240),(211,217),(160,181),(130,114)]),
 ('ploughed',[(365,0),(459,0),(470,81),(493,168),(389,178)]),
 ('stubble',[(482,0),(703,0),(722,91),(770,146),(741,192),(518,171),(492,83)]),
 ('fallow',[(521,184),(740,205),(789,224),(804,269),(738,307),(535,284)]),
 ('ploughed',[(537,293),(739,319),(707,400),(619,380),(594,315),(536,317)]),
 ('wheat',[(266,260),(318,227),(392,202),(401,265),(390,315),(293,333),(233,316)]),
 ('stubble',[(406,202),(495,192),(508,265),(507,313),(402,314),(412,267)]),
 ('fallow',[(225,335),(295,344),(287,478),(228,491),(236,446),(219,380)]),
 ('ploughed',[(307,344),(411,330),(419,420),(412,484),(338,475),(300,481)]),
 ('wheat',[(250,514),(337,496),(405,504),(392,577),(263,567)]),
 ('stubble',[(266,577),(389,588),(372,661),(268,677)]),
 ('fallow',[(265,690),(378,677),(386,789),(354,774),(284,731)]),
 ('ploughed',[(384,669),(463,670),(449,737),(446,789),(398,783)]),
 ('stubble',[(205,766),(256,747),(344,796),(321,908),(211,884),(189,830),(146,811)]),
 ('wheat',[(351,801),(446,815),(455,867),(482,946),(502,1023),(310,1023)]),
 ('ploughed',[(189,898),(307,922),(295,1023),(243,1023),(154,919)]),
 ('fallow',[(476,862),(574,861),(597,893),(557,934),(583,1023),(527,1023),(509,943)]),
 ('wheat',[(578,753),(718,733),(753,804),(738,893),(688,880),(595,883)]),
 ('stubble',[(745,731),(929,717),(963,777),(909,809),(879,900),(800,932),(760,960),(748,920),(772,800)]),
 ('ploughed',[(487,684),(585,669),(713,638),(792,653),(734,719),(573,739),(477,747)]),
 ('fallow',[(814,652),(913,637),(1019,607),(1023,754),(980,764),(942,702),(758,715)]),
 ('wheat',[(602,396),(698,415),(665,467),(682,518),(647,580),(606,568)]),
 ('stubble',[(753,318),(816,283),(889,331),(1019,345),(1023,506),(833,482),(743,431)]),
 ('ploughed',[(819,496),(1019,518),(1018,574),(915,614),(832,629),(777,621),(789,541)])]
WATER=[(687,451),(709,441),(742,453),(747,476),(734,506),(741,528),(732,550),
       (716,563),(696,551),(704,524),(696,499),(680,478)]
WATER=[(x+50,round(533+(y-508)*.66)) for x,y in WATER]
MARSH=[(703,488),(746,470),(797,487),(815,515),(804,554),(775,588),(741,582),(711,549)]
def rect(x,y,w,d):
    return [[x-w//2,y-d//2],[x+w//2,y-d//2],[x+w//2,y+d//2],[x-w//2,y+d//2]]

def height(x,y):
    result=0.
    for _,rise,width,crest in RIDGES:
        for (a,b),(u,v) in pairs(crest):
            dx,dy=u-a,v-b
            t=max(0.,min(1.,((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy)))
            result=max(result,rise*(1-((x-a-t*dx)**2+(y-b-t*dy)**2)/width**2))
    return result

def join_tracks(lanes):
    # Track lines get their own rounded end and wheel marks in the vector
    # paint. Stop at the first adjoining cell and reserve the asphalt for roads.
    road=checks.line_cells(MAIN,1,512)
    for t in lanes:
        if t['class']!='track':continue
        points=t['line']=list(t['line'])
        for end,other in [(0,1),(-1,-2)]:
            x,y=points[end]
            if abs(x-road_x(y))>2:continue
            side=1 if points[other][0]>x else -1
            u=x//2
            while (u,y//2) in road:u+=side
            points[end]=(2*u+1,2*(y//2)+1)

def build():
    base=DATA/'maps/greybox_01'
    src=read(base/'map.json')
    dress=read(base/'dressing.json')
    plans={a['id']:a for a in dress['buildings']}
    originals={a['id']:a for a in src['features'] if a['type']=='building'}
    dress.pop('power_lines',None)
    dress.update(map=ID,buildings=[],areas=[],doc='Autumn. Long gardens, livestock yards and orchards along the main road.')
    scenario=read(base/'scenario_slice.json')
    scenario.pop('victory',None)
    scenario.update(id='valley',map=ID,doc='Two-sided practice. No control zones, tickets, automatic victory or scripted orders.')
    # Preserve the two existing rosters, shifting their starting rows into pasture.
    for player,x0 in ((0,296),(1,304)):
        group=[f for f in scenario['forces'] if f['player']==player]
        for i,f in enumerate(group):
            y=47+38*(i//7)
            if y>120:y=105
            f['at']=[x0+39*(i%7)+(14 if i//7 else 0),y if player==0 else 1023-y]
    terrain=[]
    features=[]
    trees=[]
    world=dict(version=1,id=ID,name='Brodek Vale',size_m=1024,geo=src['geo'],default_terrain='open',
               doc='A road village on a dry shoulder between the wooded rise and the mill pond.',
               terrain=terrain,features=features,relief=[dict(id=k,height_m=h,half_width_m=w,crest=c) for k,h,w,c in RIDGES],trees=trees)
    art=dict(models={},plots=[],yards=[],crops={},routes=['main_road','west_lane','mill_lane','east_lane'])
    tree_queue=[]
    lanes=[]
    rng=Random(514)
    def area(name,kind,poly):
        terrain.append(dict(id=name,**{'class':kind},polygon=poly))
    def lane(name,points,road=False):
        lanes.append(dict(id=name,**{'class':'road' if road else 'track'},line=points,half_width_cells=int(road)))
    def boundary(points,kind='hedge'):
        features.append(dict(id=kind+'_'+str(len(features)),type=kind,line=points))
    def field(key,name,pts):
        area(key,'field',pts)
        art['crops'][key]=name
    for i,points in enumerate(WOODS):area('wood_'+str(i),'forest',points)
    for i,(crop,points) in enumerate(PARCELS):field('strip_'+str(i),crop,points)
    area('water_meadow','marsh',MARSH)
    area('mill_pond','water',WATER)
    for name,points in zip(art['routes'],(MAIN,WEST,MILL,EAST)):lane(name,points,name=='main_road')
    # Keep the headlands on the east open. Link the western paddocks into smaller enclosures.
    for pts in [
        [(230,330),(297,338),(413,322)],[(299,351),(294,469)],[(347,480),(416,490)],
        [(260,574),(395,582)],[(393,577),(409,513)],[(262,682),(374,668),(380,765)],
        [(328,223),(394,198),(490,184)],[(263,269),(241,306)],[(315,789),(328,795),(305,930)],
        [(736,318),(706,405)],[(588,746),(721,725),(790,673)],
        [(479,857),(579,854)],[(198,247),(185,309)],[(212,586),(240,635),(245,674)],
        [(249,283),(221,327),(212,379)],[(222,406),(228,447),(213,482)],
        [(197,537),(204,570)],[(251,698),(281,735),(346,777)],
        [(138,122),(162,185),(207,221)],[(186,892),(294,916)],
        [(167,791),(206,756),(253,740)],[(393,19),(406,133)],[(759,193),(798,231)]]:
        boundary(pts)
    for i in (1,4,6,8,9,10,12,14,18,21,22,23):
        # A tree line ends at a change of field direction, never in the middle of a crop.
        a,b=PARCELS[i][1][:2]
        for j in range(1,int(hypot(a[0]-b[0],a[1]-b[1])//19),2):
            t=19*j/hypot(a[0]-b[0],a[1]-b[1])
            tree_queue.append(('tree_oak',round(a[0]+t*(b[0]-a[0])),round(a[1]+t*(b[1]-a[1]))))
    def building(name,model,x,y):
        # Move the entire survey by whole cells. The footprint, entrances, parts,
        # orientation and construction all stay registered to the original mesh.
        feature=deepcopy(originals[model])
        look=deepcopy(plans[model])
        xs,ys=zip(*feature['polygon'])
        dx=round((x-(min(xs)+max(xs))/2)/2)*2
        dy=round((y-(min(ys)+max(ys))/2)/2)*2
        feature['id']=look['id']=name
        for shape in [feature,*look['parts']]:
            shape['polygon']=[[u+dx,v+dy] for u,v in shape['polygon']]
        for door in look['entrances']:
            a,b=door['cell']
            door['cell']=[a+dx//2,b+dy//2]
        features.append(feature)
        dress['buildings'].append(look)
        art['models'][name]=dict(source=model,offset=[dx,dy])
    # West and east street fronts have their own handed wings and door positions.
    west_models=['cottage','house_3','house_1','house_2','cottage','church','house_3','house_2','cottage']
    east_models=['workshop','house_4','house_5','house_4','shop','house_5','house_4','house_5']
    def plot(n,y,s,depth,w,style):
        x=road_x(y)
        name=('west_' if s<0 else 'east_')+str(n)
        drive=y-w//2+4
        offset=rng.choice([17,19,22,24])
        church=style=='church'
        if church:offset=33
        if style=='cottage':offset=[29,16,13][(n+s)%3]
        if style=='tall':offset=23
        if style=='farm':offset=21 if s<0 else 27
        if style=='shop':offset=21
        if style=='barn':offset=27
        setback=8 if s==1 else 6
        rake=(0,5,-4,8,-3,2,-7,4,6)[n]*s if not church else 0
        pts=[(road_x(v)+s*k,v) for v,k in [(y-w//2,setback),(y-w//2,depth-rake),
              (y+w//2,depth-4+rake),(y+w//2,setback)]]
        area(name+'_plot','urban' if not church else 'open',pts)
        model='village_'+(west_models if s<0 else east_models)[n]
        if model!='village_cottage':offset=max(22,offset)
        bid={'church':'church','shop':'vale_shop'}.get(style,name)
        building(bid,model,x+s*offset,y)
        back=x+s*(depth-12)
        if not church:
            # The turn-in is level with the yard, with short parking bays at
            # smaller houses. Keep the first metre beside the existing gate.
            court=style in ('farm','tall','gable','shop')
            length=offset+((29 if style=='gable' else 24) if court else 5)
            end=x+s*length
            line=[(road_x(drive),drive),(x+s*11,drive),(x+s*(length-4),drive+1)]
            line.append((end,y-5 if court else drive+2))
            lane(name+'_drive',line)
            area(name+'_turn','urban',rect(end,line[-1][1],9 if court else 6,6))
        art['plots'].append(dict(key=name,x=x,y=y,side=s,depth=depth,width=w,style=style,drive=drive))
        if church:
            # Leave the gate open between the two stone gateposts.
            features.append(dict(id='wall_churchyard',type='wall',line=[(503,530)]+pts+[(503,536)]))
            for u,v in [(13,13),(64,15),(59,-15),(49,11),(71,-12)]:
                tree_queue.append(('tree_lime_avenue',x-u,y+v))
        else:
            if name in ('west_1','west_3','west_6','west_8','east_1','east_2','east_7'):
                a,b=y+5,y+w//2-3
                boundary([(road_x(v)+s*7,v) for v in (a,b)])
            if n%4!=1:boundary([pts[2],pts[3]])
            if style in ('farm','tall','gable','shop'):
                bx=x+s*(offset+(29 if style=='gable' else 24))
                area(name+'_court','urban',rect(bx,y-3,20,20))
                building(name+'_store','village_barn' if style in ('farm','gable') else 'farm_shed',bx,y+4)
            if style in ('farm','cottage') or style=='tall' and n%2:
                field(name+'_beds','ploughed',rect(back,y-1+(n%4-2)*2,8+2*(n%3),w-13-2*(n%4)))
            if style in ('farm','cottage','tall','gable'):
                for dx in (20,29):
                    for dy in (8,15) if w>=38 else (9,):
                        tree_queue.append(('tree_fruit',back+s*2-dx*s,y+dy))
            tree_queue.append(('tree_yard',x+s*9,y+w//2-5))
            tree_queue.append(('tree_yard',x+s*(depth-6),y-10))
            if n%3!=1:tree_queue.append(('tree_birch',x+s*(offset+9),y+w//2-3))
            for u in ([57,65] if style!='cottage' else [42,49,56,63]):
                for v in (-6,1,8):tree_queue.append(('tree_fruit',x+s*u,y+v))
            if style in ('farm','cottage','tall'):boundary([pts[1],pts[2]])
    west=[(340,89,30,'cottage'),(378,83,38,'farm'),(415,79,34,'gable'),(449,82,32,'tall'),
          (482,71,30,'cottage'),(532,80,46,'church'),(576,91,40,'farm'),(618,88,38,'tall'),(656,79,34,'cottage')]
    east=[(338,71,36,'barn'),(379,76,40,'farm'),(419,80,36,'tall'),(456,82,36,'cottage'),
          (495,78,38,'shop'),(536,76,38,'gable'),(597,81,38,'tall'),(638,89,40,'farm')]
    for s,group in ((-1,west),(1,east)):
        for i,(y,d,w,k) in enumerate(group):plot(i,y,s,d,w,k)
    def farm(label,x,y,flip):
        # A sheltered working courtyard with a cottage to the side and two ranges.
        area(label+'_yard','urban',rect(x,y,84,62))
        art['yards'].append(dict(key=label,x=x,y=y,flip=flip))
        # The long barn opens north into the yard. Leave a gap for the approach lane.
        building(label+'_barn','farm_barn',x+(-18 if label=='mill' else 19),y-20)
        building(label+'_home','farmhouse',x+24*flip,y+16)
        building(label+'_byre','village_workshop' if label!='dairy' else 'farm_barn',x-14*flip,y+17)
        building(label+'_shed','village_barn' if label!='orchard_farm' else 'farm_shed',
                 x+(28 if label=='mill' else -24),y+(-16 if label=='mill' else -11))
        boundary([(x+40*flip,y-25),(x+40*flip,y+30),(x-41*flip,y+30),(x-41*flip,y-22)],'hedge')
        for dx,dy in ((-42,33),(-42,12),(-39,-16),(23,36),(33,35),(46,-25)):
            tree_queue.append(('tree_yard',x+dx*flip,y+dy))
        for i in range(4):
            for j in range(4):tree_queue.append(('tree_fruit',x+(48+7*i)*flip,y+3+j*7))
    farm('orchard_farm',360,152,1)
    farm('dairy',533,799,-1)
    farm('mill',320,536,-1)
    lane('orchard_drive',[(392,191),(404,176),(404,153),(388,148),(365,153)])
    lane('dairy_drive',[(457,804),(480,781),(492,781),(501,795),(529,799)])
    lane('mill_drive',[(338,485),(321,500),(320,536)])
    # Outlying cottages by the entrances. Keep the old lane into the paddock open.
    for tag,y,s in [('south_fold',134,1),('north_fold',891,-1)]:
        x=road_x(y)
        area(tag+'_plot','open',rect(x+s*39,y,60,46))
        area(tag+'_court','urban',rect(x+s*49,y+5,26,22))
        building(tag+'_home','village_house_4' if s>0 else 'village_cottage',x+23*s,y+7)
        building(tag+'_stable','village_barn' if s>0 else 'farm_barn',x+50*s,y+8)
        if s<0:building(tag+'_lean','farm_shed',x+50*s,y-14)
        lane(tag+'_drive',[(road_x(y-8),y-8),(x+s*23,y-6),(x+s*47,y-3)])
        boundary([(x+s*11,y+21),(x+s*69,y+21),(x+s*69,y-23),(x+s*24,y-23)])
        for u,v in ((29,17),(63,12),(60,-11),(22,-16),(34,4)):
            tree_queue.append(('tree_yard',x+u*s,y+v))
    for j in range(0,1000,24):
        if 307<j<679 or 92<j<206 or 765<j<924:continue
        for s in (-1,1):
            y=j+8+rng.randrange(-3,4)
            if rng.random()<.75:tree_queue.append(('tree_lime_avenue',road_x(y)+s*9,y))
    for path in [MILL[1:4],WEST[3:-2],WATER+[WATER[0]],EAST[1:3]]:
        for (a,b),(c,d) in pairs(path):
            for j in range(0,int(hypot(c-a,d-b)),11):
                t=j/hypot(c-a,d-b)
                x,y=a+t*(c-a),b+t*(d-b)
                tree_queue.append(('tree_alder' if path[0]==WATER[0] else 'tree_birch',
                                   round(x+rng.choice([-6,7])),round(y+rng.choice([-6,5]))))
    # A church walk has no vehicle wheel tracks. Keep its cells clear
    # and run the actual paving from the road gate to the south door.
    area('church_walk','urban',[(506,531),(506,535),(492,535),(490,525),
                                (477,525),(477,528),(473,528),(473,521),(494,521),(496,531)])
    # Parked vehicles by the shop and inside the farm courts. Keep the lawn
    # and verandas clear. Footprints are surveyed in 2 m cells.
    lots=[
        ('shop_car','car_parked',520,488,2,4),('shop_van','car_parked',520,496,2,4),
        ('shop_delivery','trailer',546,490,4,2),('bus_stop','bus_shelter',520,506,2,4),
        ('mill_tractor','tractor',332,526,4,4),('mill_logs','woodpile',334,540,4,2),
        ('orchard_cart','trailer',346,158,6,2),('orchard_car','car_parked',368,158,4,2),
        ('dairy_tractor','tractor',540,790,4,4),('dairy_trailer','trailer',548,790,6,2),
        ('dairy_car','car_parked',522,804,4,2),('dairy_logs','woodpile',522,784,2,4),
        ('lane_car','car_parked',474,408,4,2),('north_car','car_parked',480,608,4,2),
        ('hop_garage','garage',460,482,6,4),('birch_garage','garage',556,454,6,4),
        ('smithy_car','car_parked',542,328,4,2),('smithy_shed','garden_shed',570,344,2,2),
        ('mill_shed_west','garden_shed',432,586,2,2),('cottage_shed','garden_shed',434,660,2,2),
        ('east_coop','hen_house',566,546,2,2),('south_coop','hen_house',480,348,2,2),
        ('west_logs','woodpile',478,422,2,4),('east_logs','woodpile',550,390,4,2)]
    for name,asset,x,y,w,h in lots:
        features.append(dict(id=name,type=dress['assets'][asset]['prop'],asset=asset,polygon=rect(x+w//2,y+h//2,w,h)))
    join_tracks(lanes)
    # A verge is planted independently of the road surface mesh. Reserve
    # the footway and the narrow shoulder underneath it before laying lanes.
    path=[(x//2*2+1,y//2*2+1) for x,y in MAIN]
    def at(t):
        return next((round(x+(u-x)*(t-y)/(v-y)),t) for (x,y),(u,v) in pairs(path) if y<=t<=v)
    for name,lo,hi,left,right in [('approach',209,317,5,6),('footway',317,662,5,7),('exit',662,776,5,6)]:
        edge=[at(lo)]+[(x,y) for x,y in path if lo<y<hi]+[at(hi)]
        area(name,'urban',[(x-left,y) for x,y in edge]+[(x+right,y) for x,y in reversed(edge)])
    terrain.extend(lanes)
    mask=checks.terrain_lookup(world)
    busy=set()
    for _,cells in checks.feature_cells(world,mask):busy.update(cells)
    for k,x,y in tree_queue:
        cell=(x//2,y//2)
        if cell in busy or mask(cell) in ('forest','water','road','track'):continue
        if any(min(u for u,v in b['polygon'])-2<x<max(u for u,v in b['polygon'])+2 and
               min(v for u,v in b['polygon'])-2<y<max(v for u,v in b['polygon'])+2
               for b in features if b['type']=='building'):continue
        if any(hypot(x-t['at'][0],y-t['at'][1])<4.6 for t in trees):continue
        busy.add(cell)
        lo,hi=dress['assets'][k]['height_m']
        trees.append(dict(id='tree_'+str(len(trees)),at=[x,y],asset=k,height_m=round(rng.uniform(lo,hi),2)))
    for crop in sorted(set(art['crops'].values())):
        ids=[k for k,c in art['crops'].items() if c==crop]
        dress['areas'].append(dict(id=crop,what='Cultivated land',where=dict(terrain_ids=ids),
                                   items=[dict(asset='field_'+('winter_' if crop=='wheat' else '')+crop,cover_pct=100)]))
    template={a['id']:a for a in read(base/'dressing.json')['areas']}
    dress['areas'].append(dict(id='churchyard',what='Whitewashed churchyard wall',
        where=dict(feature_ids=['wall_churchyard','church'],terrain_ids=['west_5_plot']),
        items=[dict(asset='wall_churchyard',cover_pct=100)]))
    town=[t['id'] for t in terrain if t['class']=='urban' and t['id'].endswith('_plot')]
    fronts=[f['id'] for f in features if f['type']=='building' and f['id'].startswith(('west_','east_','vale_shop'))]
    dress['areas'].append(dict(id='village',what='Grass gardens, paths to doors and gravel by the shop',
        where=dict(terrain_ids=town,feature_ids=fronts),items=[
        dict(asset='grass_rough',cover_pct=100),dict(asset='paving_path',cover_pct=100),
        dict(asset='gravel',cover_pct=100)]))
    dress['areas'].append(dict(id='outbuildings',what='Surveyed yard props',
        where=dict(feature_ids=[r[0] for r in lots]),items=[
        dict(asset=k,count=n) for k,n in Counter(r[1] for r in lots).items()]))
    wood=template['woods']
    wood['where']=dict(terrain_ids=[t['id'] for t in terrain if t['class']=='forest'])
    dress['areas'].append(wood)
    for tag,location,keep in [
        ('main_road',dict(terrain_ids=['main_road']),['asphalt_patched','grass_verge','marker_post']),
        ('tracks',dict(terrain_ids=[a['id'] for a in lanes if a['class']=='track']),['track_dirt','grass_verge']),
        ('open_ground',dict(terrain_classes=['open']),['grass_rough']),
        ('marsh',dict(terrain_ids=['water_meadow']),['reeds_low','sedge_tussock']),
        ('hedges',dict(feature_ids=[a['id'] for a in features if a['type']=='hedge']),['hedge_mass','grass_verge'])]:
        items=[i for i in template[tag]['items'] if i['asset'] in keep]
        dress['areas'].append(dict(id=tag,what=tag.replace('_',' ').capitalize(),where=location,items=items))
    return world,dress,scenario,art

def export():
    world,dress,scenario,art=build()
    MAP.mkdir(parents=True,exist_ok=True)
    for f,doc in [('map',world),('dressing',dress),('scenario_valley',scenario)]:
        (MAP/(f+'.json')).write_text(json.dumps(doc,indent=1)+'\n',encoding='utf8')
    (OUT/'layout.json').write_text(json.dumps(art,indent=1)+'\n',encoding='utf8')
    print(MAP,len(dress['buildings']),'buildings',len(world['trees']),'trees outside forests')
if __name__=='__main__':export()
