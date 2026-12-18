# Current ground conditions · v0.5

## For the owner

Open a fresh live innings, choose **Conditions**, then **Record an observation**. Check the ground, date, batting innings and next attempt shown on the form. A new delivery invalidates an open form for the previous attempt.

1. Choose **observed** if you saw it directly, **reported** for an attributed report, **forecast** for a future expectation, or **opinion** for an expert view. Enter the event time in the device’s local time zone. A forecast needs its issue time and a future valid time. Include the speaker for opinions.
2. Write a short authorized summary. Copy only facts you are allowed to record. Enter only supported fields. **No** means an explicit negative observation. Leave absent information blank. A bowler’s style needs the bowler’s name. Ball age counts legal deliveries with the actual ball.
3. Choose uncertainty about the evidence. High uncertainty and opinions remain available for review. They cannot supply selected values. Record dew severity only when dew is positively reported. Confirm rights and save.
4. Review the source, timing and conflicts. A later forecast remains in the future section. A weather update can change the evidence without moving an estimate. The official prediction stays separate from research output.

**Dew chance is not estimated.** Relative humidity measures water vapour relative to saturation. Spread is the difference between simultaneous air temperature and dew point in °C. Neither is a dew probability. A source may explicitly forecast low, moderate or high risk. Rain probability describes precipitation only. Damp ground, dew, a wet ball, grip problems and a pitch description are distinct claims.

## How a report qualifies

The private main database stores observations in the append-only ground_observations table. A proof hashes the entire stored payload. The live match ID binds immutable team, ground, scheduled date, competition, format, division, innings and target, with venue or upstream IDs where available. The service checks the current positional index, matching team metadata and the date window. A source cannot change receipt time or impersonate another channel through the owner form. A conflicting or stale score feed prevents new entries. Keep the Windows account, database, configuration files and source inbox private.

All machine timestamps are Unix seconds UTC in the snapshot and offset-aware ISO timestamps on input. At the feature cutoff, the original event or issue time and receipt must already be known. For model data with no published issue time, that field stays null and the first verified retrieval controls availability. Forecasts must still be for a future time. Manual forecasts may look up to six hours ahead.

| Evidence | Selection window |
|---|---|
| Firsthand observation | 20 minutes from the observation |
| Attributed, ground-specific report | 15 minutes from the observation, or publication for qualifying legacy reports |
| Ball age or named bowling style | Current upcoming attempt only, at most two minutes |
| Current grid estimate | 30 minutes from the model time |
| Weather-provider hourly forecast | Until its next UTC hour boundary |
| Owner or licensed forecast | Until its valid time or two hours after issue, whichever comes first |
| Opinion | 30 minutes for review only |

Automatic licensing deadlines can shorten these limits. A snapshot keeps a recent list of up to 12 stale records for explanation. Expiry governs eligibility. It does not erase stored records. Obtain separate permission for retention, backups and any prospective training. The [evaluation guide](CONDITIONS_SCIENCE.md) explains which records qualify for comparison against outcomes.

### How disagreements are handled

- Fields are selected individually. Each upstream family supplies its latest applicable statement per field. A more recently downloaded older report cannot replace a later observation. For forecasts the nearest eligible valid time is preferred. Replays of identical products do not extend their receipt time. Exact repeated events are rejected, and copied wording with the same values from another family cannot provide extra confirmation.
- Direct observations take priority over attributed reports, then grid estimates. This policy chooses source evidence only. It gives no automatic score advantage and assigns no learned coefficient. Disagreements among the strongest remaining sources make the field unknown and disputed. A weaker contradictory report stays in the evidence. Missing fields never imply dry conditions, a zero reading or an absence of dew.
- Spread is available only when the selected temperatures come from the same report. A severity claim is withheld if dew is absent, unknown or disputed. More than 256 active records or a potentially incomplete scan suppresses selection. Keep reporting families accurate across syndicated channels. The program cannot prove source independence or detect every reworded copy.
- The snapshot includes nullable values, a separate forecast map, field-to-proof references, source mode, family, statement type, speaker, evidence text, negation and timing flags, uncertainty, units and expiry. The version includes selected evidence. A separate feature_version identifies numerical or categorical input changes. Neither is a forecast accuracy measure.
- Older reviewed pitch or dew entries qualify only for the same immutable live innings ID and exact ground as subject, with a matching supported statement, public link and relevant timestamp. Original manual versus automated capture mode is unknown and shown as legacy. Broad weather stories, current headlines, archived previews and old weather prose are never converted into stadium measurements.

## Optional automatic weather

Leave external retrieval off until the conditions of use and actual ground coordinates have been verified. To enable the existing free noncommercial route, the administrator needs an exact live innings identifier, the correct stadium coordinates and a positive daily request allowance. The disabled example belongs at `private/weather.json` or in the configured private directory. Refresh runs in the background. No key or billing action is included.

```json
{
  "enabled": false, "free": false, "noncommercial": false, "model_use": false,
  "cost_usd_micros": 0, "rights_ref": "", "expires": "2025-01-01T00:00:00Z",
  "interval_minutes": 15,
  "fixtures": {
    "live-example": {
      "fixture": "North vs South", "venue": "Example Oval", "date": "2025-01-01",
      "innings": 1, "team": "North", "lat": 0, "lon": 0, "verified": false
    }
  }
}
```

Replace all placeholders and verify that the account is eligible before making the booleans true. Existing verified configurations use their unique live ID and exact venue. Include the additional fixture, date and innings checks above wherever available. Any supplied identifier must agree. A false model_use flag restricts weather to the review card. Incomplete metadata also prevents structured model input. The direct one-off weather command updates only the evidence card.

