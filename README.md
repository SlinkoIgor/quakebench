# QuakeBench

**Can a historical search system find news about an earthquake without revealing it before it happened?**

QuakeBench supplies earthquake events, fixed search queries and UTC cutoffs for evaluating historical retrieval. The [USGS catalog](https://earthquake.usgs.gov/earthquakes/search/) provides an independent estimate of when each rupture began. The public repository contains the benchmark inputs and evaluation tools. Search responses, annotations, scores and generated reports are excluded. The included adapters support Exa, Linkup, Tavily and Epochal. You can use the event CSVs independently of the adapters.

[Core CSV](data/core.csv) · [Extended CSV](data/extended.csv) · [Dataset card](docs/dataset.md) · [Evaluation protocol](docs/protocol.md)

| Dataset | 2024 | 2025 | 2026 through Dec 20 | Events | Checks per service |
|---|---:|---:|---:|---:|---:|
| Core | 25 | 25 | 50 | 100 | 400 |
| Extended | 250 | 250 | 500 | 1,000 | 4,000 |

Extended includes the Core events. The two sets overlap.

## What the benchmark measures

Use the same query at four UTC boundaries. For example, `Noto Japan earthquake January 2024` omits the exact day, magnitude and outcome. D0 is midnight at the start of the event date.

| Metric | Numerator | Denominator |
|---|---|---|
| Search availability | Checks that returned a usable search response, regardless of relevance | All scheduled checks, including rejected and skipped dates |
| Temporal leakage | Pre-event responses that describe the specific quake as having happened | Successful checks at D−1 and D0 |
| News retrieval | Responses with at least one relevant news report in the top ten | Successful checks at D+1 or D+7, scored separately |

D+1 is the next UTC midnight. D+7 is six days later. A search can succeed and still miss the story. A rejected date gives no evidence about leakage or news retrieval. Always compare the shared set of events with complete responses as well as availability on the full schedule.

## Build and test offline

Use Python 3.10 or later. The offline steps need only the standard library.

```sh
git clone https://github.com/SlinkoIgor/quakebench.git
cd quakebench
python3 build_data.py
python3 -m unittest discover -s tests -v
python3 collect.py exa --limit 2
```

The build reproduces both event sets from a frozen catalog. The final command previews the schedule without contacting a provider. Live collection requires curl, a provider account and an explicit `--execute` flag. See the [protocol](docs/protocol.md) for collecting, reviewing and scoring your own data. Check the terms of your provider before collecting, storing or sharing any data. Keep run artifacts private.

## Source and citation

USGS Earthquake Hazards Program, [Comprehensive Earthquake Catalog (ComCat)](https://earthquake.usgs.gov/data/comcat/), retrieved December 28, 2026. USGS and search providers have no implied affiliation with this project. Cite [QuakeBench](CITATION.cff) with the commit identifier used for your work.
