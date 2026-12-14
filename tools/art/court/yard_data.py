"""Current vehicle proofs. The previous Motorpool scenes stay available as donors."""
from pool_data import OUT as ARCHIVE,models,FACTIONS,sheet,FAMILIES,HEIGHTS

OUT=ARCHIVE/'Yard'
OUT.mkdir(exist_ok=True)
TANKS={r['id'] for r in models() if r['role']=='mbt'}
TRUCKS={'adc_logistics','edp_logistics'}
BUSES={'adc_apc','edp_apc'}
from fleet_design import BOARD,TRACK
NEW=set(BOARD)
PASSENGERS={r['id'] for r in models() if r['role'] in ('apc','ifv')}
PIVOTS=TANKS|BUSES|{r['id'] for r in models() if r['role']=='ifv' or BOARD[r['id']]=='wheels' or (r['role']=='artillery' and r['id'] in TRACK)}
DRIVE='packhorse'


def views(key):
    if key in TRUCKS:return {'Covered':'base','Empty bed':'empty','Rear':'rear','Cab':'cab','Grey model':'clay'}
    if key in PASSENGERS:return {'On the road':'base','Boarding':'rear','Cabin':'inside'}
    if key in TANKS:
        return {'Crew':'base','Closed':'closed','Quarter turn':'turn','Rear':'rear','Grey model':'clay'}
    return {'Exterior':'base'}
