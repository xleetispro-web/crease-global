# Long-form forecasts and T10 support

**Use privately for retrospective research.** Crease now estimates match outcomes and innings scores for men's Tests and men's domestic first-class games. In 116 held-back men's Test openings, the model had a three-class Brier score of 0.5380 versus 0.6029 for historical frequencies. The corresponding first-class comparison was much closer and the uncertainty interval included no improvement. Neither study establishes prospective accuracy.

## Reading a Test or first-class scorecard

Look for the historical estimates at the opening of the selected innings and again after 30 overs, if the innings continued. Match ID 1528711 is an example. Team A bats first in the match. The same team labels apply across all innings, including a follow-on.

- The three probabilities cover Team A winning, a draw and Team B winning, conditional on no tie. There were two ties in the eligible first-class archive and none in the eligible Test archive. Tie probabilities are unavailable, never assigned zero. A draw remains a separate outcome.
- The two shorter projections are **additional runs** in the current innings over the next 30 or 90 six-ball overs, stopping at innings end. The final projection is the **total score** of that innings. A declaration, successful chase, draw or other normal end can stop play before the window closes.
- The archive does not locate sessions or day boundaries by delivery. The windows are measured in legal balls. They cannot be read as observed lunch, tea or stumps times. The private forecast API can map a confirmed remaining session or day budget of 180 or 540 legal balls to its corresponding projection. Other budgets, missing schedules and clock-based predictions remain unavailable. No assumption of five full 90-over days enters the model. See the [ICC playing conditions](https://www.icc-cricket.com/about/cricket/rules-and-regulations/playing-conditions) for variants.
- A declaration already made is an input for subsequent innings. Observed innings order distinguishes an ordinary match from a follow-on. The fourth-innings target comes from prior totals. Crease does not decide whether to declare, enforce a follow-on or predict an interruption. Forfeitures, changed conditions, unusual over counts and innings-level penalty awards are outside this experiment.

The separate [opening score study](ACCURACY.md) uses a different eligibility rule, dates, estimator and training population. Its first-innings estimates can differ. Neither serves as independent confirmation of the other.

## Measured results from 2024 onward

Each row refers to one checkpoint per game. Do not sum rows as independent matches. Brier is the sum of squared errors across the three outcomes, averaged over games. Log loss uses natural logarithms. Lower values are better. Score errors are mean absolute errors in runs. Coverage targets 80% of observed innings totals.

| Men's format and checkpoint | Outcome tests | Brier | Frequency Brier | Log loss | Innings MAE | Baseline MAE | Coverage | Mean width |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Test, innings 1 opening | 116 | .5380 | .6029 | .9258 | 111.00 | 119.89 | 80.17% | 351.88 |
| Test, innings 1 after 30 overs | 115 | .5190 | .6024 | .8823 | 84.78 | 119.23 | 80.87% | 264.65 |
| Test, innings 2 opening | 116 | .4766 | .6012 | .7940 | 114.65 | 120.34 | 85.34% | 394.08 |
| Test, innings 3 opening | 116 | .3332 | .5981 | .5776 | 85.44 | 85.29 | 78.45% | 264.98 |
| Test, innings 4 opening | 92 | .2928 | .5689 | .5051 | 38.11 | 39.51 | 94.57% | 173.97 |
| First-class, innings 1 opening | 629 | .6607 | .6625 | 1.0888 | 106.64 | 107.17 | 75.24% | 301.89 |
| First-class, innings 1 after 30 overs | 620 | .6364 | .6621 | 1.0518 | 80.45 | 100.85 | 76.33% | 226.34 |
| First-class, innings 4 opening | 367 | .4951 | .6626 | .8263 | 51.66 | 54.43 | 79.35% | 147.99 |

One additional tied first-class match contributes to score metrics for each listed first-class row. The test sample includes 5,099 checkpoint projections in 746 distinct matches. The opening Test error for the next 30 overs was 18.46 runs and for the next 90 overs was 63.21. The [full report](formats_report.json) gives all 16 fitted groups, including five probability bins for each outcome with count, mean estimate and observed frequency.

The paired Brier difference against the frequency baseline at match opening had a bootstrap 95% interval of −0.1214 to −0.0062 for men's Tests and −0.0093 to +0.0055 for men's first-class games. The 1,000 fixed-seed draws resampled start dates together. Dependencies across dates or within series remain possible. The intervals for innings totals are wide. A coverage figure close to 80% alone does not establish useful precision. In the Test third innings the opening score forecast even lost to the mean-score comparator.

## Method and evidence limits

The bundled [Cricsheet JSON archive](https://cricsheet.org/downloads/all_json.zip), distributed under the [Open Data Commons Attribution License](https://opendatacommons.org/licenses/by/1-0/), supplied 3,192 long-form records. Of these, 2,940 met the study rules. We excluded 245 with special innings, five failing score checks, one with unsupported conditions and one without a regular innings. Selection uses a completed archive. Each checkpoint requires another legal delivery after the mark. This retrospective filter introduces selection effects. Missing games, reporting delays and retrospective edits cannot be reconstructed.

1. Fit separate models by gender, format, innings number and checkpoint on pre-2021 starts. Require 100 fitting examples, ten examples per non-tied outcome, 25 validation examples and 15 interval calibration examples. The first Test checkpoint had only nine eligible training matches for women. Women's forecasts abstain. No model borrows coefficients from a different gender or format.
2. Update team Elo ratings only after the recorded match end plus two calendar days. Every match on the same start date uses identical historical cutoffs. Update by 28 times the gap between actual and expected match points, starting at 1500. The models use ratings, lead, wickets, score, legal balls elapsed, batting side, confirmed declarations and follow-on status. Future innings, final duration, lineups, text reports and weather are absent from features.
3. Fit a penalized logistic draw model and a separate decisive-game winner model. Multiply the two conditional win probabilities by the non-draw probability. Compare mixtures with smoothed training frequencies in quarter steps using 2021–22 validation. Reject mixtures with worse log loss than the baseline. Select the remaining weight with minimum Brier score, including the baseline. Keep parameters fixed while earlier completed games continue updating ratings.
4. Fit three ridge regressions for additional runs over the next 30 overs, 90 overs and to innings end. Select a common blend with training means by validation innings MAE. Enforce ordered, nonnegative estimates. The fourth-innings mean must be consistent with the chance of reaching the target, allowing up to five surplus runs on an ordinary winning boundary. This consistency check was added after initial test review, when separately fitted score and win estimates could imply incompatible outcomes. The fourth-innings score evaluation is exploratory. No new test-based weights were selected.
5. Use the absolute innings residual at ascending rank ceil(0.8 × (n + 1)) in 2023 to set an interval radius, rounded outward and bounded by current score and any ordinary winning limit. No training, validation or calibration label crosses its cutoff. Evaluate 2024 onward only after writing the forecast artifact. The actual outcomes were already available historically. Local file digests help detect mismatches against trusted copies. They cannot prove when a forecast was made.

## T10 and existing limited-overs support

`formats.t10_state` validates a standard exercise with 60 legal balls, six-ball overs, up to two overs per bowler, no consecutive overs by one bowler, restricted dismissals on free hits, illegal deliveries, ten wickets and target completion. An explicit powerplay length is optional. The helper rejects mid-over bowler changes for manual review. It does not adjudicate all tournament-specific rules. See the [European Cricket Network T10 conditions](https://www.ecn.cricket/static-assets/pdfs/ecn_t10playingconditions.pdf?v=30.04) and [example competition rules](https://boundrylive.com/index.php?id=3&r=trules). No supported training sample was present, so this helper never produces a T10 probability.

The existing [delivery engine](MODEL.md) uses independent ODI and T20 partitions with 300 and 120 legal-ball caps. T20I and domestic T20 share one delivery partition per gender. The longer-form models are separate. Regression checks covered quotas, final-ball and illegal-delivery handling, free hits, target limits, gender and date abstention, and end-of-innings distributions. Limited-overs simulation still approximates player rotation and changing event-specific conditions.

## Installation and reproduction

The optional data pack places formats_replay.sqlite beside formats.py. Each scorecard opens it read-only and retrieves one match by ID. The research bundle also supports a compressed JSON fallback. When neither archive is present, study returns no entry. The optional formats_models.json.gz contains fitted models and dated historical outcomes used solely to reconstruct prior ratings. No external connection is required.

Run the following from an isolated copy of the full research folder including world.db and all_json.zip. The build replaces the generated format artifacts, including the read-only lookup index. Stop serving that copy first.

    runtime\python.exe -B formats_train.py
    runtime\python.exe -B -m unittest -v test_formats test_engine_global test_history

To rebuild only the lookup index from the trusted compressed forecasts and matching report, run `runtime\python.exe -B formats_index.py`. The index builder verifies the uncompressed payload digest before replacement. The tests include independent recalculation of opening Brier and log loss against the source index, cutoff checks, prefix invariance, forecast consistency bounds, follow-on handling, support thresholds, T10 rules and lazy lookup. Research checks skip when their optional files are absent.
