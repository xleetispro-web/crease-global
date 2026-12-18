# Release 0.5 measurements

[Performance](PERFORMANCE.md) contains the current baseline and condition study timings and links to the machine-readable results. Earlier measurements below are retained for historical comparison.

---

# Benchmark guide · 0.4

The [current performance report](PERFORMANCE.md) covers 609 constrained calls, the local web service, memory, disk and the separate training process. The earlier trial below supplies historical replay scoring comparisons. Its installation sizes and timings describe the older package only. Workloads and system conditions differ.

---

# Windows inference and scoring check

**A full forecast took 89.38 ms at the median and 247.54 ms at the 95th percentile.** This single-process run used the bundled 64-bit Python 3.14.11 on Windows build 26300 with 12 logical processors and 31.69 GiB of physical RAM. It does not establish capacity on the planned 8 GB server.

## Performance

The 15 December 2026 run selected 80 matches, making 640 scheduled observations. At 31 checkpoints the innings had already ended. Both APIs ran at the remaining 609 checkpoints. All 609 simulations returned verified arithmetic, each with 1,000 paths. The horizon layer withheld all estimates at one checkpoint.

| Group | Calls | Wall p50 ms | Wall p95 ms | CPU p50 ms | CPU p95 ms |
|---|---:|---:|---:|---:|---:|
| T20 women | 75 | 74.12 | 113.49 | 78.13 | 109.38 |
| T20 men | 79 | 71.73 | 117.69 | 78.13 | 125.00 |
| ODI women | 73 | 155.99 | 252.91 | 156.25 | 250.00 |
| ODI men | 73 | 154.99 | 262.35 | 156.25 | 265.63 |
| List A women | 75 | 152.98 | 262.79 | 156.25 | 265.63 |
| List A men | 79 | 162.27 | 248.74 | 156.25 | 250.00 |
| Hundred women | 77 | 57.70 | 99.26 | 62.50 | 93.75 |
| Hundred men | 78 | 61.03 | 95.45 | 62.50 | 93.75 |
| Combined | 609 | 89.38 | 247.54 | 93.75 | 250.00 |

Mean wall time was 112.84 ms and the slowest combined call took 311.37 ms. The opening checkpoint's p95 was 264.48 ms, falling to 84.77 ms at three-quarters of the scheduled innings. The simulation and delivery API accounted for 112.11 ms on average. The horizon ensemble added 0.73 ms on average. Their respective wall p95 values were 247.30 ms and 1.34 ms. Summing percentiles would be misleading.

The measured run took 69.80 wall seconds and 68.70 CPU seconds, or 98.4% of one logical processor. Inference alone took 68.72 seconds of wall time and 67.72 seconds of CPU time, averaging 8.86 complete sequential forecast pairs per second. The process working set started at 29.11 MiB, peaked at 88.41 MiB and ended at 86.61 MiB. Private commit peaked at 78.76 MiB. The packaged world.db index occupied 29.92 MiB and the active weights with interval and review settings occupied 2.85 MiB.

The simulation accounts for most measured cost. Before purchasing more capacity, repeat the run on the target server with representative concurrent feeds and monitor queue delays, operating-system memory pressure and storage growth. This test alone does not justify a larger machine.

## Scoring checks

Across all 609 simulated prefixes, next-wicket Brier was 0.03606 and final innings MAE was 25.83 runs. The raw simulation interval contained only 52.55% of final totals. Restricting to comparable predictions yields the following paired observations.

| Outcome | Pairs | Metric | Simulator | Horizon ensemble |
|---|---:|---|---:|---:|
| Next-attempt total runs | 608 | Brier | 0.62852 | 0.62461 |
| Regulation chase | 180 | Brier | 0.27217 | 0.17708 |
| Remaining current over | 378 | MAE, runs | 2.65 | 2.64 |
| Following over | 608 | MAE, runs | 2.88 | 2.83 |
| Next 6 over-equivalents | 477 | MAE, runs | 8.77 | 8.42 |
| Next 10 over-equivalents | 477 | MAE, runs | 12.81 | 12.07 |
| Next 12 over-equivalents | 304 | MAE, runs | 15.27 | 14.07 |
| Final innings total | 455 | MAE, runs | 26.74 | 25.37 |
| Final innings interval | 455 | Coverage | 49.67% | 76.48% |

Both final innings ranges missed the 80% target in the paired sample. The historical check mixes early and late prefixes, first innings and chases, and four formats. Its MAE cannot be compared directly with an opening first-innings experiment. The simulator column uses the existing delivery model for next-attempt probabilities and Monte Carlo paths for longer horizons.

## How to reproduce

Run from a fresh copy of the extracted folder.

    runtime\python.exe -B benchmark.py

The script replaces benchmark.json in that copy. It uses the packaged read-only world.db and the application’s world.replay interface. It never opens the owner's database or provider inbox. It uses no credentials, remote calls, extra training libraries or Telegram requests. The JSON file contains only aggregate measurements, public historical match IDs, coarse OS and interpreter details, sizes and inference versions.

## Workload

