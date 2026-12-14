"""Art direction indexed by unit. Coordinates refer to the fictional concept plates."""
PLATES={
    'armour':'adc_mbt edp_heavy_mbt psa_mbt scu_mbt dsa_mbt iof_mbt',
    'dismount':'adc_ifv edp_ifv dsa_ifv iof_ifv',
    'support':'adc_artillery edp_artillery iof_artillery edp_air_defence iof_air_defence iof_company_hq',
    'carrier':'adc_apc edp_apc psa_apc scu_apc dsa_apc iof_apc',
    'wheels':'psa_ifv scu_ifv psa_assault_gun scu_tank_destroyer',
    'patrol':'adc_ltv edp_ltv psa_ltv scu_ltv dsa_ltv iof_ltv',
    'scout':'scu_raid_group scu_technical dsa_pickup',
    'freight':'adc_logistics edp_logistics psa_logistics scu_logistics dsa_logistics iof_logistics',
    'special':'adc_air_defence edp_rocket_launcher psa_artillery psa_loiter_launcher scu_artillery dsa_artillery',
    'service':'edp_ew_truck psa_air_defence scu_air_defence dsa_air_defence',
    'edp63':'edp_mbt',
}

# Camera azimuth, distance, offset and wheel contact line for the near-ground studies.
STUDIES={
 'edp_heavy_mbt':('EDP heavy',.64,19.42,.614,1.45,1.548),
 'adc_ltv':('ADC patrol',.734,13.78,.082,1.22,.92),
 'edp_ifv':('EDP carrier',.475,16.21,.063,1.49,1.263),
 'psa_mbt':('PSA tank',.454,19.936,.733,1.33,1.454),
 'scu_mbt':('SCU tank',.727,18.87,.638,1.408,1.347),
 'dsa_pickup':('DSA pickup',.577,13.93,.022,1.269,.878),
 'iof_ifv':('IOF carrier',.694,16.957,.084,1.537,1.324),
 'adc_mbt':('ADC tank',.541,20.12,.743,1.514,1.48),
}
BOARD={key:name for name,group in PLATES.items() for key in group.split()}
# End points and baseline on the original boards. Scale the height separately where
# perspective or the artist's stylisation distorts the people scale of the vehicle.
# left, right, floor, deck, art length, width, roof height, wheels, top left and right
TRACK={
    'edp_heavy_mbt':(786,1465,309,159,7.56,3.81,1.70,7,876,1266,82),
    'psa_mbt':(13,688,640,492,7.02,3.57,1.54,7,112,519,432),
    'scu_mbt':(813,1391,640,503,6.43,3.31,1.47,6,932,1242,417),
    'dsa_mbt':(13,718,999,860,7.38,3.68,1.56,7,107,517,783),
    'iof_mbt':(782,1494,998,847,7.46,3.68,1.62,7,854,1248,766),
    'adc_ifv':(33,743,432,143,6.77,3.18,2.44,5,395,550,110),
    'edp_ifv':(795,1517,430,221,6.82,3.16,2.22,6,1043,1190,178),
    'dsa_ifv':(37,743,926,677,6.74,3.27,2.25,5,392,520,649),
    'iof_ifv':(818,1514,927,656,6.88,3.25,2.31,6,1195,1343,625),
    'adc_artillery':(23,651,304,197,7.31,3.47,1.41,8,42,349,48),
    'edp_artillery':(819,1414,303,194,7.19,3.44,1.47,8,841,1149,63),
    'iof_artillery':(55,682,645,523,7.29,3.46,1.47,8,70,387,383),
    'edp_air_defence':(847,1448,648,514,6.96,3.22,1.68,7,885,1321,434),
    'iof_air_defence':(91,656,992,873,6.84,3.26,1.61,7,204,514,748),
    'iof_company_hq':(817,1496,994,783,7.12,3.28,2.48,7,0,0,0)
}

