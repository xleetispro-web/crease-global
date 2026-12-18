# Current work log · 0.5

See the [live conditions engineering log](PROGRESS05.md) for this release. The following entry is the previous release record.

# Crease Global 0.4 · Engineering log

15 December 2026. This is a continuation of the checksum-verified 0.3 tree in a new version folder. The earlier installation, model files, research reports, delivery records and user data are retained. The application and data are packaged separately. No purchase or external activation has been authorized.

## Baseline audit

| Requirement | Finding at intake | Release work |
|---|---|---|
| Data | 23,605 games, including 828 SMA matches, 17,628 standard limited overs replays. Domestic India and T10 gaps. | Reconcile public feed and linked registers. Isolate secondary match summaries from training. |
| Inference | 5 candidate votes, 46 of 64 retained horizon comparisons. Limited overs first innings lacked a winner forecast. Two intervals have weak first innings coverage. | New chronological winner study and interval review. Independent prediction checks. |
| Intelligence | 18 callable modules. News review exists, contextual effect unvalidated. Ground coverage and roster detail incomplete. | Add indexed drilldowns, provenance, independent checks and contextual research evaluation. |
| Providers | Two controlled parsers. No automatic fixture discovery and free-only settings. | Add documented discovery and licensed configuration controls. |
| Platform | Website, Telegram, operator tools and virtual ledger. No per-user entitlement expiry, browser holds session in tab storage. | Central access rules, client session controls, admin telemetry and feature gates. |
| Operations | Local startup, supervisor and single-file backup. | Offline full backup and recovery, private HTTPS configuration, security audit, deployment checks. |
| Release | Existing installation ZIP excludes the historical store. | Preserve split, re-run all tests, benchmarks, integrity, browser and clean-install checks. |

## Progress

- Verified both 0.3 ZIPs, manifest and all three database hashes. Copied the project to a versioned folder and rechecked before editing.
- Started separate provider, statistical and operations reviews. Rechecked public data sources. The budget ceiling is retired. Spending remains disabled until explicitly approved.

- Indexed 13,860 match-linked people and 550 grounds. Added 354,596 phase and dismissal records. Supplementary tables contain 1,140 accepted match summaries and 403 season records. Their provenance stays separate from model inputs.
- Added explicit Standard, Research and Suspended access, expiry, key rotation, browser session cookies and gateway checks. The first targeted server regression run passed 14 tests.
- Integrated candidate match forecasts with pre-toss identity-only input, dated first-innings estimates, scoreboard checks and the horizon auditor. Archive simulations remain separately labelled.
- The actual Caddy binary matched the published release digest. A temporary certificate and isolated trust context exercised the private HTTPS gateway. No permanent installation or trust change occurred.

- An independent source review excluded 15 questionable scorecards after checking multi-innings aggregation and winning margins. All original games and 354,596 derived rows reconciled. 24 chronological boundaries passed.
- The browser suite exercised desktop, mobile, search, source cards, the online directory, per-record navigation, historical forecasts, sessions, backups and the portable preview. Prospective performance remains unknown.
- Application backups now go to a temporary name until integrity and digest checks finish. Candidate probability and chase support checks fail closed.
- The 18-item local AI evaluation found category gains and weaker opinion detection. Automatic extraction remains advisory. Hosted AI evaluation requires owner-approved data and provider access.

- Completed eligible weather, prepaid news and dual supplier checks. Added a 168-hour operator view of accepted polls, disagreement, stale observations and latency. The counter test uses synthetic responses.
- All 202 development tests and 13 further statistical tests passed. Headless Edge validated the website and five-match preview. The timing audit completed 609 constrained predictions and 192 mixed HTTP requests over eight concurrent sessions.
- The clean installation first exposed an absent test import. The package selection now includes its small training helper modules. A fresh offline extraction passed 196 installed tests with six developer-only checks skipped, authenticated HTTP and separate weekly maintenance.
- This version remains under private evaluation. The [activation register](ACTIVATION.md) consolidates external requirements. [Task status](TASKS.md) records the next decision for each area. No spending, provider activation or target-server changes occurred.
