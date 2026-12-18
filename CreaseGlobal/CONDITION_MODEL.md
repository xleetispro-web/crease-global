# Condition-aware forecasts in v0.5

**Operational adjustment is disabled.** A current observation can change what the site displays while the original forecast stays fixed. A numerical experiment also needs a time-eligible, locally fitted model, matching study authorization, adequate training support and a reproducible original delivery distribution. This release ships no learned condition coefficients or dew occurrence estimator. Humidity and temperature spread remain physical quantities. Neither is a dew probability.

## What can run

The challenger has separate partitions for men's and women's T20, ODI, List A and Hundred matches. It checks the actual official forecast at the requested position. Unsupported groups, completed innings, revised targets, super overs and interruptions receive no adjustment. T10, Test and other multi-day matches have no compatible validated delivery model for this experiment. First-innings result corrections require an enabled original match estimate. A chase uses its announced target. A team that only ties the score has not reached that target.

The three entry points in condition_engine.py are used in order on the same observed prefix.

1. `features(m, balls, p, snapshot)` builds a flat numerical feature map for the sealed revision.
2. `targets(p, m, balls)` captures the original comparator. The engine reconstructs the detailed event distribution and checks it against the saved probabilities. This supplies the exact mean next-delivery runs, including all extras. Without that distribution the mean is omitted. The heterogeneous “other” run bucket has no assumed value.
3. `predict(m, balls, p, snapshot, features, model)` returns an isolated experiment marked Shadow or an Unavailable response with no targets. It never edits the official object. The caller retains the fitted version, feature cutoff, scores, method by target and evidence behind each revision.

| Target | Interpretation |
|---|---|
| runs | Expected runs from the next attempt, including extras |
| wicket, extras, boundary | Marginal probabilities from the same event law |
| current | Further runs to the end of this over or set |
| next | Runs in the following over or set |
| 6, 10, 12 | Runs added over that many legal units from the current position |
| innings | Final innings score including runs already made |
| chase | Probability of reaching the announced target in regulation |
| match | Probability of team one winning in regulation during the first innings |

Units have six legal deliveries, except five in the Hundred. Unsupported remaining lengths are omitted. An early innings end holds the total fixed and adds no further runs. A score interval appears as a separate pair of endpoints when available.

## Evidence and matchup

condition_features.py reads only the selected snapshot values, the corroborated news categories and the observed delivery prefix. The snapshot service checks source rights, fixture identity, times, expiry, duplicates and conflicts. The feature builder also checks the selected evidence times and the identity of a structured snapshot. A mismatch between a known next bowler and a style report suppresses that style. It never infers ball age from total legal balls or infers a bowling style from a name.

- `condition/` contains supported physical readings, explicit boolean values, reported categories, bowling style, ball age and corroborated injury, team, weather or pitch claims. A forecast uses a separate `forecast_` field and an issue-to-valid lead where both times exist. The reported categorical dew outlook is encoded once, even when repeated for display. An attributed report about weather stays distinct from an observed wet ball. Expert opinions do not enter this numerical model.
- `missing/` distinguishes an absent reading from an observed negative. A recorded dry ball is zero. An unknown ball has no wet-ball value. Every condition must also pass the training sample and range checks.
- `context/` includes innings progress, phase, target pressure, wickets, free-hit state, partnership, recent attempts and current batter and bowler form. The spell counts legal deliveries in consecutive bowling appearances with at most one intervening unit. Incoming batters and unannounced bowlers can be unknown.
- The history lookup requires earlier completed games in the same division and format. It uses up to ten recent games per role, up to twenty joint appearances for the exact batter and bowler identifiers, and up to forty regular matches at a uniquely matched venue. The current date and later games are excluded. Historical player signals require verified identifiers. Sample sizes accompany rates. Unknown identities stay missing.
- `cross/` and `joint/` encode interactions with form, head-to-head rates, venue, phase, style, age and other reports. A report of dew does not discard the matchup. The fitter can retain only a subset of these terms. A source confidence flag is never interpreted as a predictive coefficient.

