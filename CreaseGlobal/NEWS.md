# Sports news intelligence · 0.5

The single-signal rule below belongs to the legacy wicket feature. The separate [joint shadow learner](CONDITION_MODEL.md) reads compatible, corroborated news alongside current conditions, prior form, opponent and venue. It uses measured outcomes and support checks. It cannot add multiple legacy offsets or promote a prose opinion into a weather observation. [Condition input policies](CONDITIONS_INPUT.md) describe direct observation and forecast ingestion.

**Current statistical effect is zero.** No qualifying historical archive of news with contemporaneous receipt timestamps or validated live settlements was supplied. The software can ingest observations, check whether they were available at forecast time, and train and apply an adjustment. The included retrospective items demonstrate source handling only.

## What a match shows

1. The opening replay includes five linked, short, dated summaries covering an injury, a team change, the surface, weather and a former player’s view. The source dates include offsets. The review date indicates when the research was assembled. These items never enter the live feature ledger.
2. The website loads sources on demand. Earlier batting and bowling windows use registry IDs and the same format and division. Team form uses exact names, with the most recent earlier matches first. The live gateway can use owner-verified IDs. Missing identity remains unknown.
3. Approved RSS entries are labelled by local keyword and script rules for injury, team, pitch, weather and analysis. These rules can miss negation, names, language variants and sarcasm. A headline alone cannot establish a fact, a specific diagnosis or the independence of a reporter. The weather card is a forecast, with its retrieval time recorded separately. [Input guide](EVIDENCE.md) covers licensing and retrieval.
4. For a fresh dual-source innings, the owner can enter an approved observation in **Sports news**. Use the affected batting or fielding side for a team or injury item and ground for other types. Use the same subject across corroborating reports. The category, subject, claim, attribution and publisher group are recorded with a public HTTPS link, publication time with offset, server receipt time and digest. Named experts and former players remain opinions.

## Automatic, authorized structured reports

For a trusted local publisher integration, the operator can define **private/bulletins.json**. Keep each upstream reporting family under a stable identifier. The following disabled example authorizes nothing. A real mapping needs operator-verified rights, no additional per-call charge, the exact article host, approved live innings identifiers and a current expiration.

~~~json
{
  "board": {
    "enabled": false, "free": true, "rights_ref": "Replace with actual permission",
    "family": "Example board", "host": "board.example.org",
    "matches": ["live-demo"], "expires": "2026-12-31T00:00:00Z"
  }
}
~~~

An approved local process atomically replaces **private/bulletins/board.json** with at most 50 structured reports. The fixture text must match both score suppliers. The operator controls the publisher family, trusted file permissions and side mapping. Receipt time always comes from the local process. Repeated observations are deduplicated. This example uses fictional names and dates.

~~~json
[{
  "id": "live-demo", "fixture": "North vs South", "category": "Injury",
  "subject": "Example player", "claim": "doubtful", "side": "batting",
  "summary": "The team reported a fitness check before selection.",
  "published": "2026-12-15T07:00:00Z",
  "link": "https://board.example.org/match-report"
}]
~~~

The monitor checks this local inbox about once a minute. A matching fresh innings must already exist. A report accepted after a forecast can affect only subsequent positions. Configure **private/rosters.json** separately when both incoming score feeds use precisely verified player labels. Each entry maps an exact live ID to an object with verified true, the exact fixture name in name, ISO match date in date and a people object mapping unique labels to eight-character Cricsheet IDs. Unknown or conflicting IDs receive no identity-based boost. Use an independently maintained mapping, never a surname guess.

## Evidence and model decisions

| Category | Allowed claims | Maximum age |
|---|---|---|
| Injury | out, doubtful, available | 7 days |
| Team | selected, omitted, replacement, captain | 48 hours |
| Pitch | dry, seam, spin, flat, slow, balanced, grass, bounce, two-paced, used, deteriorating | 24 hours |
| Weather | rain, clear, dew, wind, hot, humidity, cloud | 1 hour |
| Former player or Expert | batting, bowling, neutral, with a named speaker | 48 hours |

The newest claim from each reporting family supersedes that family's older statements. Conflicting current claims are disputed. Agreement needs two declared families, two article hosts and distinct summaries. Opinions also require two different named speakers. These tests cannot prove the absence of syndication. The owner must check upstream ownership. Too many active observations or multiple distinct features prevent an adjustment. External text is never executed.

At a fresh position the app freezes qualifying hashes and the cutoff alongside the unadjusted wicket probability. The adjustment is a bounded change to log odds, applied before match constraints. The first delivery then feeds the path simulation. The independent run-horizon study remains unchanged. Ledger entry and outcome order, match date, time to settlement, unresolved conflicts and a two-day embargo restrict the weekly fit. Replays and synthetic samples cannot contribute. A single feature is estimated within a format and division. It needs 240 fixtures on at least 90 dates, disjoint time folds, at least 40 fixtures in each and improvement in both Brier and log loss on both later folds. Each improvement must exceed 3.8 estimated standard errors using day-level averages. Offsets expire after 14 days and are bounded by ±0.25. No rule guarantees real-world generalization.

The stored news table is append-only and its references are sealed with the forecast. Local machine administrators remain a trust boundary. Restrict access to injury information and only use legally authorized public facts. The next scientific step is independently timestamped prospective ablation by competition, including lineup status, calibration, duplicated sources and cross-day dependence.
## Editorial review in 0.4

The [local classifier](AI.md) supplies a topic, report type, language and relevance suggestion alongside keyword triage. A suggestion is excluded from the model ledger. Reviewed items are also visible to the corresponding intelligence modules. The reporting group table shows current statements by publisher and speaker, disputes, corroboration and mean delay from publication to receipt. No speaker accuracy or diagnosis is implied. More than 500 recent candidate reports disables adjustment because a partial scan could hide contradictory evidence.

The local bulletin reader can use a prepaid, fixed entitlement with free set to false, prepaid, no_overage and owner_approved all true, cost_usd_micros set to the integer zero, and the same active rights and fixture checks. This reads an authorized local file. Any agreement covering a feed must be approved separately.
