**16 December 2026 update** · [Live intelligence guide](LIVE_PHASE.md) and [current provider comparison](LIVE_PROVIDERS.md) take precedence for provider order, discovery, budget controls and study setup. [Rolling forecast tests](LIVE_FORECASTS.md) and [news measurements](NEWS_AI.md) are offline evidence only.

# Crease Global · Monthly operating costs

15 December 2026 · The application adds **₹0 in vendor and hosted model charges by default**. There is no monthly rupee ceiling. This does not authorize purchases, accounts, trials, renewals or metered billing. The optional cricket adapters can use verified free access or an existing, owner-approved prepaid entitlement with no incremental charges. The application never negotiates, pays or cancels a contract. Weather and publisher polling retain separate permissions.

## What to price

Prices below are public monthly reference points before taxes, usage charges, foreign exchange and negotiated rights. For orientation, the [ECB reference sheet](https://www.ecb.europa.eu/stats/shared/pdf/eurofxref.pdf) reviewed on 15 December was dated 14 December 2026, showing ₹99.145 and $1.0754 per euro. This implies roughly ₹92.19 per dollar. Obtain a dated all-in quote before committing.

| Scenario | Monthly supplier cost | Outstanding items |
|---|---|---|
| Local archive and inference | ₹0 in incremental APIs | Existing compute, electricity, storage and maintenance |
| Two bundled vendors | Sportradar quote + Sportmonks Enterprise from €129, about ₹12,790 for the Sportmonks component | Licensed storage, model use, additional properties, source independence and event timing |
| Preferred professional evaluation | Sportradar quote + Stats Perform quote | Raw deliveries, historical depth, correction service, region, web and bot rights, adapter development and support |
| Optional India coverage study | SportStatsAPI One Sport $79 introductory rate, about ₹7,283, or Entity Elite $450, about ₹41,486 | These plans provide different depth. Neither guarantees all domestic events or sufficient delivery speed. |
| Optional push comparison | Roanuz Business+ ₹59,999 | Verify each event has MG100 and the contract permits all intended transformations |

See [coverage and rights](PROVIDERS.md) for restrictions. A professional total cannot be quoted reliably until both suppliers specify coverage, use rights and quotas. No supplier has received a price request through this application.

## Monthly cricket data

| Supplier | Monthly charge | Included usage and caveat |
|---|---|---|
| [Sportradar](https://developer.sportradar.com/getting-started/docs/bp-rate-limits-and-quotas) | Obtain written quote | Negotiate request rate and rolling 30-day volume per product. Standard trial capacity cannot cover a full four-hour match at ten-second intervals. |
| [Stats Perform / Opta](https://www.statsperform.com/team-performance/performance-solutions-for-cricket/) | Obtain written quote | Request delivery data, separately priced archives, performance metrics, redistribution and correction service. |
| [Roanuz](https://www.cricketapi.com/v5/package-pricing) | Essential ₹17,669 · Business ₹34,999 · Business+ ₹59,999 | Respectively 100 matches and 400k calls, 200 and 800k, unlimited matches and 1.6M. One app on each standard plan. Confirm India pricing eligibility, MG100, push, summaries and additional app charges. |
| [Sportmonks](https://www.sportmonks.com/cricket-api/plans-pricing/) | Major €29 · World €75 · Enterprise from €129 | 20+, 60+ and 100+ advertised leagues respectively. All list 2,000 requests per endpoint per hour. Storage consent needed. |
| [Entity Sport](https://www.entitysport.com/pricing/) | Starter $150 · Pro $250 · Elite $450 | 500k, 1M and 2M calls respectively. Pro adds domestic T20 and T10. Elite adds first-class and List A. |
| [SportStatsAPI](https://sportstatsapi.com/pricing/) | Basic $19, One Sport $79, All Sports $199 introductory, list $29/$99/$249 | Basic can be 15 minutes delayed. [One Sport timing](https://sportstatsapi.com/docs/data-freshness/) can still miss entire deliveries. Check promotional end dates and commercial rights. |
| [CricketData](https://cricketdata.org/pricing/) | Free · S $5.99 · M $12.99 · L $29.99 · U $64.99 | 100, 2k, 10k, 100k and nominally unlimited daily calls respectively, subject to fair use. Delay prevents timely corroboration. |
| [OpenCricket API](https://opencricketapi.com/pricing) | Starter $0 · Developer $14 · Pro $39 | 1k, 250k and 2M monthly calls with minute limits of 10, 100 and 250. Live access begins on Developer. Source licences still apply. |
| [Cricsheet JSON](https://cricsheet.org/downloads/) | $0 | Archive downloads with [attribution](https://cricsheet.org/licensing/). No live service. |

### Scenarios

- **Private archive** adds $0 monthly in feed and model charges. Keep existing compute while measuring resource usage. A separate encrypted backup holding 100 GB would add about $0.70 per 30 days at [Backblaze B2's $6.95 per TB](https://www.backblaze.com/cloud-storage/pricing), before credits, data transfer, transactions and taxes. This is an illustration only. Clear regional storage and data rights first.
- **Live pilot** requires independent entitlement and existing credentials. One 4-hour match at 15 seconds per poll needs up to 960 calls per vendor, 1,920 total before schedule and pre-start checks. At the default trial ceiling, the remaining headroom is at most 40 per vendor. In practice the standard trials do not authorize this deployment.
- **Optional editorial discovery** via [NewsAPI Business](https://newsapi.org/pricing) adds $449 for 250,000 monthly requests. The free tier is restricted to development. [Publication rights](https://newsapi.org/terms) are separate. [Open-Meteo](https://open-meteo.com/en/pricing) permits noncommercial evaluation within 600 calls/minute, 5,000/hour, 10,000/day and 300,000/month. Obtain paid commercial pricing for the customer endpoint. Cache by verified ground, model run and validity window.

## Request planning

The worker has no per-call billing path. It reserves one shared daily slot transactionally before each attempted vendor, RSS or weather request. Failed requests still count. The worker checks the paired providers every 15 seconds, with each fixture constrained by its own interval. The two vendors together can use up to 480 daily slots per hour at a 15-second cadence. Each unique approved RSS URL and each eligible live weather mapping can consume about 48 requests per day at the 30-minute cadence. For a 4-hour match polled every 30 seconds, one all-day RSS feed and one weather mapping eligible for four hours, allow roughly 960 + 48 + 8 = 1,016 shared slots. Scheduled retries and restarts can alter counts.

For discovery across seven UTC dates every six hours, allow 28 daily Sportradar calls plus four Sportmonks calls for each page per refresh, e.g. 40 total if each list spans three pages. For 30 days this is 840 Sportradar and 360 Sportmonks calls. Schedule and delivery work share each vendor’s hourly and rolling 30-day allowance. Revisions, diagnostics and explicit rights deadlines affect effective coverage. Adjust frequency to stay within the actual entitlement.

The dashboard's USD estimate sums recorded accounting entries. The estimate excludes prepaid contracts, currency conversion and invoices. It cannot determine third-party charges outside the worker. Keep the shared quota at zero without verified entitlements. [Open-Meteo terms](https://open-meteo.com/en/terms) exclude undisclosed research at commercial entities from the free service. Leave weather polling disabled if eligibility is uncertain.

For comparison with a future faster adapter, 200 four-hour matches require 288,000 requests at a ten-second interval, or 576,000 at five seconds. With a 20% allowance for retries and discovery these become 345,600 and 691,200 per supplier. Longer matches increase the total proportionally. At ten seconds, four simultaneous matches consume 1,440 requests per hour. Five plus the same allowance consume 2,160 and exceed the default Sportmonks limit. At a ten-second interval the standard Sportradar trial's 1,000 requests cover at most 2 h 46 min 40 s before discovery traffic.

Use one ingest worker and shared cache for the website and bot. Prefer licensed push and batched endpoints. Track forecast volume, provider calls, day and rolling-period quota, 429s, dropped matches and estimated overages per provider. Suggested controls for future adapters are a warning at 70%, stop nonessential refreshes at 85%, and no unsanctioned overages. Do not silently continue serving stale projections.

## Optional text extraction

Budget illustration for 1,000 distinct reports per month averaging 2,000 billable input and 400 billable output tokens, including any reasoning tokens. This means 2M inputs and 0.4M outputs. The calculation assumes short, standard text requests with no tools, cache writes, retries, search, tax or discounts.

| Candidate | USD per 1M input / output tokens | Monthly example |
|---|---:|---:|
| [OpenAI GPT-6 Luna](https://developers.openai.com/api/docs/pricing) | $0.10 / $0.50 | $0.40 |
| [Gemini 3.1 Flash-Lite](https://aistudio.google.com/docs/pricing#gemini-3.1-flash-lite) | $0.25 / $1.50 | $1.10 |
| [Claude Haiku 5.5](https://platform.claude.com/docs/en/about-claude/pricing) | $0.10 / $0.50 up to 100k prompt tokens | $0.40 |
| [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) | Apache 2.0 model, locally hosted | No external token charges. Compute and maintenance unmeasured. |

[ChatGPT and API billing](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform) are separate. Do not count on subscription credits. No model was tried on publisher content. Start with human-reviewed, rights-cleared examples and deterministic extraction. Compare entity accuracy, attributed claims, negation, timestamp errors and abstention by language against human labels. After deduplication, send only the permitted fields. Use at most one paid service if it improves held-out results at acceptable cost. Never invoke it per delivery. Four billion raw 16-bit parameters alone require around 8 GB, before inference overhead. Benchmark compressed local weights away from the 8 GB live host.

## Compute decision

No extra host recommended yet. Measure peak working set, paging, CPU, disk growth, queue delay and p95 inference time on the actual server with concurrent matches and backups. Move retraining off-host first if it interferes with inference. An optional separate 16 GB, four-vCPU Linux training instance is listed at [$84 per month on Lightsail](https://aws.amazon.com/lightsail/pricing/) for the general-purpose public IPv4 bundle. This is a price comparison, with no instance created. Check region, egress, access controls and licences before deployment.
