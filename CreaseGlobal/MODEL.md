# 0.5 · How the models work together

For the joint experimental correction and supported endpoints read [CONDITION_MODEL.md](CONDITION_MODEL.md). The validated data needed for a numerical dew chance are missing. The five original candidates and gate files have the same checksums as 0.4. No dynamic weighting or newly learned condition coefficients are shipped.

[Match outcomes and interval selection](MATCH.md) add an independently evaluated family for pre-toss and first-innings forecasts. The five delivery candidates continue to contribute votes on supported inputs. Where a simple method wins it can supply the entire selected prediction. A missing estimate or interval is an intentional response to weak evidence. See [independent review](ACCURACY.md) and [oversight tests](SESSIONS.md).

The original five wicket candidates remain available. [Wicket review](WICKET.md) selects the prospective method. Historical replays retain the earlier calibrated blend, avoiding post-period method selection. Monte Carlo still generates 1,000 regulation paths and reports separate illustrative distributions. [Horizon studies](HORIZONS.md) add five independently fitted candidate families for next-attempt runs and longer horizons. They use ridge, Bayesian, sequence, state cohort and context estimates with horizon-specific weights and a prior. The candidates share source observations and are correlated. The horizon study has its own gate and is displayed separately from simulation.

[Format boundaries](FORMATS.md), [sports evidence](NEWS.md) and the opening exercise in [Accuracy](ACCURACY.md) have distinct eligibility and time boundaries. The raw archive, training inputs, old comparison scripts and row-level exports referenced below are retained in the full development folder. The lightweight installation needs only runtime code, fitted parameters and the separate indexed pack.

---

# Crease Global delivery research

**Release decision** Keep the models in private research. The wicket forecast improved on pooled frequencies in the archived test. The innings ranges frequently missed the advertised 80% target. The original IPL experiment and separate score models in ACCURACY.md answer different questions.

## Reproduction

From the extracted application directory use the following commands in a separate scratch copy. The training and evaluation commands replace fitted artifacts in that copy. They use only the bundled Python standard library.

    runtime\python.exe -B engine_train.py all_json.zip
    runtime\python.exe -B engine_audit.py
    runtime\python.exe -B engine_intervals.py
    runtime\python.exe -B -m unittest test_engine test_engine_global test_history

