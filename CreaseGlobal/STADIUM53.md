# Stadium forecast contract

Keep the installed version intact until all deployment gates clear. See also MATCHUP53.md.

## Worker and permission boundaries

* CreaseMajorContext checks its local queue about every three minutes and on due evidence events. The current private noncommercial grant, weather and API switches, exact venue map, global budget, provider allowance and health controls still apply. Use the existing private weather path. A customer request never runs a forecast provider.
* The server can also consider an already received, permitted open calendar (BBL or tour, confirmed start and reviewed stadium). Scheduled play remains scheduled. Public grants and private Sportmonks data are never inferred from that calendar. Validate the calendar or provider fixture again before dispatch and after return. Only stadium coordinates and field choices leave the host.
* One successful private Open-Meteo retrieval per due station per hour in the eligible window. Start with eligible live matches and upcoming matches within 48 hours where enabled. A shared SQLite reservation prevents another match at the same ground or a restart from requesting a fresh grid twice. Reserve up to four due locations per sweep, subject to the existing allowances. Missing or failed grids may retry after 15 minutes. The private worker sends eligible coordinates together in one HTTP request. It validates the returned position, grid, UTC times and units independently for each ground. Location reservations remain separate. The HTTP count does not establish provider billing units.
* In the private API panel, a status read projects the verified cache into stadiums53. A local recheck while the panel is open uses the same read-only route. On a missing or rejected grant, expired cache, unmatched station, partial interval or withdrawn schedule, withhold unsupported data. No private Open-Meteo sample goes into guest feeds, training, exports, AI prompts or champion adjustments through this feature.
* Public match cards keep the separately licensed MET Norway source with attribution. The same clock, rain and dew widgets can display a private grid in a local QA viewer. Ground time is the initial view. The local time switch uses the customer's existing timezone setting and changes only the presentation. Forecast network work remains outside the score path.

## Forecast interpretation

Times are UTC in storage. Align Open-Meteo precipitation probability to the preceding hour ending at its timestamp. MET Norway reports the following hour. Keep forecast validity, receipt, model issue time where available, and current estimates distinct. A model grid never proves what happened on the grass. A wet hour can confound turf moisture with rain. The low-risk “No” is a negative weather signal. Missing inputs stay unknown. Reuse the existing qualitative temperature/dew point, sunlight, sunrise, wind, recent precipitation and cloud assessment.

The percentage is the share of fully classified match-hour bins flagged Moderate or High over the expected span. Five bins cover a five-hour window. A sixth time tab is the boundary sample. Suppress the summary when bins are incomplete or all are low. Do not interpret this share as the probability of dew, the interval of continuous wetness or a numerical model input.

Sources and attribution are [Open-Meteo](https://open-meteo.com/en/docs), [terms of use](https://open-meteo.com/en/terms), [MET Norway](https://api.met.no/doc/TermsOfService) and [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Derived indicators and clock alignment are Crease calculations.

## Reproduction

Use an isolated copy with the test runtime. Run unittest modules test_stadium53, test_major_context, test_weather49, test_intel38, test_meteo_live and test_context39. Verify on the owner API page and use the real guest viewer separately. Retain the same pilot thresholds and require a genuine production code path before declaring live coverage.

The unrelated Scale52 member test reads complete SSE messages at revocation. It ignores only an exact heartbeat and requires EOF within four seconds. Customer frames and truncated reads fail the check. The smoke mode waits long enough for a heartbeat to accumulate. The receipt for a throughput stage remains separate from post-run access recovery.
