**16 December 2026 update** · [Live intelligence guide](LIVE_PHASE.md) and [current provider comparison](LIVE_PROVIDERS.md) take precedence for provider order, discovery, budget controls and study setup. [Rolling forecast tests](LIVE_FORECASTS.md) and [news measurements](NEWS_AI.md) are offline evidence only.

# Crease Global 0.5 · Independent historical accuracy review

## Condition experiment

**No empirical accuracy estimate** · The weekly worker found zero authorized condition and outcome pairs. It reported Blocked and left the operational adjustment disabled. No new estimate of dew probability, Brier improvement, run error or improved interval coverage is supported. The 60 deliberately artificial fixtures exercise the software and do not enter historical results. The following historical comparisons are retained from 0.4. They concern the unchanged baseline and earlier research models. They cannot validate the new condition layer.

[Chronological design and minimum support](CONDITIONS_SCIENCE.md) · [Input eligibility and measurement gaps](CONDITIONS_READINESS.md) · [Model and simulation](CONDITION_MODEL.md)

**No prospective accuracy has been established.** All reported gains come from historical records that the project has inspected. Comparisons below use different targets and eligibility rules. Smaller Brier, log loss and mean absolute error are better.

| Decision | Measured result | Consequence |
|---|---|---|
| [First-innings total](MATCH.md) | At 9,801 paired checkpoints in five eligible groups, mean absolute error fell from 21.66 to **19.66 runs**. Coverage rose from 75.16% to **78.87%** against an 80% target. | This compares the prior study with the new regression at the same positions. The wider ranges still miss the target. At the opening alone the new model averaged 33.62 runs of absolute error across 2,046 accepted opening totals. |
| [Pre-toss outcome](MATCH.md) | The men's T20 Elo forecast scored 0.47006 versus 0.47662 for recent Elo in the historical veto block. | Select Elo for future research in this one group. Withhold the other seven. |
| [First-innings result](MATCH.md) | Men's T20 multiclass Brier 0.39302 versus 0.40178 for Elo plus resources on 143,135 eligible prefixes. In the Hundred, calibration errors reached about 13 to 15 percentage points on just 33 women's and 34 men's games. | Six of eight result groups and six of eight score groups survived independent gates. Treat the Hundred as especially uncertain. |
| [Wicket method](WICKET.md) | Selection on 1,081,442 attempts in 2024–25. In the 608,155-attempt 2026 veto, Brier was 0.04400145 versus 0.04409451 for the strongest simple references and 0.04400619 for always blending. | Keep the blend for five groups. Prefer boosting for women’s ODI and T20 and men’s Hundred in future research. Retain all five votes. The improvement is slight. |
| [Horizon models](HORIZONS.md) | Across 2,129 matches in 2026, 51 previously qualified group and horizon combinations beat their strongest tested simple baseline. Five lost eligibility under the second uncertainty review. | Retain 46 of 64 for future research. For men’s T20, chase Brier 0.12262 versus 0.15481. Final total MAE 16.66 versus 17.81 across eligible prefixes. |
| Weekly opening exercise | Across ten groups, 2,058 test scores were evaluated where comparisons were possible. Women’s T20I first-innings form MAE was 28.2640 runs versus 29.4762 in 402 matches. | The form challenger passed there. Men’s T20I and ODI use the team baseline. Seven other groups withhold the new estimate. |
| [Multi-day study](FORMATS.md) | 116 men’s Test openings produced W/D/L Brier 0.5380 versus 0.6029. First-class outcomes showed an uncertain difference. | Research checkpoints only. No tie model, calibrated T10 or women’s Test probabilities. |
| [API replay check](BENCHMARK.md) | For 455 eligible paired positions, 80% innings intervals covered 76.48% for the study versus 49.67% for raw simulation. | The 80% target was missed. Avoid interpreting path ranges as guaranteed coverage. |
| [News](NEWS.md) | Zero eligible live adjustment groups at release. | Keep the adjustment at zero. No historical evidence of added predictive value. |

## Independent checks and uncertainty

