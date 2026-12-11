# CurveSafe Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python pipeline and dashboard that finds horizontal curves on one district's rural OSM roads, computes an IRC safe speed for each, adds measured speeds from a phone GPS log, ranks curves into treatment tiers, and reports honest validation metrics.

**Architecture:**
- Pure-function core: `curves`, `safe_speed`, `rank`, `replay`.
- I/O modules around the core: `fetch_roads` (osmnx), `drive_speeds` (GPS logs), `validate` (ground-truth CSV).
- A CLI writes `outputs/`. A Streamlit app reads `outputs/` and never recomputes.
- Every assumed number lives in `config.yaml` with `source` and `verified`.

**Tech Stack:** Python 3.12 (via `uv`), osmnx 2.x, geopandas, shapely 2, numpy, pandas, gpxpy, astral, pyyaml, streamlit, streamlit-folium, folium, pytest. mappymatch is optional and not installed by default.

**Spec:** `docs/superpowers/specs/2026-12-11-curvesafe-design.md`. Evidence: `curvesafe-research.md`.

## Global Constraints

**Dependencies and runtime**
- Python 3.12. Use only MIT, BSD or Apache dependencies. No GPL code; adamfranco/curvature is a reference for the method only.
- No paid APIs. Cache OSM data locally after the first fetch.

**Parameters and provenance**
- Every assumed parameter goes in `config.yaml` with `source` and `verified: true/false`.
- An unset value is YAML `null`, never `0`.
- `f = 0.15` (IRC:38 cl. 4.2, IRC:73 cl. 9.4.1, verified).
- `e_max`: plain 0.07, rolling 0.07, hilly 0.10 (IRC:73 cl. 9.3.1, IRC:38 cl. 4.3, verified).
- Curve detection defaults: `turn_min_deg = 1.25` (Li 2012), `gap_max_m = 30`, `deflection_min_deg = 15` (TTI 0-5439).
- Tottadi & Mehar tangent V85 is `78.5 − 215.19/√600 = 69.7 km/h`. The general formula is `V85(R) = 78.5 − 215.19/√R` km/h.
- MoRTH S.O. 1522(E) legal limits start as `null` with `verified: false`. **Do not fill them from memory.** Copy them from the PDF or leave them null.

**Ranking rules**
- Tier thresholds on `gap_kmh`: `<8 → 0 None`, `8–16 → 1 Warning sign`, `16–24 → 2 Warning sign + advisory speed plate`, `24–32 → 3 Add delineators`, `≥32 → 4 Chevrons`.
- `gap_kmh = speed_in − v_safe_high`.
- `speed_in` is the median `v_approach` over traversals if the curve was driven; otherwise it is the modelled approach speed.
- `overspeed_kmh = v_curve − v_safe_high` is display-only.
- Sort order: tier desc, then gap desc, then confidence (high > medium > low), then source (measured > modelled).
- No Lamm class anywhere in the code or the UI.

**Wording**
- Call V_safe an "IRC design-equation advisory speed" in the UI and outputs, never a friction limit.
- Never label a single drive as V85.

## Review Focus

1. **`place` unset, or osmnx returns no edges.** The CLI exits non-zero with a message naming the config key. It does not write empty outputs. Tested in Task 7.
2. **Two-way roads appear as both u→v and v→u edges.** Each physical curve appears once. Tested in Task 3.
3. **An OSM edge has no `geometry` attribute** (a straight two-node edge). It is treated as a 2-point line and yields no curves, with no exception. Tested in Task 3.
4. **A GPS log is empty after cleaning, or no fix is near any curve.** Traversals are an empty DataFrame and every curve ranks as `modelled`, with no crash. Tested in Tasks 4 and 5.
5. **Collinear or near-collinear points reach the circle fit.** The fit returns `radius = inf` without raising, and the curve gets confidence `low`. Tested in Task 2.

---

## File Structure

```
pyproject.toml              package metadata + pinned deps (uv)
config.yaml                 all parameters with source/verified
curvesafe/__init__.py
curvesafe/config.py         load + validate config (returns dict, raises ConfigError)
curvesafe/safe_speed.py     IRC formula, band, modelled approach speed
curvesafe/curves.py         turn angles, segmentation, circle fits, confidence, extract_curves
curvesafe/fetch_roads.py    osmnx load/cache, road_edges, density_report
curvesafe/drive_speeds.py   load/clean/project logs, find_traversals
curvesafe/rank.py           tiers, treatments, rank_curves
curvesafe/validate.py       ground-truth evaluation, metrics.md writer
curvesafe/replay.py         upcoming_warning for the drive-replay tab
curvesafe/cli.py            `run` and `check-density` subcommands
curvesafe/__main__.py       calls cli.main()
app.py                      Streamlit dashboard
data/logs/                  drive logs (CSV/GPX); data/ground_truth.csv
outputs/                    generated
tests/                      one test module per core module + test_cli_smoke.py
```

