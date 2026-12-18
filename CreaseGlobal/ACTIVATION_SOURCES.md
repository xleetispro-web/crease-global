**News and weather update · 16 December 2026** · [Combined owner setup](NEWS_WEATHER_SETUP.md) supersedes earlier instructions on hosted news analysis, manual free checks and weather mapping. The [Gemini guide](GEMINI_LIVE.md) explains eligibility. A key and a successful probe are required. No gain in match prediction accuracy has been established.

# Owner setup for weather, headlines and field reports

**Start with the network allowance at zero.** Enter settings under the Windows account running the service. Saving a form makes no request. Once a valid source and a positive daily allowance coexist, a scheduled check can start without another click. A local commentary reader can run with a zero network allowance. Set `CREASE_OFFLINE=1` before starting the service to stop all these checks, including the local reader.

A **Configured** source passed local checks. Only a successful retrieval can show whether a provider accepts the account and supplies the selected data. The **Review** state flags problems such as expired rights or a changed weather key. A live match can still have no matching news, no usable observation or no eligible weather location. Daily requests count attempts across services, including failed connections. Keep a separate record of the supplier's billing units and other consumers of its allowance.

## Approve one innings

1. Use the exact `live-` innings ID, including its prefix. Weather and commentary require a fresh, undisputed Live innings at ingestion. Settings can be prepared before the first delivery.
2. Enter a short internal reference for the written permission and a future expiry with a time zone. Check whether the agreement covers retrieval, storage, backups, attribution, display and every intended use, including model development and onward delivery where applicable. A checkbox records your decision. It cannot verify a contract.
3. Select free access only where permitted. For an existing prepaid plan, confirm that requests cannot trigger additional charges. These controls do not purchase, renew, upgrade or cancel services.
4. Approve the source. For another fixture on the same source use the same source settings, reference and expiry. Supply the new innings ID and the fixture-specific fields. A change that would also renew other fixtures is blocked. Disable the source and approve each mapping again if its terms change.
5. For an authorized network test, set a suitable daily request allowance. Run the worker check or wait for the next scheduled cycle. A manual check uses the same filters, freshness requirements, cooldowns and quotas. It can process other eligible fixtures on that worker. Inspect the worker result and evidence on the correct innings.

Disabling a source stops further checks. It retains previously saved reports and does not revoke an external credential. Follow the agreement's retention and access requirements separately. Use the dedicated credential form for keys. Never paste one into a URL, rights reference or report.

## Open-Meteo

