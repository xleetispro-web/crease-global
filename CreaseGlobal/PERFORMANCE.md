# Windows performance · 0.5

**Desktop measurements only.** All tests used local compute. The 8 GB Windows Server 2025 host, sustained traffic and live-provider end-to-end delay were outside this run.

| Workload | Median | p95 | Peak working set |
|---|---:|---:|---:|
| Baseline with horizon, match and oversight, 609 forecasts | 90.78 ms | 247.71 ms | 90.87 MiB |
| Condition features, model check and fitted shadow, 24 synthetic positions | 176.38 ms | 226.00 ms | 87.79 MiB |
| Mixed loopback reads, 184 requests | 52.75 ms | 139.81 ms | 94.13 MiB in shared process |
| Eight replay advances alongside those reads | 134.95 ms | 165.05 ms | Same shared process |

[Constrained run](benchmark05.json) used four logical processors and a 512 MiB process commit ceiling. The 1,000-path baseline spent 69.25 CPU seconds in 71.24 elapsed seconds, about 97% of one logical processor. Inference CPU p50/p95 was 93.75/250.00 ms. This run was slower than the earlier 0.4 trial. Host load varied. These results are not a controlled speed comparison.

[Condition timing](condition_benchmark.json) used a separate temporary model trained on 2,400 synthetic pairs from 60 fictional fixtures. Fitting took 1.716 seconds. The model and study output took 87,228 bytes. All 24 sampled positions executed the path simulation and expanded windows. The timing is incremental and excludes original baseline creation, transport, journal and rendering. No coefficients from this fixture are shipped. Do not add percentiles across workloads or treat artificial signal strength as accuracy.

[Web and disk](web_benchmark05.json) measured eight sessions on four Waitress threads. A short mixed burst used 2.94 process CPU seconds in 1.88 elapsed seconds including clients. The isolated Conditions read on an archive position took 3.49 ms median, 4.44 ms p95 and 1,424 compressed bytes. It contains no live evidence. The underlying databases remain 244,359,168 bytes. The test ledger grew from 253,952 to 376,832 bytes in 12 replay advances. Live revision growth depends on evidence volume. The weekly empty-condition job and existing fits ran separately in 2.04 seconds. Reproduce with benchmark05.py, bench_http05.py and synthetic_bench.py in a disposable developer tree.

Run large retraining and high-volume scenario work on a separate workstation. Keep the 8 GB host for inference and bounded maintenance. Measure real peak load with provider refreshes, revisions and backup tasks before enabling additional concurrent games.

## Earlier measurements retained for reference

The following notes describe 0.4 and its matching files only.

---

# Local resource benchmark for v0.4

**609 sequential forecast calls** completed at a median of **51.93 ms** and a 95th percentile of **171.68 ms**. Peak process working set reached **91.76 MiB**. The benchmark used a Windows Job with a 512 MiB per-process commit limit and a process affinity mask of four logical processors. The script verified membership and both limits before and after the run.

This is one local simulation of resource limits. Windows Server performance and concurrent user capacity remain unverified. The host retained all its memory and shared caches. Processor affinity restricts scheduling but leaves individual core speed unchanged. The Job caps process memory commitments. It does not cap system RAM, mapped file cache or other processes.

## Workload

The run used Windows build 26300 with 12 logical processors, 31.69 GiB installed memory and bundled 64-bit Python 3.14.11. It selected the ten lowest SHA-256 ranks per group from eligible packaged replay fixtures dated 1 January to 14 December 2026, using the stable prefix `benchmark-v1/` and match ID. The 80 matches were sampled across formats and genders. This balanced design does not estimate the traffic mix of any real installation.

Each innings contributed checkpoints at 0%, 25%, 50% and 75% of scheduled legal balls. Of 640 scheduled positions, 31 occurred at or after the end of an innings and were skipped. The benchmark supplied only observed delivery prefixes and known match metadata. It called all four components, including 1,000 paths per call, with the ordinary retrospective forecast screens. On a chase the first-innings model returned immediately by design. No saved predictions were reused. The model caches populated naturally during the timed run, including cold loads.

