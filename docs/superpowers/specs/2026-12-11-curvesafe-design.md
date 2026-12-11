# CurveSafe: design

Status: draft for approval. Date: 11 Dec 2026. Evidence and citations: [curvesafe-research.md](../../../curvesafe-research.md).

## 1. Intent

CurveSafe finds the rural curves where vehicles go much faster than the curve safely allows, and ranks them so a district can fix the worst first. The fixes are chevrons, advisory speed plates and rumble strips, which are cheap to install.

It is our entry to the IIT Madras Road Safety Hackathon 2027, Theme 1 "Safer Speeds on Rural Roads and Highways". The goal is to win, so it is judged against the hackathon's rules:
- a clear road-safety outcome;
- original work with every source credited;
- honest accuracy, including failures and night conditions;
- everything in the video runs from the repository;
- a real deployment path.

**Why it matters.** In 2024, rural areas had 70.8% of road deaths, and about 70% of crashes were linked to over-speeding (MoRTH). Existing Indian systems either need fleet ADAS hardware (iRASTE) or react only after deaths (iRAD, Mappls). CurveSafe finds risky curves *before* crashes, using only map data and a phone.

**Deployment owners named in the pitch:**
- District Road Safety Committees and State PWD, who act on the ranked list.
- State Transport Undertaking bus fleets, who use the in-cab curve warning and supply drive logs.

## 2. Goals, non-goals, anti-goals

**Goals**
1. For one district, find every horizontal curve on the rural road network. For each, fit a radius and compute the IRC design-equation safe speed.
2. Add the measured driven speed on curves covered by at least one real phone drive.
3. Rank curves by risk and assign each the recommended treatment tier.
4. Show it in a dashboard: a map plus a ranked table plus curve details. A drive-replay view demonstrates the in-cab "curve ahead, slow to X" warning.
5. Publish honest validation:
   - curve detection rate and false-positive rate;
   - radius error compared with satellite imagery;
   - GPS-derived radius against the map radius;
   - day and night drives reported separately if both exist.

**Non-goals**
- A custom Android app. An off-the-shelf logger is used instead.
- Real-time enforcement or challans.
- Crash prediction.
- Multiple districts.
- Night sign visibility (the "NightSight" idea).
- Vertical curves or gradients.

**Anti-goals** (any of these would make the entry fail even if the code works)
- An invented accuracy number, or a crash-reduction percentage claimed for India.
- Presenting the IRC formula output as a measured friction limit, or one drive as V85.
- A demo step that does not run from the repository.
- Quoting any figure marked UNVERIFIED in the research notes as fact.

## 3. Constraints
- **Budget:** 25–30 hours of build time. Submit on **19 Dec 2026** (the official deadline is 20 Dec, 23:59 IST).
- **Software only.** Python 3.12 on Linux. Phone data comes from a free logger app.
- **Licences:** only MIT, BSD or Apache components. No GPL code; adamfranco/curvature is a reference for the method only.
- **Runs without paid APIs.** OSM data is cached locally after the first download.
- **Provenance:** every assumed parameter lives in `config.yaml`, with its source and a `verified: true/false` flag.

## 4. Approaches considered

| | Approach | Trade-off | Decision |
|---|---|---|---|
| **A** | **Map-first.** osmnx roads, our own curve module, IRC safe speed, and the phone drive added as measured speeds and validation | Covers the whole district even if the drive fails; depends on OSM vertex density | **Chosen** by the user |
| B | Drive-first, Georgia DOT style: radius and speed from phone GPS and IMU | More accurate on driven roads, but covers only those roads; needs many drives and calibration | Rejected: does not fit 25 hours |
| C | Fork adamfranco/curvature | Fastest start, but GPL-3; outputs a twistiness score, not a radius per curve | Rejected: licence, and needs rework |

## 5. Design

### 5.1 Pipeline

```
config.yaml ─┐
             ▼
fetch_roads ─► curves ─► safe_speed ─► (drive_speeds) ─► rank ─► outputs/ ─► dashboard
                                            ▲
                         logs/*.gpx|csv ────┘           validate ─► outputs/metrics.md
```

Command-line entry point: `python -m curvesafe run --config config.yaml`. It produces:
- `outputs/curves.geojson`: every curve with its attributes;
- `outputs/ranking.csv`;
- `outputs/metrics.md`.

