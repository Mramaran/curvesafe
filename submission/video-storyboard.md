# CurveSafe: 2-minute demo video storyboard

Everything shown must run from the repository (hackathon rule). Record your screen while running these commands:

```bash
.venv/bin/python -m curvesafe check-density
.venv/bin/python -m curvesafe run
.venv/bin/streamlit run app.py
```

| Time | Screen | Voice-over (summary) |
|---|---|---|
| 0:00–0:15 | Title card; statistic: rural roads have 70.8% of road deaths | A long straight, then a sharp bend: the classic over-speed trap. Today we find these bends only after people die there. |
| 0:15–0:35 | Terminal: `check-density`, then `run` finishing in seconds | CurveSafe reads the district's roads from OpenStreetMap and tells you up front how good the map data is. Here only 23% of curves are well mapped, and it says so. |
| 0:35–1:00 | Dashboard map tab, tiers coloured, zoom to the top curve, switch to the satellite layer | Every curve gets a radius and an IRC safe speed. The redder the curve, the bigger the speed drop needed. Here is a sharp bend at the end of a long straight. |
| 1:00–1:15 | Ranking tab: filter tier 4, high/medium; download the CSV | The district gets a work order: which curves need chevrons, delineators or an advisory speed plate. |
| 1:15–1:35 | Drive replay tab, press Play; "Curve ahead … slow to 30 km/h" banner | The same data drives an in-cab warning for bus and truck drivers. *(Use your own logged drive. If there is none, show replay only with a log you recorded yourself; do not present synthetic data as a real drive.)* |
| 1:35–1:50 | Metrics tab and limitations; blackspot table | We report our limits: modelled speeds, map gaps, and a blackspot check that is inconclusive on 2016 data. |
| 1:50–2:00 | Deployment slide | Open data, open source, a laptop: ready for a district pilot. |
