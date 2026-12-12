# CurveSafe

**Find the deadly rural curves before anyone dies on them, with open maps and a phone.**

Team Ember Syndicate · IIT Madras Road Safety Innovation Challenge & Hackathon 2027 · Working proof of concept

Live dashboard: https://curvesafe.vercel.app · Demo video (1:40): https://drive.google.com/file/d/1zmntkpZeFQ64j66Q6fz2oDWBxS-dIHye/view?usp=sharing · Pitch deck: [curvesafe-deck.pdf](submission/deck/curvesafe-deck.pdf)

## 1. Theme and problem

Theme: Safer Speeds on Rural Roads and Highways.

Rural roads carry 70.8% of India's road deaths, and over-speeding is linked to about 70% of crashes (2024 figures, hackathon brief). The classic over-speed trap is a sharp bend at the end of a long straight: drivers arrive at straight-road speed into a curve whose safe speed is half that.

Today these bends are found only after people die there. Blackspot lists need three years of fatal crashes, iRAD/eDAR record crashes after the fact, and fleet ADAS such as iRASTE needs paid hardware and covers only the corridors those fleets drive. No cheap tool answers, for a whole district, which curves demand the biggest speed drop and what signage each one needs.

## 2. Solution overview

CurveSafe finds every horizontal curve on a district's main rural roads in OpenStreetMap and fits its radius. For each curve it computes the Indian Roads Congress (IRC) design-equation safe speed and compares it with how fast vehicles arrive: measured from phone GPS drives where available, modelled otherwise. The difference, called the gap, sets a standard treatment: a warning sign, an advisory speed plate, delineators or chevrons.

District Road Safety Committees and the State PWD get a ranked work order of curves and treatments for their own roads, as a CSV they can cost by tier. State bus fleets (STUs) get an in-cab "curve ahead, slow to X km/h" warning from the same curve data, which the dashboard shows by replaying a logged drive. Their GPS logs then turn modelled speeds into measured ones.

Because the ranking comes from road geometry and speed, a curve can be flagged before its first crash. There is no hardware to buy, and a whole district runs in seconds on a laptop.

## 3. How it works

### Architecture

```
OpenStreetMap ──► fetch_roads ──► curves ──► safe_speed ─┐
(osmnx)           main roads      detect +    IRC V_safe  │
                                  fit radius              ├──► rank ──► outputs/ ──► web dashboard (dashboard/)
Phone GPS CSV ──► drive_speeds ── measured approach ──────┤    gap →     curves.geojson   Streamlit app (app.py)
(optional)                                                │    tier      ranking.csv
                  safe_speed ──── modelled approach ──────┘              metrics.md …
```

| Module | Role |
|---|---|
| `curvesafe/fetch_roads.py` | Downloads and caches the district road graph, keeps main road classes, checks map density |
| `curvesafe/curves.py` | Curve detection, circle fit, confidence, tangent lengths, curve chains |
| `curvesafe/safe_speed.py` | IRC safe-speed band, V85 model, reachable speed on the approach straight |
| `curvesafe/drive_speeds.py` | Reads GPS logs, matches them to curves, measured approach speed |
| `curvesafe/rank.py` | Gap, treatment tier, tight corners, ranking |
| `curvesafe/validate.py`, `blackspots.py` | Accuracy test against hand-measured curves; blackspot sanity check |
| `curvesafe/replay.py` | In-cab warning replay for a logged drive |
| `curvesafe/cli.py` | `run`, `check-density`, `blackspot-check` |
| `curvesafe/dashboard.py` | Helpers for the Streamlit dashboard (Go to curve, labels) |
| `dashboard/index.html` | Web dashboard (Leaflet): KPIs, map-quality check, tier map, Go to curve, safe-speed gauge, work order CSV |
| `app.py` | Streamlit dashboard, including the drive-replay tab |

### Method

1. **Roads.** osmnx downloads the drivable network for the district. The demo keeps main rural road classes (primary, secondary, tertiary and their links); village "unclassified" roads were excluded after satellite checks showed farm tracks among the top hits.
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
     - the legal limit (MoRTH S.O. 1522(E), 2018);
     - the Tottadi & Mehar 2024 tangent V85, 69.7 km/h;
     - the speed reachable on the straight before the curve, √(v₀² + 2aL), traced along chains of curves.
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

