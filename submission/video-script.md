# CurveSafe: live demo video script (target 1:50, hard limit 2:00)

**Every shot is the real software running live:** the terminal and the CurveSafe dashboard. No slides, no mock-ups, no simulated data.

The hackathon rules allow at most 2 minutes, and everything shown must run from the repository.

**Recording targets**
- About 220 words of narration (about 1:32 at a calm 145 words per minute), leaving about 20 s for typing and clicking on screen.
- Total about 1:50.
- Screen recording at 1080p.
- Upload to Google Drive with viewing access set to "Anyone with the link".

## Two versions

| Version | Use it when | Scene 5 |
|---|---|---|
| **A — no drive yet** (default today) | `data/logs/` is empty | Live terminal: the real speed-limit and blackspot files |
| **B — with your drive** | You have logged a real GPSLogger drive | Live drive replay with the curve warning |

**Never use generated or test GPS data in the video.** Version B is only for a drive you recorded yourself.

## Before you record

```bash
# Version B only: put your GPSLogger CSV in data/logs/ first
.venv/bin/python -m curvesafe check-density
.venv/bin/python -m curvesafe run                      # Version B: add --logs data/logs
.venv/bin/streamlit run app.py
```

Set up two windows:
- **Terminal:** large font (about 20 pt), project folder open, screen cleared.
- **Browser:** the dashboard at http://localhost:8501, zoomed so the whole map shows.

For scene 3, use the Map tab's **Go to curve** box. Type `C0407` and press Enter. The map zooms to the canal-side bend on satellite imagery, highlights it, opens its popup, and shows its radius, safe speed, approach speed, speed drop and treatment underneath. Type `Whole` to return to the district view (scene 6). Shortcut: http://localhost:8501/?curve=C0407 opens the dashboard straight on that curve.

## Script

| # | Time | Live screen | Narration |
|---|---|---|---|
| 1 | 0:00–0:15 | Dashboard, Map tab, whole district visible, slider at tier 1 | A long straight road, then a sharp bend. Drivers carry seventy kilometres an hour into curves that are only safe at half that, and rural roads carry seventy point eight percent of India’s road deaths. CurveSafe finds those bends before anyone dies there. |
| 2 | 0:15–0:37 | Terminal: type and run `check-density`, then `run`; let both outputs print | It reads a district’s roads from OpenStreetMap, finds every curve and fits its radius. First it checks the map: here in Mayiladuthurai only twenty-three percent of curves are well drawn, and it says so. Then the whole district runs in under ten seconds. |
| 3 | 0:37–1:02 | Dashboard, Map tab: type `C0407` in **Go to curve** → map zooms to the bend with its popup open → scroll slightly to show the figures row (radius 55, safe speed 32–39, approach 70, speed drop 30, Tier 3) | Each curve gets an Indian Roads Congress safe speed and an expected approach speed. This canal-side bend has a fifty-five metre radius and is safe below forty. After a three-hundred-metre straight, we expect vehicles at seventy. That thirty kilometre drop means it needs delineators. |
| 4 | 1:02–1:18 | Dashboard, Ranking tab: set Tier to 4, confidence to high and medium → scroll the table → click **Download work order (CSV)** | Across the district, seventy-two well-mapped curves need chevrons and fifty-one need delineators. The district road safety committee gets a ranked work order it can download and cost. |
| 5A | 1:18–1:38 | **Version A.** Terminal: `grep -A3 legal_limits config.yaml`, then `head -12 outputs/blackspot_check_strict_300m_tier4/blackspot_check.md` | Every number has a source: these speed limits come from the 2018 transport ministry gazette. We also tested against old police blackspot lists, and the result was inconclusive. We report that rather than hide it. Speeds stay modelled until we log real drives. |
| 5B | 1:18–1:38 | **Version B.** Dashboard, Drive replay tab → choose your drive → Play until the red “Curve ahead … slow to …” banner appears | This is a real drive we logged with a phone. As the car nears a flagged curve, the same data raises an in-cab warning: curve ahead, slow down. Every logged trip turns a modelled speed into a measured one. |
| 6 | 1:38–1:52 | Dashboard, Map tab: type `Whole` in **Go to curve** to zoom back out to the whole district | Open data, open source, and a laptop. One district today, any district tomorrow. CurveSafe: find the deadly curves before anyone dies on them. |

**Version B note:** in scene 5B, read the distance and speed from the banner on screen. Say them only if they are clearly visible, for example “curve ahead in 180 metres, slow to 35”.

## If you run long

Cut in this order until the video is under 2:00:
1. In scene 6, drop “One district today, any district tomorrow.” This saves about 3 s.
2. In scene 5A, drop “We report that rather than hide it.” This saves about 2 s.
3. In scene 1, drop the deaths statistic clause. This saves about 5 s.

## Fact check (every claim in the narration)

| Claim | Source |
|---|---|
| 70.8% of road deaths on rural roads | Hackathon brief, 2024 figures (`docs/hackathon-brief.md`) |
| 23% of curves well drawn | `check-density` output on screen / `outputs/density.json` (0.23) |
| District runs in under ten seconds | Measured: about 9 s with the map already downloaded (the first download takes longer) |
| 55 m radius, safe below 40, 300 m straight, 70 km/h, 30 km/h drop, delineators | Curve C0407 popup / `outputs/ranking.csv`: R 55.2 m, safe speed 32–39 km/h, straights 189 m and 324 m, modelled approach 69.7 km/h, gap 30.4 km/h, tier 3 |
| 72 need chevrons, 51 need delineators | `outputs/ranking.csv`: high/medium confidence, tight corners excluded, tier 4 and tier 3 |
| Speed limits from the 2018 gazette | `config.yaml`, legal_limits_kmh: MoRTH S.O. 1522(E), verified |
| Blackspot check inconclusive | `outputs/blackspot_check_strict_300m_tier4/blackspot_check.md` (0 of 5 vs 8% chance; loose rule 5 of 5 vs 89%) |
| Speeds modelled (Version A) | `outputs/run_meta.json`: 0 traversals |

If you re-run the pipeline, re-check these numbers before recording. In Version B, the counts in scene 4 can change once measured speeds are included, so read them from the re-run.
