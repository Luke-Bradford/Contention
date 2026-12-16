"""Map the game's ground roster to private, fictional vehicle art families."""
from pathlib import Path
from depot_data import read_csv

OUT=Path(__file__).resolve().parents[3]/'Saved/Court/Field/Motorpool'
FACTIONS=('adc','edp','psa','scu','dsa','iof')
TINT=dict(adc=(1.23,1.06,.86),edp=(.49,.57,.48),psa=(.35,.64,.74),
          scu=(.69,.74,.42),dsa=(1.67,1.24,.84),iof=(.86,.77,.43))
MARK=dict(adc=(.052,.16,.34),edp=(.4,.053,.036),psa=(.74,.49,.02),
          scu=(.76,.185,.012),dsa=(.67,.62,.52),iof=(.027,.48,.58))
VARIANTS=('base','cargo','radio','loaded')
HEIGHTS=(12,40,90)
EXCEPTIONS={'scu_raid_group':'scout','scu_technical':'open','dsa_pickup':'open',
            'edp_heavy_mbt':'heavy','edp_rocket_launcher':'bank','psa_loiter_launcher':'pod',
            'iof_company_hq':'command','edp_ew_truck':'signals'}
FAMILIES={'car':'Patrol 4×4','scout':'Scout 4×4','open':'Open bed 4×4',
          'apc':'Carrier 8×8','ifv':'Tracked carrier','mbt':'Tracked heavy',
          'short':'Short tracked','freight':'Cargo truck','van':'Forward cab',
          'carrier':'Long bed 8×8'}


def plan(row):
    role=row['role']
    wheels=row['mobility']=='wheeled'
    design=EXCEPTIONS.get(row['id'],role)
    if design in ('open','scout'):family=design
    elif role=='ltv':family='car'
    elif role=='logistics':family='freight'
    elif role=='apc' or (wheels and design in ('ifv','fire_support')):family='apc'
    elif wheels:family='van' if design in ('signals','air_defence') else 'carrier'
    elif role=='mbt' or role=='artillery':family='mbt'
    else:family='ifv' if role=='ifv' else 'short'
    if family not in FAMILIES or (family in ('mbt','ifv','short'))==wheels:
        raise ValueError(row)
    return dict(id=row['id'],team=row['faction'],name=row['name'],role=role,
                family=family,design=design,wheels=wheels)


def models():
    return [plan(r) for r in read_csv('units.csv') if r['mobility']!='foot' and r['class']!='drone']


def sheet(team):
    return [r for r in models() if r['team']==team]