The dashboard: `streamlit run app.py`.

### 5.2 Modules

**`fetch_roads.py`**
- Uses osmnx `graph_from_place(config.place)`, or `graph_from_polygon` if a boundary file is given, with `network_type="drive"` and `simplify=True`.
- Keeps road classes `primary, secondary, tertiary, unclassified, track, *_link` (configurable). Drops `residential` and `service`, because CurveSafe targets rural through-roads.
- Projects to the local UTM zone and caches the result as GraphML in `data/`.
- Records the OSM snapshot date in the outputs.

**`curves.py`** (our own code, pure functions, the core of the novelty)
1. **Turn angles.** For each edge geometry, take the signed turn angle at every original vertex.
2. **Segment.** A curve is a run of consecutive vertices turning the same way, each by ≥ `turn_min_deg` (default 1.25°, from Li 2012).
   - Short straight gaps inside a run are allowed, up to `gap_max_m` (default 30 m).
   - Keep only runs whose total deflection is ≥ `deflection_min_deg` (default 15°, from TTI).
3. **Radius.**
   - **Main radius:** a Kasa algebraic least-squares circle fit through the run's vertices plus the two bounding tangent points.
   - **Secondary radius:** the minimum three-point circumradius inside the run, kept as a diagnostic.
4. **Confidence.**
   - `high`: at least 5 original vertices and fit RMS residual ≤ 2 m.
   - `medium`: 4 vertices, or residual ≤ 5 m.
   - `low`: anything else.
   - Low-confidence curves are kept but ranked after the others.
5. **Attributes per curve:** id, geometry, osm_way_id, highway class, radius_m, radius_3pt_m, deflection_deg, length_m, n_vertices, fit_rms_m, confidence, and the approach direction(s).
6. **Edge boundaries.** Curves that cross an osmnx edge boundary (an intersection) are split there. This is accepted because few rural curves sit on junctions; the limitation is documented.

**`safe_speed.py`** (pure)
- V_safe(R, e) = √(127·R·(e+f)), with f = 0.15 (IRC:38 / IRC:73).
- Report a band:
  - `v_safe_low` at e = 0, the worst case for an unbanked rural road;
  - `v_safe_high` at e = `e_max`, which is 0.07 for plain and rolling terrain or 0.10 for hilly terrain, set from the district's terrain in the config.
- Ranking uses `v_safe_high`, the generous end, so gaps are conservative and not inflated.
- **Expected approach speed when no drive covers the curve.**
  - The rule is the lower of (a) the posted or legal speed limit for the road class, from the config, and (b) the Tottadi & Mehar 2024 V85 model evaluated at a tangent-like radius: V85 = 78.5 − 215.19/√600 ≈ 69.7 km/h.
  - (a) comes from MoRTH S.O. 1522(E) 2018. Those values must be confirmed from the PDF and stored with `verified:` before use.
  - *Builder's call.* The target vehicle class is **car (M1)**. It is the fastest class on rural roads, so it is the worst case. A `vehicle_class: bus` option in the config switches to the bus limits for the bus-fleet pitch.
  - *Builder's call.* The config maps OSM classes to the notification's road categories: `primary` → state or national highway, and other classes → "other roads". The mapping is stored with `verified: false` until it has been checked against the PDF.
  - If the limits remain unverified, the Tottadi value alone is used, labelled as such.
  - **Consequence, stated openly in the deck.** Undriven curves on the same road class share one approach speed, so their ranking is in effect by radius. Only driven curves are ranked by real measured speed.

**`drive_speeds.py`**
- **Input:** GPX or CSV from the GPSLogger for Android app by mendhak (open source; logs time, lat/lon, accuracy and the GPS-reported speed). Any logger with these fields works.
- **Clean:**
  - drop fixes with accuracy > 15 m;
  - drop speed jumps > 15 km/h per second;
  - use the logger's GPS (Doppler) speed, not speed derived from positions.
- **Associate with curves.** Default method, without full map matching:
  - a GPS point belongs to a curve if it is within 15 m of the curve geometry and its heading is within 30° of the local curve direction;
  - each contiguous pass through a curve is one traversal.
  - mappymatch LCSSMatcher is the fallback if the buffer method mis-assigns points where two roads run close together.
