# Frozen checkpoint diagnostics and revised chases

Run these checks offline on a read-only, version-pinned copy of the baseline. They depend on the private outputs from [the original session experiment](SESSION53.md). Do not regenerate or optimize those outputs. Missing or mismatched artifacts block direct comparison.

The diagnostics module replays only the previously examined development period. It checks each private artifact digest and reconciles all scheduled and matched counts, matched MAEs and mean differences against the original scorebook. It does not load fresh reserve data, fit coefficients, fetch from providers, publish forecasts, alter enrollment or change weights. The revised module reads older completed Cricsheet records. Their recorded final chase targets are suitable only for arithmetic tests. A final result cannot establish when revised terms became available.

## Running a private audit

Use the trusted candidate code as the current directory. Bind the installed baseline only for read-only model, data and runtime dependencies. Set four paths locally. The archive contains world.db, deliveries.sqlite, engine files and runtime. Private staging contains the original per-cohort private artifacts. The old report contains Checkpoint53.json and Audit53.json. Out must be a new, protected folder outside source, installation, synchronization and public trees.

```powershell
$python = Join-Path $archive 'runtime\python.exe'
$env:CREASE_OFFLINE = '1'
& $python -B -c "from pathlib import Path as P; import os,sys; a,b,c,d = (P(v).resolve() for v in sys.argv[1:]); sys.path.insert(0,str(a)); import engine_global,make_data; sys.path.insert(0,os.getcwd()); import session53_diagnostics as audit,session53_revised as rev; audit.extract(a,b,c,d); audit.export(d); rev.execute(a,d)" $archive $privateStaging $oldReport $out
& $python -B -c "import sys,os,unittest; sys.path.insert(0,os.getcwd()); unittest.main(module=None)" -v test_session53 test_session53b
```

For the protected customer publication integration tests, run in a complete isolated deployment or bind the original runtime, engine verification and model roots. The source-only checkout intentionally excludes those dependencies.

## Interpretation

- MAE uses runs, never percentages of likely outcomes. Differences are full candidate minus incumbent on identical prefixes. Bias is prediction minus actual. Positive differences mean increased absolute error. Coverage and width refer to the respective available marginal prediction intervals.
- Group intervals use match-clustered standard errors with at least 30 matches. A deterministic 5,000-draw whole-match bootstrap recomputes absolute and relative error differences for the nominated cohort. Each sampled match contributes all its original prefixes.
- Holm's step-down adjustment uses two-sided normal approximations across every paired group, conservatively retaining cells with no test statistic in the family size. The screen is exploratory. The development sample was already inspected. Evidence from this set cannot authorize selection.
- The state-only arm was separately fitted. Compare it on common triples. Report incomplete triples without attributing the full error difference to context. The latest support count uses pair availability, including a neutral or negative estimated effect. Earlier feature_counts.pair counted positive signal only. Model inputs and coefficients never depended on this diagnostic.
- Archive revisions and early ends are retrospective strata, never inputs. Revision numbers do not establish source freshness. Competition and phase breakdowns overlap. Within each partition, weighted score differences must reconcile to the group. Sparse breakdowns do not support segment-level decisions.
- Arithmetic checks explicitly withhold a regulation forecast under revised or inconsistent terms. The current over occupies a complete unit at a boundary. The next complete over requires the rest of the current unit and one further unit. No revised win probability, local DLS resource estimate or projected score is manufactured.