Every forecast passed the core verification flag and ran the independent checks. The oversight pass suppressed 9 rows. The remaining outputs included 3,478 enabled horizon rows, 271 enabled first-innings match result estimates and 238 available first-innings score intervals. Individual estimates and intervals can also be unavailable through their own release rules. See MATCH.md for predictive accuracy and holdout design.

## Latency and throughput

The timer covered delivery simulation, horizon forecasts, first-innings forecasts, construction of the sealed clock and independent oversight. Timings exclude replay lookup, position selection and memory sampling. The tables use nearest-rank percentiles and sequential calls divided by accumulated inference wall time. CPU time uses the process counter, whose coarse tick interval can move individual readings above or below wall time.

| Cohort | Calls | Wall p50 ms | Wall p95 ms | CPU p50 ms | CPU p95 ms | Calls/s |
|---|---:|---:|---:|---:|---:|---:|
| Hundred women | 77 | 28.71 | 47.73 | 31.25 | 46.88 | 32.65 |
| Hundred men | 78 | 29.47 | 44.71 | 31.25 | 46.88 | 34.77 |
| List A women | 75 | 90.86 | 195.49 | 93.75 | 187.50 | 9.89 |
| List A men | 79 | 103.99 | 214.32 | 93.75 | 218.75 | 9.35 |
| ODI women | 73 | 101.07 | 186.50 | 93.75 | 187.50 | 9.89 |
| ODI men | 73 | 108.23 | 212.20 | 109.38 | 218.75 | 9.24 |
| T20 women | 75 | 47.55 | 93.55 | 46.88 | 93.75 | 20.57 |
| T20 men | 79 | 42.53 | 89.53 | 46.88 | 78.13 | 21.92 |
| All groups | 609 | 51.93 | 171.68 | 46.88 | 171.88 | 14.11 |

| Cohort | Calls | Wall p50 ms | Wall p95 ms | CPU p50 ms | CPU p95 ms | Calls/s |
|---|---:|---:|---:|---:|---:|---:|
| First innings · 0% | 80 | 110.91 | 208.73 | 109.38 | 203.13 | 9.33 |
| First innings · 25% | 80 | 78.67 | 169.19 | 78.13 | 171.88 | 12.04 |
| First innings · 50% | 79 | 51.06 | 110.42 | 46.88 | 93.75 | 18.25 |
| First innings · 75% | 77 | 33.58 | 62.95 | 31.25 | 62.50 | 31.28 |
| Chase · 0% | 80 | 93.55 | 231.15 | 93.75 | 218.75 | 9.34 |
| Chase · 25% | 79 | 76.88 | 175.93 | 78.13 | 171.88 | 11.68 |
| Chase · 50% | 73 | 49.47 | 118.32 | 46.88 | 109.38 | 17.80 |
| Chase · 75% | 61 | 24.57 | 65.59 | 15.63 | 62.50 | 35.38 |

| Component | Wall p50 ms | Wall p95 ms | Mean ms |
|---|---:|---:|---:|
| Delivery simulation | 51.76 | 171.10 | 70.22 |
| Horizon ensemble | 0.27 | 0.81 | 0.48 |
| First-innings model or chase guard | 0.05 | 0.31 | 0.12 |
| Clock and independent checks | 0.06 | 0.14 | 0.07 |

The complete workload, including selection and replay access, took 43.79 seconds of wall time and 42.83 CPU seconds. That corresponds to 13.91 calls/s, 97.80% of one logical processor or 24.45% of the four allowed. The workload used one process and issued calls sequentially. Its slowest individual prediction took 243.62 ms. These measurements exclude browser rendering, HTTP, network feeds, training, private ledger writes, login, report export and application startup.

