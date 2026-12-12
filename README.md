# CurveSafe

**Find the deadly rural curves before anyone dies on them — with open maps and a phone.**

CurveSafe finds every horizontal curve on a district's rural roads in OpenStreetMap and fits its radius. For each curve it computes the Indian Roads Congress (IRC) design-equation advisory speed, then compares it with how fast vehicles arrive. That arrival speed is measured from phone GPS drives where available, and modelled otherwise.

The output is a ranked work order for the District Road Safety Committee or the PWD, giving the treatment for each curve:
- warning sign;
- advisory speed plate;
- delineators;
- chevrons.

A drive-replay view also shows the in-cab "curve ahead, slow to X km/h" warning that the same data can drive for bus and truck fleets.

Theme: **Safer Speeds on Rural Roads and Highways**, IIT Madras Road Safety Hackathon 2027. Hackathon brief and research notes: [docs/hackathon-brief.md](docs/hackathon-brief.md).

## Quick start

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/python -m pytest -q                       # 91 tests
```

Set `place:` in `config.yaml` (for example `"<District> district, Tamil Nadu, India"`), then:

```bash
.venv/bin/python -m curvesafe check-density --config config.yaml   # is OSM detailed enough here?
.venv/bin/python -m curvesafe run --config config.yaml \
    [--logs data/logs] [--ground-truth data/ground_truth.csv]
.venv/bin/streamlit run app.py
```

**Web dashboard (for demos):** serve the project root and open the page, which reads `outputs/` directly:

```bash
.venv/bin/python -m http.server 8600
```

Then open http://localhost:8600/dashboard/ (add `?curve=C0407` to open on a curve). It shows the district KPIs, the map-detail check, a satellite map coloured by treatment tier, curve details with a safe-speed gauge, and the work order with CSV export.

`run` writes `outputs/`:
- `curves.geojson`, `ranking.csv` (the work order) and `traversals.csv`;
- `drive_tracks.geojson`, `metrics.md` and `run_meta.json`.

The dashboard only reads `outputs/`; it never recomputes.

**Drive logs.** Use [GPSLogger for Android](https://gpslogger.app) in CSV format with a 1-second interval. If your logger's column names differ, set them in `drive.csv_columns` and `drive.speed_unit` in `config.yaml`. Only the GPS-recorded speed is used; speed derived from position changes is never used.

## Demo and submission

- Demo district: **Mayiladuthurai, Tamil Nadu** (main rural roads), outputs in `outputs/`.
- Blackspot sanity check against Tamil Nadu Police curve blackspots (RTI 2016): `python -m curvesafe blackspot-check`,
  results in `outputs/blackspot_check_*` (inconclusive; see the idea document).
- Submission documents: [idea](submission/idea.md), [deck outline](submission/deck-outline.md),
  [video storyboard](submission/video-storyboard.md), [live demo video script (1:50)](submission/video-script.md).
- Pitch deck: [submission/deck/curvesafe-deck.html](submission/deck/curvesafe-deck.html) (open in a browser, arrow keys to navigate) and [curvesafe-deck.pdf](submission/deck/curvesafe-deck.pdf) for upload.

## Method

1. **Roads.** osmnx downloads the drivable network for the district and keeps rural through-road classes (primary to unclassified).
2. **Curve detection.**
   - Bearing-change segmentation after Li et al. 2012 (TRR 2291, the Wisconsin CurveFinder): a vertex turns if it changes bearing by at least 1.25°.
   - Curves must deflect by at least 15° in total (TTI 0-5439).
   - Two same-direction turning vertices more than 60 m apart are split, because OSM draws straights as single long segments. The 60 m value is a CurveSafe heuristic.
3. **Radius.**
   - A Kasa least-squares circle is fitted to the turning vertices.
   - Curves with fewer than 3 turning vertices use tangent points clipped to 15 m and are always rated **low** confidence.
   - High confidence needs at least 5 vertices and an RMS fit error of at most 2 m.
4. **Safe speed.**
   - V = √(127 · R · (e + f)), with f = 0.15 (IRC:38, IRC:73).
   - Superelevation is unknown, so we report a band from e = 0 to e = e_max: 0.07 for plain or rolling terrain, 0.10 for hilly terrain.
   - Ranking uses the upper end, so gaps are conservative.
5. **Approach speed.**
   - **Measured:** the median GPS speed 50–150 m before curve entry, over logged drives.
   - **Modelled** (undriven curves): the minimum of three values:
     - the legal limit (MoRTH S.O. 1522(E));
     - the Tottadi & Mehar 2024 tangent V85, 69.7 km/h;
     - the speed reachable on the straight before the curve, √(v₀² + 2aL).
6. **Gap and treatment.**
   - Gap = approach speed − safe speed.
   - Tiers follow MUTCD 11th edition Table 2C-4, converted to km/h:

     | Gap | Tier | Treatment |
     |---|---|---|
     | < 8 km/h | 0 | None |
     | ≥ 8 km/h | 1 | Warning sign |
     | ≥ 16 km/h | 2 | Plus advisory speed plate |
     | ≥ 24 km/h | 3 | Delineators |
     | ≥ 32 km/h | 4 | Chevrons |

   - Bends under 15 m radius are set aside as junction-type corners for site review.
7. **Validation.** Against curves hand-digitised on satellite imagery:
   - identification rate, matched one-to-one;
   - false curves on straights;
   - radius MAPE, with failed fits counted as 100% error;
   - GPS-derived radius against map radius;
   - measured speed against the Tottadi V85 model;
   - day and night counts.

Every assumed number lives in `config.yaml` with its `source` and a `verified` flag.

## Limitations (also written into every `metrics.md`)

- V_safe is the IRC design equation, not a measured friction limit.
- Superelevation is unknown, so a band is used.
- One logged drive is one driver's speed, not V85.
- Undriven curves share modelled speeds.
- **Assumptions, not from a standard:**
  - the acceleration (1.0 m/s²);
  - the junction exit speed (20 km/h);
  - the 15 m tight-corner cut-off;
  - the 60 m split distance.
- Curves are split at OSM junctions.
- The Kasa fit underestimates tight radii on noisy vertices (about −7% at R = 50 m with 2 m noise in synthetic tests).
- Accuracy depends on how densely OSM is mapped in the district; `check-density` reports this before you trust a run.

## Evidence behind the treatment tiers

Chevrons reduced dark-condition crashes on curves by 24.5% (FHWA-HRT-09-045, Washington State). This is US evidence and is not claimed as an Indian prediction. Full citations: [curvesafe-research.md](curvesafe-research.md).

## Credits

**Data**
- Map data © OpenStreetMap contributors, ODbL.
- Satellite base layer: Esri World Imagery.

**Libraries**
- osmnx (MIT)
- geopandas, shapely, numpy, pandas (BSD)
- gpxpy (Apache-2.0)
- astral (Apache-2.0)
- Streamlit (Apache-2.0)
- folium, streamlit-folium (MIT)
- pytest (MIT)

**Methods**
- Li et al. 2012
- Bíl et al. 2018
- IRC:38-1988 and IRC:73
- MUTCD 11th edition
- Tottadi & Mehar 2024
- Srinivasan et al. 2009 (FHWA)

## Repository layout

```
curvesafe/     fetch_roads, curves, safe_speed, drive_speeds, rank, validate, replay, cli
app.py         Streamlit dashboard
dashboard/     static web dashboard (reads outputs/)
outputs/       demo run for Mayiladuthurai district
config.yaml    every parameter with source + verified flag
tests/         91 pytest tests
docs/          hackathon brief, design spec, implementation plan
submission/    idea, deck (HTML + PDF), video script
```
