# CurveSafe: pitch deck outline (first plan, 10 slides; the final deck has 11, adding a team slide)

1. **Find the deadly curves before anyone dies on them.**
   - CurveSafe: open maps plus a phone.
   - Theme: Safer Speeds on Rural Roads and Highways.

2. **The trap.**
   - Long straight, sharp bend, driver still at straight-road speed.
   - Rural roads: 70.8% of road deaths; over-speeding linked to about 70% of crashes (2024, hackathon brief).
   - Today's lists find these bends only after three years of deaths.

3. **What exists and what it misses.**
   - iRASTE needs fleet ADAS hardware.
   - iRAD and blackspot lists are reactive.
   - Navigation alerts are tied to past crashes.
   - None computes a safe speed per curve district-wide.

4. **How it works** (pipeline diagram):
   - OSM roads → curve detection and radius → IRC safe speed;
   - approach speed (phone GPS or modelled) → gap → treatment tier;
   - output: work order and in-cab warning.

5. **The science is standard, not invented.**
   - Li 2012 bearing segmentation.
   - IRC:73 V = √(127R(e+f)), with f = 0.15.
   - MoRTH 2018 speed limits.
   - Tottadi & Mehar 2024 V85.
   - MUTCD Table 2C-4 treatment tiers.

6. **Demo: Mayiladuthurai district** (map screenshot).
   - 2,176 curves on 2,605 main-road segments.
   - 72 high/medium-confidence curves need chevrons.
   - 102 tight corners set aside for site review.

7. **One curve, end to end** (satellite and dashboard side by side).
   - Radius, safe speed, approach speed, the straight before it, gap and treatment.
   - Drive replay: "Curve ahead in 134 m, slow to 30 km/h".

8. **Honest results.**
   - The data-quality check fails in the demo district: only 23% of curves are well mapped, and the tool says so.
   - Blackspot check: inconclusive with the 2016 place-name list; we show the chance rate.
   - Limits on hill roads and the assumptions are listed.

9. **Deployment.**
   - District Road Safety Committee / PWD: a ranked signage work order (CSV).
   - STU bus fleets: in-cab warning, and their GPS logs turn modelled speeds into measured ones.
   - Cost: open data, open source, a laptop.

10. **Next 30 days.**
    - One corridor drive for measured speeds.
    - 50-curve satellite accuracy test.
    - Official MoRTH blackspot coordinates for validation.
    - Pilot with one district.