| Owner input | Effect |
|---|---|
| Stadium and coordinates | Copy the exact venue label from the innings and independently verify the ground's latitude and longitude. West and south have negative signs. A city centre can select a different grid cell. |
| Free | Only for qualifying noncommercial use under the [service terms](https://open-meteo.com/en/terms). Advertising, subscriptions and undisclosed commercial research are excluded. The worker contacts `api.open-meteo.com`. |
| Prepaid | Save an existing customer key under Open-Meteo, then approve the prepaid source. The sole destination is `customer-api.open-meteo.com/v1/forecast`, as specified in [Open-Meteo's plan and endpoint guide](https://open-meteo.com/en/pricing). |
| Structured use | Enable only with permission for the [condition records](CONDITIONS_INPUT.md). Leave it off for review cards alone. |
| Interval | 15–180 minutes per mapping, default 30. The scheduler checks eligibility every minute. Up to 32 mappings share one account, interval and rights policy. |

A paid key is stored with Windows current-account DPAPI. Approval is bound to that encrypted file. Removing, changing or re-saving the key suspends retrieval until the account is approved again. The worker never falls back to the free API. The provider requires the key in its HTTPS request query. The application stores a public documentation link in the paid review card and omits keyed URLs from worker diagnostics and request accounting.

Each eligible request sends one location and [forecast parameters](https://open-meteo.com/en/docs). It sends no team, player or fixture ID. Eight current series and five hourly series cover two days. Budget conservatively because [the provider can count requests for more than ten variables fractionally](https://open-meteo.com/en/pricing). The local counter counts one HTTP attempt. At 30 minutes a continuously eligible mapping allows about 48 attempts a day.

Weather is based on grid estimates. A small difference between air temperature and dew point does not prove water on the outfield or ball. Current estimates and next-hour forecasts use separate validity times. Attribute reformatted weather and the derived temperature spread to [Open-Meteo](https://open-meteo.com/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Licensed RSS

Use a lowercase source name of 1–36 letters, digits, dashes or underscores. Avoid Windows device names. Supply a public HTTPS [RSS 2.0](https://www.rssboard.org/rss-specification) path without a query, credentials or fragment. The approved host is taken directly from this path. A supplier requiring a key, signed URL, cookies, redirect, browser execution or login is incompatible with this reader.

- Enter the region, publisher and your assessment within 92 characters combined. These appear next to the unverified headline.
- Enter 2–32 distinct terms of 2–120 characters each in the headline's language. All must occur as case-insensitive substrings. Prefer both sides and a competition or division. A title can describe another match, so inspect the source before drawing conclusions.
- The worker reads UTF-8 XML up to 1 MB, considers the first 100 items and accepts recent dated items with a public HTTPS link. Duplicates are ignored. Stories remain visible for up to 48 hours. The application does not fetch linked articles.
- At most 100 publisher profiles are checked every 30 minutes. Each can map up to 100 innings. A scheduled sweep preflights active publisher authorizations before making requests. One expired or malformed active definition can stop the sweep. Disable or repair it before trying again.

Headline matching is for human review. Use the [separate news ledger](NEWS.md) for verified claims. The weather and RSS workers check approved HTTPS destinations against public IPs and validate the TLS hostname. Proxies, redirects, mixed private DNS replies and ambiguous response framing are blocked.

## Live commentary

**Sportradar** uses the reserved source name and family `sportradar` with host `developer.sportradar.com`. Separately activate the licensed paired cricket feed and the same innings. This source reuses [Match Timeline](https://developer.sportradar.com/cricket/reference/cricket-match-timeline) after score agreement. It does not send an additional commentary request. Its documentation link is for attribution. Match coverage and license scope vary. Verify commentary retention and use against the [provider terms](https://developer.sportradar.com/sportradar-updates/page/terms-and-conditions) and your order. A timeline event time cannot establish when the description was published. Literal reports are marked high uncertainty and kept out of selected condition values. The local file reader ignores the reserved name.

**Local reports** require an authorized producer that writes to the private folder. Set a source name, exact lowercase reference host, original publisher family and 15–3600 second interval. Reposts from one original desk should have the same family. A host entry controls attribution and never triggers a web crawl. The service checks local channels every 15 seconds and rate-limits each channel separately. Up to 40 channels can each have 100 approved innings.

For a channel named `fielddesk`, the producer atomically replaces `private/conditions-inbox/fielddesk.json` with a UTF-8 array of up to 50 events and 128,000 bytes. This synthetic example deliberately uses a historical time and reserved domain.

```json
[
  {
    "id": "live-demo1",
    "fixture": "Alpha vs Beta",
    "date": "2025-03-01",
    "venue": "North Oval",
    "innings": 1,
    "event_id": "desk-230",
    "observed": "2025-03-01T14:08:00+00:00",
    "issued": "2025-03-01T14:08:10+00:00",
    "kind": "reported",
    "uncertainty": "medium",
    "summary": "Heavy dew on the outfield",
    "link": "https://example.org/field/230"
  }
]
```

Use fresh times, a unique upstream event ID and the exact match identity. This setup accepts attributed reports. It grants no direct observation authority. A few literal statements such as “No dew” can supply a condition. Ambiguous or speculative reports are rejected from current observations. The [input contract](CONDITIONS_INPUT.md) covers structured values, expiry, source conflicts and attribution. A saved source without a producer cannot add reports.

## Verification

The [offline tests](test_activation_sources.py) use disposable Windows credentials, mocked HTTPS responses and synthetic innings. They check permission expiry, malformed settings, source isolation, quota enforcement, credential replacement, cancellation during DNS, secret redaction, weather ingestion, headline filtering and local commentary. They cannot establish actual coverage, latency, billing, service availability or forecasting benefit.
