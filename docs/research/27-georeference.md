# 27. Georeferencing battle maps (#266)

*Background for `docs/design/maps.md` "Georeference". What a map needs to record to be placed on Earth
later, which sign conventions bite, and how good a cheap approximation is. All numbers below were computed
with pyproj 3.8.0 (PROJ) in a scratch script, not committed.*

## 1. What has to be recorded
A battle map is a flat square of metres (x east, y north). To place it on a globe, three things fix it:
where one corner is (latitude, longitude), which way its "up" points (an angle from true north), and its
scale (one map metre = one metre). Maps cut from real data (terrain pipeline, `docs/research/02`) come
from a **projected CRS** such as a national grid or UTM, so for them the exact answer is "this square of
that grid", and the corner's latitude/longitude and the angle are derived. Recording the CRS and the
grid corner keeps the cut reproducible: the pipeline can re-cut the same ground after a data update.

Common choices: a country's own grid where it has one (Poland EPSG:2180 "CS92", transverse Mercator,
central meridian 19° E, scale 0.9993, GRS80; Great Britain EPSG:27700), else the UTM zone of the map
centre. `docs/research/02` already reprojects to such a CRS (`gdalwarp`).

## 2. Grid north is not true north
On a transverse Mercator grid the grid's north lines are parallel, while meridians converge on the pole,
so grid north is off true north by the **meridian convergence** γ. It is zero on the central meridian,
grows with distance from it and with latitude (γ ≈ Δλ·sin φ), and is positive east of the central
meridian. Table 1 checks the sign of pyproj's `Proj(crs).get_factors(lon, lat).meridian_convergence`
against a direct measurement: step 1,000 m grid north from the point, convert both ends to latitude and
longitude, and take the geodesic azimuth between them (`Geod(ellps="WGS84").inv`).

**Table 1.** True bearing of grid north, measured vs pyproj.

| CRS | Point | Measured azimuth | `meridian_convergence` |
| --- | --- | --- | --- |
| EPSG:2180 (CM 19° E) | 52° N 20° E | +0.78809° | +0.78804° |
| EPSG:2180 | 52° N 17° E | −1.57636° | −1.57627° |
| EPSG:32634 (UTM 34N, CM 21° E) | 52° N 20° E | −0.78809° | −0.78804° |
| EPSG:27700 (CM 2° W) | 51.5° N 1° W | +0.78252° | +0.78264° |

So pyproj's value **is the true bearing of grid north** (true = grid + γ), the convention `north_deg` uses.
The same point has opposite signs in two CRSs, which is why the map stores the angle and not just "UTM".

**Axis order trap.** EPSG:2180 declares its axes north first (`axis_info`: north/metre, east/metre).
Code that trusts the declared order swaps easting and northing. The spec stores `origin_en` as
[easting, northing] always and tells tools to use `always_xy=True`.

## 3. How good is a flat approximation?
Unreal has no PROJ, and nominal (fictional) maps have no CRS at all. The spec's formula G2 treats the map
as a plane tangent at its corner: rotate by `north_deg`, then convert metres to degrees with the WGS84
radii of curvature at the corner's latitude. Measured against exact PROJ on an 8,192 m map cut from
EPSG:2180 with its corner at 52° N 20° E (convergence at the centre 0.8362°):

| Map point | Error of G2 |
| --- | --- |
| (0, 0) | 0.00 m |
| (8192, 0) | 5.11 m |
| (0, 8192) | 8.43 m |
| centre | 5.06 m |
| (8192, 8192) | **13.03 m** |
| (8192, 8192), with angle 0 | 174.2 m |

What remains is mostly the grid's scale factor (0.99936 at the centre: 5.2 m over 8 km) and convergence
changing across the map. A spherical Earth instead of the ellipsoid's radii would add about 0.3 % in the
east-west direction at 52° (spherical 68,459 m per degree of longitude vs the ellipsoid's 68,677 m): 26 m
on 8 km, hence the WGS84 radii in G2. Thirteen metres on an 8 km map is invisible on a globe and moves a
sun angle by under half a second of arc (13 m is 0.00012° of latitude), so the flat formula is enough for presentation.

## 4. Realistic vs fun
Pure plumbing, no gameplay. Realistic by default because it costs nothing: the sun rises in the right
place for the map's latitude and date, and a compass is honest. Fictional maps (ADR-0008 names) still get a
nominal point so the same presentation code runs for them; the point is a placement, not a claim that the
fictional village is a real one.

## 5. Not done
- Scale factor and convergence variation inside a map (both ignored; see §3).
- Vertical datum detail: `elevation_m` is "height above mean sea level as the source DEM gives it" (Poland:
  PL-EVRF2007-NH). Enough for a globe; nothing reads heights against another map.
- Maps rotated relative to their CRS grid: the format could hold them (`north_deg` ≠ convergence), but the
  pipeline cuts axis-aligned and the validator check (#303) assumes so.

## Sources
- PROJ / pyproj documentation: `Proj.get_factors` (meridian convergence, scale factors),
  https://pyproj4.github.io/pyproj/stable/api/proj.html ; `Transformer` and `always_xy`,
  https://pyproj4.github.io/pyproj/stable/api/transformer.html
- EPSG:2180 definition as returned by PROJ: `+proj=tmerc +lat_0=0 +lon_0=19 +k=0.9993 +x_0=500000
  +y_0=-5300000 +ellps=GRS80` (EPSG registry, https://epsg.io/2180).
- WGS84 ellipsoid: a = 6,378,137 m, f = 1/298.257223563 (NGA TR8350.2).
- Meridian convergence and radii of curvature: standard geodesy (e.g. Snyder, *Map Projections: A Working
  Manual*, USGS PP 1395, 1987, transverse Mercator chapter).
