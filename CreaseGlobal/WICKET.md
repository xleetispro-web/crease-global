# Prospective wicket method review

**Five groups retained the calibrated ensemble. Three selected gradient boosting alone.** All eight decisions were fixed on 2024–2025 records before the separate 2026 comparison. None was vetoed. The API still computes the same five candidate probabilities. The review concerns only the chosen next-attempt wicket probability, before event-law adjustments and optional contextual changes. It does not validate the resulting longer-horizon simulations, news adjustments, streaming latency or actual prospective performance.

## Evidence

The development source is the [Cricsheet](https://cricsheet.org/downloads/all_json.zip) archive under [ODC-By](https://opendatacommons.org/licenses/by/1-0/). The frozen models were fitted through 2022, with blending and calibration during 2023. No parameters were refitted for this review. The packaged SQLite catalogue supplied clean regulation games with exactly two innings. The regular-game cohort omits super-over fixtures, so it differs from the archive-level numbers in MODEL.md. Wicket observations include all attempts before completion, including attempts close to the chase target that are withheld in the separate HORIZONS.md study.

| Cohort | Matches | Attempted deliveries |
|---|---:|---:|
| Method selection, 2024 and 2025 | 3,809 | 1,081,442 |
| Veto, 1 January through 14 December 2026 | 2,129 | 608,155 |

The scoring routine independently accumulates binary Brier score and natural-log loss from engine_train.samples. The sample generator reveals only the prefix to the feature code before advancing the state. A team wicket lost is the binary label. Lower loss is better. Each attempted delivery contributes equal weight. The selection and veto procedure uses point estimates without a significance threshold. The separate paired standard errors in wicket_review.json treat matches as independent clusters. Within a match the observations can be strongly correlated.

## Decision rule

1. Require 30 regular matches and 1,500 attempted deliveries in each period. Withhold when either minimum is missed.
2. Compare four statistical references within each gender and format. They are the frozen pooled frequency, a phase rate smoothed with 200 pooled pseudo-observations, the empirical state bootstrap mean and the Bayesian estimate. Choose the statistical fallback on 2024–2025 Brier score, breaking ties with log loss. Retain the pooled rate if a different fallback fails to reduce both scores against the pooled rate.
3. Choose the ensemble only if its selection-period Brier score and log loss are both strictly lower than boosting and every statistical reference. Otherwise choose boosting if it clears every statistical reference on both metrics. Otherwise use the preselected statistical fallback.
4. Lock both choices before evaluating any 2026 forecasts in this run. Apply the same comparison hurdles to the chosen method on 2026 outcomes. Failure can only demote the method to its preselected statistical fallback, and then to pooled if the fallback fails to improve both scores against pooled. A rejected learned method cannot be substituted for the selected one after seeing 2026 outcomes.
5. Retain all five candidate diagnostics. Sequence and context remain components of the frozen blend. They are also scored individually and are outside the standalone promotion rule. Archived research predictions use the pre-existing ensemble. A prospective caller explicitly requests the reviewed decision.

## 2026 scores

These are retrospective replay scores on the veto period. For each metric the statistical comparison column reports the lowest loss among the four references for that group. The state bootstrap was the strongest on Brier throughout. It also led on statistical log loss except for the women's Hundred, where the Bayesian estimate led.

| Group | Method | Attempts | Method Brier | Best statistical Brier | Method log loss | Best statistical log loss |
|---|---|---:|---:|---:|---:|---:|
| Hundred women | Ensemble | 6,405 | 0.0563577 | 0.0565415 | 0.2240956 | 0.2252038 |
| Hundred men | Boost | 6,834 | 0.0526680 | 0.0528414 | 0.2123325 | 0.2135176 |
| List A women | Ensemble | 34,054 | 0.0267533 | 0.0267870 | 0.1242101 | 0.1245807 |
| List A men | Ensemble | 74,936 | 0.0272838 | 0.0273391 | 0.1256300 | 0.1261444 |
| ODI women | Boost | 24,279 | 0.0259391 | 0.0260389 | 0.1201259 | 0.1212546 |
| ODI men | Ensemble | 64,385 | 0.0275749 | 0.0276716 | 0.1262972 | 0.1271536 |
| T20 women | Boost | 128,042 | 0.0498141 | 0.0499282 | 0.2036222 | 0.2045535 |
| T20 men | Ensemble | 269,220 | 0.0531154 | 0.0532107 | 0.2144630 | 0.2152455 |

| Attempt-weighted strategy | Brier | Log loss |
|---|---:|---:|
| Preselected method | 0.04400145 | 0.18315820 |
| Always ensemble | 0.04400619 | 0.18319209 |
| Always boosting | 0.04401167 | 0.18324858 |
| Strongest statistical reference per group and metric | 0.04409451 | 0.18394553 |
| Always pooled | 0.04440187 | 0.18685203 |

The numerical gain over always using the calibrated blend was small. Men's Hundred selected boosting on the earlier scores and retained it because it again beat all statistical references. In 2026 the ensemble had slightly worse Brier and marginally lower log loss than boosting in that group. Women's Hundred had only 33 veto matches. There the ensemble's Brier advantage over boosting was about 0.0000053, smaller than the paired standard error of 0.0000055.

Previous Crease investigations already examined overlapping archive outcomes. This is a retrospective screen, without an independent new dataset or a guarantee that observations were published before a real forecast. Finished clean games may not represent interrupted games. The prospective decision itself needs fresh, timestamped verification.

## Reproduction

From a disposable copy of the extracted application directory run the following command. It replaces wicket_review.json in that copy and leaves model weights and source data untouched.

    runtime\python.exe -B wicket_review.py

The report includes source digests, the hash of the pre-veto method and fallback choices, each group’s selection scores and veto scores, and the independent method decision. Paired deltas are candidate loss minus reference loss. The paired standard error uses each match's summed loss difference after removing the overall difference times its attempt count, with a finite-cluster correction. All individual engine and reference losses are retained in each block.

