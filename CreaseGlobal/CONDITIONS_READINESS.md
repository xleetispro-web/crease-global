# Crease Global 0.5 · Live conditions readiness

**15 December 2026 · Private Windows research release.** The application can collect observations and run a separately fitted experiment. There are **zero eligible real condition and delivery pairs** in this release. No condition coefficient or dew occurrence model is included. The original forecast remains the only operational estimate and has its own [historical limitations](ACCURACY.md).

## What is verified

| Capability | Implemented | Tested offline | Verified live | Statistically validated on real matches | Blocker or limitation |
|---|---|---|---|---|---|
| Numeric weather, dew point and spread | Yes | Yes | No | No | Approved weather use, verified coordinates and a matching current fixture |
| Ground dew, wet ball, surface, pitch, grip, style and ball age | Yes | Yes | No | No | Each requires an explicit authorized report. Missing values remain unknown. |
| Venue bulletins, owner form, expiry, source families, disputes and future forecasts | Yes | Yes | No | No | Licensed commentary and venue sources, human review of identity, source lineage and rights |
| Estimated chance of dew | No | Absence tested | No | No | A probability study with occurrence labels by location, time and forecast horizon is missing. |
| Matchup, form, spell, weather and joint condition features | Yes | Yes | No | No | Verified player mappings and repeated supported combinations |
| Candidate next-ball runs, boundaries, extras and wickets | Yes | Yes | No | No | Fit and routing demonstrated on artificial outcomes only |
| Current and next over, 6, 10 and 12 overs, innings, eligible regulation result and chase | Yes | Yes | No | No | Requires supported base estimate and sufficient paired evidence for each target |
| Persistent wet-state simulation | Yes | Yes | No | No | Measured transitions need multiple direct observations. Unsupported durations use labelled sensitivity assumptions. |
| Same-delivery revision and settlement | Yes | Yes | No | No | Requires two independently authorized delivery clocks for scoring. Receipt time alone is insufficient. |
| Chronological study, ablation, holdout and rollback | Yes | Yes | No | No | Historical scorecards lack contemporaneous condition receipt times. |
| Conditions website and private Telegram reader | Yes | Edge, shared backend and simulated transport | No | Not applicable | Telegram account and distribution rights required for external messages |
| Public service or Windows Server 2025 acceptance | Partial | Desktop tests only | No | Not applicable | Target host access, operational review and applicable permissions |

The home page shows the original forecast. Select **Conditions** to see what was received and what the experiment used. The offline preview offers Dry, Damp, Wet, Unknown and Later forecast examples from a fictional ground. They illustrate evidence handling only. A reported condition can change the display without moving a prediction. **Dew chance is not estimated.** Humidity, dew severity, forecast risk categories and confidence in the reporter are all different quantities.

## What changed in the model

The original five candidates retain their saved selection rules. The website's Engines tab displays their real methods and weights. A separate conditional learner uses a reproducible baseline and historical context. It fits joint terms and compares them to both the original estimate and a second control without conditions. No new dynamic ensemble weights were inferred. Official and experimental intervals are labelled independently. See [model and propagation](CONDITION_MODEL.md), [study design](CONDITIONS_SCIENCE.md) and [input semantics](CONDITIONS_INPUT.md).

The experiment covers the existing limited-overs delivery models for men and women in T20, ODI, List A and Hundred. The Hundred uses five-ball sets. Test and first-class studies remain separate. T10 is score-only. Missing capability, short support, unavailable identities or modified playing conditions can withhold individual endpoints. No live or historical improvement is claimed.

## Consent, chronology and audit

1. A verified dual-source update establishes the fixture and innings. **Conditions** can accept a timestamped owner entry for the current position. Authorized local feeds and permitted gridded weather are ingested asynchronously. [Inputs](CONDITIONS_INPUT.md) describes the fields and source controls.
2. A new pending position, fresh selected evidence, expiry or changed model can create an append-only review. The key includes the local match and innings identifier, innings number, zero-based upcoming attempt, revision, condition version and model version. Each entry records feature cutoff, creation time, provenance, actual inputs, baseline, experimental targets and support. Two chains link the new record to the immutable original prediction or outcome. The primary prediction remains unchanged.
3. A reported outcome closes the attempt. For a qualifying study the **last revision created strictly before the earlier agreed delivery time** is the only candidate scored. Evidence arriving after play but before score arrival is excluded. No clock means no eligible study revision. Catch-up balls have no fabricated predictions. Once settled, the attempt is locked. Backups and startup recheck the journal.
4. The weekly worker copies the database to an isolated snapshot, verifies both chains and collects up to 30,000 eligible positions across whole fixtures. Closed innings require a two-day embargo and valid approval. An ambiguous double-header, disputed score, inconsistent target or unavailable result can exclude the example. The final match outcome needs a uniquely linked completed chase. The first-innings win label means victory for the first listed team in regulation play.
5. The study needs at least 30, 10 and 10 separate matches in chronological fit, selection and final periods, with at least 15, 5 and 5 distinct dates and 600, 120 and 120 paired positions respectively, per supported target and partition. Additional checks apply to condition combinations and class support. Final evaluation days are reserved before scoring. An eligible artifact is experimental only, expires after at most 90 days and is limited by earlier rights expiry. Stop the worker and run **runtime\\python.exe -B condition_rollback.py --previous-shadow** from the application directory to restore a prior eligible experiment or disable it. The official predictor is never replaced.

## External approvals and evidence still needed

- **Data rights and actual event clocks.** Obtain agreement for collection, private display, immutable audit retention, training and derived model use from eligible independent sources. Confirm separate scorer families and supplier timestamps. [Clock and policy contract](CONDITION_CLOCKS.md) explains why a last-update field cannot qualify. No credentials, permissions, contracts or live fixtures ship with the release.
- **Match-specific evidence.** Link venue and pitch records, individual player identities, styles, lineups and ball changes to a verified fixture. Preserve issue, observation, validity, receipt, expiry and publisher lineage. Multiple timed direct observations of the same field are needed to estimate wet-state transitions.
- **Prospective evaluation.** Capture otherwise identical forecasts with and without conditions. Review grouped Brier and log loss, score errors, calibration, interval coverage and match/day uncertainty. Retain withheld cases. Reassess by format, phase, style and horizon on independent dates. A numerical dew chance needs a separate calibrated estimator against actual dew labels.
- **Deployment.** Authorize the target host and any messaging account. Repeat concurrency, sustained load, backup recovery and upstream timing on Windows Server 2025 before expanding access. No premium service, LLM, Telegram account, certificate or server deployment was activated. No spending occurred.

[Performance](PERFORMANCE.md) · [Tests](TESTS.md) · [Changed files](CHANGES_05.md) · [Migration](SETUP.md) · [Remaining activation steps](ACTIVATION.md)
