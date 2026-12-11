# Top 3 ideas: Road Safety Hackathon 2027 (software only)

Research date: 11 Dec 2026. Constraint: software only (phones, existing CCTV/dashcam footage, maps, public data). Submissions close 20 Dec 2026.

## How the ideas were picked

- **Novel relative to what already exists:** India already has blackspot analytics (iRASTE, iRAD/eDAR), expressway enforcement (NHAI ATMS), crash-zone alerts (Mappls), helmet/no-helmet AI cameras (Bengaluru ITMS, VIOLA, AI City Challenge) and the "nearest hospital" finder (RoadSoS, from the CoERS 2026 hackathon).
- **No hardware.**
- **A believable 8-day proof of concept** using public data.
- **Room for honest accuracy reporting:** the rules ask for results split by night, rain and rural conditions.
- **A clear deployment owner,** so the "real world" rule is easy to meet.

---

## 1. CurveSafe: safe speed for every rural curve, from map data and phones (Theme 1, Safer Speeds) ⭐ recommended

**Pitch.** Find the deadly curves before anyone dies on them.
- For every curve on a district's rural roads, compute the safe speed from its geometry.
- Compare it with the speed vehicles actually reach there, logged by phones in buses, ambulances or two-wheelers.
- Rank the curves with the biggest gap as a work order: chevrons, an advisory speed plate, rumble strips.
- The same speed layer drives an offline in-cab "curve ahead, slow to 40" warning for bus and truck drivers.

**Why it's new**

| Existing | What it lacks |
|---|---|
| iRASTE (IIIT-H, Telangana) | Needs ADAS hardware on fleet buses and only covers their corridors |
| iRAD/eDAR, Mappls alerts | Reactive: built from past crashes, gives no computed safe speed |
| IIT Guwahati / IIT Bombay curve model | Covers 285 curves on one 45 km NH stretch; no deployment found |
| Georgia DOT smartphone curve method | US only, agency vehicles |
| EU Intelligent Speed Assistance | Needs speed-limit maps; India's OSM `maxspeed` coverage looks under 1% (unverified forum estimate) |

No past CoERS or Smart India Hackathon winner found on rural safe speeds.

**8-day PoC**
1. Extract curves from OSM and PMGSY GeoSadak geometry for one district. Fit the radius per curve.
2. Compute the advisory speed from the standard formula v = √(127·R·(e+f)), using IRC design values for superelevation e and side friction f. Label these as design assumptions.
3. Build an Android logger (GPS plus motion sensors). Do 2–3 real drives on a rural loop near you.
4. Run a gap analysis (driven speed against safe speed), make a ranked curve list and map, and show an offline warning app replaying a drive.
5. **Honest metrics:**
   - radius error against curves measured on satellite imagery;
   - GPS speed error against a car driven at a known speed;
   - day and night drives reported separately.

**Data:** OSM (Geofabrik India), GeoSadak (open), MoRTH speed limits S.O. 1522(E) 2018, MoRTH *Road Accidents in India 2024*.
**Deployment owner:** District Road Safety Committees and State PWD for signage; State Transport Undertaking bus fleets for the warning app.
**Risks:**
- GPS noise on tight curves. Mitigation: fit the radius from map geometry; use phones only for speed.
- Little driving data in 8 days.
- The banking and friction values are assumptions.

**Optional extension, NightSight:** a night phone-dashcam pass that scores how visible chevrons and signs are before each flagged curve. It covers the theme's "night visibility" point but is a stretch goal.

---

## 2. Golden Route: "right hospital, not nearest", plus a bystander handover (Theme 3, Emergency Care)

**Pitch.** Two linked parts:
- **(a) Planner map.** For every kilometre of a state's highways, compute the drive time to the nearest hospital that can treat trauma *and* is designated under the 2025 Cashless Treatment Scheme, rather than to any hospital. Recommend where an extra ambulance or stabilisation point would cut the most time, using a standard coverage-optimisation model.
- **(b) Bystander app.** The bystander answers five voice questions in Tamil or Hindi. The app sends a structured pre-arrival alert to the receiving hospital, over SMS as a fallback. It also issues a timestamped Good Samaritan receipt that pre-fills the evidence for a Rah-Veer reward claim.

**Why it's new**

| Existing | What it lacks |
|---|---|
| RoadSoS (CoERS 2026 hackathon) | Lists nearby hospitals; no trauma capability, scheme designation or planning |
| 108 / 112 ERSS / NHAI 1033 | Takes victims to the nearest facility; response-time data is opaque (MP 41–47 min per CAG) |
| Pixel / Apple crash detection | Premium phones only, car-focused, false-alarm problems, no triage data |
| Good Samaritan law / Rah-Veer | In a 2018 survey 62% of people were still hesitant to help; few rewards have been paid; no proof tool at the scene |

**8-day PoC**
1. Pick one state. Use OSM, OSRM routing, the National Hospital Directory with geocodes, and a hand-curated list of trauma-capable, scheme-designated hospitals for 1–2 districts.
2. Produce a highway time-to-care map and the coverage-optimisation placement.
3. Build a PWA bystander flow: offline speech-to-text with Whisper-small or Vosk, a structured trauma handover message, a mock hospital console, and the receipt.
4. **Honest metrics:** routing time against actual Google drive times for a sample, speech-to-text accuracy per language, and noisy roadside audio tested separately.

**Deployment owner:** State Road Safety Councils and NHAI for placement; the National Health Authority for the cashless scheme.
**Risks:**
- Designated-hospital lists may need manual curation.
- The triage questions need sign-off from a doctor.
- Integration with 112 can only be mocked.

---

