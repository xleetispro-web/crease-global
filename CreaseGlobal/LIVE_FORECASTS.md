# Rolling run forecasts

**These are screened research estimates. Live accuracy has not been established.** The supplement leaves the original simulations, historical model files, weights and archived predictions intact.

The current-over total adds runs already scored in this unfinished over to the existing estimate for the remainder. This shifts all five estimates and their ranges equally, leaving absolute errors unchanged. The following over remains a separate aligned window. Rolling windows start at the present legal-ball count. For example, with two legal balls of an over completed, a rolling two-over window covers the next 12 legal deliveries. The Hundred uses five-ball sets. Wides and no-balls can add runs without advancing the window. A completed chase or dismissal of the last batter ends scoring. A long window needs enough scheduled balls.

## Availability for subsequent research

The existing [horizon study](HORIZONS.md) supplies the other forecasts. The additional windows below survived both historical screens and the paired simulation check. Independent horizons can disagree because each is fitted separately.

| Rolling window | Eligible groups before state checks |
|---|---|
| 2 | Men’s and women’s T20, men’s ODI, women’s List A, men’s Hundred |
| 3 | Men’s and women’s T20 and ODI, women’s List A, men’s Hundred |
| 5 | Men’s and women’s T20, ODI and List A |
| 15 | Men’s List A, plus men’s and women’s T20 chases only |
| 20 | Men’s List A, plus men’s ODI chases only |

The rolling layer abstains on unsupported formats including Tests and T10, revised or interrupted innings, completion, and chases with three or fewer runs needed. In subsequent research it also withholds a candidate spread exceeding twice the square root of the number of legal balls. The presence of a separate simulation does not establish a passing five-model screen.

## Historical checks

Each format and gender uses the [Cricsheet archive](https://cricsheet.org/downloads/all_json.zip) snapshot identified in `over_report.json`, under [ODC-By](https://opendatacommons.org/licenses/by/1-0/). From 17,599 eligible completed matches we used the same chronological splits, year-end buffers and five candidate families as [HORIZONS.md](HORIZONS.md). Ridge, Bayesian pooling, sequence, state cohorts and context predict each window directly from the observed prefix. Earlier records through 2022 fit the candidates. The 2023 window sets nonnegative blend weights summing to one. The 2024 window calibrates absolute residual ranges separately for each candidate and ensemble, targeting 80% marginal coverage.

In 2025, 34 of 40 group and window combinations passed the four simple comparisons. The baselines use pooled, phase, whole-prefix and recent scoring rates. The recent rate counts legal deliveries in the last 12 attempts and adds a six-ball prior. Each comparison requires a negative one-sided upper loss difference after clustering by match, at least 30 matches, 500 observations in each later fitting and evaluation window, and 75% measured interval coverage. First innings and chases additionally need 20 matches, 100 observations and 75% coverage each to qualify separately. Candidate ranges are shown together only where each candidate meets its calibration count and coverage screen.

Frozen models then scored 2026 through 14 December. The table uses a separate replay of one deterministic scheduled position per match. A hash chooses the innings and legal position before observing its outcome, with around one in five positions at the start. Of 2,129 matches, 1,993 reached the selected position. The remaining 136 ended earlier. Actual runs were counted from original delivery records. Both estimates were scored on the same eligible positions using only pre-review decisions.

| Window | Pairs | Blend MAE | Existing 1,000-path MAE | Blend range coverage |
|---|---:|---:|---:|---:|
| Current total | 1,405 | 2.61 | 2.67 | 86.6% |
| 2 | 1,889 | 4.83 | 5.02 | 85.2% |
| 3 | 1,821 | 6.31 | 6.63 | 81.9% |
| 5 | 1,697 | 8.63 | 9.22 | 81.6% |
| 15 | 805 | 20.00 | 20.93 | 79.5% |
| 20 | 493 | 26.79 | 26.93 | 76.7% |

MAE is mean absolute error in runs. Groups differ in size and some had higher error than simulation. The pooled 20-unit difference was inconclusive. Full overlapping-prefix comparisons are in `over_report.json`. Paired results and uncertainty by group are in `over_audit.json`.

**We reused 2026 results for subsequent eligibility.** Repeating the full-prefix screen retained 30 combinations. An additional post-test guard retained 22 with at least 30 eligible pairs, lower MAE than simulation and at least 75% range coverage. A lower point estimate can still have an uncertain advantage. These decisions apply only to explicit live or post-archive calls. They do not revise 2026 replay estimates. Completed-match selection, shared data, repeated comparisons and selective abstention limit interpretation. New prospective results are required to assess the selected policy.

## Reproduction

Use a disposable copy containing the matching source archive, catalogue and existing horizon artifacts. The rebuild replaces only supplemental research outputs. Run from that folder.

~~~powershell
.\runtime\python.exe -B horizon_data.py .over_tmp
.\runtime\python.exe -B over_train.py .over_tmp
.\runtime\python.exe -B over_audit.py
.\runtime\python.exe -B -m unittest test_over_forecast
~~~