- **Per traversal:**
  - `v_curve`: the maximum speed inside the curve;
  - `v_approach`: the median speed over the 150–50 m before the curve entry;
  - `r_gps`: the radius from the GPS trace, computed as distance divided by heading change in radians, over the curve body.
  - Store the day/night flag from the timestamp and sunset time, and the drive id.

**`rank.py`**
- *Builder's call, a fix from the review.* The gap is the **speed drop needed on entry**, which is how MUTCD Table 2C-4 defines it. This keeps measured and modelled curves comparable.
  - `speed_in` = `v_approach` if the curve was driven, else the expected approach speed. Store the source flag as `measured` or `modelled`.
  - `gap_kmh` = `speed_in` − `v_safe_high`.
  - Driven curves also get `overspeed_kmh` = `v_curve` − `v_safe_high`. It is shown in the dashboard as "observed speed inside the curve" and does not affect the tier.
- **Treatment tier** from the gap, after MUTCD 11th edition Table 2C-4, converted to km/h:

  | Gap | Tier | Treatment |
  |---|---|---|
  | < 8 | 0 | None |
  | 8–16 | 1 | Warning sign |
  | 16–24 | 2 | Warning sign plus advisory speed plate |
  | 24–32 | 3 | Add delineators |
  | ≥ 32 | 4 | Chevrons |

- *Builder's call.* **No Lamm consistency class.** It is defined on V85 drops. Applying it to one drive or to formula speeds would break an anti-goal. Mention it only in the deck, as the method for a future fleet-scale V85.
- *Builder's call.* **Sort order:** tier descending, then gap descending. Confidence (high > medium > low) and source (measured > modelled) only break ties. Both are also available as filters, and both are always shown.
- **Pitch framing:** the evidence that treatment helps comes from US studies (chevrons: −24.5% dark crashes, FHWA-HRT-09-045), presented as US evidence, not an Indian prediction.

**`validate.py`**
- **Ground truth:** `data/ground_truth.csv`, about 50 curves hand-measured on satellite imagery (Esri World Imagery in QGIS or geojson.io).
  - Pick points on the road centreline; the radius comes from a three-point circle on those points.
  - Also add 20 straight stretches, to measure false positives.
  - *Builder's call: independent sampling.*
    - Before looking at detector output, choose 3–4 fixed rural road stretches totalling about 20–25 km.
    - Digitise **every** curve with at least 15° deflection along them. Any straight section of at least 200 m in those stretches is a candidate straight; the first 20 in order of distance along the road are used.
    - Record the stretch IDs in `ground_truth.csv`, so the sampling can be repeated.
    - If more than 50 curves turn up, digitise all of them.
- **Metrics written to `outputs/metrics.md`:**
  - identification rate;
  - Type-2 (false curve) ratio;
  - radius mean absolute percentage error (MAPE) and median error, overall and by confidence level;
  - `r_gps` against the map radius for driven curves;
  - driven `v_curve` against the Tottadi V85 prediction;
  - day and night split if both exist;
  - an explicit "known failure cases" section.

**`app.py`** (Streamlit with streamlit-folium)
- **Map:** curves coloured by tier, with a satellite base layer toggle.
- **Ranked table:** filter by tier, confidence and measured/modelled; download as CSV for the PWD work order.
- **Curve detail panel:** radius, safe-speed band, gap, treatment, and how many vertices it was computed from.
- **Drive replay tab:**
  - choose a logged drive and press play;
  - a vehicle marker moves along it;
  - when the marker is within 300 m of a tier ≥ 2 curve ahead in its heading, a banner shows "Curve ahead in X m — slow to Y km/h".
  - This is the in-cab warning concept, shown from recorded data so it runs from the repository.
- **Metrics tab:** renders `metrics.md`.

### 5.3 Repository layout
```
curvesafe/        package: fetch_roads, curves, safe_speed, drive_speeds, rank, validate, cli
app.py            Streamlit dashboard
config.yaml       place, road classes, thresholds, e/f, speed limits — each with source + verified flag
data/             cached graph, ground_truth.csv, logs/ (sample drive committed)
outputs/          generated files (committed for the demo)
tests/            pytest
README.md         setup, one-command run, method, limitations, credits
```
- Dependencies are pinned in `requirements.txt`: osmnx, geopandas, shapely, numpy, pandas, gpxpy, pyyaml, streamlit, streamlit-folium, folium, pytest, and mappymatch (optional).