A model correction needs the joint combination of observed fields and categorical or boolean states in at least six distinct training matches, all numerical conditions inside their training ranges and an active fitted condition term. An unsupported combination does not trigger several independently fitted offsets. The displayed used fields come from actual nonzero, non-centered terms. A field may be displayed or serve as an eligibility check without contributing numerically.

## Path calculation

condition_paths.py applies a fitted log-odds residual to each supported binary event and an additive residual to the mean runs. It then finds a single joint probability distribution on the original allowed delivery events. The method minimizes relative entropy subject to the feasible fitted moments. Damped Newton updates use the event covariance matrix. A failed solve or incompatible requested moments withholds that path experiment. Correlated events can move together even when only one has a directly fitted residual.

The shared engine_global.py simulation consumes this joint law on the first attempt and adjusts future event tables using the same fitted arm with phase and exposure changes. It retains the baseline rotation, bowler limits, illegal deliveries, free-hit dismissal restrictions, wickets and chase termination. At each phase or exposure change it rechecks feature support. It drops actor-specific terms when the original matchup no longer applies. Delivery-specific style and age expire at the end of the current unit. The remaining score and form covariates describe the forecast origin. Simulated exposure never becomes a new observation. An unsupported later state uses the original event table.

The wetness model uses a separate reproducible random stream. With one directly observed wetness field and enough independently timed training transitions, wet and dry episodes have separately fitted geometric durations in legal balls. An illegal ball does not advance this clock. A switch removes related severity and grip claims. Subsequent switches can occur in the same path. Gaps between reports cannot reveal switches that reversed before the next observation.

**When duration evidence is insufficient**, the experiment samples a withdrawal point uniformly over the remaining legal deliveries. After that point, related wetness, severity and grip fields become unknown. This sensitivity assumption also applies to multiple wetness fields without a fitted joint transition law. It does not estimate the probability of dew, a drying time or a future source observation. No time-to-delivery conversion is assumed. Other cutoff-time features stay fixed except for the phase and actor rules above. The result explicitly identifies this sensitivity mode. Persistence diagnostics count simulated attempts and distinct adjusted or fallback tables.

## Separate horizon and match estimates

horizons.py applies directly fitted scalar corrections to an enabled expanded baseline, or to the original simulation point where the expanded estimate was unavailable. The next-ball expanded run bins use the ratio of corrected and original event probabilities, renormalized on permitted support. The five historical engine weights remain frozen. There is no dynamic weighting claim. The direct horizon uses a translated reference interval constrained by the existing score and chase support. It never reinstates an interval withheld by the expanded model.

match_forecast.py keeps the historical regulation tie rate and moves probability between the two sides only when the resulting three-way distribution is valid. An infeasible correction is withheld. The detailed simulation remains available separately from independently fitted point estimates. For flat shadow targets, a supported direct correction takes precedence, followed by the conditional simulation where available. These two approaches can disagree. Simulation percentiles describe path variation. Neither path ranges nor translated intervals have prospective calibration.

Training evaluates the learned scalar residuals against original and context-only controls. The resulting scores do not establish the accuracy of the constrained simulation, subsequent state transitions or final deployment decisions. Those need separately settled shadow calls. The release lacks an adequate authorized sequence of time-stamped observations, receipt and delivery clocks, matched outcomes, repeated wet and dry reports, and independent match-day splits for every relevant partition. Leave the original forecast in place until those data exist and the separate review supports a change.

## Regression checks

Run the isolated engine tests from the application directory.

    .\runtime\python.exe -B -m unittest -v test_condition_engine

Nine synthetic tests cover the eight format and division partitions, dry, damp, wet and unknown states on identical prefixes, simultaneous weather, lineup and pitch claims, expiry and identity, actual snapshot ingestion, historical cutoffs, transitions and all listed horizons. They include a fitted synthetic training-to-inference round trip. Deliberately nonzero test weights and synthetic labels are confined to tests and temporary profiles. These are software checks with no evidence of real-world weather or dew prediction accuracy.

As a separate regression check, the sorted JSON outputs for the original simulation, expanded horizons and match estimate were compared before and after the shared engine change. Both innings of packaged fixture 1535465 at 32 observed attempts produced identical SHA-256 digests. This checks those positions only.

