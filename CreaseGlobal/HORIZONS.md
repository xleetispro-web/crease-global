# Multi-horizon research ensemble

Crease Global estimates next-attempt total runs, remaining runs in the current over, runs in the following over, additions over 6, 10 and 12 over-equivalents, cumulative final innings runs and the probability of reaching a chase target in regulation. This study sits beside the wicket blend and Monte Carlo paths described in MODEL.md. It uses its own candidate models, labels and evaluation. Results are historical research. A passing comparison provides no warranty of live performance.

## Measured results

The 2025 screen kept 51 of 64 group and horizon combinations. All 51 had lower average 2026 loss than the best of the four corresponding simple baselines. Relative reductions ranged from 0.21% to 36.27% on their respective loss scales. Requiring the full screen again after the test retained **46 of 64**. The other five had an uncertain advantage after grouping deliveries by match. Those were the following set and final innings for the women's Hundred, and the 10-over, 12-over and chase forecasts for women's ODI. No failed 2025 candidate was added after inspecting 2026.

| Horizon | 2026 eligible attempts | Passed 2025 out of 8 | Passed both out of 8 |
|---|---:|---:|---:|
| Next-attempt runs | 605,759 | 8 | 8 |
| Current over remaining | 605,759 | 5 | 5 |
| Following over | 590,257 | 8 | 7 |
| Next 6 | 489,188 | 7 | 7 |
| Next 10 | 393,075 | 7 | 6 |
| Next 12 | 343,350 | 5 | 4 |
| Final innings total | 605,759 | 6 | 5 |
| Regulation chase | 281,381 | 5 | 4 |

There were 2,129 held-out matches. The same match contributes to multiple rows. Eligible attempts are overlapping observations, not independent trials. The training window supplied 3,285,142 eligible attempts, the 2023 stacking window 452,309, the 2024 calibration window 517,705 and the 2025 screen 554,534. With the test window that amounts to 5,415,449 scored or training prefixes after the near-target exclusion.

For example, the 1,161 men's T20 matches in 2026 supplied 268,121 eligible attempts. Next-run Brier was 0.67086 against 0.67562. Final innings MAE was 16.66 runs against 17.81, with 81.60% interval coverage. Regulation chase Brier over 124,780 attempts was 0.12262 against 0.15481. These innings figures average over **all eligible prefixes of both innings**, including late positions where relatively few runs remain. They cannot be compared directly with an opening first-innings forecast or a fixed mid-innings checkpoint.

## Subjects and dates

