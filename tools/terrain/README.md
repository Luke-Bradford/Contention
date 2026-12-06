# tools/terrain

Turns a real place into a map blueprint (issue #30, ADR-0004). A real town gives us
believable *layout*: where houses, gardens, fences, alleys, lamps and woods sit. It
does not give us identity: names, addresses and references are dropped on the way in
(ADR-0008), and the place is never presented as itself.

Python 3.11+, standard library only. Network calls go to the public Overpass API and
honour `HTTPS_PROXY` (on the home server: `http://127.0.0.1:3128`, the bandwidth cap).
Be polite: one area at a time, with a pause between requests. The script backs off when
Overpass says it is busy.

| Tool | What it does |
| --- | --- |
| `osm_score.py` | Ranks candidate areas by how much real-world detail OSM holds (typed buildings, storeys, road hierarchy down to alleys and footpaths, walls/fences/hedges, street lamps, gardens, shops, woods and fields). Counts only: a few KB per area. |
| `osm_extract.py` | Fetches the full layout of one area and writes anonymous layers in local metres (`build/terrain/*.json`). |

```bash
python tools/terrain/osm_score.py --town Skierniewice --town Sochaczew      # Markdown table, with each area's bbox
python tools/terrain/osm_extract.py --bbox 51.95,20.13,51.97,20.16 --out build/terrain/area.json
python -m unittest discover -s tools/terrain                                 # offline tests (also run in CI)
```

## Placement rules

**Buildings are authoritative.** Nothing is paved or planted over a footprint:

- A road or path whose centreline enters a footprint is split there; the inside run is
  written with `"under": true` (a gateway through a block, a covered walkway). Ways mapped
  as `tunnel=building_passage` or `covered=yes` are `under` from the start.
- Indoor corridors (`indoor=*`), underground ways and real tunnels are dropped: they are not
  on the ground surface.
- Every road and path carries `width_m`: the mapped `width`, else `lanes` × 3.25 m, else the
  class default (main 9, local 6, service 3.5, path 1.8).
- Mapped trees inside a footprint or on a carriageway are dropped.

Anything built from these layers (the 3D preview, the gameplay grid, Unreal) must keep
that rule: draw or rasterise roads first and let buildings win.

## Licences

The extract is a derived database of OpenStreetMap data and stays under the
[ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/): every file carries the line
"Map data © OpenStreetMap contributors". Extracts are written to `build/` (git-ignored)
and are not committed. If a shipped map is built from one, its credits must carry the
same attribution.

## Not yet (rest of #30)

Elevation (Poland GUGiK NMT 1 m), rasterising to the simcore grid (CGRD v1), and the
loader test in simcore.