## 4. Setup and run

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/) (or plain `pip`). Internet access is needed the first time a district is downloaded.

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/python -m pytest -q                       # 91 tests
```

Set `place:` in `config.yaml` (for example `"<District> district, Tamil Nadu, India"`; the demo uses Mayiladuthurai), then:

```bash
.venv/bin/python -m curvesafe check-density --config config.yaml   # is OSM detailed enough here?
.venv/bin/python -m curvesafe run --config config.yaml \
    [--logs data/logs] [--ground-truth data/ground_truth.csv]
.venv/bin/python -m curvesafe blackspot-check                      # optional sanity check
```

`run` writes `outputs/`:
- `curves.geojson`, `ranking.csv` (the work order) and `traversals.csv`;
- `drive_tracks.geojson`, `metrics.md` and `run_meta.json`.

The dashboards only read `outputs/`; they never recompute. The repository already contains the demo district's outputs, so both dashboards work without running the pipeline.

Web dashboard (for demos): serve the project root and open the page:

```bash
.venv/bin/python -m http.server 8600
```

Then open http://localhost:8600/dashboard/ (add `?curve=C0407` to open on a curve). The same page with the demo outputs is hosted at https://curvesafe.vercel.app, for example https://curvesafe.vercel.app/dashboard/?curve=C0407. It shows the district KPIs, the map-detail check, a satellite map coloured by treatment tier, curve details with a safe-speed gauge, and the work order with CSV export.

Streamlit dashboard (includes drive replay):

```bash
.venv/bin/streamlit run app.py
```

## 5. Data

| Data | Where | Notes |
|---|---|---|
| Road network | OpenStreetMap via osmnx, downloaded on first run and cached as `data/*.graphml` (not in the repo) | © OpenStreetMap contributors, ODbL. Demo snapshot: 11 Dec 2026 |
| Curve blackspots | `data/blackspots/tn_state_highways_rti_2016_curves.csv` | Tamil Nadu Police state-highway blackspots whose cause is a curve (RTI reply 2016, 2013–15 data). Place names only, geocoded by us; see `data/blackspots/README.md` |
| Hand-measured curves | `data/ground_truth.example.csv` | Format for the accuracy test; copy to `data/ground_truth.csv` and fill from satellite imagery |
| Phone GPS drives | `data/logs/` (empty) | [GPSLogger for Android](https://gpslogger.app), CSV, 1-second interval. Set other loggers' columns in `drive.csv_columns` and `drive.speed_unit`. Only GPS-recorded speed is used, never speed derived from positions |
| Parameters | `config.yaml` | Every value with its source and a `verified` flag |
| Satellite base layer | Esri World Imagery | Dashboard only |

No hardware and no trained models are used.

## 6. Results

Demo run: Mayiladuthurai district, Tamil Nadu, main rural roads, OSM data of 11 Dec 2026 (`outputs/run_meta.json`). The whole district runs in under 10 seconds once the map is cached.

| | Count |
|---|---|
| Main rural road segments analysed | 2,605 |
| Curves found | 2,176 (230 high, 274 medium and 1,672 low confidence) |
| Tight junction-type corners set aside for site review | 102 |
| High/medium-confidence curves needing chevrons (tier 4) | 72 |
| High/medium-confidence curves needing delineators (tier 3) | 51 |

The map-density check fails (`outputs/density.json`). Only 23% of curves have 4 or more mapped points (median spacing 17.7 m on curves). CurveSafe reports this up front, and the ranking is meant as a screening list for a satellite or site check. The check failed in every district we tried.

The blackspot sanity check is inconclusive (`outputs/blackspot_check_*`). 5 of the 7 police-listed curve blackspots could be geocoded.

| Rule | Sites with a flagged curve nearby | Random road points with one nearby |
|---|---|---|
| Loose: tier ≥ 3 within 1 km | 5 of 5 | 89% |
| Strict: tier 4, high/medium confidence, within 300 m | 0 of 5 | 8% |

The list dates from 2013–15 and place-name geocoding is uncertain by 0.5–2 km, so it can neither support nor contradict the ranking. Official MoRTH blackspot records with coordinates are needed.

There are 91 pytest tests, covering curve detection and fitting, safe speeds, the approach-speed cap, ranking, validation metrics, the blackspot check and the dashboard helpers. Synthetic tests show the Kasa fit underestimates tight radii on noisy vertices (about −7% at R = 50 m with 2 m noise).

Not yet measured:
- No GPS drive logged yet, so all demo speeds are modelled (`outputs/traversals.csv` is empty).
- The radius-accuracy test is built but has not been run (`outputs/metrics.md`), so we report no detection or radius accuracy.

Where it fails:
- Sparse maps: curves drawn with few points get low-confidence radii.
- Ghat roads: on ghat roads (tested on Kolli Hills) hairpins are found correctly, but the approach-speed model, fitted to plain-terrain two-lane highways, over-states approach speeds.
- Village roads: on village "unclassified" roads the top hits included field-boundary farm tracks.
- Curves are split at OSM junctions.
- Four values are our own assumptions rather than from a standard:
  - acceleration 1.0 m/s²;
  - junction exit speed 20 km/h;
  - the 15 m tight-corner cut-off;
  - the 60 m split distance.
- V_safe comes from the IRC design equation rather than a measured friction limit. Superelevation is unknown, so a band is used. One logged drive is one driver's speed, not V85.

Chevrons reduced dark-condition crashes on curves by 24.5% in a US federal evaluation (FHWA-HRT-09-045). That is US evidence, and we do not claim the same reduction for India. Full citations: [curvesafe-research.md](curvesafe-research.md).

## 7. Demo and pitch links

- Live dashboard (demo district, no install): https://curvesafe.vercel.app
- Demo video (1:40): https://drive.google.com/file/d/1zmntkpZeFQ64j66Q6fz2oDWBxS-dIHye/view?usp=sharing
- Pitch deck: [submission/deck/curvesafe-deck.pdf](submission/deck/curvesafe-deck.pdf) (HTML version: [curvesafe-deck.html](submission/deck/curvesafe-deck.html), arrow keys to navigate)
- Idea submission: [submission/curvesafe-idea.pdf](submission/curvesafe-idea.pdf) (source: [idea.md](submission/idea.md); rebuild with `uv run --no-project --with markdown python submission/build_idea_pdf.py`)
- Video script: [submission/video-script.md](submission/video-script.md)
- Code: https://github.com/Mramaran/curvesafe

## 8. Team

Ember Syndicate

| Member | Contribution |
|---|---|
| Thirumaran S L | Curve detection and radius fitting, the processing pipeline and command-line tool |
| Agila T | Safe-speed and approach-speed models; IRC, MoRTH and research sources behind every config value |
| Bharathy K | Web dashboard and Streamlit app; demo video |
| Nirmal Raj S | Validation and the blackspot check, project data; idea document and pitch deck |

## Credits

Data: map data © OpenStreetMap contributors, ODbL; satellite base layer Esri World Imagery.

Libraries: osmnx (MIT); geopandas, shapely, numpy, pandas (BSD); gpxpy (Apache-2.0); astral (Apache-2.0); Streamlit (Apache-2.0); folium, streamlit-folium (MIT); Leaflet (BSD-2-Clause); pytest (MIT).

Methods: Li et al. 2012; Bíl et al. 2018; IRC:38-1988 and IRC:73; MUTCD 11th edition; Tottadi & Mehar 2024; Srinivasan et al. 2009 (FHWA).

## Repository layout

```
curvesafe/     fetch_roads, curves, safe_speed, drive_speeds, rank, validate, blackspots, replay, cli
app.py         Streamlit dashboard
dashboard/     static web dashboard (reads outputs/)
outputs/       demo run for Mayiladuthurai district
data/          blackspot list, ground-truth format, drive-log folder
config.yaml    every parameter with source + verified flag
tests/         91 pytest tests
docs/          hackathon brief, design spec, implementation plan
submission/    idea (Markdown + PDF), deck (HTML + PDF), video script
```
