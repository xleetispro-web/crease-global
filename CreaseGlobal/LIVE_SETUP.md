**News and weather update · 16 December 2026** · [Combined owner setup](NEWS_WEATHER_SETUP.md) supersedes earlier instructions on hosted news analysis, manual free checks and weather mapping. The [Gemini guide](GEMINI_LIVE.md) explains eligibility. A key and a successful probe are required. No gain in match prediction accuracy has been established.

**16 December 2026 update** · [Live intelligence guide](LIVE_PHASE.md) and [current provider comparison](LIVE_PROVIDERS.md) take precedence for provider order, discovery, budget controls and study setup. [Rolling forecast tests](LIVE_FORECASTS.md) and [news measurements](NEWS_AI.md) are offline evidence only.

# Crease Global 0.5 · Live API setup

**Owner guide · 15 December 2026**  
Open the [local application](http://127.0.0.1:8765/) as the owner. Select **/admin/api-setup**. No new accounts, usage allowance, subscriptions or live data are included. Opening this page does not contact a vendor.

## Which accounts fit

| Role | Service and scope to request | Credential and conditions |
|---|---|---|
| Default first cricket source and schedules | [Sportradar Cricket v2](https://developer.sportradar.com/cricket/reference/cricket-match-timeline) production **p2**, [daily schedule](https://developer.sportradar.com/cricket/reference/cricket-daily-schedule) and detailed ball timeline. Request a quote per competition, latency and volume. | Sportradar API key sent via the [x-api-key header](https://developer.sportradar.com/getting-started/docs/authentication). Production permission must cover storage, private display and the specific model activity. A t2 trial is sufficient only for permitted evaluation. |
| Default second scoring source and schedules | [Sportmonks Cricket v2](https://www.sportmonks.com/cricket-api/plans-pricing/) **World** at €75/month for 60+ leagues, or **Enterprise** from €129/month for 100+ leagues. Major at €29/month is narrower. Confirm today's price, taxes, actual competitions and matching live tiers. | Sportmonks Cricket API token for [fixture details](https://docs.sportmonks.com/v2/cricket-api/our-api/fixtures/get-fixture-by-id) including runs and balls.score. The provider requires the token in its request URL. Exclude request URLs from proxy logs. Obtain written storage and usage consent and a plan compatible with no auto-renewal and no overages. |
| Live commentary | Sportradar Match Timeline commentary under the **same key** where available, with separate written reuse approval. The alternative path is a structured local bulletin from an authorized producer. | In Commentary choose Sportradar timeline and the matching live innings ID. No extra fetch. Only eligible literal ground reports become timestamped evidence. Unstructured commentary, absent commentary and opinions do not establish observed wetness. |
| Weather | [Open-Meteo](https://open-meteo.com/en/pricing) **Standard** customer API for commercial use up to the documented 1M monthly plan allowance. Check the current price on the provider page. The [free tier](https://open-meteo.com/en/terms) is for eligible noncommercial use. | Customer API key for paid weather, no free-tier key. Verify stadium coordinates and exact venue name. Forecasts and estimated conditions have separate timestamps. Humidity is not a dew probability. |
| News | [GNews Essential](https://gnews.io/pricing) lists €49.99/month billed monthly and 1,000 requests/day for real-time results. Optionally use a permitted publisher RSS 2.0 URL with no embedded credentials. | GNews API key using the [X-Api-Key header](https://docs.gnews.io/authentication), or an authorized HTTPS RSS path. Review [GNews terms](https://gnews.io/legal/terms-of-service) and publisher rights for retention and display. News is queued for review and cannot by itself change the official estimate. |
| Telegram | [BotFather](https://core.telegram.org/bots/features#botfather) and the [Telegram Bot API](https://core.telegram.org/bots/api). No paid messaging option is required by the reader. | Dedicated bot token and independently verified numeric IDs for allowed private recipients. Distribution rights are separate. The check calls getMe only. Start Telegram.cmd launches the reader after approval. |

These are document-based options. **Hold purchases until both cricket vendors confirm the same sample fixtures, independent upstream collection, score and clock semantics, rights and contract terms.** Different company names do not establish independent scoring. Request a representative licensed payload and delay sample before paying. Seek explicit overlap for IPL, BBL, PSL, SMAT, Ranji, Vijay Hazare, women's competitions and the other priority series. A coverage list alone cannot prove ball-level support. Regular T20 and ODI are the paired live prediction targets. T10 score handling does not authorize unsupported projections. Other historical formats keep their existing research routes.

## Activation sequence

1. Leave the daily request limit at zero. Save credentials on **API keys**. Saved indicates that the current Windows account can decrypt the credential. It does not test the supplier. Keys are never sent back to the browser. Never paste tokens into chat, JSON mappings, screenshots or logs.
2. In **Cricket**, choose primary and secondary order, a discovery source, permission reference, contract limits and an expiry within 31 days. For paired live data, select both delivery permissions and enter the scorer independence reference. Paste only the reviewed **fixtures array** from the structure in [FEEDS.md](FEEDS.md). Remove all sample values first. Schedules cannot provide a verified player crosswalk. Confirm each player, score dictionary, ground, original scorer, toss, batting order, target and innings. Use distinct wire-prefixed IDs per innings. Pausing preserves the private file. Reapproval replaces the complete cricket setup.
3. A mapping called `wire-a-1` uses `live-wire-a-1` for weather, news, commentary and any authorized study. **Checks** lists fresh live innings, teams, venues and age. For news search, supply both exact team names first, then up to three optional phrases. RSS accepts two or more headline terms. Review reports in Sports news. Preserve source, publication and receipt times.
4. Set a daily allowance only after checking every approved source. A 30-second interval for a four-hour match is up to 480 pairs or 960 transport attempts before schedules, weather and news. Allow for the five-minute pre-start and the actual polling window, supplier rate limits, other fixtures and client usage. Zero stops scheduled Internet retrieval, not an already running Telegram reader or local bulletin import. **Checks** invokes the authorized worker subject to normal cooldowns. A worker run can make zero calls. Confirm actual counts and freshness before relying on it.
5. Start Telegram only after verifying the bot and approving its private recipients. Disabling access stops the reader on its next policy check. Revoking a local credential does not cancel a supplier account.
6. Leave the optional prospective study off unless rights explicitly include training, long-term audit retention and two independent original delivery clocks. Standard last-update fields cannot qualify. No forecast improvement, live reliability or delivery-time accuracy was established by offline tests. A paid account alone cannot activate an unvalidated model.

## Settings inventory

All paths below are relative to the protected private folder in the Windows installation. Current-user Windows DPAPI protects saved keys and the recipient list. Processes running as the same Windows user can decrypt them. Use a trusted computer. The standard launcher restricts private files to the launching user.

| Location | Purpose |
|---|---|
| `providers/{sportradar,sportmonks,openmeteo,gnews,telegram}.dpapi` | Individually encrypted credentials. The owner key is separate. |
| `providers.json`, `provider-quota.db`, `upcoming-*.json` | Cricket contracts, paired fixture mappings, rate reservations and schedule caches |
| `weather.json`, `sources/*.json`, `gnews-access.dpapi` | Weather mappings, licensed RSS and protected search approval |
| `condition_sources.json`, `conditions-inbox/`, `condition-study.json` | Commentary rights, local typed reports and optional prospective study |
| `telegram-access.dpapi` | Encrypted private recipient policy. Legacy environment access applies only without saved settings. |
| `crease.db`, `evidence.db`, `inbox/`, `fixtures.json` | Daily limits, request counts, match ledger, evidence, score snapshots and optional local schedules |
| `CREASE_OFFLINE`, `CREASE_DATA`, `CREASE_ALLOW_FALLBACK` | Worker offline switch, optional custom data directory, legacy third snapshot slot. Default Windows startup uses its own private folder. Keep fallback off. |

No provider key is required for local models or the historical database. The application package excludes personal settings and the historical databases. Keep the original 0.5 release to restore old version-bound backups. Use the same Windows identity for the protected profile. Never overwrite a running installation from the distribution ZIP.

[Cricket contracts and mappings](ACTIVATION_CRICKET.md) · [Ground conditions and RSS](ACTIVATION_SOURCES.md) · [News search](ACTIVATION_GNEWS.md) · [Telegram](ACTIVATION_TELEGRAM.md)
