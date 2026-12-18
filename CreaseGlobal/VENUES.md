# 0.5 · Venue lookup and weather

The ground directory includes 550 indexed venues. Only 52 have coordinate candidates. A candidate cannot authorize a weather request. On supported grounds select a record to inspect aggregates, toss outcomes and recent matches. Recent player splits use strictly earlier performances. Grass, bounce, seam, spin, deterioration and other pitch reports describe licensed observations. The archive cannot infer exact boundary dimensions, soil or a strip's current condition. The [evidence guide](EVIDENCE.md) describes optional cloud, precipitation, gust, daylight, dew point and other model fields.

The release retains the earlier venue audit. The indexed data pack precomputes daily aggregates by venue, competition and country. Only earlier end dates enter match context. The first run of the public weather endpoint returned 48 hourly records for the Chennai research query. A working response cannot validate coordinates or establish match-specific conditions. Automatic requests require separate confirmation of the actual stadium, permission for the service, a current fixture and a positive request budget. [Weather and licensing](EVIDENCE.md) describes the disabled configuration.

---

# Venue countries and territories

**15 December 2026** · The supplied [country lookup](venue_countries.json) covers all 550 distinct venue identifiers in the 23,605-match Cricsheet snapshot, with 89 geographic display labels. This is a directory for filtering match locations. It does not certify a ground's coordinates, playing conditions, legal jurisdiction or active status.

## How the lookup was assembled

I grouped the archive by Cricsheet venue identifier and reviewed the venue spellings, city variants, event names, competition codes and representative teams together. The [Cricsheet register guide](https://cricsheet.org/register/) explains why aliases and names alone are unreliable keys. The identifiers here came from the local match registry. For a separate coordinate cross-check, the [Cricsheet venue register](https://cricsheet.org/register/) supplied unique names and alternate spellings.

The original directory used approximate [GeoNames](https://www.geonames.org/export/) city matches. I retained consistent country suggestions after checking the ground and tournament context and assigned explicit corrections for missing or conflicting countries. I used additional sources for selected ambiguous cases below. The table is a curated geographic inference, with no claim of individual third-party certification of all 550 grounds.

The initial match index had **4,518 rows without a country**. In another **251 rows across nine venue IDs**, the country conflicted with the ground. The new lookup resolves these by venue ID. The comparison used the original country field before applying this lookup. Both key sets matched exactly, including all eight-character IDs beginning with zero.

## Review examples

| Venue | Display label and supporting evidence |
|---|---|
| Providence Stadium · 01a4fdb1 | Guyana. [Cricket West Indies](https://tickets.windiescricket.com/) locates Providence in Guyana and Sabina Park in Jamaica. |
| Sabina Park · 9a7cfff8 | Jamaica. [West Indies grounds](https://www.windiescricket.com/grounds/) identifies Kingston. |
| White Hill Field, National Stadium and Sea Breeze Oval · 1dc9ff53, 4af8b62f, f9d437a8 | Bermuda. The [ICC Americas competition](https://www.icc-cricket.com/news/usa-defeated-canada-for-the-americas-region-t20-championship), [White Hill Field fixture](https://www.icc-cricket.com/matches/271705/bermuda-vs-belize) and [local cricket schedule](https://www.royalgazette.com/general/sport/article/20260508/whats-on-where-235/) distinguish these from Hamilton in New Zealand. Seddon Park remains in New Zealand. |
| Molyneux Park · 35f11f32 | New Zealand, in [Alexandra, Central Otago](https://www.codc.govt.nz/services/parks/alexandra-area). |
| Carrara · 36c9939a | Australia. The Gold Coast location appears in [Cricket Australia’s fixtures](https://www.cricket.com.au/matches). Sponsorship names vary. |
| The Padang · 975c8d75 | Singapore. See [National Heritage Board](https://www.nhb.gov.sg/-/media/nhb/files/media/releases/2022/media-release--the-padang-to-be-gazetted-as-singapores-75th-national-monument-on-9-august-2022.ashx). |
| Merchant Taylors’ School · d9103e0a | United Kingdom, per [Middlesex Cricket’s Northwood ground guide](https://www.middlesexccc.com/grounds/merchant-taylors-school). |

Further checks covered [Dubai and Sharjah in the UAE](https://www.icc-cricket.com/media-releases/icc-announces-revised-schedule-for-the-icc-women-s-t20-world-cup-in-the-uae), [Gahanga in Kigali, Rwanda](https://www.icc-cricket.com/media-releases/rwanda-ready-for-icc-u19-men-s-cricket-world-cup-africa-qualifier), [Guanggong in Guangzhou, China](https://www.icc-cricket.com/news/pakistan-bangladesh-start-off-with-wins), the [Bologna tournament in Italy](https://www.icc-cricket.com/news/squads-announced-for-pepsi-icc-world-cricket-league-4) and [Stanley in the Falkland Islands](https://www.icc-cricket.com/news/history-written-as-icc-s-smallest-member-wins-home-t20i-series).

## Limitations and maintenance

England, Wales, Scotland and Northern Ireland are grouped under United Kingdom. Ireland covers venues in the Republic. Jersey, Guernsey, Hong Kong and other separately represented territories retain individual filters. [Happy Valley](https://www.icc-cricket.com/media-releases/fixtures-confirmed-for-icc-men-s-t20-world-cup-europe-sub-regional-qualifier-a-in-cyprus) uses the ICC's Cyprus host label. Multiple fields at one complex may have separate identifiers, as can aliases for a single physical site. Preserve original venue, city and date for audit.

For a new archive, compare its IDs against the lookup, leave unseen or ambiguous grounds Unknown pending review, and inspect conflicting country assignments before release. Never use city centroids as exact stadium coordinates for weather. Country labels do not supply dimensions, boundary lengths, altitude, pitch reports or player data.

This directory contains information derived from [Cricsheet JSON](https://cricsheet.org/downloads/) under the [Open Data Commons Attribution License 1.0](https://opendatacommons.org/licenses/by/1-0/) and geographic hints from [GeoNames](https://www.geonames.org/export/) under its Creative Commons Attribution licence. Crease curated and standardized the display labels.


## Location candidates

The [directory](venues.csv) includes 52 candidate stadium point locations. The [Cricsheet venue identifiers](https://cricsheet.org/register/venues.csv) and [name aliases](https://cricsheet.org/register/venue_names.csv) were compared to [Wikidata cricket fields](https://www.wikidata.org/wiki/Q682943) by unique normalized name or [ground identifier](https://www.wikidata.org/wiki/Property:P3572). coordinates.json records each source link. Structured coordinates follow [Wikidata CC0 terms](https://www.wikidata.org/wiki/Wikidata:Licensing). A unique match can still be incorrect. No exact pitch-level location or boundary geometry is certified. The weather command requires separately verified coordinates and is never run automatically from this table.