### 5.4 Testing
Unit tests on the pure functions, using synthetic geometry:
- Circle fit recovers a known radius from noisy arc points: R = 50, 150 and 400 m, with noise of 0.5–2 m.
- Segmentation finds the right number of curves in a synthetic S-bend and returns nothing on a straight line.
- The safe-speed formula against a hand-computed value.
- Tier boundaries.
- Curve association against a synthetic GPS track.

There is one end-to-end smoke test on a small cached sample of the graph.

### 5.5 Deliverables mapped to the submission
- **Idea document:** theme, problem, road users and place, solution, novelty, impact, evidence, feasibility.
- **Repository ZIP plus README:** on Google Drive.
- **2-minute video.** Storyboard:
  1. The problem, with statistics.
  2. The district map lighting up with ranked curves.
  3. Satellite check of the top curve.
  4. Drive replay with the warning firing.
  5. The metrics slide, including failures.
  6. Who deploys it.
- **Pitch deck, ≤10 slides:** open with the novelty ("find deadly curves before anyone dies, with a phone and open maps").

### 5.6 Schedule (about 28 hours)

| Date | Work | Hours |
|---|---|---|
| 12 Dec | OSM density go/no-go check on the chosen district (see the rule below); fetch_roads; project scaffold | 2 |
| 12–14 Dec | curves.py and safe_speed.py with tests | 9 |
| By 15 Dec | Real drive (day, plus night if possible) with GPSLogger | 3 |
| 15–16 Dec | drive_speeds, rank, dashboard | 6 |
| 17 Dec | Ground-truth digitising and validate.py | 2 |
| 18–19 Dec | Video, deck, idea document, README, submit | 6 |

**Go/no-go rule for OSM density** (*builder's call*)
- **Pass** if, on the kept road classes:
  - median vertex spacing is ≤ 25 m on curved sections, and
  - at least 60% of detected curves have ≥ 4 original vertices.
- **If the check fails,** take the first of these options that works:
  1. Switch to a neighbouring district that passes, if the drive route can still be reached.
  2. Use PMGSY GeoSadak centrelines for that district's rural roads, loaded with geopandas, if they can be downloaded within 1 hour.
  3. Carry on, but show low-confidence curves greyed out and lead the pitch with the driven curves.
- The decision is made by 12 Dec evening.

**If time runs short, cut in this order:**
1. The night drive.
2. The drive replay tab: show a static screenshot sequence instead.
3. The real drive itself: rank on modelled speed only, and say so.

### 5.7 Change after the first real-data run (11 Dec 2026, approved by the user)

**The problem.** A run on real OSM data for Thiruporur showed village corners of 3–6 m radius filling tier 4. The cause was the flat modelled approach speed of 69.7 km/h.

**What changed:**
- **Approach speed is capped by the straight before the curve.**
  - For undriven curves, the approach speed is also capped by v = √(v₀² + 2aL), where L is the straight length on each side.
  - v₀ is the neighbouring curve's `v_safe_high`, or `junction_speed_kmh` (20) when the straight starts at an edge end.
  - a = `acceleration_ms2` (1.0).
  - The faster of the two directions is used.
  - Both values are CurveSafe assumptions, marked `verified: false` in `config.yaml`.
- **Bends tighter than `tight_corner_radius_m` (15 m, an assumption) are treated as junction-type corners.**
  - They get tier 0 and a "site review" treatment, and they rank after all curves.
  - Their gap is still reported.
- **New curve fields:** `tangent_before_m`, `tangent_after_m`, `prev_curve_id`, `next_curve_id`, `tight_corner`.

The spec's §5.2 sentence "Low-confidence curves are kept but ranked after the others" is superseded by the approved rule that confidence only breaks ties.

## 6. What is decided and what is left to the builder

**Decided**
- Approach A, Python, the stack above.
- The IRC formula with f = 0.15 and the e band.
- MUTCD-derived tiers.
- No custom app; GPSLogger.
- Buffer-plus-heading association first, mappymatch as fallback.
- Single district.

**Left to the builder**
- Exact threshold tuning after looking at the real district.
- Dashboard styling.
- The circle fit variant (Kasa or Taubin), if Kasa proves biased on short arcs.
- How to store traversals internally.

**Open, and the user's to answer**
- **Which district, and which rural loop to drive.** This sets `config.place`, `e_max` (terrain) and the drive route.