---

### Task 1: Project scaffold, config and safe speed

**Files:**
- Create: `pyproject.toml`, `config.yaml`, `.gitignore`, `curvesafe/__init__.py`, `curvesafe/config.py`, `curvesafe/safe_speed.py`
- Test: `tests/test_safe_speed.py`, `tests/test_config.py`

**Interfaces:**
- Produces:
  - `config.load_config(path: str | Path) -> dict`, which raises `config.ConfigError`.
  - `safe_speed.v_safe(radius_m: float, e: float, f: float = 0.15) -> float` (km/h; `inf` radius returns `inf`).
  - `safe_speed.safe_band(radius_m: float, terrain: str, cfg: dict) -> tuple[float, float]`, returning `(v_safe_low at e=0, v_safe_high at e_max[terrain])`.
  - `safe_speed.v85_tottadi(radius_m: float) -> float`.
  - `safe_speed.expected_approach_speed(highway: str, cfg: dict) -> tuple[float, str]`, returning `(kmh, provenance_label)`.

- [ ] **Step 1: Initialise the repository and environment**

```bash
git init && git checkout -b curvesafe
uv venv --python 3.12 .venv && source .venv/bin/activate
```
Then write `pyproject.toml`:
- the dependencies listed in Tech Stack, with `osmnx>=2.0,<3`, `shapely>=2`, `streamlit-folium>=0.28`, `astral>=3`;
- `pytest` as a dev dependency.

Install with `uv pip install -e ".[dev]"`. Write `.gitignore` covering `.venv/`, `data/*.graphml`, `__pycache__/`.

The existing root `README.md` is the hackathon brief. Before Task 9 can use that path for the project README:
1. Move the brief to `docs/hackathon-brief.md`.
2. Rewrite its relative links so they point to `../ideas.md`, `../curvesafe-research.md` and `superpowers/specs/...`.
3. Leave a one-line root `README.md` stub that links to the moved brief.

- [ ] **Step 2: Write `config.yaml`**

Copy this exactly:

```yaml
place: null            # e.g. "<District>, Tamil Nadu, India" — REQUIRED, user to choose
boundary_file: null
terrain: plain         # plain | rolling | hilly
road_classes: [primary, secondary, tertiary, unclassified, track, primary_link, secondary_link, tertiary_link]
curves: {turn_min_deg: 1.25, gap_max_m: 30, deflection_min_deg: 15,
         source: "Li et al. 2012 TRR 2291; TTI 0-5439-P1", verified: true}
safe_speed:
  f: {value: 0.15, source: "IRC:38-1988 cl.4.2; IRC:73 cl.9.4.1", verified: true}
  e_max: {plain: 0.07, rolling: 0.07, hilly: 0.10, source: "IRC:73 cl.9.3.1; IRC:38 cl.4.3", verified: true}
approach_speed:
  vehicle_class: car   # car | bus
  tottadi_v85_tangent_kmh: {value: 69.7, source: "Tottadi & Mehar 2024, V85=78.5-215.19/sqrt(600)", verified: true}
  legal_limits_kmh: {car: {highway: null, other: null}, bus: {highway: null, other: null},
                     source: "MoRTH S.O. 1522(E) 2018 — copy from PDF", verified: false}
  osm_to_category: {primary: highway, trunk: highway, default: other, verified: false}
drive:
  max_accuracy_m: 15
  max_speed_jump_kmh_per_s: 15
  buffer_m: 15
  heading_tol_deg: 30
  approach_window_m: [50, 150]
  csv_columns: {time: time, lat: lat, lon: lon, speed: speed, accuracy: accuracy}  # confirm from first real GPSLogger CSV
  speed_unit: m/s      # confirm from first real log
tiers_kmh: [8, 16, 24, 32]
```

- [ ] **Step 3: Write the failing tests**

