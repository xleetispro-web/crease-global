**16 December 2026 update** · [Live intelligence guide](LIVE_PHASE.md) and [current provider comparison](LIVE_PROVIDERS.md) take precedence for provider order, discovery, budget controls and study setup. [Rolling forecast tests](LIVE_FORECASTS.md) and [news measurements](NEWS_AI.md) are offline evidence only.

**Live API update** · [Owner setup, subscriptions and protected credentials](LIVE_SETUP.md) is available in Admin. It takes precedence over earlier console-only setup directions below.

# Live feeds and worldwide schedules

**Retrieval is off by default.** No accounts, credentials, rights or subscriptions are included. [Review the vendor comparison](PROVIDERS.md) and [usage estimates](COSTS.md). A plan or API key alone cannot authorize the intended use. Keep Telegram off for vendor data unless the agreement also covers bot delivery.

## Worker and credentials

The web service starts the worker. Admin’s UTC daily request allowance starts at zero. A positive allowance is required for vendor, RSS and weather work. Set `CREASE_OFFLINE=1` before startup for an offline session. The worker checks eligible live pairs every 15 seconds, schedule refresh times every minute, and weather and approved news every 30 minutes. These run in separate threads. Missed polls do not accumulate.

After private setup, stop the service and run the relevant commands in a local console. Enter each key at the hidden prompt. Do not put keys in JSON, command arguments or logs.

```powershell
.\runtime\python.exe -B providers.py sportradar
.\runtime\python.exe -B providers.py sportmonks
```

These commands store current-user Windows DPAPI ciphertext in the private data directory under `providers`. Only selected vendors need keys for discovery. The paired delivery gateway needs both keys. Keep the Windows account, data folder, backups, configuration and quota database private. DPAPI protects the keys at rest. Another process running as the same user may decrypt them.

## Discover upcoming fixtures

Use the following inactive example as a guide for `providers.json` in the private data directory. This example requests only Sportmonks schedules. A schedule contract must cover every returned competition on the selected account, local caching and private display. Use a similarly scoped record for `sportradar` to include it in `sources`. Verify actual rights and replace placeholders before setting both enabled switches. Leave fixtures empty for schedule-only use.

```json
{
  "enabled": false,
  "discovery": {
    "enabled": false, "sources": ["sportmonks"],
    "days": 7, "interval_minutes": 360, "max_pages": 5
  },
  "rights": {
    "sportmonks": {
      "free": false, "owner_approved": false, "prepaid": false,
      "approval_ref": "", "permission_ref": "", "total_inr": 0,
      "overages": false, "auto_renew": false,
      "max_calls": 1, "hourly_calls": 1,
      "expires": "2025-01-01T00:00:00Z",
      "schedule_storage_display": false
    }
  },
  "fixtures": []
}
```