## Memory and disk

| Resource | MiB |
|---|---:|
| Working set after imports | 29.49 |
| Median sampled working set | 87.51 |
| 95th percentile sampled working set | 88.92 |
| Peak working set | 91.76 |
| Peak process commit reported by the Job | 82.21 |
| Process commit limit | 512.00 |
| Included model weights, interval constants and review artifacts | 3.28 |
| Match index | 29.92 |
| Delivery archive | 199.48 |

The working set includes shared pages and differs from committed private memory. Disk entries use logical file sizes. The runtime, source code, other research products, user data and backups require additional disk space.

## Reproduce

In a disposable, writable release copy, run the dedicated subprocess from PowerShell.

    .\runtime\python.exe -B benchmark04.py

The script constrains only its own process. It exits on failure to establish the limits and writes benchmark04.json after a successful run. That file contains fixture IDs, stages, percentile summaries, timing counters, limits, versions, code and model digests and file-level disk usage. Timing varies with contention, host caches and processor speed. The older benchmark.py supplies sampling, timing and Windows memory helpers. Its historical report covers a different pipeline and should not be used as an unadjusted speed comparison.


## Web response and working storage

[Measurements](web_benchmark04.json) use an isolated owner, a new database and a historical replay. The first in-process forecast took 194.76 ms. The following WSGI measurements reuse a locally stored result. They include application execution, database reads and encoding. The table excludes browser rendering and network time. Compression was requested, with small bodies left uncompressed.

| Panel | Reads | Median ms | p95 ms | Returned bytes |
|---|---:|---:|---:|---:|
| Forecasts | 60 | 1.72 | 2.59 | 3,324 |
| Intel | 25 | 3.49 | 4.49 | 6,446 |
| News | 25 | 2.21 | 3.15 | 3,054 |
| Full compatibility | 25 | 4.34 | 6.10 | 7,500 |
| Directory | 12 | 7.86 | 8.12 | 800 |
| Coverage | 15 | 0.80 | 1.07 | 3,438 |
| Archive | 15 | 2.00 | 2.69 | 10,709 |
| Engines | 20 | 1.66 | 1.98 | 1,938 |

Eight separate sessions on loopback used a real four-thread Waitress listener. The workload included 184 reads and eight replay advances. In the final run, 192 calls took 0.993 seconds and used 1.453 process CPU seconds, including client threads. Read p95 was 78.06 ms and advance p95 was 79.48 ms. Peak working set was 93.84 MiB. No responses failed. An earlier run during development took 2.502 seconds and reached 167.91 ms and 192.46 ms respectively. These are short bursts on a desktop under variable load. With only eight advances their p95 is the sample maximum. This is not a sustained throughput forecast.

The first page contains about 73 KB of HTML, JavaScript and CSS before compression. The locally cached font and image together use about 1.31 MB uncompressed on disk. Detailed intelligence, lists and archive cards load on demand. The two installation downloads are approximately 17.7 MB of software and 187.7 MB of data. The three databases use 244,359,168 bytes on disk before filesystem overhead. The test ledger grew from 204,800 to 327,680 bytes over 12 advances. Local backup and ongoing ingestion will require additional space. Measure retention before setting a storage policy.

The isolated weekly fit took 0.924 seconds with an empty live training history and 25 ledger entries. Run bench_http04.py on a disposable copy to repeat the web checks. Rerunning either benchmark changes its measured output and requires a new digest review.

## Deployment recommendation

Keep the 8 GB host focused on inference, retrieval and light scheduled fits. Rebuild delivery models, run chronological calibration, compare external classifiers and refresh large archives on a separate existing workstation. Transfer reviewed artifacts with their digests and a rollback copy. A workstation with more available memory reduces contention during these offline passes. There is no evidence here that purchasing another server will improve predictions. Measure end-to-end lag, page faults and disk queues under peak target traffic before changing hardware.