`tests/test_safe_speed.py`:
- `test_v_safe_hand_computed`: `v_safe(100, 0.07)` ≈ `sqrt(127*100*0.22)` = `52.86` (abs 0.01).
- `test_v_safe_infinite_radius`: `v_safe(inf, 0.07) == inf`.
- `test_safe_band_plain_and_hilly`:
  - `safe_band(100, "plain", cfg) == (approx 43.65, approx 52.86)`;
  - the hilly high value ≈ `sqrt(127*100*0.25)` = `56.35`.
- `test_v85_tottadi`: `v85_tottadi(600)` ≈ `69.71` (abs 0.01).
- `test_expected_approach_uses_tottadi_when_limits_null`: with the shipped config, returns `(69.7, label)` where the label contains `"Tottadi"`.
- `test_expected_approach_takes_min_with_verified_limit`: in a copied config, set `legal_limits_kmh.car.other = 50`; the result is 50 and the label contains `"MoRTH"`.

`tests/test_config.py`:
- `test_load_shipped_config` passes.
- `test_unknown_terrain_raises_config_error`.

- [ ] **Step 4: Run the tests and confirm they fail**

Run: `pytest tests/test_safe_speed.py tests/test_config.py -v`
Expected: FAIL (ImportError).

- [ ] **Step 5: Implement `config.py` and `safe_speed.py`**

- `load_config` parses the YAML.
- It checks that `terrain ∈ e_max` and that `vehicle_class ∈ legal_limits_kmh`.
- It does **not** require `place` here; the CLI checks that.

- [ ] **Step 6: Run the tests and confirm they pass**

Run: `pytest tests/test_safe_speed.py tests/test_config.py -v`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add -A && git commit -m "feat: scaffold, config with provenance, IRC safe speed"
```

---

### Task 2: Curve geometry core (pure)

**Files:**
- Create: `curvesafe/curves.py` (geometry functions only in this task)
- Test: `tests/test_curves_geometry.py`

**Interfaces:**
- Produces:
  - `turn_angles(xy: np.ndarray) -> np.ndarray`. Input shape (n,2) in metres. Returns signed degrees at interior vertices, length `n-2`. Left turns are positive.
  - `segment_curves(xy: np.ndarray, turn_min_deg: float, gap_max_m: float, deflection_min_deg: float) -> list[tuple[int, int, float]]`. Returns `(start_idx, end_idx, deflection_deg)`. The indices are the tangent points (the vertex before the first turning vertex, the vertex after the last), inclusive. Deflection is signed.
  - `fit_circle_kasa(pts: np.ndarray) -> tuple[float, float, float, float]`, returning `(cx, cy, radius, rms_residual)`. Degenerate or collinear input returns `(nan, nan, inf, inf)`.
  - `min_three_point_radius(pts: np.ndarray) -> float`. Collinear triples are skipped; if all are collinear it returns `inf`.
  - `confidence(n_vertices: int, fit_rms_m: float) -> str`:
    - `"high"` if `n ≥ 5 and rms ≤ 2`;
    - `"medium"` if `n ≥ 4 and rms ≤ 5`;
    - else `"low"`.
    - This reads the spec's "4 vertices, or residual ≤ 5 m" as a conjunction, because a 3-point fit always has rms 0 and must not count as medium.
    - `n_vertices` counts the points in the inclusive range, tangent points included.

- [ ] **Step 1: Write the failing tests**

Helper: `arc(R, deg, n, noise_m, seed)` returns points on a circle arc with Gaussian noise, preceded and followed by 100 m straight tangents of 3 vertices each.

- `test_turn_angles_straight_is_zero`: all values satisfy `abs < 1e-9`.
- `test_turn_angles_sign`: a left-turning arc gives values > 0, and the mirrored arc gives values < 0.
- `test_kasa_recovers_radius` (parametrised over R ∈ {50, 150, 400}, noise ∈ {0.5, 2.0}, 90° arc, 12 vertices): relative error < 5%.
- `test_kasa_collinear_returns_inf`: `fit_circle_kasa(points on a line)[2] == inf`, with no exception.
- `test_segment_single_arc`: exactly 1 segment, and `|deflection| ≈ 90` (abs 3).
- `test_segment_s_bend`: a left 60° arc, 50 m straight, right 60° arc gives 2 segments with opposite signs.
- `test_segment_straight_none`: `[]`.
- `test_segment_below_deflection_min`: a 10° bend gives `[]`.
- `test_segment_bridges_short_gap`: one arc with a single 20 m near-straight vertex inside gives 1 segment.
- `test_confidence_rules`:
  - `(5, 1.0) → high`;
  - `(4, 1.0) → medium`;
  - `(3, 0.0) → low`;
  - `(6, 4.0) → medium`;
  - `(6, 9.0) → low`.
- `test_min_three_point_radius_collinear_inf`.

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `pytest tests/test_curves_geometry.py -v`
Expected: FAIL (ImportError).

- [ ] **Step 3: Implement the functions in `curvesafe/curves.py`**

Kasa fit:
- Solve `A·[D,E,F]ᵀ = -(x²+y²)` by least squares, with `A = [x, y, 1]`.
- Centre `(-D/2, -E/2)`, `r = sqrt(cx²+cy²-F)`.
- Centre the points on their mean first, for numerical stability.
- Collinear when `np.linalg.matrix_rank(A) < 3`, or when `cx²+cy²−F ≤ 0`, or when `r > 1e5`.

Segmentation algorithm (vertex i is the interior vertex index `1..n-2`):

```
runs = []; cur = None
for i, a in enumerate(turns, start=1):
    if abs(a) >= turn_min and (cur is None or sign(a) == cur.sign):
        if cur is None: cur = Run(first=i, last=i, sign=sign(a), defl=a)
        else: cur.last = i; cur.defl += a
    elif cur is not None:
        # keep the run open across small wiggles while along-line distance since cur.last <= gap_max
        if dist_along(xy, cur.last, i) > gap_max or (abs(a) >= turn_min and sign(a) != cur.sign):
            runs.append(cur)
            cur = Run(first=i, last=i, sign=sign(a), defl=a) if abs(a) >= turn_min else None
        else:
            cur.defl += a   # small wiggle inside the gap counts toward deflection
