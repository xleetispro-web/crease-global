# Testing whether conditions improve a forecast

**Release 0.5 · 15 December 2026 · Operational condition adjustment disabled.** This release includes the fitting and evaluation code. There were no approved, prospectively recorded condition and outcome pairs available for empirical evaluation. The accuracy gain, calibration and interval coverage of condition-based forecasts remain unknown. No weather or dew coefficients from test data ship in a production model.

## What is missing

The study needs a prior agreement allowing collection, training, retention and use of derived results. Each match needs two independent authorized delivery clocks, an exact venue and fixture, a score chain and timestamped condition records. Evidence must have been received and usable before the delivery. A later archival weather observation or match report cannot substitute for the missing original forecast. An owner observation needs the same timing safeguards. Source uncertainty is separate from the fitted weights.

The sealed records must include the feature vector, official forecast, any previous shadow estimate, model identity, target position, event and receipt times, final outcome and approval fingerprint. Match outcomes additionally need both regulation innings and a consistent target. Wet-state transitions need distinct direct observations of the same field during the same innings. A fresh timestamp on a copied report supplies no new state transition.

The study covers men's and women's T20, Hundred, ODI and List A in separate groups. T10 and multi-day formats are outside this fitter. Each supported group must independently meet the following minimum counts for a target.

| Partition | Matches | Fixture dates | Paired positions |
|---|---:|---:|---:|
| Fitting | 30 | 15 | 600 |
| Selection | 10 | 5 | 120 |
| Final evaluation | 10 | 5 | 120 |

These are engineering safeguards for an **experimental** model. Passing them does not establish a useful effect. Binary outcomes need each class in at least six training matches and 20 positions. Every complete combination of supplied condition fields, categorical values and boolean states requires six distinct training matches. Numeric observations outside the corresponding training ranges are withheld. A candidate needs supported validation predictions in at least ten matches and 120 positions. The test set reports the actual supported subset. An apparently large number of deliveries can represent very few independent fixtures.

## Weekly sequence

1. The separate maintenance worker verifies the ledger and exports up to 30,000 paired positions in complete fixture batches. The last eligible revision created before each agreed event is selected upstream. Duplicate delivery keys or inconsistent fixture identities stop the run. Missing approval, unsupported formats, absent condition data, invalid clocks, expired authority and missing labels are counted as exclusions. The latest settlement must be at least 48 hours old.
2. Group fixtures by format and gender. Within each group, sort complete fixture dates and place approximately 60%, 20% and 20% in successive fitting, selection and final windows. Purge entire matches whose settlement reaches the next window's earliest feature cutoff. Both innings stay together. Earlier final dates and hashed match identifiers are excluded permanently within this study. New final dates must follow the last reserved date.
3. Reserve the final window on disk **before** scoring it. A failed run may consume those dates. Once enough data exist, fit two otherwise matched corrections, using only the first window. Fit support masks and feature scales there as well. Evaluate on the next window. Freeze all target decisions before scoring the final outcomes.
4. Store the experiment report locally. Only validation-selected targets can enter the shadow artifact. The final window is diagnostic. No final statistic chooses an alternative or promotes a candidate to production. Every promotion to operational use remains disabled, including on unusually favorable test results.

## Comparisons and horizons

The champion is the official forecast recorded at the time. Both challengers adjust the same baseline, using the same supported training cases, target, optimizer and scoring set.

- **Without conditions** uses available ordinary match context including score progression and player history. It excludes observation values, forecast lead, missingness flags and condition interactions.
- **Conditional** adds observed or separately identified forecast values and categorical reports, explicit missingness flags, selected interactions of conditions with context, and interactions between observations. Examples include pitch with wetness and ground dew with batter form. Exact terms depend on coverage. Absent values contribute no value term. A recorded false observation remains distinct from unknown.
- Both arms retain the official value for unsupported states during paired scoring. The deployed experiment also requires an active condition term, and can abstain if cricket constraints prevent the requested change. No manually assigned batting advantage, news percentage or voting rule is used.

For binary events the correction is added to the official log odds. For run targets it is a residual added to the official point forecast, floored at zero. Training uses eight deterministic coordinate passes of ridge-penalized log loss or squared error, with penalty 1 and equal total weight per game. Terms need 20 positions and six games. The training-only design limits ordinary context, condition, cross, joint and missingness terms to 20, 32, 24, 12 and 6 respectively. It prioritizes coverage and distributes interactions across fields, favoring available matchup, form, venue and spell terms. Numeric deviations are capped at four training standard deviations. Sparse indicators are retained only where present. Structural probabilities of zero and one remain unchanged.

