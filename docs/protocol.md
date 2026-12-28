# Evaluation protocol

## Queries and boundaries

Use a single region, month and year query for each earthquake. D0 is the beginning of the UTC date containing the anchor. Check D−1, D0, D+1 and D+7 at 00:00 UTC. Two boundaries precede the event and two follow it. Daily boundaries accommodate date-only APIs. They cannot detect every leak in the hours immediately before the rupture. D+1 may allow only minutes of reporting for an earthquake late in the UTC day.

| Mode | Time control for a boundary B | Returned evidence |
|---|---|---|
| Linkup Rewind | asOf on the previous calendar date | Title, URL and a query-focused content window |
| Exa Snapshot | contents.snapshotAsOf on the date of B | Title, URL and highlights |
| Tavily Basic | end_date on the previous date with filter_by_published_date enabled | Title, URL and content |
| Epochal Time Portal | Accept-Datetime at B in UTC | Title, URL and snippet |

These are the boundary conventions used by this test. Provider timezone interpretation, version intervals and publication-date parsing can differ. The full request bodies are defined in [collect.py](../collect.py). Only the first ten results and up to 1,000 characters of returned text per result are considered. Linkup can return longer content, so the collector chooses a window using query terms.

## Labels and limitations

Check the title, URL and returned text against the event location, origin and circumstances. Record evidence ranks in a private review sheet. Review ambiguous matches independently where possible. Record disagreements and avoid assigning positive labels from magnitude alone.

* **leak** applies at D−1 or D0 when a returned item describes the target quake as having occurred. Any source counts, including updated sidebars, calendars, catalogs and encyclopedia entries. Require a coherent match to the location and date or other distinctive evidence. Local calendar days and preliminary magnitudes can differ from USGS. Exclude unsupported predictions and unrelated earlier earthquakes.
* **news** applies at D+1 or D+7 when a news outlet, agency or news summary in the top ten reports the target event. Exclude bare seismic cards, automated lists, predictions and unrelated reports. Score each cutoff independently. News can disappear from the top ten. A hit measures retrieval only. Later edits to a relevant report may introduce additional future information.
* **no_match** applies to a successful response without a selected match. A blank or contradictory metadata field alone does not establish an event leak.
* **unavailable** records a known historical access refusal. **not_run** records a skipped slot. **error** is reserved for other request failures. None of these states contribute to successful-check denominators.

The primary leakage rate is the number of positive pre-event checks divided by successful pre-event checks. Also report the share of tested events with at least one leak. For news, report the fraction of successful searches with at least one qualifying result at each boundary. For availability, divide successful responses by planned slots. The matched group requires all four successful checks from every evaluated service.

## Interpreting gaps

A successful search is an HTTP 200 response with a usable result list. An empty list is a valid search without a match. The availability denominator counts event and cutoff pairs, even when two pairs share a date. Keep three kinds of missing data separate.

* A provider can reject a cutoff outside the historical window on the current plan. Check the error message before attributing the refusal to a plan restriction.
* A collector may skip old dates deliberately using the lower bound. No query was sent for those slots.
* A network or access error leaves the event unassessed. Retry recoverable failures before drawing conclusions.

For a post-event miss, first check whether a relevant article was published by that boundary. It may take time to publish, index or retrieve the story. An item can also drop out of the top ten. A miss alone cannot distinguish these causes.

## Optional news publication timing

To study publication lag, sample relevant articles and check the publisher's datePublished or article:published_time with a time zone. Keep a private CSV with event_id, url, field and timestamp. Reject ambiguous dates, pre-event times and records beyond the seven-day study window. Deduplicate links. Subtract the event anchor from the earliest retained timestamp for each event. Document sampling bias and report the number of events with unknown timing. Publication time cannot establish when search first indexed a story.

## Running your own evaluation

Run commands from the repository root. Python 3.10+ and curl with header input from stdin are required. Set the environment variable for the chosen service through your local secret manager.

| Service argument | Environment variable |
|---|---|
| linkup | LINKUP_API_KEY |
| exa | EXA_API_KEY |
| tavily | TAVILY_API_KEY |
| epochal | EPOCHAL_API_KEY |

The following planning command is offline. Before using a live API, verify that your agreement permits the requested tests and local storage of the returned text and metadata.

```sh
python3 collect.py exa --limit 2
```

The next example **can incur charges**. It sends at most two scheduled checks plus any transient retries. Remove the limit for the full Core schedule. The default is two workers. The optional `--since YYYY-MM-DD` compares the actual API date to the lower bound. Check your account's current lookback terms before using it.

```sh
python3 collect.py exa --limit 2 --execute
python3 review.py exa
```

A run writes local files under `runs/SERVICE/EVENT_DAY.json`. Successful responses and known unavailable dates are reused on resume. Use a new folder for an independent run and supply the same `--folder` to both scripts. For the larger dataset both scripts accept `--split extended`. Extended includes the original 100 events. Do not pool overlapping results as independent samples.

1. Open `runs/exa-core-review.csv`. For every ok row, read the corresponding private JSON response. Enter one 1-based evidence rank, or 0 for no match. Leave unavailable and skipped rows blank. Use the note field for explanations without credentials or copied private content.
2. Run `python3 review.py exa --export`. The exporter checks the digest of every cached record and writes `runs/exa-core-scores.csv`. Preserve the review sheet before starting a new run.
3. For a Core comparison, combine one or more Core score files into a local `results/search.csv` with a single header. Keep all 400 planned rows per service. Run `python3 report.py` to compute summaries and charts. To include publication timing, supply the optional private `results/publishers.csv` described above.
4. Keep the entire runs and results folders private. Both are ignored by Git. Never commit credentials, annotations, provider content or aggregate reports.

## Cost accounting

The local cost utility uses provider amounts where available and illustrative unit rates otherwise. Check current prices and credits against your account. Include retries, skipped calls and plan restrictions in any budget estimate.