close final run
keep runs with abs(defl) >= deflection_min; return (first-1, last+1, defl)
```

- [ ] **Step 4: Run the tests and confirm they pass**

Run: `pytest tests/test_curves_geometry.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: curve segmentation and circle fitting"
```

---

### Task 3: Road fetch, curve extraction and the density go/no-go check

**Files:**
- Create: `curvesafe/fetch_roads.py`
- Modify: `curvesafe/curves.py`, adding `extract_curves`
- Test: `tests/test_extract.py`

**Interfaces:**
- Consumes: the Task 2 functions and `config.load_config`.
- Produces:
  - **`fetch_roads.load_graph(cfg: dict, cache_dir: Path = Path("data")) -> nx.MultiDiGraph`**
    - Projected to UTM with `ox.project_graph`.
    - Cached as `data/graph_<slug(place)>.graphml`.
    - Records the OSM fetch timestamp in `G.graph["fetched_utc"]`.
  - **`fetch_roads.road_edges(G: nx.MultiDiGraph, keep_classes: list[str]) -> gpd.GeoDataFrame`**
    - Columns `osm_way_id: str`, `highway: str`, `geometry: LineString`, in the projected CRS.
    - One row per physical edge: u→v and v→u become one row, via a key of `frozenset((u, v))` plus the geometry's rounded endpoints.
    - A missing geometry becomes a straight line between the node coordinates.
    - A list-valued `highway` or `osmid` takes the first element.
  - **`curves.extract_curves(edges: gpd.GeoDataFrame, cfg: dict) -> gpd.GeoDataFrame`**
    - Columns: `curve_id` (str, `"C0001"`…), `geometry` (LineString of the inclusive vertex range), `osm_way_id`, `highway`, `radius_m`, `radius_3pt_m`, `deflection_deg` (abs), `direction` (`"L"`/`"R"`), `length_m`, `n_vertices`, `fit_rms_m`, `confidence`.
    - Same CRS as `edges`.
  - **`fetch_roads.density_report(edges: gpd.GeoDataFrame, curves: gpd.GeoDataFrame) -> dict`**
    - Keys: `median_vertex_spacing_curved_m`, `share_curves_ge4_vertices`, `n_curves`, `n_edges`, `passed` (bool).
    - `passed` is true when spacing ≤ 25 and share ≥ 0.60.

- [ ] **Step 1: Write the failing tests**

Build a tiny `nx.MultiDiGraph` by hand, in a UTM CRS (`graph["crs"] = "EPSG:32644"`). It has:
- one 90° R=150 arc edge, stored as u→v and v→u with reversed geometry;
- one straight edge without a `geometry` attribute;
- one `residential` arc edge.

Tests:
- `test_road_edges_dedupes_two_way`: the arc appears once.
- `test_road_edges_missing_geometry_ok`: the straight edge is present as a 2-point LineString.
- `test_road_edges_filters_classes`: the residential edge is absent.
- `test_extract_curves_one_curve`:
  - exactly 1 row;
  - `radius_m` within 5% of 150;
  - `confidence == "high"`;
  - `direction` is in {"L","R"};
  - `curve_id == "C0001"`.
- `test_density_report_pass_and_fail`:
  - with dense arcs, `passed` is True;
  - after resampling arcs to 3 vertices, `passed` is False.

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `pytest tests/test_extract.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement**

