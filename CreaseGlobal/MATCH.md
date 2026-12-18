# Match results, first-innings totals and settled forecast audit

## Release decision

The model estimates a regulation win for either side and a tie. It can abstain separately from the first-innings total estimate. These are historical research forecasts. The evidence does not justify operational use without new prospective records. The 2026 review retained **one of eight pre-toss groups, six first-innings winner groups and six first-innings score groups**.

| Group | Pre-toss | Winner during first innings | First-innings score interval |
|---|---|---|---|
| T20 men | Elo | Team, venue and resources | Enabled |
| T20 women | Withheld | Team, venue and resources | Enabled |
| ODI men | Withheld | Withheld | Enabled |
| ODI women | Withheld | Withheld | Enabled |
| List A men | Withheld | Elo and resources | Enabled |
| List A women | Withheld | Elo and resources | Withheld |
| Hundred men | Withheld | Elo and resources | Enabled |
| Hundred women | Withheld | Score and wickets | Withheld |

Here, enabled means eligible for the post-test research screen. Individual calls can still be withheld for unknown team identities, inadequate prior observations or unsupported match states. During 2026 retrospective replay only the earlier 2025 screen applies. That screen admitted four pre-toss groups, seven first-innings winner groups and six score groups. Using a later review decision in a historical forecast could reveal subsequent results.

## Chronology and eligibility

