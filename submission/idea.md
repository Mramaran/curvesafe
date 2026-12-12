# CurveSafe: idea submission

CurveSafe finds the rural curves where vehicles arrive faster than the curve allows, before anyone dies there, using open maps and a phone.

- Team: Ember Syndicate (Thirumaran S L, Agila T, Bharathy K, Nirmal Raj S)
- Stage: working proof of concept, run on a real district
- Live dashboard: https://curvesafe.vercel.app
- Code: https://github.com/Mramaran/curvesafe
- Demo video (1:40): https://drive.google.com/file/d/1zmntkpZeFQ64j66Q6fz2oDWBxS-dIHye/view?usp=sharing

## 1. Theme

Safer Speeds on Rural Roads and Highways.

## 2. Problem definition

Rural areas account for 70.8% of India's road deaths, and over-speeding is linked to about 70% of crashes (2024 figures from the hackathon brief). A sharp bend at the end of a long straight is the classic over-speed trap: the driver carries straight-road speed into a curve whose safe speed is half that.

Today these bends are found after people die on them. Blackspot lists are built from three years of fatal crashes, iRAD and eDAR record crashes after the fact, and navigation-app curve alerts come from past crashes. Fleet ADAS such as iRASTE can find them earlier, but it needs paid hardware and only covers the corridors those fleets drive.

No cheap tool answers, for a whole district, which curves demand the biggest speed drop and what signage each one needs.

## 3. Road users and place

The people hurt are drivers and passengers of cars, buses and trucks, and two-wheeler riders, on two-lane state highways and major district roads.

The danger sits at sharp horizontal curves on rural main roads, above all a bend at the end of a long straight, where vehicles arrive fastest. It applies whenever a vehicle carries straight-road speed into the bend. Darkness and rain make it worse because the driver sees the bend later, which is why delineators and chevrons target curve visibility, and why the chevron evidence below is for dark conditions.

The demo district is Mayiladuthurai in Tamil Nadu. It lies in the Cauvery delta, where roads follow canals and field boundaries and bend sharply and often. The Tamil Nadu Police list of state-highway blackspots names two curve blackspots in this district: Achalpuram ("continuous S curve") and Vaitheeswarankoil ("sharp curve").

## 4. Proposed solution

CurveSafe is open-source Python with a web dashboard. It works in six steps.

1. It downloads the district's main rural roads from OpenStreetMap.
2. It finds every horizontal curve by bearing-change segmentation (Li et al. 2012, the Wisconsin CurveFinder method), fits a least-squares circle for the radius, and rates each curve's confidence by how densely OSM mapped it.
3. It computes the IRC design-equation advisory speed, V = √(127·R·(e+f)) with f = 0.15 (IRC:38, IRC:73).
4. It estimates how fast vehicles arrive. Where a phone GPS drive has been logged with a free app, it uses the measured speed. Elsewhere it takes the lowest of the legal limit (MoRTH S.O. 1522(E), 2018), an Indian two-lane V85 model (Tottadi & Mehar 2024) and the speed a vehicle can physically reach on the straight before the curve.
5. It ranks the gap between approach speed and safe speed and maps it to the MUTCD sign tiers: warning sign, advisory speed plate, delineators, chevrons. The ranked list downloads as a CSV work order.
6. The same curve data drives an in-cab "Curve ahead in 300 m, slow to 30 km/h" warning, which the dashboard shows by replaying a logged drive.

## 5. Novelty

CurveSafe ranks curves by their geometry and the speed drivers bring into them, so a curve can be flagged before its first fatal crash. It needs open maps and any phone; there are no ADAS units, radar or survey vehicles to buy. The demo district runs end to end in under 10 seconds once the map data is downloaded, and each curve comes out with a specific standard treatment that a road agency can cost.

The tool also says how far to trust it. Every assumed number in the config carries its source and a verified or unverified flag, every output lists its limitations, and a density check reports whether the local map is detailed enough before anyone relies on the ranking.

We found no deployed Indian system, and no past CoERS or Smart India Hackathon winner, that computes curve safe speeds against approach speeds from open maps.

## 6. Road safety impact

The target is fewer run-off-road and head-on crashes at rural curves, by bringing approach speeds down to each curve's safe speed before crashes build up there.

In a district pilot we would measure three things:

