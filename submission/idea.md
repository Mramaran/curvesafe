# CurveSafe: idea submission

- **Theme:** Safer Speeds on Rural Roads and Highways
- **One line:** Find the rural curves where vehicles arrive faster than the curve allows, before anyone dies there, using only open maps and a phone.
- **Team:** Ember Syndicate (Thirumaran S L, Agila T, Bharathy K, Nirmal Raj S)
- **Current stage:** working proof of concept, run on a real district. Code: https://github.com/Mramaran/curvesafe
- **Demo video (1:40):** https://drive.google.com/file/d/1zmntkpZeFQ64j66Q6fz2oDWBxS-dIHye/view?usp=sharing

## 1. Problem definition

The hackathon brief gives the 2024 figures:

- rural areas account for **70.8%** of India's road deaths;
- over-speeding is linked to about **70%** of crashes.

A sharp bend at the end of a long straight is the classic over-speed trap. The driver arrives at straight-road speed into a curve whose safe speed is half that.

Today these places are found **after** people die there:

- blackspot lists are built from three years of fatal crashes;
- iRAD/eDAR record crashes after the fact;
- navigation-app curve alerts are tied to past crashes.

Fleet ADAS (for example iRASTE) can find them earlier, but it needs paid hardware and covers only the corridors those fleets drive.

What is missing is a cheap, district-wide answer to one question: **which curves demand the biggest speed drop, and what signage does each need?**

## 2. Road users and place

- **Who gets hurt:** drivers and passengers of cars, buses and trucks, and two-wheeler riders on two-lane state highways and major district roads.
- **Where:** at sharp horizontal curves on rural main roads, above all a bend at the end of a long straight, where vehicles arrive fastest.
- **When:** whenever a vehicle carries straight-road speed into the bend. Darkness and rain make it worse because the bend is seen later; this is why the treatments below (delineators, chevrons) target curve visibility, and the chevron evidence is for dark conditions.
- **Demo place:** Mayiladuthurai district, Tamil Nadu. It is in the Cauvery delta, where roads follow canals and field boundaries and are full of sharp bends. The Tamil Nadu Police list of state-highway blackspots names two curve blackspots in this district: Achalpuram ("continuous S curve") and Vaitheeswarankoil ("sharp curve").

## 3. Proposed solution

CurveSafe is open-source Python with a web dashboard.

1. **Download the roads.** The district's main rural roads come from OpenStreetMap.
2. **Find every horizontal curve and fit its radius.**
   - Curves are found by bearing-change segmentation (Li et al. 2012, the Wisconsin CurveFinder method).
   - The radius comes from a least-squares circle.
   - Each curve gets a confidence level from how densely OSM mapped it.
3. **Compute the safe speed.** This is the IRC design-equation advisory speed, V = √(127·R·(e+f)), with f = 0.15 (IRC:38, IRC:73).
4. **Estimate how fast vehicles arrive.**
   - **Measured:** from any phone GPS drive logged with a free app.
   - **Modelled:** the lowest of three values:
     - the legal limit (MoRTH S.O. 1522(E), 2018);
     - an Indian two-lane V85 model (Tottadi & Mehar 2024);
     - the speed a vehicle can physically reach on the straight before the curve.
5. **Rank the gap and assign a treatment.** The gap (approach speed minus safe speed) maps to the MUTCD sign tiers:
   - warning sign;
   - advisory speed plate;
   - delineators;
   - chevrons.

   The ranked list downloads as a CSV work order.
6. **In-cab warning.** The same curve layer drives a "Curve ahead in 300 m, slow to 30 km/h" warning, shown in the dashboard by replaying a logged drive.

## 4. Novelty

- **Before crashes, not after.** Ranking is by geometry and speed, not by fatal history.
- **No hardware.** Open maps plus any phone; no ADAS units, radar or survey vehicles.
- **District-wide in seconds.** The demo district runs end to end in under 10 seconds once the map data is downloaded.
- **An actionable output.** Each curve gets a specific, standard treatment, not just a heat map.
- **Honest by construction.**
  - Every assumed number carries its source and a verified/unverified flag.
  - Every output lists its limitations.
  - The tool checks whether the local map data is good enough before you trust it.

We found no deployed Indian system, and no past CoERS or Smart India Hackathon winner, that computes curve safe speeds against approach speeds from open maps.

## 5. Road-safety impact

**Target outcome.** Fewer run-off-road and head-on crashes at rural curves, by bringing approach speeds down to each curve's safe speed before the first crash rather than after the third year of crashes.

**How we measure it** (in a district pilot):

1. **Speed at the curve.** Phone GPS drives before and after the signs go up, on the treated curves. CurveSafe already computes the measured approach speed per curve, so the gap (approach minus safe speed) is the direct, early measure; the aim is to bring every treated curve below the 8 km/h first-tier gap.
2. **Crashes.** Crash counts from iRAD/eDAR on treated curves against comparable untreated curves, over the same years, for at least three years (the period blackspot lists use).
3. **Coverage.** The share of high- and medium-confidence tier-3 and tier-4 curves in the district that have been verified on site and treated.