The match study reserved 2,141 games from January through 14 December 2026 after training through 2023, calibration in 2024 and selection in 2025. [An additional replay](match_check.json) reconstructs predictions from ordered historical observations. This is an implementation cross-check on a reused period. It cannot supply independent future evidence. Prefixes within a match are dependent. Match counts and eligibility matter more than the apparent number of deliveries. The oversight stage also removes weak first-innings ranges for the men's T20 next 12 overs and men's ODI final total in the older horizon study. The new regression has its own interval gate.

The [local AI comparison](AI.md) identified the topic on 14 of 18 examples against 12 for keywords. Report versus opinion accuracy fell from 15 to 14. No provider or classifier receives forecasting weight on that basis. No hosted run occurred. [Source checks](DATA_AUDIT.md) also identified inconsistencies in selected secondary scorecards. Their records never enter the models.

In the application, Accuracy → Verify and score independently checks the saved ledger and calculates eligible settled rows by horizon. Preserve absent, pending and suppressed entries in the operational review. Replays, synthetic tests, current live estimates and settled live predictions are separate categories. Genuine prospective results must use new matches, independent event timestamps, frozen configuration and documented exclusions.

## Opening comparison and earlier evidence

The opening comparison partitions by gender and format, separating T20 internationals. Each day uses settled results at least two days old. For this release coefficients use data before 2024. The 2024 block chooses a baseline and challenger. Improvement over the strongest 2025 reference must clear a day-grouped uncertainty check. In 2026 the selected method is withheld if a simpler comparator has lower MAE or support is too small. This uses the last year as a deployment veto, so further confirmation needs new observations. The release metrics and sufficient statistics are in opening03.json. The research studies that follow are retained as earlier benchmarks.

---

# Crease Global accuracy review

**Keep this build in private research.** The previous IPL failure is reproducible. The new opening model improved the average error on that cohort, but a simple recent-score average did better. Worldwide, the nominal 80% intervals contained 80.52% of opening first-innings outcomes in one historical experiment. Individual groups ranged from 74.86% to 89.80%. The average hides important weaknesses. No prospective evidence is available.

Use these results only for the archived opening and checkpoint studies. The separate delivery models are described in [MODEL.md](MODEL.md).

## The previous IPL result

The archived 0.1 code ran against the original IPL source. All published report fields agreed to an absolute tolerance of 1e-12 for floating-point values. A second pass reconstructed the date boundary, summed each held-back first innings directly from the source JSON and recalculated its errors. The stages share the original eligibility parser and forecast implementation. Neither verifies the upstream scorer.

| IPL frozen test, 219 matches | Measured value |
|---|---:|
| Opening estimate in every match | 163.478 runs |
| Nominal 80% interval in every match | 139–188 |
| Actual average | 192.82 |
| Bias, forecast minus actual | −29.34 |
| Simulated standard deviation | 20.02 |
| Observed sample standard deviation | 36.42 |
| Below / inside / above | 10 / 88 / 121 |
| Mean absolute error | **37.54 runs** |
| Observed interval coverage | **40.18%** |

In the previous experiment the opening sequence was empty and historical counts were frozen before 18 May 2023. There was no venue, team or known player input at that point. A fixed pseudo-random seed repeated the same 500 simulations. The estimate was systematically low and the simulated distribution too narrow. Increasing simulation count alone would leave these problems. A scoring-era shift is plausible, but the study does not isolate its cause.

On exactly the same match IDs, we fit an IPL-only ridge regression on 832 matches before 2022 and calibrated on 135 before 18 May 2023. One result near the cutoff was embargoed. Coefficients and radii stayed fixed while settled earlier results could update features. This differs from the old frozen setup. The holdout had already been inspected, so this comparison is exploratory.

| Opening method | MAE in runs | 80% coverage | Average width |
|---|---:|---:|---:|
| Legacy frozen joint model | 37.54 | 40.18% | 49.00 |
| IPL rolling ridge | 32.62 | 71.23% | 86.53 |
| Recent IPL scoring baseline | 29.13 | — | — |

