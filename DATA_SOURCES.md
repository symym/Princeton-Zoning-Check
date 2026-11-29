# Data sources

Every input, where it comes from, when it was retrieved, and its terms. The frozen copies used for the reported results are in `analysis/data/raw_snapshot_2026-11-28.zip` (retrieved 2026-11-25 to 2026-11-28; personal and financial fields removed, see the README's Privacy section).

| Input (file in `data/raw/`) | Source and citation | Retrieved | Terms |
|---|---|---|---|
| `zoning_districts_2026.geojson` | Municipality of Princeton, NJ, GIS. *2026_Zoning_Update_Draft_For_Review*, layer "Zoning_Authoritative" (last edited Oct 2026). ArcGIS Online, services5.arcgis.com/YDej7f2G8aXR0FNl | 2026-11-25 | Public municipal GIS data; no license stated |
| `zoning_districts_with_links.geojson`, `zoning_overlays.geojson`, `cluster_developments.geojson`, `municipal_boundary.geojson` | Municipality of Princeton, NJ, GIS: *Zoning_Districts_with_Links*, *ZoningOverlays*, *Cluster_Development_Boundaries*, *Municipal_Boundary* (same service) | 2026-11-25 | As above |
| `parcels_2025.geojson` | Municipality of Princeton, NJ, GIS. *Princeton_NJ_Parcels_2025* (parcels with MOD-IV tax-list attributes) | 2026-11-25 | Public record. Owner, mailing, deed, sale, assessment and tax fields removed |
| `cama_buildings.geojson` | Municipality of Princeton, NJ, Tax Assessor. *PowerCAMA_PBT* (building square feet, year built, stories) | 2026-11-25 | Public record |
| `ms_building_footprints.geojson` | Microsoft (2026). *Global ML Building Footprints*, release 2026-02-03, quadkey 032010103. github.com/microsoft/GlobalMLBuildingFootprints | 2026-11-25 | ODbL 1.0 |
| `overture_buildings.geojson` | Overture Maps Foundation (2026). *Buildings theme*, release 2026-11-18.0 (s3://overturemaps-us-west-2). Mostly OpenStreetMap outlines | 2026-11-28 | ODbL 1.0; © OpenStreetMap contributors |
| `usa_structures.geojson` | FEMA and Oak Ridge National Laboratory. *USA Structures* (USA_Structures_View, services2.arcgis.com/FiaPA4ga0iQKduv3) | 2026-11-28 | U.S. Government work, public domain |
| `township_schedule_of_regulations.pdf`, `consolidated_zoning_map.pdf` | Princeton Code, attachments on ecode360 (General Code) | 2026-11-25 | Municipal law; kept for reference |
| `zba/*.pdf` (only with `--fetch`; not redistributed) | Princeton Zoning Board of Adjustment agendas and minutes, 2017–2026. Princeton Agenda Center, www.princetonnj.gov/AgendaCenter (category 4) | 2026-11-27 | Public records |
| `princeton_parcels_modiv.geojson` (optional) | NJ Office of GIS. *Parcels and MOD-IV Composite of NJ* (Parcels_Composite_NJ_WM), PCL_MUN 1114 | 2026-11-25 | NJ public data; owner/sale/tax fields removed |

## Zoning rules

`analysis/data/rules/` was transcribed by hand (in `scripts/04_build_rules_table.py`) from the Code of the Municipality of Princeton, NJ, on ecode360, legislation current through 2026-10-12:

- Former Borough: Chapter B17A, Land Use and Zoning (ecode360.com/36813655), §§ B17A-232, -240, -246, -258, -265, -266, -268.26, -373, -376, -376.1, -403.
- Former Township: Chapter T10B, Land Use (ecode360.com/36739376), § T10B-246 Schedule of Regulations, §§ T10B-246.1, -251, -252.1, -255.2, -256.2, -330.

The transcription is a research aid, not the official code.

## Derived data in this repository

- `data/*.js` (the website's data) and `analysis/expected/` are derived from the inputs above. Because the house outlines come from OpenStreetMap and Microsoft footprints, these files are made available under the Open Database License 1.0 (opendatacommons.org/licenses/odbl/1-0/), with attribution "© OpenStreetMap contributors; Microsoft; FEMA/ORNL USA Structures; Municipality of Princeton GIS".
- `analysis/data/interim/zba_case_blocks.csv`: agenda items split per case, with lines naming owners, applicants and attorneys removed.
- `analysis/data/interim/zba_validation_gold.csv`: 38 hand-assigned variance tags (by the author).

## Software

Leaflet 1.9.4 (BSD-2-Clause) from cdnjs; basemap tiles from Esri (World Light Gray Canvas, World Imagery), used under Esri's terms with on-map attribution. Python: geopandas, shapely, pandas, numpy, pyarrow, matplotlib, requests (versions in `requirements.txt`).