The weather worker checks due mappings every minute. Set interval_minutes from 15 to 180, default 30. Each attempt consumes a daily slot. Restarting the worker preserves the last attempt. At the fastest interval a continuously eligible mapping can consume 96 HTTP requests per day. [Open-Meteo pricing](https://open-meteo.com/en/pricing) counts some requests fractionally. Allow for up to 13 requested series across current and forecast data even though some variables repeat. Check total usage across installations. [Free access terms](https://open-meteo.com/en/terms) exclude commercial use and undisclosed research at commercial entities. No paid weather route is configured.

[Open-Meteo’s forecast API](https://open-meteo.com/en/docs) supports current estimates based on 15-minute model data, including temperature, relative humidity, dew point, wind, gusts, cloud cover, precipitation and daylight. Current precipitation is tied to its model interval. The hourly forecast separately requests temperature, humidity, dew point, wind and precipitation probability. The local service preserves numerical values and times before formatting the review card. It does not infer ball moisture from the weather model. Grid interpolation and local conditions can differ materially. These reformatted estimates and the derived spread use [Open-Meteo](https://open-meteo.com/) data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Optional approved reporting and commentary

An authorized integration can atomically replace one UTF-8 JSON array per publisher in `private/conditions-inbox`. This is a trusted local file interface, independent of visitor input and score feeds. The disabled access file below is `private/condition_sources.json`. It authorizes nothing as written.

```json
{
  "fielddesk": {
    "enabled": false, "licensed": false, "model_use": false,
    "free": true, "cost_usd_micros": 0, "rights_ref": "",
    "expires": "2025-01-01T00:00:00Z",
    "family": "Example reporting group", "host": "example.org",
    "matches": ["live-example"], "source": "commentary",
    "can_observe": false, "poll_seconds": 60
  }
}
```

The corresponding `private/conditions-inbox/fielddesk.json` could contain this fictional report.

```json
[{
  "id": "live-example", "event_id": "report-004", "fixture": "North vs South",
  "venue": "Example Oval", "date": "2025-01-01", "innings": 1,
  "kind": "reported", "observed": "2025-01-01T14:05:00Z",
  "issued": "2025-01-01T14:05:15Z", "uncertainty": "medium",
  "speaker": "Example reporter", "summary": "Heavy dew on the outfield.",
  "ground_dew": true, "severity": "heavy", "link": "https://example.org/report"
}]
```

- Choose source from board, team, venue, official, local, commentary or expert. Expert sources must use opinion. The source family should identify the originating newsroom or scorer, regardless of mirror host. Use a separate family only for genuinely separate reporting. The service requires an exact approved HTTPS host and a link without credentials, query or fragment. It never fetches the link. Firsthand observation requires can_observe to be true.
- Each item needs an immutable event_id within its family and innings. A later correction requires a new event and a defensible later timestamp. The item time observed holds the observation or forecast issue time. A separately known publication time may be supplied in issued for an observation or report. Forecasts also need valid. Uncertainty is low, medium or high. The browser cannot supply event IDs, source authority, upstream publication overrides or receipt time.
- Use typed numbers, booleans and listed categories. Omit missing fields. For ball_age or style include integer pos, the number of recorded attempts so far. Include bowler for style. Use the same categories as the owner form. A single literal English commentary statement such as “No dew”, “The ball is wet” or “The pitch is slow” can be parsed without extra fields. Complex language, mixed claims, ambiguous timing and translations require authorized human review. Negated and speculative text checks are conservative, incomplete safeguards. Do not use them to verify truth.
- Set poll_seconds from 15 to 3,600. The asynchronous reader permits up to 40 configured channels and 50 entries per file, capped at 128,000 bytes per bulletin. Enable only with current automated capture, display, retention and model-use rights. Existing fixed no-overage access may use free false and prepaid, no_overage and owner_approved all true with zero incremental cost. No purchases or registrations are performed.
- The worker accepts these files independently of the HTTP allowance. CREASE_OFFLINE=1 stops the background worker. This adapter cannot authenticate a publisher by its text label. Restrict file writers and revoke unauthorized channels at the source.

### Source availability checked 15 December 2026

[Sportradar’s match timeline](https://developer.sportradar.com/cricket/reference/cricket-match-timeline) documents event commentary and categorical weather, pitch moisture, surface quality and grass fields. Its descriptions do not establish metric values, ball wetness, exact observation time or an evaluated probability of dew. [Sportmonks’ fixture endpoint](https://docs.sportmonks.com/v2/cricket-api/our-api/fixtures/get-fixture-by-id) documents delivery and venue relations. It does not establish a dedicated verified wet-ball feed. The package provides a controlled path for individually authorized timestamped reports. It does not silently parse paid commentary or infer new rights from a score key. Review [Sportradar terms](https://developer.sportradar.com/sportradar-updates/page/terms-and-conditions) and [Sportmonks terms](https://www.sportmonks.com/terms-of-service/) before processing either supplier’s content.

## Verification scope

The new [input tests](test_conditions.py) use temporary private stores, synthetic innings and mock data. No live credential or real-time provider was used. In a local in-memory SQLite measurement over 320 repeated snapshot builds per case, median and 95th-percentile times were 0.052 and 0.090 ms for an empty snapshot, 0.363 and 0.913 ms with four active reports, and 2.563 and 4.542 ms with 32. This excludes network, real disk contention, model inference, journaling and rendering. These timings give no evidence about dew accuracy or match predictions.
