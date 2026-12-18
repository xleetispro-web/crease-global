# Crease Global 0.5 · Competition coverage

There are three distinct types of historical evidence. Only the first supports a delivery replay. Counts in the columns below are overlapping source collections and must never be added. No competition has a verified live connection here.

| Selected competition | Delivery matches | Separate match summaries | Supplementary season placements |
|---|---:|---:|---:|
| Indian Premier League | 1,243 | — | — |
| Syed Mushtaq Ali Trophy | 828 | — | 19 |
| Big Bash League | 663 | — | — |
| Women's Big Bash League | 562 | — | — |
| Pakistan Super League | 357 | — | — |
| Ranji Trophy | 0 | 251 | 91 |
| Vijay Hazare Trophy | 0 | 283 | 23 |
| Duleep Trophy | 0 | 15 | 59 |
| Zim Afro T10 | 0 | 48 | — |
| Abu Dhabi T10 | 0 | — | 9 |
| Tamil Nadu Premier League | 0 | 52 | 9 |
| Women's Senior T20 Trophy | 0 | 19 | 16 |
| Women's Senior One Day Trophy | 0 | 12 | 19 |

The [full delivery matrix](coverage.csv) reports the underlying archive. The [additional competition matrix](reference_coverage.csv) groups all 1,140 accepted match summaries and 403 season records by competition, division and format. A dash in the selected table means the supplement did not supply that series. Supplementary records are selected facts. They can omit games, grounds and seasons. Only 31 selected summaries are women's games. See [independent audit](DATA_AUDIT.md) and [attribution](REFERENCE_LICENCE.md). The web directory and Telegram reader expose the supplement separately from the model archive.

## Separate delivery archive and update audit

The 0.2 catalogue is preserved byte for byte. The separate indexed pack holds an exact compressed body for each match plus the two source notices, 6,961 first-innings study rows, 47 study groups and 39,016 precomputed daily summaries. An independent index contains 3,192 multi-day match records. The 15 December 2026 Cricsheet 30-day download had 333 identical records, zero additions and zero revisions. Coverage rows are served 60 at a time. Raw CSV exports, source archives and training tables remain in the development folder.

After a successful append, local counts can exceed the frozen table below. New match IDs do not automatically acquire a retrospective forecast or a verified venue location. Never equate catalogue presence with forecast eligibility, a live connection or licensed public display.

---

# Coverage as of the bundled archive

The [Cricsheet all-match JSON snapshot](https://cricsheet.org/downloads/all_json.zip) contains **23,605 games** from 19 December 2001 to 14 December 2026. It includes 10,978 international and 12,627 domestic or club records. Its README reports another 388 withheld games. The exact source digest is in source.sha256. Coverage changes with later downloads. This release claims only the included snapshot.

| Format | Men's matches | Women's matches | Replay candidates | Candidates since 2024 |
|---|---:|---:|---:|---:|
| T20 including international | 11,043 | 3,616 | 13,091 | 4,746 |
| ODI | 2,648 | 620 | 2,601 | 440 |
| List A | 1,740 | 357 | 1,572 | 560 |
| The Hundred | 201 | 188 | 364 | 192 |
| Test | 907 | 25 | 0 | 0 |
| Other multi-day / first-class | 2,260 | 0 | 0 | 0 |
| T10 | 0 | 0 | 0 | 0 |

**Live availability is unconnected for every competition.** The [local matrix](coverage.csv) lists 1,425 combinations of event label, source code, level, division and format, including bilateral tours. This is not a count of distinct leagues. The numbers count recorded attempts including illegal balls, player-match records with registry IDs and distinct venue keys. The [vendor comparison table](vendor_matrix.csv) records advertised features, separate from licensed access. The [venue directory](venues.csv) has a row per ground key.

The recent replay filter limits results to standard games dated from 2024. Older games retain timelines, results and manual replay of eligible innings without fitted delivery forecasts. Fewer than 50 standard replays marks a sparse segment as a display warning only. No segment qualifies automatically for live use. Delivery validation pools T20 and T20I within gender. Opening research separates them. Coverage of earlier Test and first-class totals is reported separately in ACCURACY.md.

The archive includes ICC events, associate matches, qualifiers, IPL, WPL, BBL, WBBL, PSL, CPL, WCPL, BPL, SA20, ILT20, MLC, LPL, Nepal Premier League, Hundred, Blast, Super Smash, Syed Mushtaq Ali, County Championship, English and Australian one-day competitions, Sheffield Shield, Plunket Shield, CSA and Sri Lankan domestic matches. Event names, team names and naming rights vary by season. World Test Championship participation is not reconstructed across all bilateral series.

The delivery archive does not establish ball-by-ball coverage of Abu Dhabi T10, Global Super League, Ranji, Vijay Hazare, Duleep, Irani, Deodhar, Tamil Nadu, Karnataka Maharaja, Delhi, Mumbai, Maharashtra, Uttar Pradesh, Rajasthan, Bengal or Kerala leagues, all Pakistan domestic competitions or an Under-19 cohort. Treat them as gaps pending identity, history and supplier verification. Missing records do not imply that those competitions were never played.

## Rebuild

Use a separate staging copy. Place the trusted all_json.zip there, preserve licence notices, and run `runtime\python.exe -B build_index.py` and `runtime\python.exe -B check_archive.py`. The builder discovers event names and newly added IDs from source metadata. Reconcile new venue keys in venue_countries.json. Stop readers before replacing immutable indexes. Recompute and version all downstream artifacts before release. Licensed provider discovery, continuous updates, correction handling and automatic promotion of new sources remain separate work.
