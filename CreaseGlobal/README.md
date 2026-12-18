**Live API update** · [Owner setup, subscriptions and protected credentials](LIVE_SETUP.md) is available in Admin. It takes precedence over earlier console-only setup directions below.

# Crease Global 0.5 · Private Windows edition

**New in 0.5** · Open **Conditions** in the match centre. The preview provides five fictional examples in a separate section. The real application displays only time-eligible records and a distinct shadow column when a model qualifies. No condition estimate has been validated on real results. [Readiness and remaining dependencies](CONDITIONS_READINESS.md) · [Operator input guide](CONDITIONS_INPUT.md) · [Changes](CHANGES_05.md).

For an existing 0.4 private profile read [migration](SETUP.md) before starting. A clean install creates separate accounts. The original data pack and prior models are preserved.

**Start here.** Use this build to inspect real match archives, replay limited-overs innings and compare statistical models. It has no connected live supplier. No billing, paid AI calls or real-money services are active.

## On a Windows laptop

1. Keep **CreaseGlobal-Data.zip** and **CreaseGlobal-Windows-x64.zip** together. Leave the data ZIP closed. Right-click only the Windows ZIP and choose **Extract All**. See [setup](SETUP.md). Choose a new local folder outside OneDrive, shared folders and older Crease installations. Allow 1 GB of free space for extraction and initial use. Leave the runtime folder intact.
2. Open **CreaseGlobal** and double-click **Start.cmd**. Keep the console open. Your browser opens a private session at [127.0.0.1:8765](http://127.0.0.1:8765/). The owner key is encrypted for this Windows account. If automatic sign-in expires, run **Copy access key.cmd** on the same computer, paste into the local sign-in and clear clipboard history. Never share the key, private folder or backups.
3. You should see **Chennai Super Kings 107/3**, chasing 174 on 22 March 2024. Click **Next delivery**. Switch between Forecasts, Scorecard, Timeline, Intelligence, Engines and Sports news. On a phone-sized screen swipe the navigation row for the remaining tabs.
4. Open **Matches**, choose a format and division and tick **Recent replay candidates**. Pick an archived game, select an innings and click **Open replay**. Each innings has its own saved position. All users share it. Scorecards show the eventual outcome, so replay performance cannot establish live accuracy.
5. In **Simulator**, record a virtual outcome before advancing the replay. You start with 1,000 credits. Pending entries reserve their credits. The reciprocal forecast probability supplies the hypothetical multiplier. This can produce large swings on rare outcomes. Export the ledger as JSON.
6. Use **Accuracy** to compare research results, **Coverage** to inspect availability and **Admin** to check the ledger, add or revoke viewers and make backups. Close the console or press Ctrl+C to stop. Restart to continue.

The separate **Crease Global Preview.html** works without a server. It contains five recorded examples and seven positions per example, plus 30 sample coverage groups and an accuracy view. Use the two ZIPs for the whole archive and private accounts.

## Retained archive and model features

The new **Directory** includes players, grounds, selected regional match totals and season placements. Search **Ranji** or **Vijay Hazare** there. Results and titles carry source links. For full ball-by-ball replays use **Matches**. Try **1535465** for the pre-toss and first-innings study. **Accuracy → Verify and score** checks the local ledger and settled horizons. **Admin** shows the operational counters, access levels and proof for a new backup.

The [release decision](PROJECT_STATUS.md), [acceptance checklist](ACTIVATION.md) and [independent data audit](DATA_AUDIT.md) are the starting points for further operation.

Search **1535657** and open the first innings to inspect the extended estimates. **Engines** explains the decision for each supported horizon. In a Test scorecard, try **1528711** for a multi-day study. Read [horizons](HORIZONS.md), [wicket decisions](WICKET.md), [Test and T10](FORMATS.md) and [news and verification](NEWS.md).

The desktop app reads one indexed match at a time. [Measurements](PERFORMANCE.md) describe local performance and the untested 8 GB server target. Verified public Cricsheet updates are available while the server runs. With no other feeds configured, setting the daily request limit in Admin to 1 allows the daily archive check. The default of 0 keeps remote access off. Weekly local fits run even in offline mode. External feeds require separate rights. No fees or purchases are enabled.

## Optional tools

- **Install.cmd** checks files and offers to copy the package to a new folder in the current account's LocalAppData. Extraction alone is sufficient. A previous installation is never overwritten. The installer does not move private data or register startup.
- **Check files.cmd** checks local SHA-256 digests. **Verify.cmd** runs the installed tests in isolated databases. The complete research suite needs the development folder. **Check-dependency.cmd** asks PyPI about the pinned Waitress version. This last command requires internet access.
- For unattended sign-in, monitoring and recovery read [Deployment](DEPLOYMENT.md). Do not open the network port. Keep the prior Crease installation separate and stopped while running this release.
- [Project status](PROJECT_STATUS.md) describes limitations. [Accuracy](ACCURACY.md) and [delivery models](MODEL.md) explain what the numbers measure. [Providers](PROVIDERS.md) and [costs](COSTS.md) cover proposed suppliers. [Coverage](COVERAGE.md), [venues](VENUES.md), [live intake](FEEDS.md), [research](EVIDENCE.md) and [Telegram](BOT.md) describe the data.
- [Security review](SECURITY.md), [architecture](ARCHITECTURE.md), [test report](TESTS.md), [tasks](TASKS.md) and [changes](CHANGELOG.md) are included.

## Attribution

The historical match and register data come from [Cricsheet](https://cricsheet.org/), under the [Open Data Commons Attribution License 1.0](https://opendatacommons.org/licenses/by/1-0/). Keep this notice and the original archive notices. The delivery-derived tables and model inputs are derived works. Selected reference results and placements come separately from English Wikipedia contributors under CC BY-SA 4.0. See [attribution and changes](REFERENCE_LICENCE.md). [GeoNames](https://www.geonames.org/export/) supplied geographic hints under CC BY. Some candidate locations use [Wikidata](https://www.wikidata.org/wiki/Wikidata:Licensing) structured data under CC0. See VENUES.md. The decorative stadium scene is AI-generated and does not represent any particular venue or match. Team initials are text labels.

The Windows x64 embedded Python 3.14.11 distribution includes its licence in runtime. Its original package SHA-256 was 52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964. The local path file adds the application directory. Waitress 3.0.2 includes its licence inside its wheel. Inter is bundled with Inter-OFL.txt. The optional model comparison libraries and Playwright are developer tools only.
