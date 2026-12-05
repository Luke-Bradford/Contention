# ADR-0004: Bounded battle maps built from GIS data

- **Status:** Accepted
- **Date:** 2026-12-05
- **Deciders:** Luke (PO), Claude

## Context
The vision includes zooming from continents to squads. Every shipped game in the genre uses bounded battle maps. Content cost, not engine precision, limits a solo developer.

## Decision
Battle maps of **8×8 km** at first, architected for 16–32 km. Terrain comes from real elevation and land-cover data (LiDAR or Copernicus DEM, ESA WorldCover, OpenStreetMap), processed by a Python/GDAL pipeline into Unreal Landscape plus PCG placement. **Place names and features are fictionalised.** Strategic zoom goes down to a "map table" view of the battle map. A continent or campaign layer is a separate scene later.

## Consequences
- Uses the PO's data-engineering skills.
- The first map is generic Eastern European terrain (rolling farmland, forest belts, villages, a river valley, a small town) taken from an open-data source and renamed. The source area is chosen in M2, avoiding active conflict zones.
- Detail: research 02.
