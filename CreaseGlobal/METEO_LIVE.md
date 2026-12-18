# Open-Meteo ground weather

## Verified scope

The isolated Windows profile made **one unkeyed HTTPS forecast request** to the free Open-Meteo endpoint for Wankhede Stadium, Mumbai. It used a one-request limit and no credentials. A separate sandbox DNS lookup had failed before any dispatch. The working profile received a response on 15 December 2026 at 19:01:11 UTC (16 December 2026 at 00:31:11 India time). These are archived test results. No fixture, current score, training case or live prediction was created.

| Field | Model estimate valid 19:00 UTC | Forecast valid 20:00 UTC |
|---|---:|---:|
| Air temperature | 24.4 °C | 23.7 °C |
| Relative humidity | 54% | 59% |
| Dew point | 14.5 °C | 15.2 °C |
| Wind at 10 m | 2.4 km/h | 3.0 km/h |
| Cloud cover | 0% | 0% |
| Rain | 0 mm in 15 min | 0 mm in 60 min |
| Total precipitation | 0 mm in 15 min | 0 mm in 60 min |
| Precipitation probability | Unknown | 0% |
| Dew probability | Not estimated | Not estimated |

Weather data by [Open-Meteo](https://open-meteo.com/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This report selects, relabels and formats returned values. The requested point was 18.938917° N, 72.825722° E. The returned model grid centre was 19.015816° N, 72.869820° E, about 9.7 km away. The ground can experience different conditions. The [forecast documentation](https://open-meteo.com/en/docs) describes current conditions as model values at 15-minute resolution. Some regions rely on interpolation. Receipt time records when the app obtained the response. This endpoint does not supply the model issue time used here.

## Using the owner page

1. In **Admin → News & Weather Setup**, select the exact ground and check noncommercial eligibility before running a test. An owner test reads a fixed public endpoint. It cannot enable scheduled use, enter match records or change numerical predictions. A cached result can be reused for 15 minutes. The scheduled worker has a separate cache because a test lacks any match permission.
2. When a fresh verified match is available, bind its precise live innings to that ground. Check the venue, date and teams before authorizing. Built-in presets use the cricket ground coordinates recorded for [Wankhede Stadium](https://www.wikidata.org/wiki/Q177067), [Eden Gardens](https://www.wikidata.org/wiki/Q2035004), [Lord's](https://www.wikidata.org/wiki/Q331613) and [Melbourne Cricket Ground](https://www.wikidata.org/wiki/Q330136). These are Wikidata coordinates converted to decimal degrees. Only Wankhede was queried live. Other verified venues can use the existing Live API setup page. A city name alone cannot select a ground.
3. Scheduled polling also requires a positive shared request limit, an active weather permission, a fresh score and an exact venue match. Allow eligible model inputs explicitly. A display-only mapping can populate weather cards without supplying prediction features. Previously approved paid accounts remain a separate configuration route. The preset test makes no customer request.
4. To preserve forecasts as they were known at the time, both reception and validity are checked. Cached evidence first matched to a new innings is attached at the new check time. A test, a changed grant or a later feed receipt cannot be backdated into earlier predictions. Forecasts remain separate even when the forecast time arrives. Current estimates expire 30 minutes after their valid time. Hourly values expire at the forecast target time. For frequent updates use the 15-minute setting. Longer intervals can deliberately produce gaps.
5. Local feature construction consumes source-selected weather measurements, including temperature spread, in the shared conditions snapshot. Telegram and the website use the same records. The legacy score remains unchanged. Only validated and separately approved research challengers can create shadow effects. The model does not infer a wet ball or surface from humidity, precipitation or dew point. Treat observed wet-ball status, reported dew and forecast dew risk as distinct claims. No validated dew probability was available.

## Limits and remaining evidence

The [free service terms](https://open-meteo.com/en/terms) allow eligible private noncommercial apps without advertising or subscriptions. Confirm that the deployment meets those conditions. Stop free retrieval before using subscriptions, advertising, promotional activity or undisclosed commercial research. Explicitly obtain a separate licence for commercial use. No account registration, purchase, renewal or customer request was made.

The free service publishes limits below 600 calls per minute, 5,000 per hour and 10,000 per day. [Provider accounting](https://open-meteo.com/en/pricing) can count more than one unit for a single HTTP request with many variables. Local counters track network attempts. Other installations sharing an IP can affect eligibility. Identical scheduled locations share one validated response within a grant and polling interval. The scheduler coalesces failures as well as successes. Expired values stay unknown.

The offline suite exercises browser-test consent, omitted values, units, stale data, location matching, grant revocation, shared requests, quota handling, no test contamination, feature extraction, Telegram rendering and unchanged official predictions. The test result above establishes API connectivity to one ground only. No active live match or real forecast improvement was verified.