- **Existing prepaid access** uses `free=false`, positive whole-rupee monthly cost equivalent, explicit owner approval, prepaid confirmation, separate approval and permission references, no overages and no automatic renewal. There is no monetary ceiling. Use existing, fully paid fixed agreements only. The Sportradar route is production p2. No billing operation exists.
- **Special free access** uses `free=true`, `total_inr=0` and omits owner_approved, prepaid, approval_ref and hourly_calls. This selects trial t2 for Sportradar. Written approval is still required. Default public trials can restrict display or start paid billing.
- Set `expires` to a timezone-aware review deadline within 31 days, no later than rights expiry. Set `max_calls` to the available rolling 30-day allowance. Free records allow 1–1,000. Prepaid records require `hourly_calls` from 1 to 2,000, conservatively applied across all endpoints per vendor. Enter lower limits where needed. The numeric fields record an operator’s attestation. Local validation cannot establish entitlement, detect third-party activity or stop external charges.
- Set `days` to 1–14 UTC calendar dates including today, `interval_minutes` to 30–1,440 and `max_pages` to 1–20. The [Sportradar daily schedule](https://developer.sportradar.com/cricket/reference/cricket-daily-schedule) takes one call per date. The [Sportmonks fixture list](https://docs.sportmonks.com/v2/cricket-api/our-api/fixtures/get-all-fixtures) uses a date filter, both teams, competition and venue. Each additional page uses one call. The worker builds the page URL itself. A missing pagination object yields a single page, so completeness is unknown. A reported total above the configured maximum blocks that vendor refresh.
- The display includes future confirmed start times for [NS](https://docs.sportmonks.com/v2/cricket-api/statuses-and-definitions) or not_started events. Missing venue or division is labelled. Malformed rows are skipped. Status counts represent source records before merging. Schedule identity is separate from live verification. Similar names never authorize polling. The service combines exact time, case-insensitive names, venue and competition matches with optional local `fixtures.json`, returning the nearest 500 rows. Vendor IDs and the oldest synchronization time remain visible to the caller.
- Each refresh replaces its private `upcoming-<vendor>.json` cache atomically after validation. Refresh failures, old caches, changed permissions or disabled discovery can hide rows. A refresh attempted before restart stays subject to the same interval, including failed attempts. Review retention rules and remove expired files and backups when required. Setting the daily allowance to zero stops network access. To hide cached results, disable discovery as well.

## Paired delivery polling

The callable `providers.poll(data, request)` accepts a private directory and a quota-controlled GET function taking a URL and headers and returning bytes. The transport must limit responses to 2 MiB, enforce HTTPS and approved hosts, refuse redirects, debit the aggregate quota before every call and suppress credentials in logs. The function returns status, configured fixture count, published pair count and sanitized errors. A separate `feed.scan()` reconciles accepted pairs before the service processes scores. Neither component ever purchases an account.

For cricket, weather and RSS, worker.py resolves each approved host once, rejects mixed public/private DNS replies and connects directly to a checked address using the host name for TLS certificate validation. It refuses redirects, compressed or oversized responses, and any cricket route outside the four documented routes. A scoped permission check runs again before each cricket request. The worker waits at least 1.05 seconds after each cricket vendor response before another request to that host. HTTP 401, 403, 429 and 503 responses activate an in-memory cooldown for at least a minute, with a five-minute default or the numeric Retry-After period. Preserve network egress restrictions. See [research configuration](EVIDENCE.md).

- [Sportradar Cricket v2 Match Timeline](https://developer.sportradar.com/cricket/reference/cricket-match-timeline) uses trial t2 or production p2 on api.sportradar.com and [header authentication](https://developer.sportradar.com/getting-started/docs/authentication). Match, schedule, competitors, tournament, division, venue, regular innings, allotted overs, score and legal-ball counts must agree. Only events with explicit striker and bowler identities are converted. Unsupported dismissals and mixed no-ball/bye events cause rejection. The final delivery event supplies the upstream time.
- [Sportmonks Cricket v2 fixture](https://docs.sportmonks.com/v2/cricket-api/our-api/fixtures/get-fixture-by-id) on cricket.sportmonks.com uses the server-side [token query](https://docs.sportmonks.com/v2/cricket-api/getting-started/getting-started) with [runs and nested balls.score](https://www.sportmonks.com/blogs/how-to-build-a-live-cricket-score-tracker/). Disable URL logging throughout the transport and proxy chain. Map the licensed [score dictionary](https://docs.sportmonks.com/v2/cricket-api/our-api/scores/get-all-scores) manually to avoid guessing how the feed classifies extras. The adapter requires summary and ball fixture IDs, S1/S2 scoreboard, batting team, ordered attempt numbers, player IDs, score IDs and a timezone-aware last-ball updated_at. The operator's verified league, team and player crosswalk supplies division context. Require actual samples before treating field availability as confirmed.

Both integrations are based on public documentation and strict interpretations of optional fields. Offline tests use synthetic responses, with no provider calls. The shape of production arrays, extras codes, final-ball update time, illegal-ball numbering and dismissal records still require vendor confirmation. Missing fields, changed ordering, absent timestamps, disagreement or exhausted allowances pause publication. The paired adapters support regular T20, ODI and score-only T10 play. They suspend altered conditions and unsupported formats. A timezone-aware delivery update field and precise player mapping are required for Sportmonks. Production availability is unverified.

## Example combined configuration

The following inactive, fictional configuration shows both delivery sources with special free access. For existing prepaid agreements, use the approved fields described above. Add schedule fields only for sources with a separate schedule permission. Store all settings in the same private providers.json file. Replace the examples with confirmed details and keep wire IDs unique.

```json
{
  "enabled": false,
  "discovery": {"enabled": false, "sources": ["sportradar","sportmonks"], "days": 7, "interval_minutes": 360, "max_pages": 5},
  "independent": false,
  "independence_ref": "",
  "interval_seconds": 20,
  "rights": {
    "sportradar": {"free": true, "schedule_storage_display": false, "total_inr": 0, "overages": false, "auto_renew": false, "expires": "2025-01-01T00:00:00Z", "max_calls": 1, "permission_ref": "", "private_storage_display_and_model_use": false},
    "sportmonks": {"free": true, "schedule_storage_display": false, "total_inr": 0, "overages": false, "auto_renew": false, "expires": "2025-01-01T00:00:00Z", "max_calls": 1, "permission_ref": "", "private_storage_display_and_model_use": false}
  },
  "fixtures": [{
    "id":"wire-example-1", "format":"T20", "teams":["North","South"], "batting":0, "gender":"female",
    "start":"2024-12-20T08:00:00Z", "venue":"Example Ground", "competition":"Example Women",
    "target":null, "regular_conditions_confirmed":false,
    "sportradar":{
      "fixture":"sr:match:123", "venue":"sr:venue:13", "league":"sr:tournament:12",
      "teams":["sr:competitor:1","sr:competitor:2"],
      "batters":{"sr:player:3":"Alpha"}, "bowlers":{"sr:player:4":"Beta"}
    },
    "sportmonks":{
      "fixture":123, "venue":13, "league":12, "teams":[1,2],
      "batters":{"3":"Alpha"}, "bowlers":{"4":"Beta"},
      "scores":{"1":["1 Bye",0,1,0,0,false]}
    }
  }]
}
```

Each score entry lists exact vendor label, bat runs, total extras, wide extras, no-ball extras and wicket flag in order. Include every approved code. Both sources must map to the same unique canonical player labels. Keep team order identical and set batting to zero or one as an index. Supply the exact scheduled UTC instant and use a new wire-prefixed key per innings. A chase target must equal the first total plus one. Check the scorecard again when resuming after any delay or change.

Use one worker and one quota database per allowance. Keep provider-quota.db across restarts and restores. Up to eight fixtures may be configured with a 15–60 second minimum interval. The 15-second worker tick can round this up. The live poll window begins five minutes before the listed start and ends after four hours for T10, seven for T20 and twelve for ODI. A paired attempt reserves both vendor allowances before retrieval, even if only one request runs. Discovery and delivery attempts share the hourly and rolling 30-day quotas. The separate daily allowance records individual transport attempts before DNS resolution. Neither channel authorizes subscriptions.

Successful pairs are validated before either file is replaced. Each file is published atomically. During a mismatch the inbox checker may temporarily suspend the pair, then recover on the next consistent scan. Failed polls invalidate managed snapshots. Stopping polling altogether leaves the last snapshot usable only until its 90-second expiry. Reserve wire-prefixed keys exclusively for this poller, with no manually supplied fallback.

## Existing local snapshot interface

For other licensed integrations use the normalized inbox below. Restrict write access to trusted adapter service accounts. Source labels alone cannot authenticate providers.

For each innings use a unique lowercase ASCII key of 1–48 letters, digits, underscores or hyphens. Have each adapter atomically replace its file after every event and verified heartbeat. Use UTF-8 in the data directory's inbox. For key game1 use game1.primary.json and game1.secondary.json. The following stale example describes one file.

```json
{
  "id": "game1", "source": "vendor_one", "stamp": 1700000000,
  "name": "North vs South", "venue": "Example Oval",
  "team": "North", "gender": "female", "date": "2023-11-14",
  "competition": "Example T20", "format": "T20", "target": null,
  "balls": [
    {"seq": 1, "batter": "player01", "bowler": "player12",
     "bat": 0, "extras": 1, "runs": 1, "wide": 1, "legal": false, "wicket": false}
  ]
}
```

Stamp is Unix seconds of the latest genuine upstream confirmation. Never re-stamp cached data on retries. Synchronize clocks. Use canonical IDs for players and consistent venue, match and competition strings. Use T20, ODI, List A, T10 or Hundred. Use the precise name pattern A vs B and identify the batting team in team. The pair of fields date and gender is required for predictions. Supported genders are male and female. Use wide and noball for the respective number of extra runs on illegal deliveries. Omit when zero. The live schema carries participant labels only. Registry-dependent features will have reduced context. Target is null for the first innings or the total needed to win. Include all attempts in order from 1, including illegal deliveries. The schema is exact. A wicket means a team wicket lost. No provider-specific dismissal or extras adjudication is performed.

Two distinct source labels and identical content excluding source and stamp are required. The older confirmation governs freshness. More than 90 seconds old or two seconds ahead fails. Set CREASE_ALLOW_FALLBACK=1 only after approval for game1.fallback.json and other third-provider files. Fallback replaces an absent, stale or invalid source. Two valid but divergent feeds suspend forecasts even if a third agrees with one. A conflicting initial pair creates no match. Existing matches enter Conflict until reconciled. Corrections to accepted history require manual reconciliation outside this gateway. Do not recycle keys. Removing finished files can mark matches Conflict as there is no finalized status.

Snapshots are limited to 256,000 bytes, 420 attempts, 25 runs per attempt and targets up to 2,000. These are operational quarantine limits. Unchanged pairs are idempotent. A batch jump settles previously forecast events once and creates only the newest eligible forecast. The audit log records accepted changes and suspensions. scan() returns per-key diagnostics. Stamped arrival lag is approximate. Real-time utility, provider latency and independence remain unverified. Local receipt order cannot establish that a forecast predates the actual event at the ground. Exclude these logs from prospective accuracy claims until independently timestamped.

## Monitoring paired intake

Admin reads aggregate counters for the current UTC hour and 167 preceding hours. Each approved call records a duration bucket, status and, when available, the supplier timestamp age. The local quota database contains no payloads in these counters. Polling prunes old counters on the next recorded call. A reserved pair includes all attempted pairs, including early rejections. The second vendor is contacted only after the first passes. Its success fraction is conditional. Disputes count normalized pair disagreements. The p95 display is an upper bin edge, with an overflow bucket beyond 30 seconds.

Duration includes authorization, local validation, transport, parsing and, for pairs, local publication. It cannot measure from the on-field ball to an end user's screen. Age can reflect a last-update timestamp rather than delivery time. Negative skew is displayed as zero after applying the freshness rule. Missing observations can mean disabled services, an empty window or unreadable counters. No real supplier reliability observations are bundled.