# Wheel centres and body landmarks on the concept plates. Each entry has a
# distinct wheelbase, door line, belt and roof, including shared cab families.
ROAD={
 'adc_apc':(19,750,301,65,7.39,3.05,2.604,[142,279,492,627]),
 'edp_apc':(802,1516,301,63,7.05,2.98,2.467,[921,1058,1271,1410]),
 'psa_apc':(25,744,653,405,7.18,3.07,2.39,[147,281,514,630]),
 'scu_apc':(795,1519,652,411,7.12,3.04,2.41,[929,1070,1290,1417]),
 'dsa_apc':(26,750,993,750,7.32,3.13,2.428,[141,281,505,631]),
 'iof_apc':(798,1519,994,751,7.24,3.02,2.383,[925,1069,1293,1414]),
 'psa_ifv':(27,751,435,142,7.06,3.03,2.447,[135,276,419,565],338,474,114),
 'scu_ifv':(795,1517,435,174,7.153,3.03,2.412,[895,1038,1182,1338],1091,1250,127),
 'psa_assault_gun':(37,750,952,733,7.25,3.08,2.012,[144,278,418,552],214,448,684),
 'scu_tank_destroyer':(801,1489,953,734,7.03,3.15,2.046,[895,1041,1198,1350],1014,1255,660),
 # Back of cab, top of windscreen, bonnet joint, belt in the side drawing.
 'adc_ltv':(52,705,315,88,5.32,2.17,1.991,[160,606],226,437,515,151),
 'edp_ltv':(824,1472,321,53,5.42,2.139,2.16,[954,1379],1004,1250,1308,143),
 'psa_ltv':(47,709,670,414,5.13,2.126,1.913,[169,604],232,418,538,481),
 'scu_ltv':(851,1466,671,408,5.04,2.024,2.083,[1001,1381],1036,1231,1290,490),
 'dsa_ltv':(35,704,1010,758,5.49,2.076,2.023,[184,604],248,451,536,832),
 'iof_ltv':(824,1474,1011,754,5.21,2.101,2.044,[976,1384],1005,1208,1306,828),
 'scu_raid_group':(231,1062,380,47,4.18,1.99,1.795,[353,938],469,714,844,157),
 'scu_technical':(65,1139,801,422,5.12,1.951,1.859,[318,983],600,751,878,531),
 'dsa_pickup':(67,1184,1250,895,5.34,2.02,1.934,[300,1027],460,771,919,1001),
 'edp_logistics':(808,1504,316,82,8.53,2.49,2.86,[927,1038,1416],1264,1356,1381,135),
 'psa_logistics':(24,738,649,388,8.24,2.49,2.942,[149,257,580],523,638,702,466),
 'scu_logistics':(799,1513,649,410,8.167,2.47,2.801,[916,1034,1413],1237,1335,1369,461),
 'dsa_logistics':(24,746,1005,738,8.54,2.53,3.11,[118,239,645],546,706,738,797),
 'iof_logistics':(801,1516,1002,752,8.35,2.52,2.861,[929,1041,1413],1252,1351,1389,813),
 'adc_air_defence':(36,723,316,136,8.22,2.62,2.746,[148,264,475],492,578,625,206),
 'edp_rocket_launcher':(803,1511,317,135,8.93,2.678,2.798,[900,1002,1250],1289,1370,1410,200),
 'psa_artillery':(27,738,656,467,8.868,2.586,2.766,[136,244,505],516,607,662,520),
 'psa_loiter_launcher':(811,1500,655,460,8.019,2.57,2.741,[933,1053,1275],1282,1371,1412,528),
 'scu_artillery':(29,741,996,788,8.71,2.601,2.76,[139,262,503],497,606,653,865),
 'dsa_artillery':(790,1512,999,795,8.806,2.611,2.749,[923,1027,1261],1305,1391,1430,862),
 'edp_ew_truck':(26,737,455,167,7.55,2.52,2.92,[154,363,606],566,673,715,262),
 'psa_air_defence':(801,1510,456,180,7.976,2.642,2.749,[911,1080,1331],1317,1416,1464,265),
 'scu_air_defence':(34,736,974,681,7.924,2.543,2.854,[143,330,600],491,589,626,749),
 'dsa_air_defence':(798,1515,974,722,7.978,2.604,2.764,[912,1082,1352],1300,1407,1461,780),
}