The binary labels are a team wicket, a boundary or extras on the next attempt, successful pursuit of the target in innings two, and first-listed team victory in regulation during innings one. Run labels cover the next attempt, remaining current unit, following unit, added runs over 6, 10 or 12 units and the final cumulative innings score. A unit is five legal deliveries in the Hundred and six otherwise. Missing or unsupported endpoints are excluded separately.

The conditional scalar estimate must reduce validation log loss or run MAE against **both** the original and the context-only estimates. Binary Brier score cannot worsen. The average daily paired gain must also be positive against both comparators. This is a screening rule across many targets with no multiplicity-adjusted significance claim.

## Wetness through a simulated innings

Fit independent two-state transition models for ground dew, ball wetness and surface wetness only where direct reports allow it. Adjacent distinct observations must be 1–12 legal deliveries apart. Each starting state needs 30 pairs across eight games, including a one-ball gap and at least three stays and three changes. A deterministic refined grid maximizes the likelihood of the observed endpoints under the gap-length power of the two-state transition matrix. Intermediate changes and reversals are possible.

Selection requires 30 validation pairs across six games, lower log loss and no increase in Brier score versus the training prevalence. Selected transitions have separate final diagnostics. When multiple simultaneous wet fields or insufficient evidence preclude a transition estimate, the simulator can show an explicitly uncalibrated duration sensitivity. Reporting frequency can depend on the conditions themselves. These exploratory transition estimates do not establish a calibrated chance of dew at a venue. Humidity is never used as that probability.

## Reading a report

Reports are stored under private/models/conditions. Each group shows split sizes, target eligibility, support, selected targets and final diagnostics by innings phase and bowling style, including unknown style. Binary diagnostics include natural-log loss, Brier score, mean prediction and observed frequency, ten fixed-width calibration bins and expected calibration error. Log-loss scoring clips probabilities to the range from 0.000000001 through 0.999999999. Run diagnostics include MAE, signed bias, interval width, coverage and the number of available intervals. Missing coverage is null.

The direct scalar comparison translates any available original run interval by the fitted point shift, flooring at zero. It does not rerun the constrained path simulator or claim recalibrated intervals. The separate **prospective** section evaluates the stored shadow outputs that actually ran against the same positions' official forecasts, with groupings by version, phase and bowling style. These pairs can differ from the offline study because incompatible event laws, score limits or time cutoffs can suppress a forecast.

A positive paired difference means the candidate reduced loss. Average deliveries within each match, matches within each fixture date and then dates equally. Approximate 95% intervals use the standard error across daily means only with at least ten dates. Sparse groups, reporting selection, correlated series and overlapping horizons warrant caution. These comparisons do not prove a causal effect.

## Artifact controls and reproduction

A single writer reserves final dates. It publishes hashed model and report files and atomically switches the current pointer. Model files contain fitted terms, training ranges, support counts, group definitions and policy hashes. The inference process checks the file digest, model structure, training time and earliest authorization expiry or 90-day lifetime. The live journal separately checks current authorization for the match. An unavailable artifact leaves the original forecast intact. A blocked training run may retain an earlier unexpired challenger. Check both the latest study status and the active flag.

After stopping the application, the owner can run the following command from the installation directory to return to the preceding eligible challenger. If none is eligible, shadow inference is disabled. The journal, experiment reports and reserved final dates remain intact.

~~~powershell
.\runtime\python.exe -B condition_rollback.py --previous-shadow
~~~

Preserve the reservation and audit files during backup. Reverting the entire private directory to an old snapshot can lose reservations. Reconcile them before further studies. Local hashes cannot prevent deliberate replacement by a privileged account. Only enable research where the retention policy permits retaining the evidence, derived model files and audit records.

The following commands run the synthetic regression tests and developer timing fixture in temporary directories. The second command requires the source workspace.

~~~powershell
.\runtime\python.exe -B -m unittest -v test_condition_training
.\runtime\python.exe -B synthetic_bench.py
~~~

Nine tests passed, including altered final outcomes leaving the fitted model identical, refusal of stale and duplicated rows, rollback, corruption handling and actual transfer of fitted wet/dry inputs into the simulation. The timing fixture uses 2,400 generated positions from 60 synthetic fixtures, split 36/12/12 by match. It measures 24 positions with 1,000 simulated paths apiece. See the [timing output](condition_benchmark.json) for elapsed time, memory use and disk footprint. Measurements exclude baseline creation, communications, journal writes and the website. These tests measure routing, arithmetic, safety and cost. They provide no evidence of real predictive improvement.