**Why the treatments should work:**

- **Treatments are cheap and proven.** In a US federal evaluation (FHWA-HRT-09-045), chevrons on curves cut dark-condition crashes by 24.5%. This is US evidence and we do not claim the same reduction in India.
- **Who acts on it:**
  - District Road Safety Committees and State PWD get a ranked, costed-by-tier signage list for their own roads.
  - State Transport Undertaking bus fleets can run the in-cab warning and contribute logged drives, which turns modelled speeds into measured ones over time.

## 6. Evidence

**Of harm.**

- Rural roads: 70.8% of India's road deaths in 2024; over-speeding linked to about 70% of crashes (hackathon brief).
- Curves kill on Tamil Nadu state highways: the Tamil Nadu Police blackspot list (RTI reply, 2016, 2013–15 data) names 7 sites where the cause is a curve, two of them in the demo district.

**From the demo run (Mayiladuthurai, OSM data of 11 Dec 2026).**


| | Count |
|---|---|
| Main rural road segments analysed | 2,605 |
| Curves found | 2,176 (230 high, 274 medium and 1,672 low confidence) |
| Tight junction-type corners set aside for site review | 102 |
| High/medium-confidence curves needing chevrons (tier 4) | 72 |
| High/medium-confidence curves needing delineators (tier 3) | 51 |

**Blackspot sanity check.** We compared the ranking with the 7 curve-caused blackspots in the Tamil Nadu Police list of state-highway blackspots (RTI reply, 2016). That list has place names only, and 5 of the 7 could be geocoded.

| Rule | Sites with a flagged curve nearby | Random road points with one nearby |
|---|---|---|
| Loose: tier ≥ 3 within 1 km | 5 of 5 | 89% |
| Strict: tier 4, high/medium confidence, within 300 m | 0 of 5 | 8% |

**This data neither supports nor contradicts the ranking.**

- The list dates from 2013–15, and the sites may have been treated since.
- Place-name geocoding is uncertain by 0.5–2 km, which is wider than the strict radius.

The fix is the official MoRTH blackspot records with coordinates, which agencies hold.

**Satellite spot-check of top-ranked curves (by eye, Esri World Imagery):**

- Several are real sharp bends at the end of long straights, often at a village junction.
- On village "unclassified" roads, top hits were field-boundary farm tracks. Those roads were therefore excluded from the demo.

## 7. Honest limitations

- **Map data quality is the main limit.** In the demo district only 23% of detected curves have 4 or more mapped points, so most curves are low confidence. CurveSafe reports this instead of hiding it. The ranked list is a screening list for satellite or site verification, not a final verdict.
- **No measured speeds yet.** All demo speeds are modelled, because no GPS drive has been logged yet. One drive gives one driver's speed, not V85.
- **No accuracy figures yet.** The radius-accuracy test (curves hand-measured on satellite imagery) is built but has not been run, so we report no detection or radius accuracy.
- **The model is fitted to plain roads.** The approach-speed model comes from plain-terrain two-lane highways. On ghat roads (tested on Kolli Hills) CurveSafe correctly finds hairpins, but over-states approach speeds.
- **Assumptions, not from a standard:**
  - acceleration 1.0 m/s²;
  - junction exit speed 20 km/h;
  - tight-corner cut-off 15 m;
  - 60 m curve-split distance.
- **Superelevation is unknown,** so a band from e = 0 to 0.07 is used, and ranking uses the generous end.

## 8. Feasibility and next steps

- **Who deploys it:** the District Road Safety Committee, with the State PWD or Highways Department, which already own curve signage on these roads. State bus fleets (STUs) are the second user, for the in-cab warning and for logged drives.
- **Runs today on a laptop.** Python 3.12, open-source libraries, 91 automated tests, a web dashboard. Code, data and setup steps: https://github.com/Mramaran/curvesafe
- **Rough cost.**
  - Software and map data: free (open source, OpenStreetMap).
  - Per district: an analyst's time to run it (seconds) and to check the top-ranked curves on satellite imagery before site visits (our estimate: about a day for the top 50).
  - Treatments: standard IRC:67 signs, delineators and chevrons, bought through the PWD's normal road-safety budget; CurveSafe's tiers tell them how many of each to cost.
- **Scales without new hardware.** Any district or state with OpenStreetMap roads can run it by changing one line of the config; the map-density check says where the map is too sparse to trust.
- **Next steps:**
  1. A one-day drive with a phone logger on the top-ranked corridor turns modelled speeds into measured ones.
  2. A satellite check of the top 50 curves gives accuracy figures.
  3. Feed in the official MoRTH blackspot coordinates (available to agencies) for a proper validation.
