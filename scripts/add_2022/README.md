# How the 2022 fire-days were added (December 2, 2026)

The 2021–2026 perimeter layer (`Daily_Perimeters_2021_2026`) had no 2022 fires. 2022 was rebuilt from the
NIFC 2022 Operational Data Archive, following the method of `Large_Growth_2022_2026_With_VIIRS.ipynb`.

1. **Perimeters.** `https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/Operational_Data_Archive_2022/FeatureServer/7`
   (EventPolygon2022), FeatureCategory = 'Wildfire Daily Fire Perimeter', North Ops extent. Every archived edit is a
   snapshot. Per perimeter and UTC date the latest edit is kept (date = PolygonDateTime, else DateCurrent, else
   CreateDate). Incidents with at least 40 acres in 2022 were kept (39 IRWIN IDs).
2. **Growth by PSA** (run in a browser, no GIS library): each fire's perimeters were rasterized on a 30 m grid with
   the PSA polygons (NIFC PSA service). For each fire–PSA and date: same-date perimeters unioned; growth = cells newly
   burned compared with the cumulative footprint so far; cumulative = footprint area. (The 2021–2026 script compares
   with the previous perimeter only; the cumulative footprint avoids double counting when a day's perimeter covers
   only part of the fire.)
3. **VIIRS gap filling** (`build22.py`): NOAA-20 VIIRS detections from the FIRMS archive on the desktop
   (`_VEC/DL_FIRE_J1V-C2_VIIRS`) within 0.5 km of the fire footprint, between discovery and containment/out (WFIGS),
   weighted by confidence (l 0.5, n 1.0, h 1.5) × (1 + 0.1 × FRP). Growth between two perimeters is spread over the
   VIIRS-active dates in the gap, exactly as in the 2021–2026 script.
4. **Large fires:** fire–PSA series reaching the PSA's large-fire size (workbook minimums).
5. **Attributes** (`assemble22.py`): WFIGS point of origin for Lat/Long, USGS 3DEP elevation, FEMS hourly SIG weather
   computed the same way as all other years (checked against NC07 8/5/2021: every value matched), NLDN tile
   lightning, then `clean_dataset.py`, `flag_large_growth.py`, `compute_thresholds.py`, `build_dashboard.py`.

Output: 134 fire-days (21 fires, 43 large growth days, 32 VIIRS-imputed rows), listed in
`data/fire_growth_2022_nifc_archive.csv`.