- `load_graph` uses `ox.graph_from_place(cfg["place"], network_type="drive", simplify=True)`, or `ox.graph_from_polygon` when `boundary_file` is set (read it with geopandas, union all geometries).
- Use `ox.save_graphml` / `ox.load_graphml` for the cache.
- `extract_curves` loops over the edges:
  - `xy = np.asarray(geom.coords)`;
  - `segment_curves(...)`;
  - `fit_circle_kasa` on `xy[s:e+1]`;
  - `min_three_point_radius`;
  - then the confidence.

- [ ] **Step 4: Run the tests and confirm they pass**

Run: `pytest tests/test_extract.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: road fetch, curve extraction, density go/no-go"
```

---

### Task 4: Drive logs and curve traversals

**Files:**
- Create: `curvesafe/drive_speeds.py`
- Test: `tests/test_drive_speeds.py`

**Interfaces:**
- Consumes: the `extract_curves` output (projected GeoDataFrame).
- Produces:
  - **`load_log(path: Path, cfg: dict) -> pd.DataFrame`**
    - Columns `time` (UTC, tz-aware), `lat`, `lon`, `speed_kmh`, `accuracy_m`, `drive_id` (the file stem).
    - CSV uses `cfg["drive"]["csv_columns"]` and `speed_unit` (`m/s` is multiplied by 3.6; `km/h` is used as is).
    - GPX uses gpxpy: `point.speed` if present, else the `<speed>` extension. If neither is found, raise `ValueError("no recorded speed in GPX")`. Do not silently derive speed from positions.
  - **`clean_log(df, cfg) -> pd.DataFrame`**
    - Drop rows where `accuracy_m > max_accuracy_m`.
    - Drop rows where `|Δspeed|/Δt > max_speed_jump_kmh_per_s`.
    - Drop NaN speeds.
  - **`project_log(df, crs) -> gpd.GeoDataFrame`**
    - Adds `x`, `y`, `heading_deg` (from consecutive projected positions, forward difference; the last point copies the previous value), `cum_dist_m`.
  - **`find_traversals(log: gpd.GeoDataFrame, curves: gpd.GeoDataFrame, cfg: dict) -> pd.DataFrame`**
    - Columns `curve_id`, `drive_id`, `t_start`, `t_end`, `v_curve_kmh`, `v_approach_kmh`, `r_gps_m`, `is_night`.
    - An empty input gives an empty frame with these columns.
  - **`is_night(t: pd.Timestamp, lat: float, lon: float) -> bool`**
    - Uses astral sunrise and sunset. It is true when the time falls before sunrise or after sunset.

Rules for `find_traversals`:
- **Membership.** A point belongs to a curve when both hold:
  - its distance to the curve geometry is ≤ `buffer_m`;
  - `min(|h − d|, |h − d − 180|) mod 360 ≤ heading_tol_deg`, where `d` is the curve's local direction at the nearest point. Either travel direction counts.
- **Traversal.** A maximal run of consecutive member points of one curve, with at least 2 points, is one traversal.
- **`v_curve_kmh`.** The maximum speed within the run.
- **`v_approach_kmh`.** The median speed of the points whose `cum_dist_m` lies within `[entry − 150, entry − 50]`. If there are no such points, it is NaN.
- **`r_gps_m`.** The run's path length divided by the absolute unwrapped heading change in radians. If the change is below 10°, it is NaN.

- [ ] **Step 1: Write the failing tests**

Use a synthetic projected curve of R=150 and 90°, and a synthetic track along it at 1 Hz. The track runs 20 m/s on the approach and 15 m/s in the curve, with 200 m of straight before.

- `test_load_csv_converts_ms_to_kmh` uses a tmp CSV.
- `test_load_gpx_without_speed_raises`.
- `test_clean_drops_bad_accuracy_and_jumps`.
- `test_find_traversals_one_pass`:
  - 1 row;
  - `v_curve_kmh ≈ 54` (abs 1);
  - `v_approach_kmh ≈ 72` (abs 1);
  - `r_gps_m` within 10% of 150.
