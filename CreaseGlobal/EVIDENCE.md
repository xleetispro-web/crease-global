**Live API update** · [Owner setup, subscriptions and protected credentials](LIVE_SETUP.md) is available in Admin. It takes precedence over earlier console-only setup directions below.

# Evidence and weather · 0.5

For structured conditions see [CONDITIONS_INPUT.md](CONDITIONS_INPUT.md). The earlier headline and summary store remains separate. Historical weather prose cannot supply timed numerical training inputs. Gridded model information and future forecasts are explicitly labelled.

The [reviewed news ledger](NEWS.md) tracks approved observations, receipt times, corroboration and any conditional model adjustment. The [local classifier study](AI.md) measures language and topic suggestions separately. The headline and weather store below supports human review. No article or automated suggestion can independently authorize a forecast change.

## Access controls

The dashboard reads fresh records from evidence.db under CREASE_DATA (default private). Include it in authorized offline backups with ingestion stopped. These records have no effect on forecasts or historical training. Automatic polling starts disabled. The background worker checks eligible sources every 30 minutes. After confirming permissions, set an appropriate UTC daily request limit in Admin. Zero and `CREASE_OFFLINE=1` disable retrieval. Manual network commands share the daily allowance. Repeated retrieval attempts count even if the connection fails.

Each scheduled publisher requires an exact lowercase HTTPS host under allowed_hosts, a query-free feed address, a current offset-aware expiry, licensed set to true, a nonempty rights_ref, and the integer cost_usd_micros set to zero. Two existing entitlement types qualify.

- **Free** requires free set to true.
- **Already prepaid** requires free set to false, with prepaid, owner_approved and no_overage each true. Use only an existing fixed contract that covers the intended processing, with no incremental charge. These local confirmations cannot verify an agreement, grant permission or prevent external billing. Weather access requires its own approval.

The worker validates every active news definition before fetching. It checks each mapping again before using cached content, including shared URLs. Each HTTPS connection uses a checked public IP and verifies the TLS certificate against the approved host. Redirects, proxy routing, unsupported encodings, ambiguous message framing, private DNS replies and oversized responses are blocked. Keep the local configuration and private stores inaccessible to visitors.

## Scheduled weather

The following disabled example belongs in private/weather.json. The mapping key must identify a currently fresh Live innings whose venue label matches exactly. Obtain independent confirmation of the actual stadium coordinates. City coordinates and unverified registry suggestions are insufficient. Set verified, enabled, free and noncommercial to true only if accurate and after recording valid permissions and an expiry with timezone.

~~~json
{
  "enabled": false,
  "free": false,
  "noncommercial": false,
  "cost_usd_micros": 0,
  "rights_ref": "",
  "expires": "2025-01-01T00:00:00Z",
  "fixtures": {
    "live-example": {"venue": "Example Oval", "lat": 0, "lon": 0, "verified": false}
  }
}
~~~

