# CurveSafe: research notes (papers and open source)

Compiled 11 Dec 2026. "Verified" means checked against the primary text. **UNVERIFIED** items must not go into the deck as fact.

## 1. Papers and standards

### Finding curves and measuring their radius from map lines
- **Li, Chitturi, Bill, Noyce 2012, TRR 2291 (Wisconsin CurveFinder)** ([PDF](https://files.topslab.wisc.edu/publications/2012/Automated%20Identification%20and%20Extraction%20of%20Horizontal%20Curve%20Information%20from%20Geographic%20Information%20System%20Roadway%20Maps%20(2291-10).pdf))
  - Method: splits the road line wherever the change in direction (bearing) between segments exceeds a threshold, calibrated at 1.25°.
  - Results: 96.7% of curves identified, 0 curves missed, 8 straight stretches falsely flagged as curves (Type-2 ratio 0.11).
  - Radius was checked on only 10 curves; the fit had slope 1.0153.
  - Weaknesses: misses long smooth curves where each bend is under 1°; sparse map points give too little to fit.
  - **We copy:** its segmentation method and its error-reporting format.
- **Bíl et al. 2018, ROCA, PLoS ONE 13(12):e0208407** ([link](https://pmc.ncbi.nlm.nih.gov/articles/PMC6306265))
  - Classifies each map point with a naïve Bayes model, then fits the radius by least squares.
  - 95% of 220 curves found.
  - **We copy:** least-squares radius fitting.
- **No study validates these methods on OSM data or on Indian roads.** Treat curves with only 3–4 map points as low-confidence.

### Measuring speed and radius from a phone, and checking advisory speeds
- **Tsai et al. 2026, FHWA-GA-26-2501 (Georgia DOT)** ([link](https://rosap.ntl.bts.gov/view/dot/91916))
  - Phone GPS plus motion sensors, compared against a laser survey.
  - About 95% of advisory speeds came within ±3 mph; RMSE 1.3–2.1 mph.
  - In repeat tests, one of five vehicles showed a constant offset caused by how the phone was mounted.
- **Bonneson et al. 2007, TTI 0-5439-P1** ([link](https://library.ctr.utexas.edu/hostedPDFs/tti/0-5439-P1.pdf))
  - The traditional ball-bank method is not repeatable: two technicians measured 7.3° and 8.2° on the same curve.
  - The GPS method needs updates at least once a second and curves that turn by at least 15°.

### Safe speed formula (verified, Indian standards)
- **IRC:73-1980:** R = V²/127(e+f), with f = 0.15.
  - e is the road's banking (superelevation); f is the side friction allowed.
  - Maximum e is 7% in plain and rolling terrain and 10% in hilly areas without snow.
  - Source: [IRC:73 PDF](https://law.resource.org/pub/in/bis/irc/irc.gov.in.073.1990.pdf).
- **IRC:38-1988:** f = 0.15. That is mud-covered-pavement friction of 0.2 divided by a safety factor of 1.5. Maximum e is 7%. Source: [IRC:38](https://archive.org/details/gov.in.irc.038.1988).
- **MUTCD 11th edition (2023), US sign manual**
  - **§2C.59:** advisory speeds must come from an engineering study; a design-equation method is allowed. Drivers often go 7–10 mph above advisory speeds.
  - **Table 2C-4:** how big the speed drop into the curve is decides which signs to install:
    - 5 mph: markings or a warning sign.
    - 10 mph: a warning sign.
    - 15 mph: add delineators.
    - 20 mph or more: add chevrons.
  - Source: [MUTCD chapter 2C](https://mutcd.fhwa.dot.gov/pdfs/11th_Edition/Chapter2c.pdf).

### Indian model of how fast people actually drive curves
- **Tottadi & Mehar 2024 (NIT Warangal), Frontiers in Future Transportation** ([DOI](https://doi.org/10.3389/ffutr.2024.1260051))
  - 24 curves on two-lane highways.
  - Mixed traffic: V85 = 78.5 − 215.19/√R, R² = 0.843 (V85 is the speed 85% of drivers stay under).
  - Radius stops mattering above about 600 m.
- **Jacob & Anjaneyulu 2013 (NIT Calicut):** models by vehicle class. Coefficients **UNVERIFIED**.

### Evidence that fixing curves saves lives
- **Lamm consistency criteria** ([FHWA-HRT-17-098](https://www.fhwa.dot.gov/publications/research/safety/17098/004.cfm))
  - Compares the V85 drop from one road section to the next.
  - Good: a drop of ≤9.7 km/h. Poor: a drop of more than 19.3 km/h.
  - The thresholds were set from crash data.
- **Srinivasan et al. 2009, FHWA-HRT-09-045** ([link](https://www.fhwa.dot.gov/publications/research/safety/09045))
  - Chevrons cut night-time crashes by 24.5% (crash modification factor ≈ 0.755).
  - Upgraded signing in Connecticut cut total crashes by 17.8%.
  - Benefit-to-cost ratios: 8.6–45.9 in Washington, 19.1–102.3 in Connecticut.
- **FHWA CMF Clearinghouse, entry 73:** combined curve-and-advisory-speed sign, crash modification factor 0.87 (3 stars). The crash type it applies to is **UNVERIFIED**.
- **Curves needing a 10 km/h slowdown have about 3× the crash rate:** **UNVERIFIED**. Found only in a summary article, not the primary report.
- **India:** no curve-only crash share found. MoRTH 2022 reports curved, potholed and steep roads together at 13.8% of crashes.

### Quality of Indian map data
- No peer-reviewed study of OSM positional accuracy on Indian rural roads.
- The PMGSY/GeoSadak rural road lines are open under an OSM-compatible licence ([wiki](https://wiki.openstreetmap.org/wiki/India/PMGSY_rural_connectivty_data_import)).

## 2. Open-source survey (metadata checked 11 Dec 2026)

No maintained project does curve radius, advisory speed and driven speed together. We write those three steps ourselves.

| Project | Licence | State | Use |
|---|---|---|---|
| [osmnx](https://github.com/gboeing/osmnx) | MIT | v2.2.0 (Nov 2026), 5.9k★ | **Use.** Download district roads with full geometry and road-type tags |
| [adamfranco/curvature](https://github.com/adamfranco/curvature) | GPL-3 | Active, 271★ | **Use the method only, not the code.** Three-point circle radius and grouping; it scores twistiness, not per-curve radius |
| [mappymatch](https://github.com/NatLabRockies/mappymatch) (NREL) | BSD-3 | v0.7.1, pure Python | **Use.** Snaps GPS traces to osmnx roads (LCSSMatcher), no server needed |
| [pyvalhalla](https://pypi.org/project/pyvalhalla/) | MIT | 3.9.3, wheels for Python 3.12+ | **Fallback.** Valhalla map matching; returns OSM way IDs |
| OSRM match | BSD-2 | Active | Only via Docker; more moving parts |
| GoTrackIt | MIT | v0.3.26 | Backup matcher; documentation is in Chinese |
| FMM | Apache-2 | Needs Boost/GDAL/SWIG builds | **Avoid.** Too heavy to build in 25 h |
| leuvenmapmatching | Apache-2 | Stale since 2022 | **Avoid** |
| KDOT HorizontalCurve, SafeCurves | No licence / 2015 | Dead | **Avoid** |
| gpxpy, pandas | Apache-2 / BSD | Stable | Read the GPS logs |
| movingpandas | BSD-3 | v0.23.0 | Optional: smooth trajectories, split trips |
| folium + streamlit-folium | MIT | v1.0.0 / v0.28.1 | **Use.** Map dashboard |

**GPS speed:** use the speed the logger app records (from GPS Doppler), not speed computed from point-to-point positions. At one reading a second, computed speed is noisy exactly on curves.

## 3. Methodology to adopt
1. **Find curves.** Add extra points along each road only to measure direction changes. Split the road where the change exceeds 1–1.5° (as in Li 2012), and keep only bends that turn ≥15° in total. Count the original map points per curve; fewer than 4 means low confidence.
2. **Measure the radius.** Fit a circle to each curve's original map points by least squares (Kasa or Taubin method). Cross-check against a three-point circle and against the radius traced by the GPS log. If they disagree, mark the radius uncertain.
3. **Safe speed.** V_safe = √(127·R·(e+f)) with f = 0.15 (IRC). Banking (e) on rural roads is unknown, so report a range: e = 0 (worst case) up to 0.07. Call the result an *IRC design-equation advisory speed*, not a measured friction limit.
4. **Gap.**
   - Driven curve speed minus V_safe.
   - Speed drop needed on entry, mapped to the MUTCD 2C-4 sign tiers (≈8 / 16 / 24 / 32 km/h).
   - A Lamm consistency class for each curve.
   - Be explicit that one drive is one driver's speed, not V85.
5. **Validate.**
   - Draw 50 or more curves by hand on satellite imagery. Report how many curves were found, how many straight stretches were falsely flagged, and the radius error (MAPE).
   - Compare radius from the map with radius from the GPS log.
   - Compare driven speeds with the Tottadi & Mehar model.
   - Report day and night separately.
