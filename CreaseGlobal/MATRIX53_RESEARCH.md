# Matchup research on the laptop

The research commands run offline in a single isolated process using the existing laptop Python runtime. They do not write model artifacts to the installed application. The result directory must be a separate private research folder outside training, the immutable pulse cache and the original 53 evidence folder. Do not ship archive files, fitted coefficients or private reports with a software update.

## Inputs

- `training` is the existing laptop installation containing the historical databases, engine models and wicket review.
- `index` is the existing read-only matrix evidence index. The earlier zero-weight shadow coefficient files must be next to the index to verify the prior fits.
- `pulse` is the frozen snapshot database. Use the exact protocol revision matched to the prior evaluation.
- `prior` contains the earlier matrix evaluation summary.
- `results` is the protected study destination. Keep each distinct study in its own folder.

Run in order only for a justified reproducibility check. Do not rerun unchanged data looking for a better result.

```powershell
& $python -B matrix53_researchB.py $training $index $pulse $prior $results
& $python -B matrix53_research_reference.py $index $pulse $results
& $python -B matrix53_research_transfer.py $training $index $pulse $results
```

## Study design

The first command checks the code, engine and review hashes against the frozen cache, then verifies the prior score, legal deliveries, wicket state, chase target, ordered prefix, five engine votes and champion probability. It estimates separate role/form, batter–bowler, venue/phase and combined candidate distributions, including leave-one-block-out tests. The second command estimates a constant within-cohort probability reference from fit-only observations. The third tests eligible same-player evidence from other T20 competitions, the other T20 scope, the same ordered batter–bowler pair and exact prior venue. It checks the origin digest and baseline again before reporting. Each arm preserves the original joint support of wickets and runs. Matching a role does not guarantee a matchup.

The fit, calibration, selection and inspected development windows use disjoint games. Samples crossing the cutoff are held. Candidate selection uses only the predefined selection window. Historical development results are exploratory. Keep an unseen reserve and independent prospective checks for the production decision. All challenger customer weights remain zero.

## Reading the reports

- `protocol.json` and `transfer-protocol.json` freeze targets, features, grouping, minimum exposure, reference intervals and date cuts.
- `paired.json` and `transfer.json` contain candidate means, changes from the champion and paired match-cluster intervals. A missing interval means fewer than 30 matches. `dropMinusJoint` is the recalibrated leave-out arm minus the combined variant. The intervals are descriptive and have no multiplicity correction.
- Wicket Brier is binary. The run score sums squared errors over seven mutually exclusive team-run categories. A wicket can co-occur with team runs. Calibration bins contain record count, summed probability and observed event count. Coverage uses the discrete equal-tail interval. Never turn Brier into a percent accuracy.
- `reference.json` records identical-origin comparisons against the fit-only reference. Exposure counts distinguish target origins, target games and distinct players or ordered pairs. They are not separate independent labels or new live settlements.
- Run the synthetic modules `test_matrix53_researchB` and `test_matrix53_research_transfer` with the laptop unittest runner. Tests do not open customer or provider data.