1. Speed at the curve. Phone GPS drives on the treated curves before and after the signs go up. CurveSafe already computes the measured approach speed for each curve, so the gap is the earliest direct measure. The aim is to bring every treated curve below the 8 km/h gap that triggers the first tier.
2. Crashes. iRAD and eDAR crash counts on treated curves against comparable untreated curves over the same years, for at least three years, the period blackspot lists use.
3. Coverage. The share of high- and medium-confidence tier 3 and tier 4 curves in the district that have been checked on site and treated.

The treatments are cheap and have been evaluated. In a US federal evaluation (FHWA-HRT-09-045), chevrons on curves cut dark-condition crashes by 24.5%. That is US evidence, and we do not claim the same reduction for India.

District Road Safety Committees and the State PWD would act on the ranked signage list for their own roads. State Transport Undertaking bus fleets can run the in-cab warning, and their logged drives turn modelled speeds into measured ones over time.

## 7. Evidence

### Harm

Rural roads had 70.8% of India's road deaths in 2024, and over-speeding is linked to about 70% of crashes (hackathon brief). On Tamil Nadu state highways, the police blackspot list (RTI reply 2016, covering 2013–15) names 7 sites where the cause is a curve, two of them in the demo district.

### Demo run

Mayiladuthurai district, main rural roads, OpenStreetMap data of 11 Dec 2026:

| | Count |
|---|---|
| Main rural road segments analysed | 2,605 |
| Curves found | 2,176 (230 high, 274 medium and 1,672 low confidence) |
| Tight junction-type corners set aside for site review | 102 |
| High/medium-confidence curves needing chevrons (tier 4) | 72 |
| High/medium-confidence curves needing delineators (tier 3) | 51 |

### Blackspot check

We compared the ranking with the 7 curve-caused sites in the Tamil Nadu Police list. The list gives place names only, and we could geocode 5 of the 7.

| Rule | Sites with a flagged curve nearby | Random road points with one nearby |
|---|---|---|
| Loose: tier ≥ 3 within 1 km | 5 of 5 | 89% |
| Strict: tier 4, high/medium confidence, within 300 m | 0 of 5 | 8% |

This neither supports nor contradicts the ranking. The list dates from 2013–15 and the sites may have been treated since, and geocoding a place name is uncertain by 0.5–2 km, which is wider than the strict radius. A real test needs the official MoRTH blackspot records with coordinates, which agencies hold.

### Satellite spot check

We looked at the top-ranked curves on Esri World Imagery by eye. Several are real sharp bends at the end of long straights, often at a village junction. On village "unclassified" roads the top hits were field-boundary farm tracks, so we excluded those roads from the demo.

### Limitations

Map detail is the main limit. In the demo district only 23% of detected curves have 4 or more mapped points, so most curves are low confidence, and CurveSafe reports this up front. The ranked list is meant as a screening list for a satellite or site check.

All demo speeds are modelled because no GPS drive has been logged yet, and one drive would give one driver's speed rather than V85. The radius-accuracy test against curves hand-measured on satellite imagery is built but has not been run, so we report no detection or radius accuracy.

The approach-speed model comes from plain-terrain two-lane highways. On ghat roads (tested on Kolli Hills) CurveSafe finds the hairpins correctly but overstates approach speeds.

Four values are our own assumptions rather than taken from a standard: acceleration of 1.0 m/s², a junction exit speed of 20 km/h, a 15 m tight-corner cut-off and a 60 m curve-split distance. Superelevation is unknown, so the safe speed is a band from e = 0 to 0.07, and the ranking uses the generous end.

## 8. Feasibility

The District Road Safety Committee would deploy it, with the State PWD or Highways Department, which already own curve signage on these roads. State bus fleets are the second user, for the in-cab warning and for logged drives.

It runs today on a laptop: Python 3.12, open-source libraries, 91 automated tests and a web dashboard. Code, data and setup steps are at https://github.com/Mramaran/curvesafe, and the demo district's dashboard is live at https://curvesafe.vercel.app.

Rough cost:

- Software and map data are free (open source code, OpenStreetMap).
- Each district needs an analyst's time to run it, which takes seconds, and to check the top-ranked curves on satellite imagery before site visits. We estimate about a day for the top 50.
- The treatments are standard IRC:67 signs, delineators and chevrons, bought through the PWD's normal road safety budget. CurveSafe's tiers tell them how many of each to cost.

Any district or state with OpenStreetMap roads can run it by changing one line of the config, and the density check shows where the map is too sparse to trust.

Next steps:

1. A one-day drive with a phone logger on the top-ranked corridor, to replace modelled speeds with measured ones.
2. A satellite check of the top 50 curves, to get accuracy figures.
3. The official MoRTH blackspot coordinates, which agencies hold, for a proper validation.