The scheduler considers at most 32 weather mappings per configuration and skips absent, stale, disputed and replay rows. The Open-Meteo helper sends coordinates, units and requested variables without player, team or fixture identifiers. Never enable it for a commercial service or undisclosed commercial research under [free-tier terms](https://open-meteo.com/en/terms). For commercial access use the [customer setup](ACTIVATION_SOURCES.md) with a licensed key. Keep separate legal and network controls over direct operator commands.

### Reading the weather card

Each [Open-Meteo](https://open-meteo.com/en/docs) request asks for five hourly series and four optional current fields at a single ground over two days. The returned values are model estimates. They do not establish the measured local conditions, presence of dew, likelihood of a delay, or how the pitch will play.

- **Forecast** is for the next UTC hour boundary. Temperature, relative humidity, dew point and wind are estimates at that time. Precipitation probability covers more than 0.1 mm during the hour ending then. Dew spread is calculated as air temperature minus dew point, both at 2 m in °C. Small values indicate limited separation from saturation. They do not establish that the playing surface has become wet.
- **Model** shows the current estimate's own UTC timestamp. Cloud cover, total precipitation over the reported interval, gusts at 10 m and daylight or night are shown when available. The interval must be known for a precipitation amount. Current fields are omitted for absent, future or 30-minute-old timestamps. Missing values stay missing. Unsupported units and out-of-range numbers invalidate the report.
- A single request covers the fields above. Keep within the provider's [free limits](https://open-meteo.com/en/pricing) across installations. The local daily count cannot account for calls elsewhere. The service supplies no reliable publication time for these estimates. Retrieval time determines freshness and the publication field remains blank. Reformatted forecasts and the derived spread use [Open-Meteo](https://open-meteo.com/) data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Operator examples below use placeholders. From the project directory substitute the installed Python executable, exact match key and approved source information.

~~~powershell
python evidence.py MATCH_KEY news "https://example.org/approved-feed" "Specific fixture phrase" --licensed
python evidence.py MATCH_KEY weather LATITUDE LONGITUDE --licensed --noncommercial
python evidence.py MATCH_KEY pitch "https://example.org/report" "YYYY-MM-DDTHH:MM:SS+00:00" "Reporter, reliability assessment" "Original summary of observed conditions"
python evidence.py MATCH_KEY expert "https://example.org/interview" "YYYY-MM-DDTHH:MM:SS+00:00" "Speaker, reliability assessment" "Original summary of opinion"
~~~

- The operator controls source access. Individual manual news and weather commands are separate one-off requests. These require the indicated flags and a positive daily allowance. They bypass scheduled fixture mapping and expiry checks. Supply only independently authorized, no-charge sources and confirm the current venue and fixture before use. Use only trusted public HTTPS URLs without embedded credentials or tracking tokens. Source links are displayed. Never pass links obtained from visitors into this command. The licence flag attests that automated retrieval, headline storage and display are permitted. It performs no rights check.
- RSS 2.0 requires UTF-8, no redirects, at most 1 MB and a dated item with an HTTPS link among the first 100. Phrase matching can misattribute stories. Review manually. News and opinions expire after 48 hours, pitch reports after 12. Old and future reports are skipped. Exact repeated records are ignored. Matching headlines from the same URL collapse to their newest entry. Different links remain visible. The system does not independently verify claims.
- Verify decimal coordinates against the actual ground, including longitude sign. Only the newest weather estimate under one hour old appears. Review [Open-Meteo eligibility](https://open-meteo.com/en/terms) before enabling free noncommercial access.
- At the built-in 30-minute interval each eligible mapping or unique feed can use approximately 48 calls daily. Avoid duplicate scheduled runs. Remove old records under the approved retention policy. There is no automatic deletion.

Offline fixture tests cover RSS filtering, duplicates, expiry, unsafe URLs, XML declarations, future reports, fixture separation and weather forecast rollover. No live publisher or weather endpoint was tested.


## International source discovery

The batch worker discovers locally approved publisher mappings for arbitrary regions, competitions and languages. It does not crawl the web or infer rights from a public link. No licensed channels are bundled. A trusted operator can put one UTF-8 JSON file per authorized channel under private/sources. The following example is disabled and uses a reserved domain.

~~~json
{
  "licensed": false,
  "free": false,
  "cost_usd_micros": 0,
  "allowed_hosts": ["example.org"],
  "expires": "2027-01-01T00:00:00+00:00",
  "rights_ref": "replace with internal licence reference",
  "url": "https://example.org/sport/rss",
  "region": "Region",
  "publisher": "Publisher",
  "assessment": "Secondary reporting",
  "fixtures": {
    "live-example": ["Team Alpha", "Team Bravo", "Women"]
  }
}
~~~

Set licensed true only after confirming permitted automated access, storage, display and downstream destinations, including bot delivery if enabled. All mapped terms must appear in the headline, ignoring case. Use disambiguating names in the publisher's language and remove expired fixture mappings. Headlines remain unverified and can match unrelated games. The assessment comes from a human reviewer. Names, dates and permissions require auditing. Restrict network egress to approved publisher hosts and never allow visitor-supplied mappings.

Run `runtime\python.exe -B evidence.py world batch` from the application directory for a manual pass through the same permission checks. Avoid overlapping scheduled passes. Each run considers the first 100 alphabetical JSON files and up to 100 fixtures per file. At 15-minute intervals a unique feed needs 96 requests daily, subject to permission and quota. Failed endpoints can be retried by another mapping. Expired authorizations and malformed sources generate error counts. Review those before extending collection. Budget weather separately.

For reviewed pitch or expert material append --topic "winner" --stance "team-alpha" or equivalent controlled values to the original ingestion command. Use one canonical topic per question, scoped to the same fixture, and make speaker and status explicit in attribution. Different stances trigger a conflict label. Matching stances from distinct hostnames show agreement with unknown independence. Revisions can flag a conflict until expiry. Open the underlying links and check chronology, quoting and syndication before interpretation. No signal is assigned weight by celebrity.

## Editorial examples checked 15 December 2026 UTC

These historical publisher records illustrate the difference between reports, official decisions and opinions. They are references only. Day-level publication dates are unsuitable for intraday forecasting and cannot prove availability at match time. No item here has been backfilled into a replay.

- The [ICC initial injury report on 17 June](https://www.icc-cricket.com/tournaments/womens-t20-worldcup-2026/news/india-suffer-injury-concern-in-women-s-t20-world-cup) described an uncertain situation. The [18 June replacement decision](https://www.icc-cricket.com/tournaments/womens-t20-worldcup-2026/news/india-name-replacement-as-spinner-ruled-out-of-t20wc-2026) is stronger evidence on tournament availability, effective only from its publication.
- The [PCB Asia Cup announcement](https://www.pcb.com.pk/press-release-detail/sadaf-shamas-replaces-injured-najiha-alvi-in-pakistan-squad-for-acc-women-s-asia-cup.html) dated 24 August 2026 is a primary source for a squad replacement. The [PCB West Indies preview](https://www.pcb.com.pk/press-release-detail/fatima-sana-led-pakistan-upbeat-for-t20i-series-challenge-against-west-indies-women.html) is useful for fixtures, with team commentary treated as attributed opinion.
- [Cricket Australia WBBL team analysis](https://www.cricket.com.au/news/4598445/scorchers-wbbl12-preview) and [ECB Women's Blast preview](https://www.ecb.co.uk/news/4506572/vitality-blast-womens-competition--teambyteam-preview) provide regional editorial context. They do not establish a final XI.
- [Ricky Ponting's assessment published by the ICC](https://www.icc-cricket.com/tournaments/mens-t20-world-cup-2026/news/ponting-analyses-australia-s-chances-at-t20-world-cup) is a former captain's perspective. No measured forecasting advantage follows from the source alone.

## Incremental predictive value

No eligible archived forecast pairs were supplied. There is no measured improvement from these inputs. The offline evaluator accepts a JSON array of pre-recorded paired first-innings score forecasts from an independent holdout, one row per fixture and kind. Required keys are fixture, kind, forecast, start, settled, baseline, enhanced and actual. Supply offset-aware ISO timestamps and numeric scores. Both predictions must be frozen at the same forecast time using identical models except for the named signal. Preserve separately signed input logs and model hashes because the file alone cannot prove this.

Run runtime\python.exe -B evidence.py world ablate PAIRS.json against the evidence database containing the original retrieval timestamps. The evaluator requires forecast before start before settlement and an unexpired report retrieved strictly before the cutoff. It skips unavailable pairs and rejects duplicate fixture and kind combinations. Positive mae_reduction means lower absolute error with the extra input. Empty output means no usable pairs. Report uncertainty by competition and season before considering promotion. This diagnostic does not train enhanced models, validate operator-supplied probabilities or establish causal impact.

Offline tests in test_evidence.py, test_weather04.py and test_worker03.py cover timing, optional fields, credentials, shared fetches, quotas, changed permissions, one checked DNS resolution, unsupported weather units and late evidence.
