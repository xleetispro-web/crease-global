# Cumulative over checkpoints

## Deployed baseline and staging changes

Version 20.52 already used separately fitted rolling run estimates. The scorebook translated a rolling estimate into a fixed checkpoint only on an exact legal-over boundary. The reviewer also knew how to reuse the current over remainder or innings total. Session53 now records those additional approved translations on the same inference pass when their legal endpoints match. Only the existing eligible result can enter the scorebook. No synthetic forecasts are inserted at missed states.

A rolling 20-over estimate was calculated but dropped at the review, ledger and projection boundaries. This path is restored for 50-over formats, subject to the original horizon checks. “Next 20” means additional runs after 120 legal deliveries or earlier termination. “At 20” means cumulative score from the innings start. Existing horizon labels permit the final score as the stopping value if the innings ends early. Only crossed checkpoints become observed totals in the UI.

The supported fixed endpoints are 6, 10, 12, 15 and 20 six-ball overs where legal. T10 ends at 10. The Hundred uses five-ball sets in research. Test and first-class innings require separate models. Unsupported states, revised targets, conflicting clocks and missing evidence are withheld. No unverified estimates are promoted. Existing source, timing and viewer permissions apply before exposing projections.

## Private research

- **session53.py** validates the observed prefix and computes separate exact translations and shadow values. The shadow never mutates approved results. The production caller has no challenger artifact by default.
- **session53_fit.py** is a single-process laptop job. It uses immutable database reads and integrity-checked Cricsheet records. Grouping separates format, gender, international/domestic scope, innings and checkpoint. Whole matches stay in one date partition. A record crossing a partition by its creation date is excluded. The chronology uses the later of recorded creation and match date and disallows same-day history. Revisions have no reliable as-issued timestamp. This is a historical analysis only.
- The evaluation grid uses legal counts 6, 24, 29, 54, 61, 72, 90 and 112 for six-ball formats. Five-ball sets use 5, 20, 24, 45, 51, 60, 75 and 93. No future order, lineup inferred from a final scorecard, current ranking, or observed weather from after the prefix enters inference. A prior same-team XI provides a **proxy** pool for remaining batting. Historical lineups are not evidence of a confirmed toss XI. Unseen participants and bowling rotation are unknown. Team, competition and venue context uses exact archive labels, with no manufactured links for aliases.
- Both full and state-only fits use the existing regularized solver. For legal span L and feature vector x, solve ridge least squares on x times square root of L against additional runs divided by square root of L. The cumulative prediction is observed score plus L times the learned rate. State features include pace, pressure, phase, partnership, free hit and wickets. Context adds shrunk player, matchup, ground, league and team rates, their availability, observed bowling usage and the prior roster proxy. Each candidate calibrates marginal 80% ranges from scaled absolute residuals. Omit low-support or invalid estimates and conservative chase overshoots.
- Fit through 2023, calibrate in 2024, inspect the fixed design in 2025 and score the unchanged challenger on the existing historical 2026 archive. The 2026 period has previously been used for incumbent audits. It is not untouched prospective validation. Freeze prior context through 2025. No per-origin external service calls.
- Simulation subsample is chosen before inspecting outcomes. Rank by a stable digest per group. Use at most 32 matches per group and both innings, rotating among one completed unit, four units, and one legal delivery short of five units. Invoke the normal 1,000-path reviewer there. Score whole-prefix pace, recent 12-attempt pace, and the empirical fitted remaining-run mean for each scheduled phase. The no-context ablation is separately fit.
- **session53_compare.py** verifies each private artifact digest and independently scores all reached historical prefixes. It uses the incumbent preparation, horizon, oversight, blend and chase gates without running redundant simulation on every prefix. Cumulative comparisons are limited to matched exact endpoints. Intervals use empirical coverage and mean width. The reported difference is candidate MAE minus comparator MAE. Normal 95% intervals use match-clustered errors for at least 30 games. Overlapping endpoints and many comparisons mean they cannot individually authorize promotion. The 20-over rolling comparison covers ODI and List A only.
- **test_session53.py** covers extras, completed and missing endpoints, mismatched clocks, revised targets, unknown formats, withholding, profile cutoff, artifact digest, interval/confidence handling and noninterference with the champion.

## Reproduction

Run from a trusted staging CreaseGlobal directory. Use a separate output and a dedicated protected private staging directory outside source and deployment trees. The bound installed engine and its model files must be the approved baseline. No direct private fit or extract may be uploaded. Use the following in PowerShell with local paths already assigned to the three variables. If the baseline has changed, re-establish a pinned, trusted historical copy before running.

```powershell
$python = Join-Path $archive 'runtime\python.exe'
$env:CREASE_OFFLINE = '1'
& $python -B -c "import os,sys; sys.path.insert(0,sys.argv[1]); import engine_global; sys.path.insert(0,os.getcwd()); import session53_fit; session53_fit.main()" $archive $privateStaging $report --sample 32
& $python -B -c "import os,sys; sys.path.insert(0,sys.argv[1]); import engine_global; sys.path.insert(0,os.getcwd()); import session53_compare; session53_compare.main()" $archive $privateStaging $report
& $python -B -c "import os,sys,unittest; sys.path.insert(0,os.getcwd()); unittest.main(module=None)" -v test_session53
```

Creating a file named `pause` in the private staging folder stops subsequent fits at the next cohort boundary. Re-run the same command after removing the marker. Existing cohort results require the expected artifact digest and matching version, sample count and input manifest. Changed inputs require fresh staging folders. The digest protects local experiment consistency. The artifact format has no production approval route.

Checkpoint53.json includes per-group training counts, calibration, comparisons and withheld cases. Audit53.json includes frozen interval and paired comparisons, coverage by competition, next-attempt scoring and supported rolling errors. Reading the two files does not require private fitted weights. See the owner audit for the actual holdout and gate outcomes.