These experiments use the packaged transformation of the [Cricsheet archive](https://cricsheet.org/downloads/all_json.zip), supplied under [ODC-By](https://opendatacommons.org/licenses/by/1-0/). Keep its licence and attribution with the derived records. Results reflect completed, standard limited-overs games. The study includes standard regulation innings ending tied even if a subsequent tie-break decided the contest. No tie-break delivery enters the estimates. This cohort therefore differs from HORIZONS.md.

| Stage | Matches | Use |
|---|---:|---|
| Through 2023 | 11,753 | Estimate coefficients and group tie priors |
| 2024 | 1,886 | Calibrate conditional logits and interval residuals |
| 2025 | 1,927 | Select or withhold methods |
| 1 January to 14 December 2026 | 2,141 | Evaluate frozen choices and veto future promotion |

The archive supplied 17,707 matches and 2,898,766 first-innings attempts after excluding 29 matches from the last two dates before year boundaries. Of 176 regulation ties, 108 had subsequent super overs. The source digests and all decisions are in match_report.json. Model selection cannot establish real-time data publication, and a clean historical archive may favor uninterrupted games. Other Crease studies have already examined the same period.

**Point-in-time control.** Every match updates the team and venue records only after predictions for that match. Each snapshot becomes available two calendar days after play. The application uses a dated lookup and excludes same-day and next-day results. Model coefficients, interval constants and 2025 decisions are fixed before inspecting the 2026 labels in this experiment. Historical team ratings continue to update from earlier settled matches during the test under that two-day lag. The deployed artifact holds the latest seed before the test and the dated updates through the archive end. Features never read the current result or unobserved suffix. No result from private updates changes these packaged ratings. Ratings need a new, versioned training run as the archive ages.

## Estimators

Each gender and format has its own parameter set. International and domestic games can share the same format. When available, the competition scope adjusts the rolling par and defence rate. Team and venue labels use exact text. Renaming or duplicate names can fragment or merge histories. The model does not rely on lineup availability, paid feeds, speaker opinions or inferred news.

- Before the toss, the system compares slow and recent Elo, a smoothed 24-game form contrast and a team logistic model. The latter combines both ratings with form and historical first-innings scoring margin. Symmetric team contrasts make switching team display order swap the probabilities. No prior batting order or toss result is needed.
- With the batting side known, alternatives add score relative to historical par, wickets and progress. The full logistic estimator includes the pace and wicket interactions, team strengths and the recent venue and side-specific scoring context. Elo and form remain simpler comparisons.
- The slower and faster ratings change by 0.19 and 0.48 times the difference between outcome and expectation on a log-odds scale. Both decline with extended inactivity. Pre-match and early-play result forecasts require at least three prior matches for each side. At 20% of the legal-ball allocation the state model can use neutral priors for unfamiliar teams.
- Conditional logistic models fit decisive matches using regularized Newton steps. The first-innings fitting pass samples every tenth of an innings in attempted-delivery units, including the opening state. Calibration and evaluation use every eligible prefix. The 2024 calibration shrinks a slope and, in the first innings, an intercept toward the original model. Raw Elo and form are direct reference rates. A constant group tie rate, estimated as (historical ties + 1) / (historical matches + 100), reserves mass for a regulation tie. This is deliberately coarse. It does not model tactical changes in the tie rate.
- First-innings total regression predicts extra runs around a rolling par path. Corrections scale with the remaining legal-ball fraction. The score is floored at the runs already observed. Calibration uses absolute errors divided by the square root of remaining legal balls, partitioned into four progress bands. The upper 80% order statistic at rank ceil(0.8 × (n + 1)) supplies each expansion before rounding outward. Overlapping prefixes and distribution change prevent a guarantee of conditional coverage.

## Screening and measured accuracy

For regulation forecasts the primary metric is summed three-class Brier loss. Log loss is also required to fall, against every simpler method at the relevant tier. The pre-toss team logistic model must beat equal teams, form and both Elo estimates. Otherwise ordinary Elo can qualify against equal teams, form and recent Elo. For first innings the full model must beat those direct statistical references, the historical defence rate, score-only logistic and Elo plus resources. A simpler logistic estimator can qualify against its own lower tier when the full model fails. At least 30 comparison matches are required. The one-sided approximate 95% upper bound on the paired Brier difference from equal teams must be negative, using the match as the cluster. This uncertainty check applies to the neutral comparison. Small differences from stronger comparators may still be noise.

Score regression must reduce MAE against rolling par, shrunk current pace and a simpler score-and-wickets regression. Measured 80% coverage must reach at least 75%. The second screen repeats these tests on the 2026 cohort, with no method switching and no reopening rejected groups.

In 2026, 2,050 pre-toss matches and 323,184 first-innings winner prefixes met the team and state filters before method screening. There were 325,889 score prefixes. Men's T20 pre-toss Elo Brier was 0.47006 against 0.47662 for recent Elo. The first-innings men's T20 model recorded 0.39302 against 0.40178 for Elo plus resources across 143,135 eligible prefixes. These positions are strongly correlated. In the Hundred, 33 women's and 34 men's matches produced first-innings binned calibration errors of about 13 and 15 percentage points. Treat these groups with particular caution.

### Independent checkpoint comparison

match_check.py invokes the actual forecast API and resolves the outcome only after obtaining predictions. Pre-match Brier scores are checked against the original report with the teams in source display order. It also compares both deployed first-innings score APIs at 0%, 25%, 50%, 75% and 90% of legal balls on surviving 2026 prefixes. The comparison uses only regular matches and checkpoints that both APIs accepted.

| Paired estimate | MAE, runs | 80% interval coverage | Mean width, runs |
|---|---:|---:|---:|
| Existing horizon module | 21.66 | 75.16% | 56.07 |
| New first-innings regression | 19.66 | 78.87% | 59.92 |

These **9,801 paired checkpoints** are repeated measures across five eligible format and gender groups. The wider intervals still fell short of 80%. The check shares the 2026 source matches with the main study. It does not provide an independent new sample. Mean error at the start and late in an innings are different questions. For instance, the new model's opening MAE on all 2,046 accepted opening totals was 33.62 runs. See match_check.json for the detailed denominators.

## Reproduction and API

Run the following in a disposable copy of the release, using a new scratch directory. No package installation, external calls or user database access is needed. Extraction reads only the packaged world.db and deliveries.sqlite. Training replaces the match artifacts in the working copy. At most three fitting workers run at once.

    runtime\python.exe -B match_data.py match_work
    runtime\python.exe -B match_train.py match_work
    runtime\python.exe -B match_check.py
    runtime\python.exe -B -m unittest test_match_forecast test_horizon_audit

match_models.json.gz contains each group's coefficients, calibration, dated history and 2025 screens. match_review.json holds the 2026 veto decisions and expected model digest. match_report.json contains rolling losses, ten-point reliability bins and paired uncertainty diagnostics. Under each group, selection and test contain pre, first and total entries. Gate and future decisions use the same keys. The delivery counts behind intervals are calibration prefixes, not independent matches.

Call match_forecast.forecast(meta, balls) using only the ordered observed prefix. Supply date, format, gender and teams in display order with target set to None. For pre-toss forecasts leave team unset and supply an empty prefix. To start first-innings mode set team to the batting side and supply venue and scope where known. Live callers set origin to Live. For canonical live names the form A vs B can identify teams when a list is absent. The response gives win1, win2 and tie in the displayed order, or nulls with a reason. Check score_interval separately even on a withheld result. Use the existing regulation chase model for a second innings. Modified targets, incomplete identities, Test and T10 formats and historical dates before 2026 are outside the forecast contract.

## Ledger audit

horizon_audit.metrics(c) is a read-only report over the application's own sealed records. Each output row identifies origin, format, gender and horizon with its metric, average loss, number of settled predictions, distinct game identifiers and interval coverage where available. Simulation, expanded horizon and new first-innings estimates retain separate rows. Ball and result distributions use summed multiclass Brier loss. A binary chase or wicket uses binary Brier. Numerical totals use MAE. Checkpoints are cumulative. Current, following and multiple-over estimates measure future additions.

The verifier checks chain hashes, append order, local timestamps, dates, match states and continuity. A broken ledger fails closed. Empty output may mean no eligible observations or failed integrity. Use the separate ledger verification action to distinguish them. Conflicted records and previously suspended feed IDs are excluded. A forecast from a nonzero start can carry a sealed clock with score, legal balls and wickets lost. Older records are reconstructed from only the earlier delivery indices after matching the recorded prefix digest. Future deliveries come exclusively from sealed outcomes. There is no lookup of the archive result or the unseen replay suffix for settlement.

An illegal attempt can settle next-ball metrics without advancing over clocks. Early completion holds the score fixed and assigns zero to a following over that never starts. Final scores and chase probabilities require confirmed target attainment, ten wickets or the scheduled legal-ball count. A tied chase is a failed target attempt but a separate category in the regulation distribution. First-innings match probabilities require one matching, completed chase with the same stable match ID, date, format, gender and origin, a consistent batting pair and target, and a chase recorded after the first innings ended. Missing identifiers leave that result unscored.

Prediction creation must precede the first scored outcome. This proves local order only. A late feed or a viewer familiar with a historical score can still know the outcome outside the application. Keep live, replay and synthetic results separate.