- `test_find_traversals_reverse_direction_counts`: the reversed track also gives 1 row.
- `test_find_traversals_far_track_empty`: a track offset 100 m gives an empty frame with the exact columns.
- `test_find_traversals_empty_log`: an empty log gives an empty frame with the exact columns.
- `test_is_night`: Chennai coordinates (13.08, 80.27):
  - 2026-12-15T06:30Z (12:00 IST) → False;
  - 2026-12-15T16:30Z (22:00 IST) → True.

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `pytest tests/test_drive_speeds.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement as specified above**

For membership, use `curves.sindex.query(points, predicate="dwithin", distance=buffer_m)` (shapely 2 / geopandas ≥ 0.14).

- [ ] **Step 4: Run the tests and confirm they pass**

Run: `pytest tests/test_drive_speeds.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: GPS log loading and curve traversals"
```

---

### Task 5: Ranking and treatment tiers

**Files:**
- Create: `curvesafe/rank.py`
- Test: `tests/test_rank.py`

**Interfaces:**
- Consumes: `extract_curves` output, `find_traversals` output (possibly empty), `safe_band`, `expected_approach_speed`.
- Produces:
  - `TREATMENTS: dict[int, str]`, with the exact strings from Global Constraints.
  - `assign_tier(gap_kmh: float, thresholds: list[float]) -> int`. A NaN gap returns 0.
  - **`rank_curves(curves: gpd.GeoDataFrame, traversals: pd.DataFrame, cfg: dict) -> gpd.GeoDataFrame`**
    - Adds the columns `v_safe_low`, `v_safe_high`, `speed_in`, `speed_source` (`measured`/`modelled`), `speed_provenance`, `gap_kmh`, `overspeed_kmh` (NaN if not driven), `n_traversals`, `any_night`, `tier`, `treatment`, `rank` (1-based).
    - Sorted per Global Constraints.
    - A curve counts as `measured` only if at least one traversal has a non-NaN `v_approach_kmh`.

- [ ] **Step 1: Write the failing tests**

- `test_assign_tier_boundaries`:
  - 7.9 → 0;
  - 8 → 1;
  - 16 → 2;
  - 24 → 3;
  - 32 → 4;
  - nan → 0.
- `test_rank_modelled_when_no_traversals`:
  - every row has `speed_source == "modelled"`;
  - `speed_in == 69.7`;
  - `overspeed_kmh` is NaN.
- `test_rank_measured_uses_median_approach`: traversals with v_approach 60 and 80 give `speed_in == 70`.
- `test_rank_gap_uses_approach_not_curve_speed`: a curve with v_approach 80 and v_curve 40 has `gap_kmh == 80 − v_safe_high`.
- `test_sort_tier_first`:
  - a measured, high-confidence tier-0 curve ranks below a modelled, low-confidence tier-4 curve;
  - when the tier and gap are equal, high confidence ranks before low.
- `test_no_lamm_column`: there is no column name containing `"lamm"`.

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `pytest tests/test_rank.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement**

- [ ] **Step 4: Run the tests and confirm they pass**

Run: `pytest tests/test_rank.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: gap, treatment tiers and ranking"
```

---

### Task 6: Validation metrics

**Files:**
- Create: `curvesafe/validate.py`, `data/ground_truth.example.csv`
- Test: `tests/test_validate.py`

