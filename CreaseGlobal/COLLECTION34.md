# Collection and provider controls in v20.34

## What the owner controls

Save a provider’s daily HTTP request allowance under APIs. It resets at midnight UTC. A blank key preserves the saved credential. Changing the cap preserves requests already reserved, the existing hourly, monthly and minute windows, spacing, and pauses. A currently authorized Major feed starts polling automatically under its worker. A first-time Major setup needs confirmation of the existing private subscription. The recorded trial stop remains 30 December 2026 at 00:00 IST or the earlier saved end. A documented continuing cricket grant can specify `"expires": null, "no_expiry": true`. Dated grants are checked against their actual deadline. The previous 31-day maximum no longer applies.

A changed Major key cannot inherit another account’s existing records. Removal retains history. Re-entering the original key through the same API card can recover the prior private scope. A genuinely different account requires separate review. An enabled legacy paired configuration without key bindings still must be paused before credential replacement. These actions never create public-display, training, transfer or independent-verification rights.

A newly confirmed Gemini project can use ongoing consent until revoked. Existing dated permissions still expire as approved. A passed project test and eligible licensed inputs are required before automatic analysis. The protected news queue retains content fingerprints and prior analysis. Every current Gemini text transport reads bounded metadata for input, output including thoughts, cached input and tool input. Cached tokens are a subset of input. Tools are disabled. Existing credit estimates and unconfirmed spend holds remain separate from provider invoices. Account limits may bind earlier than the UTC application cap. [Google describes the project rate limits and reset schedule](https://ai.google.dev/gemini-api/docs/rate-limits).

## Collection behavior

* `channels44.due` reserves attempts under SQLite BEGIN IMMEDIATE in dispatch44.sqlite before transport. A retry or pagination request needs a new reservation. A failed or interrupted send keeps its reservation. Counts describe application dispatch attempts, including uncertainty after a transport failure. They do not establish supplier billing units. A paired laptop cannot open a second allowance for registered connections. It relies on authorized sync. Independent unpaired installations have separate ledgers.
* Concurrent matching GETs join an in-process request scoped to the installation, endpoint, parameters and account. The major route also separates manual probes from authorized sync. Its static resources have a 15-minute successful-response cache limited to 32 entries and 8 MiB of serialized data. The dispatcher permits at most 32 outstanding groups. Live responses are never given a new receipt time by a warm cache. Dynamic weather and news reads retain their source-specific permissions and existing location and article caches.
* The [Sportmonks cricket guide](https://www.sportmonks.com/blogs/how-to-build-a-live-cricket-score-tracker/) documents live sweeps and related fixture includes. The existing bulk request includes teams, venue, league, runs, ball score records, batting, bowling, lineups, toss and scoreboards. Scheduler state persists the page, date bounds, completion work and observed page count. A provider-supplied link is never followed. Live work precedes schedules and lower-priority work. When all live games are interrupted the target interval increases to at least 45 seconds. Quiet sweeps use at least 120 seconds. A depleted allowance resumes at the UTC boundary subject to any provider cooldown.
* The estimate for sustained 15-second live coverage uses the observed live page count, 86,400 seconds and 8% headroom for scheduled work. The actual interval can be longer under quota pressure, network delays or provider restrictions. Each page serves the matches on that page. A polling interval cannot guarantee that every delivery is observed.
* [Sportradar documents one match per timeline](https://developer.sportradar.com/cricket/reference/cricket-match-timeline). The trial diagnostic is distinct from a licensed score and verification feed. An unavailable second feed no longer blocks a separately authorized primary Major feed. The paired reader still checks its own approvals and exact identity mappings. No occurrence clock is synthesized from an edit timestamp.
* [Open-Meteo pricing](https://open-meteo.com/en/pricing) varies by variables, time span and locations. The existing policy reserves conservative units for a bundled private weather read. HTTP counts cannot establish the supplier’s charge. No undocumented delta, conditional, push or bulk endpoint was enabled.

## Offline verification on the PC

All checks used disposable profiles, synthetic network responses and a copy of the installed runtime with the updated source overlaid. No vendor or public endpoint was contacted. A 17-module regression run passed 150 tests in 202.314 seconds. Subsequent focused checks passed 10 tests, including a fresh-process cap check, and 35 permission and discovery tests after the final grant change. The runs overlap.

The comparison used `test_collector34.workload` against the v20.33 installation copy and the v20.34 overlay. Six simultaneous readers and a seventh warm read requested the same synthetic 12-row league list. The fake responder waited 150 ms. These are first-run measurements, including local scheduling and protection overhead.

| Measurement | v20.33 | v20.34 |
| --- | ---: | ---: |
| HTTP attempts reaching the mocked transport | 7 | 1 |
| Response body bytes | 2,716 | 388 |
| Unique rows returned to each reader | 12 | 12 |
| Time to first response | 435 ms | 499 ms |
| All reads finished | 7,731 ms | 573 ms |
| Process CPU time | 547 ms | 547 ms |

Five simultaneous duplicate requests and one warm read were avoided. Dynamic live requests are deliberately excluded from this static-cache saving. A separate three-match replay used five bulk pages for fifteen eligible publications. Local receipt-to-publication delay ranged from 129 to 790 ms in the first run and 260 to 1,159 ms in the extended regression. Simulated reschedules, corrections, rain, pagination and completed results passed. Fifteen additional local match status reads after a single empty live sweep produced zero additional upstream calls.

Twenty simultaneous synthetic transport attempts against an allowance of three resulted in three sends. A fresh interpreter using the same profile refused another request. A simulated UTC rollover resumed dispatch. Retry-After, rejected keys, cache-copy isolation and removal/re-addition of the original key were tested. A synthetic Gemini response reported 90 input tokens, including 52 cached, and 15 output tokens. No real token savings or supplier costs were measured.

These measurements establish neither on-field delay, live accuracy, current plan coverage, billable units, nor RDP capacity. There is no evidence here of live clock independence or an approved replacement scorer. A live review requires the relevant account rights and production telemetry.