The [Cricsheet archive](https://cricsheet.org/downloads/all_json.zip) is used under [ODC-By](https://opendatacommons.org/licenses/by/1-0/). Keep the source attribution and licence with the transformed artifacts. The supplied world.db identifies completed, standard games with exactly two supported regulation innings and no flagged changes of conditions. Identify the snapshot by both SHA-256 digests in horizon_report.json. The input includes 17,599 matches, 35,198 innings and 5,435,806 attempted deliveries after dropping 29 matches for the date buffer. Selection on completed historical records can introduce survivorship bias. Original feed publication timestamps, late corrections and omitted matches cannot be recovered from this archive.

Every gender and format uses a separate parameter set. The eight partitions cover men's and women's T20, ODI, List A and the Hundred. T20 includes international and domestic matches. Tests, first-class, T10, interrupted matches, revised targets, declarations and super overs receive no estimates from this layer. For T20 and one-day cricket, one over-equivalent is six legal balls. For the Hundred it is a five-ball set. Wides and no-balls advance the attempt index and can add runs. They do not advance a legal checkpoint.

| Window | Purpose |
|---|---|
| Through 2022 | Fit base models |
| 2023 | Learn convex ensemble weights independently per horizon |
| 2024 | Fit probability shrinkage and run interval expansion |
| 2025 | Screen the fitted estimators against simple competitors |
| 1 January to 14 December 2026 | Score the frozen historical models, then apply a second screen for future use |

The final two dates of 2022, 2023, 2024 and 2025 are excluded as a publication buffer. Match IDs stay inside their date block. The crossing from historical replay to post-test research occurs after 14 December 2026. Explicit live calls always use the second screen. During the historical run the supplied model bytes are frozen before evaluation against 2026 labels. Each frozen model contains 2025 decisions only. A separate file stores the later review. The same 2026 archive has featured in previous Crease research. Treat this as retrospective temporal validation, with new prospective data still needed.

## Prefix and targets

The state receives only known metadata, a target if announced and the ordered prefix. Outcomes for scoring come from a separate array of cumulative runs at legal checkpoints. The next delivery's participants, future result and later deliveries never enter the state. First innings and chases share parameters within each group. Each forecast uses known score, wickets, balls used, recent events, target pressure and phase. Full innings metadata can identify team, venue and competition. Unknown labels back off to broad rates. Name collisions remain possible. The active model uses no news, expert opinion or paid external feed.

Each eligible attempt contributes a prefix before accepting that attempt. With three or fewer runs needed the layer abstains because of winning-run complications. It also withholds at completion. Multi-over forecasts require enough scheduled balls. Runs stay fixed on paths ending early. A following over that never starts contributes zero. The final total is observed runs plus the predicted remainder. A regulation tie counts as failure to reach target. This chase probability does not resolve tie-breaks.

## Five candidates

1. Ridge regression fits 15 prefix features including progress, wickets, pressure and interactions. The model fits seven indicator responses for next-attempt run bins, future runs per scheduled legal ball for the continuous horizons and a binary chase outcome. Probability outputs are clipped and normalized. The solver uses sufficient statistics with regularization of 40 on slopes and 1 on the intercept.
2. Bayesian partial pooling smooths cells defined by phase, wickets and scoring pace toward the phase and innings-type estimate. The prior strength is 40 attempted deliveries.
3. Sequence lookup smooths conditional outcomes after a two-event suffix and falls back to one event or phase. The event alphabet distinguishes wickets, illegal attempts, high scoring, smaller scoring and scoreless attempts.
4. State cohorts group by innings progress, wickets, required rate and observed pace. If a full cell lacks support the system drops the pace condition and then falls back to pooled outcomes.
5. Context combines phase rates with smoothed team, venue and competition rates. Each context rate has 200 pseudo-observations. The phase contribution is 55%. These are historical frequencies rather than real-time team or pitch assessments.

Non-global cells below eight observed prefixes are omitted. These are five statistical estimators sharing a data source. Agreement between them does not establish independent source verification. They do not replace the separate gradient-boosted wicket model, physics of an innings or detailed tactical analysis.

## Scoring and screening

The 2023 optimizer uses 300 Frank–Wolfe steps on a five-weight simplex for squared error or Brier loss. The 2024 probability adjustment shrinks toward pooled probabilities by a constrained least-squares coefficient. The reported prior weight is applied after the five-candidate blend. For numeric runs, divide absolute error by the square root of the horizon length and take ascending rank ceil(0.8 × (n + 1)), capped at the sample count. Multiply by the square root of the current length before rounding limits outward and flooring additional runs at zero. These intervals target marginal 80% coverage. Prefixes overlap and are strongly correlated. There is no formal exchangeability guarantee. The upper endpoint can exceed plausible winning-run totals in short chases.

The comparison uses summed multiclass Brier for next-attempt total runs in mutually exclusive bins 0, 1, 2, 3, 4, 6 and other. A scoreless wicket belongs to zero. Binary Brier measures chase success. Numeric runs use MAE. Smaller loss is better. Log loss for probabilities uses a floor of 1e-15. Four simple comparators are evaluated on the same eligible examples.

- Pooled historical probabilities or mean rates.
- Phase and innings-type historical probabilities or mean rates.
- Whole-prefix scoring pace shrunk by 12 legal-ball equivalents, or prefix run-bin frequencies shrunk by 24 phase observations.
- Last 12 attempts with a six-ball pace prior, or recent run-bin frequencies with 12 phase observations.

The two pace-based chase baselines use a logistic transform of projected scoring surplus divided by the square root of remaining balls. They are simple yardsticks. This study does not assert superiority to every earlier model or commercial forecast.

For each comparator estimate average loss difference with one cluster per match. Let D be the total loss difference divided by all attempts N. For each match take its summed loss difference minus D times its number of attempts. The standard error is the square root of the sum of squared residuals multiplied by M/(M−1), divided by N, for M matches. Check the one-sided upper estimate D + 1.645 × SE against zero. This approximate check accounts for repeated attempts within matches. It does not address season-level correlation or multiple comparisons across 64 partitions and horizons.

A passing group needs 30 comparison matches, 500 attempts in each of validation, calibration and evaluation, strictly lower loss than all four simple competitors, and a negative upper estimate against every comparator. Run intervals also need at least 75% measured coverage. This lower screen is less demanding than the 80% target. Passing it does not establish calibration. A later failure on 2026 data blocks future promotion without rewriting 2026 historical estimates. Live mode remains subject to separate data, licensing and service reliability checks.

## Reproduction and files

Run from a disposable copy of the extracted application directory using a fresh scratch path. The last training command replaces only the horizon model and report files in that copy. The source archive and catalogue must match this release. The embedded runtime needs no package installation. Up to three workers train format and gender partitions separately. Inputs stream one innings at a time. The fitting and calibration stages keep compact sufficient statistics or residuals.

    runtime\python.exe -B horizon_data.py horizon_work
    runtime\python.exe -B horizon_fit.py horizon_work
    runtime\python.exe -B horizon_train.py horizon_work
    runtime\python.exe -B -m unittest test_horizons

The eight horizon_<group>.json.gz files store ridge coefficients, conditional estimates, simplex weights, prior weights, interval constants and 2025 decisions. horizon_report.json records input digests, sample counts, five candidate losses, all four comparator losses and clustered differences, raw 2025 decisions, 2026 test scores and final screening by group and horizon. The splits field separates first innings and chases. horizon_review.json holds the post-evaluation decisions without changing the frozen forecast files.

The Python function horizons.forecast(m, balls) accepts format, date, gender and target in the metadata dictionary, plus optional venue, team, competition and origin. Explicit live callers must supply origin equal to Live. Supply only the known prefix. The response contains names in blend order and a horizons dictionary. Each enabled row includes its estimate, candidate outputs, calibrated prior fraction, weights and the 2025 screen's losses and match count. The estimate is either a seven-bin probability mapping, an incremental run estimate, a final innings score or a regulation chase probability. The latter is conditional on the supplied target. Inapplicable horizons are absent. Withheld rows expose reasons and no estimate. Model disagreement warnings flag a range above two square roots of the projection length for scores, or a difference above 0.25 for chase probabilities or total variation between run-bin vectors.