**Interfaces:**
- Consumes: the ranked curves (projected) and the traversals.
- Produces:
  - **The ground-truth CSV schema**
    - Columns: `gt_id, stretch_id, kind, lat1, lon1, lat2, lon2, lat3, lon3`.
    - `kind` is `curve` or `straight`.
    - For a curve, the three points are entry, middle and exit on the centreline.
    - For a straight, point 1 is the start and point 3 the end; point 2 can be empty.
  - **`load_ground_truth(path: Path, crs) -> gpd.GeoDataFrame`**
    - Adds `gt_radius_m` (three-point circle, curves only) and `geometry` (a LineString through the points), in the projected CRS.
  - **`evaluate(curves: gpd.GeoDataFrame, traversals: pd.DataFrame, gt: gpd.GeoDataFrame) -> dict`**
    - Keys:
      - `n_gt_curves`, `n_gt_straights`;
      - `identification_rate`: the share of GT curves whose middle point lies within 20 m of some detected curve;
      - `false_curve_rate_straights`: the share of GT straights intersecting the 10 m buffer of any detected curve;
      - `radius_mape`, `radius_median_abs_err_m`;
      - `radius_mape_by_confidence` (dict);
      - `gps_vs_map_radius_mape` (None if there is no driven curve);
      - `v_curve_vs_tottadi_mae_kmh` (None if not driven);
      - `day_night_counts`;
      - `worst_radius_cases`: the top 5 as a list of dicts.
  - **`write_metrics_md(m: dict, path: Path, meta: dict) -> None`**
    - `meta` holds the place, the OSM fetch time, the config hash and the git commit.
    - The file always includes a "Known failure cases" section and a "Limitations" section with these fixed bullets:
      - one drive ≠ V85;
      - V_safe is the IRC design equation;
      - modelled curves are ranked effectively by radius;
      - superelevation is unknown and a band is used;
      - curves are split at OSM edge boundaries.

- [ ] **Step 1: Write the failing tests**

Use synthetic detected curves plus GT rows built from the same arcs, with one GT curve missed and one straight that has a false curve.

- `test_identification_rate`: 2 of 3 → 0.667 (abs 0.01).
- `test_false_curve_rate`: 1 of 2 → 0.5.
- `test_radius_mape_known`: detected 160 against gt 150 → 0.0667.
- `test_driven_metrics_none_when_no_traversals`.
- `test_metrics_md_has_required_sections`: the file contains "Known failure cases", "Limitations", and the phrase "IRC design-equation advisory speed".

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `pytest tests/test_validate.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement**

- [ ] **Step 4: Run the tests and confirm they pass**

Run: `pytest tests/test_validate.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: validation metrics and metrics.md"
```

---

### Task 7: CLI pipeline and outputs

**Files:**
- Create: `curvesafe/cli.py`, `curvesafe/__main__.py`
- Test: `tests/test_cli_smoke.py`

**Interfaces:**
- Consumes: everything above.
- Produces:
  - `python -m curvesafe check-density --config config.yaml` writes `outputs/density.json` and prints PASS or FAIL with both numbers.
  - `python -m curvesafe run --config config.yaml [--logs data/logs] [--ground-truth data/ground_truth.csv]` writes:
    - `outputs/curves.geojson` (EPSG:4326, every ranked column);
    - `outputs/ranking.csv` (no geometry, plus `lat`/`lon` of the curve midpoint, sorted by `rank`);
    - `outputs/traversals.csv`;
    - `outputs/drive_tracks.geojson` (the cleaned logs as EPSG:4326 points with `drive_id`, `time`, `speed_kmh`, `heading_deg`);
    - `outputs/metrics.md` (only if ground truth is given; otherwise a stub saying validation has not run yet);
    - `outputs/run_meta.json`.
  - `main(argv: list[str] | None = None) -> int`.
- Error rule: if `place` and `boundary_file` are both null, or the graph has 0 kept edges, print `ERROR: config 'place' ...` or `ERROR: no road edges ...` to stderr and return 2 without writing anything to `outputs/`.

- [ ] **Step 1: Write the failing tests**

Monkeypatch `fetch_roads.load_graph` to return the Task 3 hand-built graph.
- `test_run_writes_outputs` (tmp output dir): every file exists, `ranking.csv` rank 1 is the arc, and the GeoJSON CRS is 4326.
- `test_run_place_null_exits_2_and_writes_nothing`.
- `test_run_zero_edges_exits_2`.
- `test_run_without_logs_all_modelled`.

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `pytest tests/test_cli_smoke.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement**

Use argparse with an `--out` option that defaults to `outputs`.

- [ ] **Step 4: Run the full suite**

Run: `pytest -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: CLI pipeline and outputs"
```

---

### Task 8: Dashboard with drive replay

**Files:**
- Create: `curvesafe/replay.py`, `app.py`
- Test: `tests/test_replay.py`

**Interfaces:**
- Consumes: the files in `outputs/` only.
- Produces: `replay.upcoming_warning(x: float, y: float, heading_deg: float, curves: gpd.GeoDataFrame, lookahead_m: float = 300, min_tier: int = 2) -> dict | None`.
  - It returns `{"curve_id", "distance_m", "advisory_kmh"}` for the nearest curve with tier ≥ min_tier.
  - That curve's nearest point must be within `lookahead_m` and within ±45° of the heading, so it is ahead of the vehicle.
  - `advisory_kmh` is `v_safe_high` rounded down to the nearest 5.
  - It returns None otherwise.

