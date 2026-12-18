# File inventory · 0.5 vs 0.4

The lists below compare file contents against the 0.4 workspace. All previous application files remain present. The Windows application manifest FILES.sha256 and this generated CHANGES_05.md inventory are also rebuilt. The embedded runtime and the separate three-database archive are unchanged. Original model and gate files were retained. No private profile is included.

## Added to the developer tree

- `bench_http05.py`
- `benchmark05.json`
- `benchmark05.py`
- `condition_benchmark.json`
- `CONDITION_CLOCKS.md`
- `condition_demo.py`
- `condition_engine.py`
- `condition_eval.py`
- `condition_features.py`
- `condition_ledger.py`
- `CONDITION_MODEL.md`
- `condition_paths.py`
- `condition_rollback.py`
- `condition_samples.py`
- `condition_training.py`
- `condition_view.py`
- `conditions.py`
- `CONDITIONS_INPUT.md`
- `CONDITIONS_READINESS.md`
- `CONDITIONS_SCIENCE.md`
- `Migrate 0.4.cmd`
- `migration05.sql`
- `PROGRESS05.md`
- `synthetic_bench.py`
- `test_condition_engine.py`
- `test_condition_ledger.py`
- `test_condition_training.py`
- `test_conditions.py`
- `test_upgrade05.py`
- `upgrade05.py`
- `web_benchmark05.json`

## Changed in the developer tree

- `ACCURACY.md`
- `ACTIVATION.md`
- `app.js`
- `ARCHITECTURE.md`
- `BENCHMARK.md`
- `BOT.md`
- `browser_checks.py`
- `CHANGELOG.md`
- `core.py`
- `COVERAGE.md`
- `DEPLOYMENT.md`
- `engine_global.py`
- `EVIDENCE.md`
- `evidence.py`
- `feed.py`
- `horizons.py`
- `index.html`
- `install.py`
- `integrity.py`
- `maintenance.py`
- `match_forecast.py`
- `membership.py`
- `MODEL.md`
- `NEWS.md`
- `PERFORMANCE.md`
- `preview.py`
- `PROGRESS.md`
- `PROJECT_STATUS.md`
- `README.md`
- `SECURITY.md`
- `server.py`
- `SETUP.md`
- `style.css`
- `supervisor.py`
- `TASKS.md`
- `telegram_bot.py`
- `test_operations.py`
- `TESTS.md`
- `ui_test.cjs`
- `VENUES.md`
- `web_benchmark.py`
- `worker.py`

## Packaging and review

The source archive adds work/package05.py, work/release_bundle05.py, work/source05.md and the accompanying development instructions. The matching top-level release contains the Windows and source archives, release guide, preview, screenshots, reports and checksums. An immutable copy of the existing data ZIP stays separate from the application.

## Tests

The [verification record](TESTS.md) and [performance report](PERFORMANCE.md) cover actual test and benchmark runs. The new [conditions matrix](CONDITIONS_READINESS.md) distinguishes software checks, real-world statistical evidence and remaining external dependencies.