The [Cricsheet archive](https://cricsheet.org/downloads/all_json.zip) supplies historical records under [ODC-By](https://opendatacommons.org/licenses/by/1-0/). The release includes a transformed model and validation summaries. See engine_validation.json for the source digest, exclusion counts, partition sizes, candidate and ensemble scores, calibration bins and weights. Keep the data attribution and archive licence with copies. The experiment used 23,580 strictly numeric source identifiers. This omitted 25 West Indies records with prefixed identifiers. Replay catalogue counts can differ. Only standard completed games with two ordinary innings enter this experiment. Super overs are excluded. Interrupted, revised, multi-day, incomplete, malformed and unsupported records are excluded. This conditions results on availability of a clean historical record. A completed-match archive cannot establish performance on a live stream. Retrospective data corrections and publication delay are unknown.

## What the five outputs measure

All five votes estimate a team wicket on the next attempted delivery. The five candidates share the archive and use different estimation methods. They should not be treated as five independent confirmations. Eight models separate men and women within T20, ODI, List A and the Hundred. No weights transfer between groups. 

1. **Gradient boosting** uses 32 small Newton boosting steps with decision stumps, L2 shrinkage, match progress, wickets, free-hit state, scoring pace, pressure and recent events. The earlier CatBoost, LightGBM and XGBoost benchmark used a separate IPL sample. Those packages do not run inside the website.
2. **Bayesian** pools wicket frequencies with empirical Beta priors. Phase, batter and bowler estimates shrink toward broader rates. A direct pair estimate shrinks toward their mixture. The last ball identifies the available pair after rotation. Unknown player IDs contribute prior rates. Sparse player-pair cells below five attempts are discarded.
3. **Sequential** uses an order-two Markov model of scoreless, scoring, boundary, wicket and illegal events. Hierarchical smoothing backs off to one event and phase. No neural network has been validated here.
4. **State bootstrap** uses the analytical mean of the empirical one-step wicket resampling law for the phase, wicket band and required-rate band. This avoids introducing simulation noise into the ensemble vote. The separate Monte Carlo simulator samples complete joint events for future paths.
5. **Context** averages phase-smoothed pre-existing venue, batting-team and competition rates. These are metadata features. No weather, pitch, opinion or news effect is asserted. Their use requires properly timestamped evidence and out-of-sample ablations.

## Chronological evidence

Fit through 2022 on 10,179 matches and 3,311,674 attempts. Within each partition, split 2023 on the date containing the middle attempt. Use earlier dates to fit nonnegative simplex weights by minimizing Brier score, then calibrate the blended log odds on the remaining dates by penalized logistic regression. This uses 1,568 matches and 458,245 attempts across both steps. Fit no new coefficients during the test. A member may receive zero weight. The feature generator reads the observed prefix, target if applicable, team, venue and competition. It does not inspect the next delivery's participants. The separate first-innings interval adjustment below uses later dates and never feeds back into wicket probabilities.

The frozen 2024 onward wicket test includes 5,974 matches and 1,699,336 attempts. Lower is better. The baseline is the historical wicket rate of the same gender and format. Comparisons describe the calibrated blend before chase-end adjustments, model disagreement screening or other display restrictions. Test matches in the cricket sense are excluded. Events within a match are correlated. No claim of statistical significance, market edge or prospective calibration follows.

| Partition | Test attempts | Pooled log loss | Blend log loss | Pooled Brier | Blend Brier |
|---|---:|---:|---:|---:|---:|
| T20 men | 770,907 | 0.217810 | 0.214128 | 0.053463 | 0.053010 |
| T20 women | 348,651 | 0.207637 | 0.203561 | 0.050305 | 0.049829 |
| ODI men | 147,980 | 0.129442 | 0.126179 | 0.027663 | 0.027408 |
| ODI women | 91,595 | 0.128848 | 0.125919 | 0.027501 | 0.027293 |
| List A men | 222,782 | 0.132319 | 0.129755 | 0.028441 | 0.028242 |
| List A women | 79,255 | 0.126153 | 0.123527 | 0.026798 | 0.026608 |
| Hundred men | 19,052 | 0.228538 | 0.223692 | 0.056902 | 0.056267 |
| Hundred women | 19,114 | 0.229515 | 0.224130 | 0.057199 | 0.056404 |

Weighting by held-out attempts, blend Brier was **0.044338** versus **0.044725** for the pooled rate and **0.044342** for boosting alone. Blend log loss was **0.184480** versus **0.188002** and **0.184537**, respectively. The observed advantage over standalone boosting is very small. This aggregate gives more weight to men's T20 because of archive volume. The replay catalogue excludes matches containing super overs while this experiment keeps their regulation innings, so its denominators differ.

## Simulation and interpretation

For matches from 2024 with an available model, engine_global.py reweights a historical phase distribution of joint events to the calibrated next-wicket estimate. The first simulation draw and next-attempt probabilities use the same distribution. Later draws use historical phase distributions plus a partial adjustment for available player IDs. Future selected batters and bowling strategies are unknown. Anonymous relief slots and a simple rotation respect the one-fifth individual limit and avoid consecutive scheduled overs. The Hundred permits longer spells, but the simulation chooses five-ball sets and changes ends every ten balls. Observed prefixes are accepted as recorded, including any historical exceptions to the assumed rotation. The simulator tracks legal balls, score, free hits, restricted dismissals, wickets, extras, ordinary strike changes and winning runs. It ends at target, ten wickets or the format cap. A run-out in simulated play assumes the striker departs. Crossings, overthrows, tournament-specific powerplays, changing no-ball penalties and exceptional dismissals remain approximations. Review the [ICC playing conditions](https://www.icc-cricket.com/about/cricket/rules-and-regulations/playing-conditions) and [Hundred rules](https://www.thehundred.com/info/competition-rules) for event-specific decisions.

Only limited-over caps of 120, 100 and 300 legal balls have fitted forecasts. T10 has a 60-ball rule and parser, with no fitted historical model. Tests and first-class play require session, declaration and draw modeling. No DLS, revised target, super-over or interruption forecasts are authorized. T20 and Hundred synthetic examples without date and gender use the illustrative legacy prior. A missing model in dated, identified play triggers abstention. Structural verification checks arithmetic, distributions and limits. Raw engine disagreement above 15 percentage points or run-bin total variation above 0.25 from the phase reference suppresses a forecast. These thresholds are provisional.

* Total runs on an attempt use mutually exclusive bins 0, 1, 2, 3, 4, 6 and other. Five belongs to other. Zero includes scoreless wickets. Wickets, boundaries and extras can overlap run bins. A no-ball can include other extras. Legacy illegal deliveries may lack a type.
* Current-over projections include both future additional runs and projected final total. The next-over estimate includes zero when an innings finishes before that over. The Hundred uses sets of five. Incremental forecasts start now, measured in full over-equivalents. Checkpoint forecasts are cumulative. Early endings hold the final total flat. Reach measures the probability of using all legal balls to that point.
* The innings distribution includes score already made. Full length means all scheduled legal balls were used. Regulation chase win, tie and loss sum to one. A tie still needs the competition-specific result procedure. First innings have no match-winner probability.

When a simulated no-ball leads to a free hit, later draws filter out the disallowed dismissals before normalizing the remaining event frequencies. The simulation skips the usual player wicket adjustment on those draws. Otherwise a rare run-out could receive nearly the full ordinary wicket probability. If a free hit is already known at the forecast origin, the first draw uses the blended estimate with a free-hit indicator in the boosting model and the same dismissal eligibility screen. Neither branch estimates a separate batting strategy for free hits.

## Independent checks of simulation ranges

The deterministic spot check in engine_audit.json used 90 qualifying 2024 onward matches per partition, selected by the SHA-256 order of their IDs. At 57 legal balls in T20, 48 in the Hundred and 147 in one-day innings it froze each surviving prefix and generated 250 paths. Current-over and next-over MAE, interval widths and empirical coverage, chase Brier, total MAE and a current-rate comparison are reported separately. Raw first-innings P10 to P90 intervals covered only **30.3% to 67.8%** across groups. In both T20 divisions and women's ODI first innings, simple scoring-rate extrapolation beat this simulation on MAE at that checkpoint.

An exploratory follow-up used 1,000 paths and one deterministic, hash-selected legal checkpoint per match, excluding innings that had already ended. It selected up to 100 surviving matches in 2024 and up to 100 from 2025 onward per group. Divide the distance outside the raw interval by the square root of remaining legal balls. Take the rounded-up 80% split conformal order statistic using n + 1 on 2024 data. Expand both sides by that correction times the square root of remaining balls, rounding outward and flooring at the current score. No 2025 onward outcomes enter the correction. We already inspected overlapping archive outcomes before designing this follow-up, so a fresh prospective test is needed.

See engine_intervals.json for the separate experiment. Across groups, raw coverage of **44.0% to 63.6%** rose to **70.0% to 80.3%** on the 2025 onward sample. Final mean widths ranged from 42.3 to 111.8 runs. This calibration is marginal across sampled game states. It cannot guarantee conditional coverage by competition or checkpoint. In the API, innings.conformal holds the expanded estimate for first innings from 2025 using 1,000 paths and at least 30 calibration examples. Original low and high values remain path quantiles. Neither set should support operational decisions.

The eight groups contributed 513 calibration and 722 evaluation matches. The expanded interval contained 531 of 722 final totals (73.55%). The raw interval contained 360 (49.86%). Width increased, and uncertainty remains underestimated overall.

---

## Archived joint delivery baseline · joint-0.1

The notes below document the standalone historical engine.py used to reproduce the earlier IPL research. They do not describe the current ensemble.

Use only for research. The hand-set prior totals 100 pseudo-events. Every probability without historical data relies on this illustrative prior and recent observations. Treat no model output as calibrated. Inputs must be independently licensed and checked.

## Reading a forecast

The mutually exclusive bins refer to **total runs** on the next attempted delivery, including illegal deliveries. Zero includes scoreless wickets. Wicket and any extras are separate marginals that can overlap these bins and each other. Over projections cover only the remainder of the current over or the next full over at an over boundary. The Hundred uses sets of five. A boundary means four or six off the bat, an approximation when runs are completed by running. Innings projections include runs already scored. Remaining wickets is the simulated end-of-innings mean. Win means reaching the supplied target. Ties count as failed chases. First innings have no win estimate.

## Inputs and estimator

Supply one ordered innings. Each event carries nonnegative integer runs = bat + extras, boolean legal and wicket (team wicket lost), batter and bowler IDs, and optionally venue ID. The caller must normalize dismissals, illegal balls and extras and separately verify chronology, IDs and duplicates. The last event can carry next_batter and next_bowler known at the cutoff. Otherwise the last observed pair proxies the next pair, which can be wrong after strike changes, wickets or over breaks.

Pass an iterable or History index of earlier comparable deliveries only. Split by format and freeze before match start. Extend the index after results become available. Optional phase values are powerplay, middle and death, using legal balls elapsed before delivery. Powerplay and death windows are first 36 and last 24 for T20, first 25 and last 20 for Hundred.

1. Add historical joint counts to the prior and normalize. Shrink phase frequencies toward that pooled distribution with 200 pseudo-events.
2. Blend this phase distribution equally with available batter, bowler, matchup and venue distributions, each shrunk toward phase with 80 pseudo-events. For example, one direct observation carries 1/81 within its component. This controls sparse samples. Subsets overlap and the mixture is heuristic. Add the last 18 attempts against 100 pseudo-events from the blend.
3. Simulate 1,000 paths by default using a fixed seed. After the first draw drop player components, retaining observed recent context and updating phase. Stop at ten wickets, target or format limit. The 10th and 90th empirical percentiles reflect path variation only. They omit parameter uncertainty. No evidence yet establishes their coverage.

## Verification and limits

The verified flag checks probability range, mass and total variation of run bins from the pooled reference at most 0.25. It checks internal consistency only. The reference shares historical counts. Independent validation against outcomes is still needed. All prior strengths and thresholds require out-of-sample tuning before promotion.

Missing refinements include free hits, dismissal eligibility, short chases with truncated winning runs, revised targets, penalties outside deliveries, shortened innings, super overs, weather, team selection, bowler rotation and batter transitions. Scores can overshoot a chase target. Simulations sample whole events and preserve observed overlap, but do not adjudicate cricket law. Player summaries count wicket events including run-outs, and total runs include extras. Do not use these as official bowling figures. Statistical rates by bowling style and venue attributes require additional metadata. No claim of predictive advantage is made.