The new IPL estimate still averaged 18.66 runs too low. Its excess MAE versus the rolling comparator was 3.49 runs with a paired date-bootstrap 95% interval of +1.44 to +5.26. Do not promote this IPL challenger. Revisit responsiveness to scoring changes and evaluate on new matches.

## Worldwide opening experiment

We read 23,605 matches in the bundled [Cricsheet all-match download](https://cricsheet.org/downloads/all_json.zip) and found 21,411 eligible first innings. See the [Cricsheet JSON specification](https://cricsheet.org/format/json/) and [Open Data Commons Attribution License](https://opendatacommons.org/licenses/by/1-0/). The archive notes 388 withheld matches. This sample cannot represent all cricket worldwide.

Eligibility required a recorded first innings reaching a supported quota, losing ten wickets or ending by declaration in a multi-day game. A later chase need not be complete. The parser rejected 1,091 records for exceptional conditions or multi-date limited matches, 833 incomplete or unsupported first innings, 249 first-innings adjustments, 19 unsupported allocations and two with a delivery after completion. Selection uses completed records, including exceptional-condition flags. At the time of a live prediction we cannot guarantee future eligibility.

The study fit each format and gender separately and split international T20s from domestic T20s. There were too few women's Tests to fit a model and no supported T10 sample. The Test and first-class target includes declared first-innings totals. These results do not measure session, match or chase outcomes.

- Training partitions contained 12,612 records before 2023, including 15 women's Tests below the fitting threshold. Calibration used 1,823 matches in 2023. Five near-cutoff labels were embargoed and ten later women's Tests lacked training history.
- The held-back period ran from 1 January 2024 through 14 December 2026. It contains 6,961 matches, 473 distinct competition or event names and 333 nonempty venue labels. Exact labels can split a single ground or conflate similarly named teams.
- Train and calibration labels had to be available by their respective boundaries. Histories advance only at least two calendar dates after the recorded **end** of a previous match. No same-day results enter features. A separate frozen run fixes history at 1 January 2024 for the entire test period. Neither run updates fitted coefficients on the holdout. Archived corrections and publication delays cannot be reconstructed. These are date-based availability proxies.
- Opening inputs include batting and fielding teams, Cricsheet competition code, ground and format. Historical scores form a 150-match pool. The rolling baseline smooths the last 60 circuit totals toward this pool with eight pseudo-matches. The ridge models add the last 15 circuit results, 30 venue totals and 20 batting and fielding team totals. The fixed penalty is five with an unpenalized intercept.
- Each model requires 25 training and 20 calibration matches. Calibration uses a circuit with at least 40 residuals, otherwise the same format and gender. The radius is the absolute calibration residual at ascending rank ceil(0.8 × (n + 1)). Lower scores are clipped at zero. This is a marginal target and can fail under drift. Milestone probabilities are the fraction of signed calibration residuals large enough to clear that score, using a half success and a half failure for smoothing.

### Walk-forward results

MAE, baseline error and full interval width are in runs. Brier and natural log loss score the binary event of reaching the listed milestone. Smaller errors and losses are better.

| Format | Group | Matches | MAE | Baseline MAE | 80% coverage | Width | Milestone | Brier | Log loss |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| First-class | Men | 654 | 103.62 | 105.23 | 75.99% | 309.16 | 300 | 0.243 | 0.679 |
| Hundred | Women | 98 | 19.15 | 19.54 | 89.80% | 78.83 | 130 | 0.282 | 0.758 |
| Hundred | Men | 98 | 23.86 | 23.57 | 84.69% | 80.38 | 130 | 0.228 | 0.661 |
| List A | Women | 148 | 55.38 | 45.93 | 75.00% | 158.95 | 250 | 0.262 | 0.723 |
| List A | Men | 462 | 56.35 | 57.84 | 86.58% | 215.81 | 250 | 0.224 | 0.640 |
| ODI | Women | 179 | 56.96 | 58.37 | 74.86% | 168.62 | 250 | 0.212 | 0.618 |
| ODI | Men | 290 | 53.32 | 58.52 | 86.55% | 191.54 | 250 | 0.240 | 0.675 |
| T20 | Women | 409 | 25.32 | 20.64 | 85.57% | 88.71 | 160 | 0.214 | 0.615 |
| T20 | Men | 1,822 | 27.32 | 27.45 | 81.78% | 89.54 | 160 | 0.220 | 0.631 |
| T20I | Women | 1,124 | 28.41 | 33.62 | 80.43% | 95.64 | 160 | 0.136 | 0.433 |
| T20I | Men | 1,558 | 33.23 | 38.10 | 77.47% | 100.10 | 160 | 0.220 | 0.627 |
| Test | Men | 119 | 113.02 | 117.50 | 75.63% | 343.33 | 300 | 0.244 | 0.683 |

The walk-forward MAE averaged 41.54 runs versus 43.61 for its rolling comparator. The paired difference was −2.07 runs. A 1,000-draw bootstrap resampling match-start dates gave a 95% percentile interval of −2.54 to −1.62. It retains within-day dependence but cannot capture all dependence between tournament rounds. Mean full width was 133.67 runs. Frozen history gave 43.07 runs MAE versus 44.35 for its frozen baseline and 78.97% coverage. Use individual groups for decisions because the pooled average mixes formats of very different scales.

Women's domestic T20 MAE rose from 21.62 in 2024 to 28.75 in 2026 and the forecast averaged 21.70 runs too low in 2026. The drift flag compares first and last observed years with at least 50 tests in each, triggering for absolute relative movement above 15%. Competition mix could explain some apparent drift. Women's List A was also worse than the baseline.

Refitting without team terms increased worldwide MAE from 41.54 to 43.44. Removing the venue term gave 41.55. These comparisons do not establish causality. No verified timestamped pre-match archive was available here for news, pitch, weather, injury, player availability or expert projections. Their impact remains unmeasured and none entered this model.

## First-innings checkpoint study

A second regression fit **remaining runs** independently at each checkpoint with the same cutoffs, source filters and end-date lag. It adds score, wickets lost, a squared wickets term and their interaction to opening features. Fit and calibration are separate by format, gender and checkpoint. Lower limits cannot fall below the observed total. The limited-overs comparator extrapolates the current rate to the standard quota. The multi-day comparator adds the mean remaining runs from training at that checkpoint.

The 19,935 forecasts cover 35 groups. Limited-overs marks occur at 20%, 50% and 80% of the quota. Multi-day marks are 30, 60 and 90 six-ball overs. Men's Tests lacked enough 90-over calibration data. A row requires that the innings continued to another legal delivery. The model reads the score and wickets on the first delivery reaching the mark. Later wides or no-balls do not revise that snapshot. Multiple checkpoints from one match are correlated.

| Selected marks | Legal balls | Tests | MAE | Baseline MAE | 80% coverage |
|---|---:|---:|---:|---:|---:|
| Women's Hundred | 50 | 98 | 11.94 | 14.15 | 80.61% |
| Men's T20 | 60 | 1,822 | 16.48 | 21.61 | 82.38% |
| Women's T20I | 60 | 1,121 | 13.89 | 16.21 | 79.30% |
| Women's ODI | 150 | 177 | 30.62 | 37.45 | **64.97%** |
| Men's Test | 360 | 90 | 58.38 | 92.29 | 76.67% |

A replay can show the last measured checkpoint until the next one becomes available. Group scores use the whole test period and must never be model inputs. Interval reliability is conditional on the innings continuing and varies widely.

## Audit and reproduction

Run in Command Prompt from a fresh extracted copy. The embedded Python standard library is sufficient. Regeneration overwrites the science reports. Run training separately from the website.

    runtime\python.exe -B science_reproduce.py
    runtime\python.exe -B science.py
    runtime\python.exe -B science_checkpoints.py
    runtime\python.exe -B -m unittest -v science_tests

The first command uses the frozen source in science_legacy.zip and the [original IPL archive](https://cricsheet.org/downloads/ipl_json.zip) saved as science_ipl.zip. Digests are recorded in IPL diagnostics (source package, science_diagnostics.json) and [overall results](science.json). Fresh downloads can differ.

- [Opening metrics](science.json) include biases, date-bootstrap intervals, ablations, counts, frozen results and calibration bins. Bin i covers probabilities from i/10 inclusive to (i+1)/10 exclusive. Check sample sizes.
- Segment scores (source package, science_segments.csv) cover circuit, event name, venue label and year. Segments under 50 tests are marked sparse. The cuts overlap. Avoid summing them. Checkpoint scores (source package, science_checkpoints.csv) include training and calibration counts.
- Compressed JSON line files named science_walk, science_frozen, science_ipl_openings and science_checkpoints separate predictions from actuals before aggregate scoring. Actuals (source package, science_outcomes.csv) join on source ID for the worldwide studies. The IPL comparison uses its own selection (source package, science_cohort.json).
- Every line includes SHA-256 of the previous hexadecimal digest plus compact, key-sorted JSON without the digest field. The initial digest is 64 zeroes. Opening heads are in science.json and the checkpoint head in science_checkpoints.sha256. This reveals edits against a trusted copy. Local files can be replaced together. Retrospective records do not establish that forecasts existed before the real game.
- Thirteen tests check legacy score reproduction, prediction chains for walk-forward, frozen and checkpoint studies, recalculated metrics, date blocking, multi-day completion embargoes, gender isolation, low support, format rules and prefix-only lookup.

## Preserved 0.1 report

The following is the previous release report. Use science_reproduce.py above for the archived opening rerun. Other older commands and dependencies may differ in this release.


# Forecast evaluation | IPL

**Release decision — research only.** The model beat pooled frequencies for the next delivery. It substantially underestimated uncertainty in first-innings totals. A simple logistic challenger had lower wicket loss. Neither model is approved for live decisions.

## Evidence

The [Cricsheet IPL JSON archive](https://cricsheet.org/downloads/ipl_json.zip) supplied historical deliveries under [Cricsheet attribution and licensing terms](https://cricsheet.org/matches/). See [format documentation](https://cricsheet.org/format/json/). The separate dashboard replay bundle uses a smaller training window than this evaluation. Its numbers must not be assigned these benchmark scores. IPL_full.json records its SHA-256, date boundaries, rejected records and calibration tables. Reproduce from this folder with Python 3.11+ using the same archive.

    python backtest.py ipl_json.zip --out new_metrics.json
    python challengers.py ipl_json.zip
    python -m unittest test_history

Of 1,243 archive matches, 1,187 were eligible from April 2008 through May 2026. Exclusions included 24 modified conditions or multiple dates, 7 unsupported innings, 8 truncated innings, 11 revised targets and 6 incomplete games. Super overs are excluded. Splits use whole dates. The earliest 60% of dates initialize history. From 14 October 2020 each day's forecasts used only earlier dates, then updated history. From 18 May 2023 history stayed frozen. The current innings prefix always updated after each delivery. No same-day results trained subsequent matches. The model used previous delivery participants as proxies without reading the next delivery. Individual name collisions remain possible. Archive revisions and point-in-time publication delays cannot be reconstructed here.

| Frozen test, 219 matches and 52,789 events | joint-0.1 | Pooled with prior | Logistic |
|---|---:|---:|---:|
| Total runs log loss | 1.37264 | 1.39781 | — |
| Total runs Brier | 0.69293 | 0.70510 | — |
| Wicket log loss | 0.19861 | 0.19968 | 0.19704 |
| Wicket Brier | 0.04772 | 0.04785 | 0.04756 |
| Extras log loss | 0.22899 | 0.23149 | — |
| Extras Brier | 0.05741 | 0.05769 | — |

Lower is better. Natural log loss floors the observed probability at 1e-15. Runs use seven mutually exclusive total-run bins and summed multiclass Brier. Wickets and extras are separate binary events. The pooled comparator removes all phase, participant, venue and recent context together. The binary logistic model fits three chronological SGD passes over pre-holdout data using innings progress, phase, wickets lost, score, chase and required rate. Its constant benchmark scored 0.19968 log loss. These are descriptive comparisons without match-cluster confidence bounds.

Opening first-innings projections used 500 simulated paths per match. The 227 walk-forward matches gave 25.82 runs MAE and 52.86% coverage of nominal 80% intervals. Frozen test MAE was **37.54 runs** and coverage **40.18%**. Next-run log loss rose 0.04823 from walk-forward to holdout. Check scoring-era change, frozen history and between-match variance before recalibration. The separate IPL_metrics.json recent-window sensitivity run used the last 80 eligible games and overlapped the full test. Its 16 test innings still had only 56.25% coverage.

Calibration entries use five-percentage-point bins indexed from zero with count, mean prediction and observed frequency. No external news, weather, pitch or opinion inputs entered inference. Their incremental value is unknown. Per-source ablations require timestamped archives. Tree challengers are optional via --trees with separately installed NumPy, CatBoost, LightGBM and XGBoost on an isolated training machine. The separate wicket experiment below used these libraries. No validation yet covers other competitions, over projections, chase probabilities, production feed timing or live app forecasts without this historical index. Reserve new unseen matches for model selection confirmation after any changes.


## Split conformal follow-up

A separate offline experiment tested whether wider intervals would address undercoverage. Reproduce with `python calibrate.py ipl_json.zip`. Results and the input digest are in IPL_intervals.json. We inspected the original test results before proposing this experiment, so this is exploratory. No test outcomes entered the expansion calculation.

The history index was frozen **before** 14 October 2020 after 741 matches. This differs from the preceding backtest, where history continued updating during walk-forward evaluation. The next 227 matches through 17 May 2023 supplied calibration data. At each checkpoint in the first innings, 500 simulations estimated the 10th and 90th percentiles. For each match the score was the distance of the final total outside the interval, zero when inside. We expanded both ends by the score at ascending rank ceil(0.8 × (n + 1)), using only that checkpoint's calibration sample. Both the model and expansions then stayed fixed through the test.

| Legal balls completed | Calibration / test matches | Runs added each side | Raw coverage | Expanded coverage | Mean width, runs |
|---|---:|---:|---:|---:|---:|
| 0 | 227 / 219 | 17 | 40.18% | 60.73% | 50 → 84 |
| 36 | 227 / 219 | 10 | 49.77% | 64.84% | 45.0 → 65.0 |
| 60 | 227 / 219 | 10 | 45.21% | 65.30% | 36.3 → 56.3 |
| 96 | 226 / 217 | 6 | 59.45% | 79.72% | 24.1 → 36.1 |

Only innings still in progress at each checkpoint qualify. Intervals target marginal coverage per checkpoint. Match conditions and scoring distributions can change over time, compromising exchangeability. Even after expansion, 36.07% of finals were above the opening upper bound. The wider ranges improved coverage but left substantial bias. No live adjustment is enabled. These offsets do not transfer to the dashboard's second-innings replay, other history indexes, or untested phases. A future release needs a fresh chronological evaluation after adjusting for scoring-era change.

## Wicket model comparison

Reproduce with Python 3.11 and the versions in IPL_trees.json using python challengers.py ipl_json.zip --trees. This offline experiment evaluated the same 52,789 attempts from 18 May 2023 onwards. Features were innings state, phase and chase context. The stand-alone classifiers used the entire earlier training window. The equal-weight ensembles trained their components before 13 April 2022 and used the remaining pre-holdout dates to fit a logistic calibration of mean-probability log odds. The raw blend leaves out that last step.

| Model | Wicket log loss | Brier |
|---|---:|---:|
| Logistic | 0.197036 | 0.047562 |
| CatBoost | 0.197409 | 0.047796 |
| LightGBM | 0.197199 | 0.047672 |
| XGBoost | 0.198252 | 0.047860 |
| Raw blend | 0.197250 | 0.047693 |
| Calibrated blend | 0.196969 | 0.047616 |

The calibrated blend narrowly led on log loss and logistic regression led on Brier. This is an exploratory comparison made after reviewing baseline results. A new locked test and paired uncertainty estimates are needed before promotion. No tree libraries or weights run in the website.
