# CurveSafe: demo video script (target 1:50, hard limit 2:00)

The hackathon rules allow at most 2 minutes, and everything shown must run from the repository.

**Recording targets**
- About 270 words of narration at a calm 145 words per minute, which is about 1:52.
- Screen recording at 1080p.
- Upload to Google Drive with viewing access set to "Anyone with the link".

## Before you record

Run these once, so every screen is ready and nothing waits on a download during recording:

```bash
.venv/bin/python -m curvesafe check-density
.venv/bin/python -m curvesafe run
.venv/bin/streamlit run app.py
```

Have three windows ready:
- **A terminal** with large font, for scene 2.
- **The dashboard** at http://localhost:8501, for scenes 3–5.
- **The pitch deck PDF** (`submission/deck/curvesafe-deck.pdf`), for scenes 1, 5 (fallback), 6 and 7.

**Drive replay (scene 5) only with a drive you logged yourself.** Use a GPSLogger CSV in `data/logs/`, then re-run with `--logs data/logs`. If you have no real drive yet, use the deck fallback written in scene 5. Never show generated test data as a real drive.

## Script

| # | Time | Screen | Narration |
|---|---|---|---|
| 1 | 0:00–0:18 | Deck slide 1 (cover), then slide 2 (the problem) | A long straight road. Then a sharp bend. Drivers carry seventy kilometres an hour into a curve that is only safe at half that. Rural roads account for seventy point eight percent of India’s road deaths, and today we only find these bends after people die on them. |
| 2 | 0:18–0:40 | Terminal: run `check-density`, then `run`, and let the output print | This is CurveSafe. It reads a district’s roads from OpenStreetMap, finds every curve and fits its radius. First it checks the map itself: here in Mayiladuthurai, only twenty-three percent of curves are well drawn, and it says so up front. Then the whole district runs in under ten seconds. |
| 3 | 0:40–1:05 | Dashboard, Map tab → zoom to the canal-side bend at 11.219° N, 79.661° E (curve C0407) → switch the layer control to Satellite → click the curve to open its popup | Each curve gets an Indian Roads Congress safe speed. Then we estimate how fast vehicles arrive, from the speed limit, an Indian speed model, and the length of the straight before it. This canal-side bend has a fifty-five metre radius and is safe below forty. After a three-hundred-metre straight, we expect vehicles at seventy. That thirty kilometre drop means it needs delineators. |
| 4 | 1:05–1:18 | Dashboard, Ranking tab: filter Tier 4 and confidence high and medium → click **Download work order (CSV)** | Across the district, seventy-two well-mapped curves need chevrons, and fifty-one need delineators. The district road safety committee gets a ranked work order it can download and cost. |
| 5 | 1:18–1:31 | **With your own logged drive:** Drive replay tab → press Play until the warning banner appears. **Without one:** deck slide 4, zoomed on the “In-cab warning” card | The same data drives an in-cab warning for bus drivers: curve ahead in three hundred metres, slow to thirty. Every logged trip turns a modelled speed into a measured one. |
| 6 | 1:31–1:46 | Deck slide 8 (honest results) | We are honest about the limits. Speeds are modelled until we log drives, rural map data is thin, and our check against old police blackspot lists was inconclusive. Every number and assumption is sourced in the repository. |
| 7 | 1:46–1:55 | Deck slide 10 (next steps), then hold on the cover | Open data, open source, and a laptop. CurveSafe: find the deadly curves before anyone dies on them. |

## If you run long

Cut in this order until the video is under 2:00:
1. In scene 3, drop the sentence “Then we estimate how fast vehicles arrive, from the speed limit, an Indian speed model, and the length of the straight before it.” This saves about 7 s.
2. In scene 6, drop “Every number and assumption is sourced in the repository.” This saves about 3 s.
3. Shorten scene 5 to the warning sentence only. This saves about 4 s.

## Fact check (every claim in the narration)

| Claim | Source in this repository |
|---|---|
| 70.8% of road deaths on rural roads | Hackathon brief, 2024 figures (`docs/hackathon-brief.md`) |
| 23% of curves well drawn | `outputs/density.json`, share of curves with 4 or more turning points: 0.23 |
| District runs in under ten seconds | Measured: about 9 s with the map already downloaded (the first download takes longer) |
| 55 m radius, safe below 40, 300 m straight, 70 km/h, 30 km/h drop, delineators | `outputs/ranking.csv`, curve C0407: R 55.2 m, safe speed 32–39 km/h, straights 189 m and 324 m, modelled approach 69.7 km/h, gap 30.4 km/h, tier 3 |
| 72 need chevrons, 51 need delineators | `outputs/ranking.csv`: high/medium confidence, tight corners excluded, tier 4 and tier 3 |
| Speeds are modelled | `outputs/run_meta.json`: 0 traversals |
| Blackspot check inconclusive | `outputs/blackspot_check_*/blackspot_check.md` |

If you re-run the pipeline after changing the config or the map data, re-check these numbers before recording.
