# Automatic Match Intelligence on v20.38

This code-only update targets a signed v20.37 base through Software Updates. The approved additive migration creates cg_ext_intel38. Rollback keeps extension rows. Test the actual package and encrypted backup on a disposable signed installation before release. Keep the original service identity, the pinned publisher and separate data roots. A new signature is required for any code change. No live data or research artifacts belong in the package.

## Execution map

| Agent | Host and existing responsibilities | Output and timing |
|---|---|---|
| Match Horizon | Server, major_live and major_schedule | Shared fixture cache and T−48h queue. The context lane checks every 180 seconds while authorized. |
| Match Research | Server, RSS, news_weather, workers 10 and 15 | Permission-filtered topics, attribution and explicitly separate opinions. Local matching can run independently of paired scoring. |
| Ground Weather | Server, major_context, atmos25 and workers 6 to 9 | Exact site grid, forecast time, earlier venue records and flags for missing evidence. |
| Player Evolution | Both, pulse_profiles38, evolution38 and workers 1 to 5 | Canonical appearance windows and recent versus older pair statistics. Numeric experiments run on the laptop. |
| League Venue Evolution | Laptop worker 14 and referee38 | Historical competition and ground priors. Small samples shrink toward format assumptions. |
| Evidence Relay | Both, intel38, worker 15 and relay38 | Private revisions and references. Only the separate authorized relay may transfer eligible records. |
| Sixth Sense | Server, review17 and pulse_runtime38, workers 11 to 13 and 16 | Explanation of a checked prefix. The six29 numerical signal is a separate shadow component. |
| Learning Coach | Laptop, pulse_jobs38 and workers 17 and 18 | Hourly eligibility check, checkpointed later evaluation, zero production weight. |
| Performance Referee | Laptop, pulse_audit38 and reward42 | Scoring and ledger-derived badges. No agent gets authority to change budgets, rights or model weights. |
| Master Supervisor | Both, worker and control39 | Worker deadlines, retries, holds and status. |

The worker registry retains skill areas for form, evolution, batting, bowling, matchups, ground, pitch, weather, dew, commentary, pressure, team strategy, partnerships, league and venue, news, behaviour, errors and research. A logical role can share a worker with another role. The owner dashboard distinguishes local telemetry from data which must arrive separately from another machine.

## Operation

AI & Learning shows the private master control. The first eligible tick opens each cached dossier. Start changes and cancellations update work by fixture ID. Deadline milestones are 48, 24, 12, 6, 3 and 1 hour before play and match start. Grid intervals vary from six hours to 15 minutes. Four grid requests at most per pass protect the shared worker. Other sources keep their own permissions and budgets. News, provider verification, automatic learning and collector switches remain independently protected. Pausing the dossier queue preserves the existing feed and near-match weather service. A failed or expired source cannot confer another right. The queue keeps bounded operational revisions, no full articles, with an expiry capped by the current private window. A missing issue time remains unknown. In particular humidity is not a dew probability.

Only earlier data can be attached to a decision. The sealed forecast names its prefix and snapshot. Profile coverage is limited by resolved roles and the bounded cold-cache search of 32 appearances and 64 co-appearances. DNB, substitutions and injury are never inferred from an absence. The 24-month boundary is inclusive and the cutoff day exclusive. Run-outs are excluded from bowler wickets. Cards may show fewer eligible examples. Statistical priors are separate from observations. The deployed model's existing rules, disagreement checks and confidence screens remain authoritative. See [MatchPulse](MATCHPULSE.md).

The Gemini catalog uses a single bounded metadata request with the configured credential and shared quota controls. Model listing does not prove support for a tool. The existing structured extraction route still requires valid consent and a matching source. Local tools return only fixed read projections for the same revision and cutoff. No article URL fetch, search-grounding import, tool-directed administrative action, paid escalation or media route is enabled by this update. Keep external account rights, transfer, training, public display and billing separate.

## Reproducibility and limits

Run referee38.run against the private laptop study folder only. It checks the prefix hash and deployed wicket probability against each historical origin. Score all six numerical signals, the selected forecast and residual hypotheses. Compare runs on the joint distribution across 0, 1, 2, 3, 4, 6 and other. Multiclass Brier sums squared differences over all categories. Use earlier division prevalence for skill and 400 match-level bootstrap draws for paired differences. Report actual screening coverage for each run horizon. This diagnostic reuses an inspected block. The next review needs 75 later eligible games and separate training, calibration and evaluation support. Never assume that reaching a count authorizes deployment.

Use capacity38.py --stage-5000 only on a disposable offline laptop installation. The harness provides synthetic fixture and proxy inputs, a fixed event clock and local Waitress. It exercises public authorization, IP checks, the feed projection and response serialization with a separate traffic process. It does not measure WAN, TLS, five thousand sockets, SSE or a real target server. Active HTTP admission and stream limits stay protected. The public viewer uses the next collection cadence for polling and backs off on stream failure. Count successful background reads in memory instead of persisting an IP row for each refresh. Actual page requests and errors retain their normal handling. Never extrapolate a short replay to a production SLA.

Official implementation references include [model listing](https://ai.google.dev/api/models), [function calls](https://ai.google.dev/gemini-api/docs/function-calling), [structured output](https://ai.google.dev/gemini-api/docs/structured-output), [URL context](https://ai.google.dev/gemini-api/docs/url-context), [Google terms](https://ai.google.dev/gemini-api/terms), [forecast fields](https://open-meteo.com/en/docs), [weather licensing](https://open-meteo.com/en/pricing), [Sportmonks](https://docs.sportmonks.com/cricket), [Sportradar timeline](https://developer.sportradar.com/cricket/reference/cricket-match-timeline) and [probability metrics](https://scikit-learn.org/stable/modules/model_evaluation.html).