## 3. Crossing Risk Index: pedestrian near-miss scoring from existing CCTV (Theme 2, Two-Wheelers and Pedestrians)

**Pitch.** Rank a city's pedestrian crossings by how often vehicles, mostly two-wheelers, come dangerously close to people. The measure is post-encroachment time (PET), a standard safety measure from traffic research. Cities can then build raised crossings or refuge islands before deaths, using cameras they already own.

**Why it's new**

| Existing | What it lacks |
|---|---|
| Bengaluru ITMS, Telangana VIOLA, AI City Challenge Track 5 | Find violators (helmet, triple riding); they don't measure pedestrian risk |
| Chennai's adaptive signals (165 junctions), Gurugram's pedestrian signals | Optimise traffic flow, not conflicts |
| "I See You" dataset | Near-accident data from Peru, not India |

No deployed Indian system scoring pedestrian conflicts was found. Avoid the overused versions of this theme: smart alcohol helmets, helmet/no-helmet YOLO, crash-SMS, rash-riding scores from the phone's motion sensors.

**8-day PoC**
1. Record 2–3 hours of your own phone footage from footbridges or rooftops over local crossings, plus public CCTV clips.
2. Detect and track road users with YOLO plus ByteTrack. Map image points to the ground from four marked reference points per camera.
3. Compute PET per vehicle–pedestrian interaction. Output a ranked heatmap and a dashboard per crossing.
4. **Honest metrics:**
   - tracking accuracy on hand-labelled clips;
   - PET agreement with manual frame-counting;
   - day and night reported separately;
   - occlusion failure cases shown.

**Data:** IDD-PeD (Indian pedestrians), METEOR, IDD-AW (bad weather), your own footage.
**Deployment owner:** City traffic police and Smart City SPVs that already run ITMS cameras.
**Risks:**
- Calibration and occlusion in dense traffic.
- No crash ground truth. Present it as a surrogate safety measure, not a crash predictor.

---

## Ranking

| | CurveSafe | Golden Route | Crossing Risk Index |
|---|---|---|---|
| Novelty against past winners | High (no prior winner found) | Medium–high (extends RoadSoS) | High in India |
| Fit with the theme's statistics | Strong (rural 70.8%, over-speeding ~70%) | Strong (severity 36.3 per 100) | Strong (pedestrians 20.6%) |
| 8-day feasibility | Good | Good, but two parts to build | Medium (computer-vision tuning) |
| Demo video impact | Map plus live in-cab warning | Voice triage to hospital alert | Heatmap over real footage |
| Likely competition in the theme | Lower | Higher (crash-detect apps) | Higher (helmet apps) |

## Sources

### Theme 1: Safer Speeds
- iRASTE Telangana: https://theprint.in/india/200-telangana-buses-plying-highways-were-fitted-with-ai-based-alert-devices-accidents-down-40-in-1-yr/2179264
- iRAD at IIT Madras: https://coers.iitm.ac.in/irad/
- Mappls alerts (MoRTH, IIT Madras, MapmyIndia): https://www.dqindia.com/mapmyindia-morth-iit-madras-collaborate-for-road-safety-with-iot
- IIT Guwahati / IIT Bombay curve model: https://www.tribuneindia.com/news/nation/road-safety-iit-researchers-working-on-first-of-its-kind-geography-based-smart-speed-warning-system-325816
- Georgia DOT smartphone curve method: https://rosap.ntl.bts.gov/view/dot/91916
- India OSM `maxspeed` coverage (forum remark): https://community.openstreetmap.org/t/issue-with-southern-zone-map-missing-maxspeed-tags-for-offline-speed-limiter/130954
- PMGSY GeoSadak open data: https://geosadak-pmgsy.nic.in/opendata/
- MoRTH speed limits, S.O. 1522(E) 2018: https://www.acma.in/uploads/ciculer-attachement/FN-April2018-Speedlimits.pdf
- MoRTH *Road Accidents in India 2024*: https://data.opencity.in/dataset/road-accidents-in-india-2024

### Theme 3: Emergency Care
- RoadSoS at the CoERS 2026 hackathon: https://www.iitm.ac.in/hi/node/17946
- CAG audit (ambulance response times): https://cag.gov.in/uploads/download_audit_report/2026/Chapter-III-06a87dc3085f1d2.26085793.pdf
- Cashless Treatment Scheme: https://eparlib.sansad.in/bitstream/123456789/2996727/1/AU4751_QK7Bbv.pdf
- Good Samaritan law study (SaveLIFE, 2018): https://savelifefoundation.org/wp-content/uploads/2018/11/NATIONAL-STUDY-ON-IMPACT-OF-GOOD-SAMARITAN-LAW.pdf
- National Hospital Directory with geocodes: https://data.gov.in/resource/nin-health-faclities-geo-code-and-additional-parameters-updated-till-last-month

### Theme 2: Two-Wheelers and Pedestrians
- AI City Challenge Track 5: https://arxiv.org/pdf/2304.07500
- Telangana VIOLA: https://telanganatoday.com/ai-traffic-cop-viola-helps-telangana-police-detect-violations-using-dashcams
- "I See You" near-accident dataset: https://arxiv.org/pdf/2211.09342
- IDD-PeD: https://arxiv.org/html/2506.22111v1
- CoERS 2023 hackathon winners: https://www.iitm.ac.in/happenings/press-releases-and-coverages/iit-madras-centre-excellence-road-safety-concludes-national

## Not verified
- The 36.6% National Highways figure (only checked through secondary summaries).
- The official 2025 CoERS hackathon winners.
- Licences for the AI City Challenge and Roboflow datasets.
- Machine-readable lists of hospitals designated under the cashless scheme.