- [ ] **Step 1: Write the failing tests**

- `test_warning_ahead_within_range`: a tier-3 curve 200 m ahead gives the expected dict, with `advisory_kmh` a multiple of 5.
- `test_no_warning_behind`: the same curve directly behind the vehicle gives None.
- `test_no_warning_low_tier`: a tier-1 curve gives None.
- `test_no_warning_out_of_range`: 400 m ahead gives None.

- [ ] **Step 2: Run the tests and confirm they fail, implement, then confirm they pass**

Run: `pytest tests/test_replay.py -v`
Expected: FAIL first, then PASS.

- [ ] **Step 3: Build `app.py` with four tabs**

1. **Map.** A folium map:
   - curves coloured by tier (0 grey, 1 yellow, 2 orange, 3 red, 4 dark red);
   - low-confidence curves drawn dashed;
   - Esri World Imagery as an optional base layer;
   - popups with the curve detail fields.
2. **Ranking.** `st.dataframe` with filters on tier, confidence and source, plus `st.download_button` for the CSV.
3. **Drive replay.**
   - Pick a drive from `drive_tracks.geojson`, with a time slider and a play button using `st.session_state` plus `st.rerun` at about 5 Hz.
   - Show the marker on the map.
   - When `upcoming_warning` returns a dict, show the banner `Curve ahead in {distance_m:.0f} m — slow to {advisory_kmh} km/h`.
4. **Metrics.** Render `metrics.md`.

The header line must say: "Speeds shown are IRC design-equation advisory speeds."

The `outputs/` files are in EPSG:4326, but `upcoming_warning` works in metres. So the app reprojects curves and tracks to `curves_gdf.estimate_utm_crs()` once, caches them with `st.cache_data`, and recomputes heading in that CRS.

- [ ] **Step 4: Check by hand**

Run: `streamlit run app.py`, after a `run` on real or test outputs.
Expected:
- all four tabs render;
- the replay banner appears before a tier ≥ 2 curve;
- the CSV downloads.

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: Streamlit dashboard with drive replay warning"
```

---

### Task 9: Real-data run, README and submission package

**Files:**
- Modify: `config.yaml` (place, terrain, any MoRTH limits verified from the PDF)
- Create: `README.md` (project; replaces the stub from Task 1), `data/ground_truth.csv`, `submission/idea.md`, `submission/deck-outline.md`, `submission/video-storyboard.md`

**Interfaces:**
- Consumes: the whole pipeline.

- [ ] **Step 1: Set `place` and `terrain` for the chosen district and run the density check**

Run: `python -m curvesafe check-density --config config.yaml`
Expected: PASS. If it FAILS, follow the spec's go/no-go fallback order (neighbouring district, then GeoSadak, then continue with low-confidence curves greyed out) and record the decision in `README.md`.

- [ ] **Step 2: Do the real drive**

- Record with GPSLogger in CSV format, at 1 s intervals.
- Copy the file to `data/logs/`.
- Fix `csv_columns` and `speed_unit` in `config.yaml` to match the real header.

- [ ] **Step 3: Digitise the ground truth**

Follow the spec's independent-sampling protocol: 3–4 stretches chosen **before** looking at the output, every curve of at least 15°, and 20 straights.

- [ ] **Step 4: Run the full pipeline**

Run: `python -m curvesafe run --config config.yaml --logs data/logs --ground-truth data/ground_truth.csv`
Expected: all outputs present, and `metrics.md` filled in with real numbers.

- [ ] **Step 5: Write the README**

It covers:
- setup (`uv venv`, install) and the one-command run;
- the method, with citations;
- the limitations, copied from `metrics.md`;
- credits for every dataset and library (osmnx MIT, OSM ODbL attribution, etc.).

- [ ] **Step 6: Write the submission documents**

- **`idea.md`.** Covers the theme, problem, road users and place, solution, novelty, impact, evidence and feasibility. Use only verified figures from `curvesafe-research.md`.
- **`deck-outline.md`.** At most 10 slides, opening with the novelty.
- **`video-storyboard.md`.** The six beats from spec §5.5, at most 2 minutes.

- [ ] **Step 7: Commit, then zip the repository**

```bash
git add -A && git commit -m "docs: real-district run, README and submission package"
git archive --format=zip -o ../curvesafe-submission.zip HEAD
```
