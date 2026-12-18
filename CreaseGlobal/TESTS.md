# Crease Global 0.5 · Verification record

**15 December 2026** · All 246 developer tests and the 13 additional scientific reproduction checks passed in isolated profiles. The lean Windows installation omits the global raw archive and some developer inputs. Six format reconstruction checks require those files. These checks ran in the full developer suite. Do not add overlapping reruns as independent evidence.

## New conditions checks

- Ingestion, automatic and manual attribution, forecasts, model estimates, clock cutoffs, report conflicts, stale inputs, syndicated copies, negation, fixture mismatches and missingness.
- Joint inputs under dry, damp, wet and unknown states on the same prefix. Fitted synthetic effects propagated through next-ball, over and innings simulations and eligible result paths. Baseline outputs matched the previous version at both inspected positions of match 1535465.
- A real fit on artificial pairs exercised shadow-only output. A fresh same-position observation changed experimental values with unchanged official JSON. Policy removal withheld further display. The last eligible revision was selected before the independently supplied synthetic event. A later report arriving before score receipt could not take its place. A four-run shot flagged as a non-boundary was scored correctly.
- Idempotent migration, previous ledger preservation, consent timing, expiry, model rollback, distinct-day selection and untouched test outcomes. A local Edge run posted a synthetic observation in a disposable profile and exercised the Conditions tab, typed weather fields, visibility and five labelled preview cases. The Telegram test used its local reader and simulated transport.
- A 609-call baseline benchmark and 24 fitted synthetic shadow calls are reported separately in [Performance](PERFORMANCE.md). No live verification or condition accuracy gain is inferred.

## Retained and repeated checks

| Check | Observed result |
|---|---|
| Preservation | All 23,605 compressed original records matched the previous release and the source ZIP. All 354,596 player split rows reconciled to the index. 3,219 player rows in 160 matches were independently rebuilt. 24 temporal boundaries passed. See [data audit](DATA_AUDIT.md). |
| Supplemental references | 108 page hashes examined. Margin and innings checks excluded 15 questionable initial rows. 1,140 scores and 403 placements remain outside training. |
| Real archive check | The Cricsheet recent 30-day capture matched the earlier SHA-256 digest. The earlier scan of those same bytes counted 333 unchanged games. Simulated additions, duplicates, revisions, malformed ZIPs and arithmetic faults were also tested. |
| Models | Five candidates and 18 modules exercised. Independent checks covered wicket and horizon vetoes, leakage, date ordering, finite losses, overshoot, disagreement, prefixes and separate score and winner eligibility. See [match study](MATCH.md) and [accuracy](ACCURACY.md). |
| Authentication | Owner, Standard, Research, suspension, expiry, role changes, cookie flags, logout, rotation, throttling, origin rejection and failure to publish an invalid backup. [Session suite](SESSIONS.md) covers 17 tests. |
| Recovery and TLS | Verified protected backup, staging, tamper refusal, recovery and review locks locally. Caddy and a test Waitress endpoint used a temporary certificate with isolated trust. See [security](SECURITY.md). |
| News and provider tests | Controlled data covered source families, opinions, copied text, stale or future reports, quotas, counters, rolling expiration, schema disagreement, disabled sources, scheduled discovery, redaction and weather. Hosted AI, vendor feeds and Telegram were never called with live credentials. |
| Edge | Headless Edge at 1440×1050, 390×844 and 1280×900. Login, cookies, score, seven panels, two themes, five archival source cards, directory search and pagination, players, venues, fixtures, scorecards, audit, coverage, simulator, owner backup proof, Test study, women's ODI replay, sign-out and standalone HTML passed. |
| Mixed HTTP | Four Waitress threads and eight loopback clients processed 184 reads and eight replay advances with every returned forecast verified. See [performance](PERFORMANCE.md). |
| Fresh extraction | CRC and manifest verification, database extraction, startup, application HTTP checks, directory, stored models, virtual credit settlement, ledger, backup and separate offline maintenance passed. No permanent installation, task registration or machine configuration occurred. |

## Problems identified and corrected

A supplemental card parser missed a second first-class innings. Winning margins could conflict with published totals. Independent interval checks needed finite baseline tests and a chase ceiling. A failed backup could leave a final-looking file. The bot shared a redirect helper removed during transport hardening. A clean extraction initially omitted two imports needed by a model test. The corrections are covered by re-extraction, reconciliation and regression tests. Missing supplied data remain visible as gaps.

## Reproduction

Run in a disposable full developer tree with the matching database files. Browser QA also requires an installed Edge browser and Node.js with Playwright. The setup guide describes Verify.cmd for the smaller installation. Run performance checks in a test copy since their output files are regenerated.

~~~powershell
.\runtime\python.exe -B -m unittest discover -v
.\runtime\python.exe -B -m unittest science_tests -v
.\runtime\python.exe -B preview.py
.\runtime\python.exe -B browser_checks.py
.\runtime\python.exe -B benchmark05.py
.\runtime\python.exe -B bench_http05.py
~~~

No test establishes a public deployment, sustained uptime, prospective accuracy, scorekeeper independence or Windows Server 2025 capacity. A real feed test needs authority and independent event times. [Acceptance](ACTIVATION.md) covers the remaining work.
