# Cricket activation and verification

**Off by default.** The adapters store existing credentials and apply owner-approved rights. They cannot buy access, start trials, confirm a contract or certify that two vendors have independent upstream scoring. All tests below use invented payloads. Production responses, available matches, timestamps and observed network latency remain unverified.

## Owner setup

1. Confirm the permitted competitions, usage, retention, private display and any model activity with each supplier. Check independence of the two scorers for live games. Obtain permission for commentary and messaging separately. A schedule listing alone never authorizes a live fixture.
2. While cricket is paused, save each required protected key on this Windows account. Keep tokens out of settings, screenshots, logs and support messages.
3. Use the complete [schedule or paired configuration](FEEDS.md). Replace every placeholder with confirmed values. Use the checkboxes and fields in **Admin → Live API setup → Cricket**. For paired deliveries paste only the reviewed JSON fixtures array into the mapping field. The form assembles the rest of the settings. Select one or both vendors for discovery. Live ingestion needs both, independent upstream confirmation, both complete fixture mappings and approval of regular playing conditions. Quotas and expiring grants are separate for each vendor. The local daily request limit must also permit work.
4. Check the resulting state. **Configured** means the local keys, grants and mappings passed validation. **Blocked** means something requires review, including expired rights or changed credentials. **Off** means paused or absent. A successful settings save performs no HTTP request. The worker can begin eligible calls once the separate execution controls permit them.
5. Pause before replacing keys, changing account or withdrawing rights. Reapprove the complete configuration after checking coverage and grants. A pause preserves valid local mappings. Handle any required deletion of private, archived and backed-up information separately in accordance with the agreement.

The settings API only writes the fixed local `providers.json` through an atomic replacement. It rejects duplicate or unknown settings, owner-supplied key bindings, missing required keys, unsolicited routes and unsupported fixture mappings. The status API returns flags, counts, selected source names, limits for scheduling, expiry dates and a short reason. It omits key values, digests, fixture mappings and agreement references.

New approvals bind the selected credentials using local, vendor-specific digests in the private `_approved_keys` property. Leave this field out of owner input. Legacy hand-written settings lack the digest. Both the console and owner page require pausing before key changes, and a legacy key file newer than the approval blocks use. File timestamps alone cannot establish the account associated with an old grant. Reapprove legacy settings in the owner form to bind them explicitly. Protect the entire private folder against modification by other processes.

## Provider checks

- Sportradar documents a [v2 daily schedule](https://developer.sportradar.com/cricket/reference/cricket-daily-schedule) with a 300-second cache and a [match timeline](https://developer.sportradar.com/cricket/reference/cricket-match-timeline) with a 10-second cache. The client sends the [API key header](https://developer.sportradar.com/getting-started/docs/authentication) to `api.sportradar.com`. The two paths under `/cricket-t2/en/` or `/cricket-p2/en/` are `schedules/{date}/schedule.json` and `matches/{match_id}/timeline.json`.
- Sportradar lists [typical trial limits](https://developer.sportradar.com/getting-started/docs/bp-rate-limits-and-quotas) of one call per second and 1,000 requests per rolling 30 days. Production allowances depend on the contract. Review the [licensing terms](https://developer.sportradar.com/sportradar-updates/page/terms-and-conditions), including restrictions on use of intellectual property for training and obligations at expiry. Do not infer permission from a trial key.
- Sportmonks documents [fixture discovery](https://docs.sportmonks.com/v2/cricket-api/our-api/fixtures/get-all-fixtures) and [fixture detail](https://docs.sportmonks.com/v2/cricket-api/our-api/fixtures/get-fixture-by-id) under `cricket.sportmonks.com/api/v2.0/fixtures`. The list uses `filter[starts_between]` with local and visiting teams, league and venue. The detail route adds the numeric ID and requests `runs,balls.score`. Keep query strings out of logs. Pagination uses the reported page count and trusted route construction. A response without pagination and without links is a single page of uncertain completeness.
- [Sportmonks cricket pricing](https://www.sportmonks.com/cricket-api/plans-pricing/) lists Major at €29 monthly for 20+ leagues and World at €75 for 60+. Enterprise starts at €129 for 100+ leagues. The advertised allowance is 2,000 calls per endpoint per hour. The app applies its lower configured limit across the selected vendor. Pricing and coverage can change. The [subscription terms](https://www.sportmonks.com/terms-of-service/) describe a card-backed trial with recurring billing and require prior written consent for storage and redistribution. The standard trial does not fit this installation's no-renewal control.

## Fixture and score checks

Use a unique `wire-` identifier for each innings. The live pair supports regular T20, ODI and T10 scores. Missing or contradictory identities, unknown player or score codes, changed conditions, unsupported dismissals, out-of-order records, inconsistent totals, or stale snapshots prevent publication.

- Sportradar uses an `sr:match:` identifier in the timeline route. If the verified response has an `sr:sport_event:` identity, add that exact string as `sportradar.event_id` alongside `sportradar.fixture`. Obtain both from the provider. The adapter never converts the prefix or assumes shared numeric IDs.
- Sportmonks innings can be numeric or use [scoreboard codes S1 and S2](https://docs.sportmonks.com/v2/cricket-api/relationships/scoreboards). A score dictionary entry retains the six fields in [FEEDS.md](FEEDS.md). An optional seventh integer asserts the exact raw `score.runs` value. Some [supplier examples](https://docs.sportmonks.com/v2/cricket-api/our-api/scores/get-all-scores) encode a five-run leg-bye outcome with four raw runs. An explicitly approved entry could be `["1 Leg Bye + 4 Runs",0,5,0,0,false,4]`. This produces zero batter runs and five extras. Extra totals, boundary flags and both providers' normalized delivery sequences must still agree. Legality follows the wide and no-ball mapping.
- A timezone-aware last delivery update is required for Sportmonks. An update timestamp can be later than play. This pair does not provide two independently verified event clocks for training or measured before-delivery accuracy. Score agreement alone cannot change that.

## Optional timeline reports

The reserved `sportradar` commentary source must have its own explicit, unexpired permission for the exact live innings. It reuses the already retrieved timeline after a paired score is accepted. It makes zero additional requests. Only supported literal commentary about pitch, dew, surface, ball wetness and grip is considered. Ambiguous or speculative wording is ignored. The live monitor checks the current grants, keys, both inbox files, match status, timestamp, position and full delivery prefix again before saving. Pending work expires after 30 seconds.

A saved item is a high-uncertainty **reported** claim. It remains visible for review without affecting numerical forecasts. Event time anchors freshness. Receipt is recorded when the app commits the report, and publication time remains unknown. Replaying the same event cannot renew it. Commentary failures leave the accepted score intact.

## Offline regression command

```powershell
.\runtime\python.exe -B -m unittest test_activation_cricket test_providers test_discovery test_worker03 test_wire_commentary
```

These tests exercise the Windows vault using temporary synthetic keys, mocked HTTP responses, grant and key changes, schedule pagination, delivery cross-checks and isolated database insertion. They do not test a paid account or real feed.

