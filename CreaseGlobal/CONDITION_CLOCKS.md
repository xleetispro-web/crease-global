# Delivery-time and study authorization contract

**Local configuration is opt-in.** The website can review weather without enabling any prospective study. A qualifying study requires new authorized observations, outcomes and actual event timestamps. The supplied score APIs have no approved live contract.

The [Sportradar timeline](https://developer.sportradar.com/cricket/reference/cricket-match-timeline) documents a play-by-play endpoint. The [Sportmonks fixture endpoint](https://docs.sportmonks.com/v2/cricket-api/our-api/fixtures/get-fixture-by-id) documents balls and runs. The existing normalization reads a timeline timestamp and a last-update timestamp respectively. Their presence does not establish two independent clocks for physical delivery time. Neither timestamp is automatically promoted to a study label. [Open-Meteo](https://open-meteo.com/en/docs) provides weather model products, without a measurement of a cricket ball's wetness.

## Paired clock input

Extend each authorized [local score snapshot](FEEDS.md) with an optional top-level **event_times** array. Each element is a finite UTC Unix time in seconds for the actual attempted delivery, including illegal balls. One timestamp per ball in original order, strictly increasing. Keep the same source identifiers, match identifier, venue, innings, division, date, team and score prefix. The two independent snapshots still need identical cricket facts. The study keeps the earlier of the two timestamps only when both agree within two seconds. The pair must arrive within 90 seconds of that event. A clock cannot be in the future. Malformed clock arrays cause that feed input to fail validation. Missing or differing clocks cannot supply study evidence.

A licensed normalizer must supply these event times from its verified source. Do not derive them from the HTTP response, commentary, scheduled start, database insert time, weather or polling period. Both event and receipt times and the selected revision are stored in the sealed journal. The identity of the operator and the provenance of external timestamps still require independent review. A privileged writer on the same Windows account can replace local files.

## Prior local policy

Create a restricted **private/condition-study.json** only with explicit authority to retain the underlying observations, event timestamps, immutable audit records and derived research products. The following inactive sample grants no rights. Times require a UTC offset. Match IDs are the complete live innings identifiers. Use each supplier's exact source identifier as a key. Values identify independently verified upstream families. Register the full planned cohort before collecting data.

~~~json
{
  "owner_approved": false,
  "training_and_retention": false,
  "rights_ref": "Replace with the approved agreement identifier",
  "start": "2027-01-01T00:00:00Z",
  "expires": "2027-02-01T00:00:00Z",
  "sources": {"publisher-a": "scorekeeper-a", "publisher-b": "scorekeeper-b"},
  "matches": ["live-example-first", "live-example-chase"]
}
~~~

Approval and retention must both be true and cover each included delivery, report and study window. A fingerprint of the complete policy is captured at prediction time, checked at settlement, checked again for training and required during shadow inference. Editing or withdrawing the policy invalidates eligibility for the old fingerprint. Do not change the cohort mid-study. A later grant cannot retroactively qualify older observations. Keep prior versions in protected audit storage and plan a separate evaluation for a new cohort.

The example is intentionally short. Real collection needs enough dates for all temporal partitions, an embargo and subsequent evaluation. The journal is append-only and is retained locally with the score ledger, including across policy expiry. Expiry stops use and never proves deletion. Where terms mandate erasure or prohibit this retention, decline ingestion until a separate retention solution is approved. Protect backups and study reservation files under the same policy. Do not send credentials in this file or in chat.