The benchmark sorts eligible 2026 IDs by the SHA-256 hash of a fixed prefix and the match ID. It takes ten games per gender and format across T20, ODI, List A and the Hundred. It visits both innings at 0%, 25%, 50% and 75% of the scheduled legal-ball budget. Ended innings contribute no later observations. Each eligible checkpoint calls engine_global.forecast with 1,000 simulated paths and then horizons.forecast with the same observed prefix. There is no memoization of complete forecasts. The normal model caches remain active. Groups run serially, so this measures one process with locality within a group. All first loads are included. An interleaved schedule across more than three groups may reload horizon models more often.

The scoring code reads the suffix after both inference calls. Seven-bin Brier sums the squared errors of mutually exclusive total-run probabilities. Wicket and regulation chase Brier are binary. Run errors use absolute differences. Interval coverage counts inclusive lower and upper endpoints. Paired entries include only cases where both forecasts were present and the respective 2025 screen permitted the ensemble. The simulator range uses raw path quantiles. The horizon range uses the 2024 residual expansion. Different scoring subsets cannot be compared as if they were identical.

This historical sample overlaps HORIZONS.md. It checks the implemented APIs and score arithmetic on actual replay prefixes. It provides no independent prospective evidence or measured provider latency. Each match contributes several correlated checkpoints. The sample deliberately balances format and gender instead of weighting groups by archive volume.

## Interpretation

Per-prediction wall and CPU measurements use Python performance-counter and process-time clocks just around the two inference calls. Percentiles use nearest ranks. The Windows CPU clock can produce coarse steps for short calls. Process totals also include match lookup, replay preparation, monitoring and scoring. HTTP serving, prediction persistence, login, concurrent users, Telegram delivery and feed ingestion are outside this measurement.

Windows [GetProcessMemoryInfo](https://learn.microsoft.com/en-us/windows/win32/api/psapi/nf-psapi-getprocessmemoryinfo) supplies the resident working set and its process peak. Private commit, recorded separately, measures a different resource. The [Microsoft counter reference](https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-process_memory_counters_ex) defines both. Process peaks are sampled just before the final report serialization. Size figures for database and weight files come from the packaged files and exclude the interpreter, archives, logs, future ledger growth and backups. CPU utilization is relative to one logical processor.


## Website, disk and weekly process

**Cached forecast requests took 1.71 ms at the median and 2.46 ms at p95.** This second benchmark used web_benchmark.py in a disposable private folder on the same Windows desktop. It measured the in-process WSGI handler with authentication, JSON, SQLite and gzip. It excludes network transit, browser rendering, concurrent sessions and Waitress queue time. The first authenticated request for the opening replay, including model initialization and storing the result, took 170.64 ms. The first detailed profile request can also be slower than warm reads.

| Request | Warm calls | Median ms | p95 ms | JSON bytes | Compressed bytes |
|---|---:|---:|---:|---:|---:|
| Forecasts | 60 | 1.71 | 2.46 | 10,310 | 3,273 |
| Intelligence | 25 | 2.79 | 3.23 | 35,563 | 5,299 |
| Sports news | 25 | 1.90 | 2.25 | 8,785 | 3,005 |
| Engines, opening example | 20 | 1.71 | 2.62 | 5,789 | 1,884 |
| Coverage page | 15 | 0.76 | 1.13 | 18,203 | 3,438 |
| Archive page with facets | 15 | 1.98 | 5.80 | 53,050 | 10,709 |
| Full compatibility response | 25 | 3.67 | 4.51 | 40,995 | 7,170 |

The default position response was about 75% smaller before compression than the full response from the same build. The warm figures refer to the 2024 opening example. Later matches can contain additional eligible horizons. The page uses approximately 60 KiB of uncompressed HTML, CSS and JavaScript plus a 431,581-byte JPEG and the locally cached 876,576-byte Inter font. No match database is a browser asset.

Peak web benchmark process working set was 98,340,864 bytes, about 93.79 MiB. The separate maintenance subprocess took 0.905 seconds including startup, a snapshot check and fitting opening and news candidates. Its memory is separate. No performance claim is made for full corpus training. Twelve replay advances took 0.417 seconds and the disposable ledger grew from 188,416 to 299,008 bytes. That short example averaged 9 KiB per advance, with larger forecasts, history, logs, event volume and backups affecting real growth.

| Disk component | Bytes or working allowance |
|---|---:|
| Original immutable world.db | 31,371,264 |
| Indexed compressed deliveries and study summaries | 191,168,512 |
| Multi-day checkpoints | 3,817,472 |
| Independent data ZIP | 182,793,596 |
| Windows app including Python, without the database pack | about 17.1 MB zipped, 30.3 MB unpacked |
| Extra private catalogue on first archive addition or revision | about 31.4 MB before further additions |

A fresh app and three databases occupy about 257 MB, excluding both ZIPs, temporary staging, user records and backups. The use of separate compressed records increases some storage costs in exchange for indexed, bounded reads. The supplied database pack is needed once per installation.

**8 GB server recommendation.** Start with one web process and bounded caches. Measure real traffic with background updates and backup activity. Run large model fits, full archive rebuilds and feature experiments on another existing computer. Publish reviewed artifacts only after the same holdout guards and checksum checks pass. No new paid training infrastructure was purchased or shown necessary for this evaluation. The offline measurements do not substitute for a sustained test on the actual 8 GB host.
