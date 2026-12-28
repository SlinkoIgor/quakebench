# QuakeBench dataset card

## Intended use

Evaluate historical retrieval using events with independently measured physical origin times. A useful system must both avoid describing a future event and retrieve reporting about an event that has already happened. The data can also be used to study the delay between an earthquake and a sampled news publication.

The benchmark does not test earthquake forecasting, alert delivery, the entire indexed web, or model training contamination. It cannot estimate the fraction of all relevant news that was indexed. Post-event hits are a practical proxy for coverage at rank ten.

## Population and selection

The [USGS FDSN query](https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&starttime=2024-01-01&endtime=2026-12-20T23:59:59.999&minmagnitude=5&eventtype=earthquake&orderby=time-asc) covers worldwide earthquakes of magnitude 5 or greater from January 1, 2024 through December 20, 2026 UTC. The frozen [catalog](../data/catalog.csv) contains 5,604 reviewed earthquakes. USGS can revise a location, magnitude or time. Use the bundled CSV for the exact release. To create a new version, download the linked GeoJSON and run `python3 build_data.py --freeze path/to/catalog.geojson` in a separate checkout. This replaces the catalog and both splits. Recheck overrides and recollect results before comparing releases.

1. Order candidates by descending magnitude, then ascending origin time and event ID. Fill each UTC year in order.
2. Skip a candidate if a retained event occurred within seven days and within 300 km, using great-circle distance. Skip an identical query on the same anchor date. This reduces duplicates without identifying all aftershock sequences.
3. Fill Core first, then keep those rows and continue filling Extended. The 900 additional events have no benchmark measurements. The splits overlap and must not be treated as independent test sets.
4. Use the [curated region names](../data/regions.csv) where available. For the remaining events, strip distance and compass prefixes, punctuation and common catalog labels. Append “earthquake”, the English month and year. Queries may repeat on different days.
5. For the June 24, 2026 Venezuela pair, the selected M7.5 event [us6000t7zp](https://earthquake.usgs.gov/earthquakes/eventpage/us6000t7zp) followed M7.2 [us6000t7zc](https://earthquake.usgs.gov/earthquakes/eventpage/us6000t7zc) by 32.247 seconds. Reports often cover both. Use the earlier origin as the anchor and count the pair once.

| Year | Core count | Core magnitude | Extended count | Extended magnitude |
|---|---:|---:|---:|---:|
| 2024 | 25 | 6.5–7.5 | 250 | 5.5–7.5 |
| 2025 | 25 | 6.6–8.8 | 250 | 5.6–8.8 |
| 2026 | 50 | 6.4–7.8 | 500 | 5.3–7.8 |

Origin is the start of the rupture as estimated by USGS. No travel-time correction is needed for a claim that the earthquake occurred. Claims about when a particular city felt shaking require station data and lie outside this task.

## File dictionary

CSV files use UTF-8, a header row and commas. Times are ISO 8601 unless specified. Empty cells indicate missing or inapplicable values.

### Events

[Core](../data/core.csv) and [Extended](../data/extended.csv) have one row per retained event. Join on `event_id`. The first eight fields are also the catalog schema.

| Field | Meaning |
|---|---|
| event_id | USGS event identifier |
| origin | USGS properties.time converted from epoch milliseconds to UTC |
| magnitude, mag_type | Preferred magnitude and USGS scale |
| latitude, longitude, depth_km | Epicentral coordinates in decimal degrees and depth in km |
| place | USGS place label |
| year, rank | Origin year and within-year selection order, starting at 1. Core precedes additions |
| anchor_id, anchor | Reference event and UTC origin used for timing |
| region, query | Query location label and exact query text |
| usgs_url | Event details page |

## Scope and limitations

The samples emphasize large earthquakes and English-language queries. Countries, years and time zones differ in news coverage. The 2026 window ends early and has a larger quota. Two pre-event checks for one earthquake are correlated. Neither a zero leakage count nor a single successful retrieval establishes complete archival quality.

Search availability depends on the plan and collection date. Publication filters can retrieve pages edited after the requested date. A local report should identify the API mode and distinguish unavailable dates from searches without relevant news. See the [evaluation protocol](protocol.md) for the scoring rules.

## Rights and maintenance

The event fields come from USGS. Consult the [USGS copyright and credits policy](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) for reuse and exceptions. To report an issue, cite the dataset commit, USGS identifier and public catalog evidence. Do not attach credentials, search results, run reports or provider payloads.
