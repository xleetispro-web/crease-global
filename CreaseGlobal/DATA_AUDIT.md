# Data audit · 15 December 2026

## What changed

The **23,605 delivery records** are identical to release 0.3. Supplementary scorecards, season honours, player and venue profiles are searchable reference material. They add no new ball-by-ball training examples. Limited-overs player splits come directly from the original deliveries.

| Read-only comparison | Finding |
|---|---|
| All raw games | Identical IDs, stored hashes and compressed bytes in both releases. Decompression, SHA-256 and exact byte comparison against each JSON file in the local Cricsheet ZIP all passed. |
| Other original tables | No differences in 39,016 daily aggregates, 6,961 studies, 47 cohorts, three source entries or two notices. The whole world.db and formats_replay.sqlite files have identical hashes to 0.3. SQLite integrity passed for deliveries.sqlite. |
| Player and venue indexes | All 13,860 player and 550 venue IDs, match counts and date ranges agree with the original index. Only 52 venues have coordinates. A player's games count reflects matches appearing in recorded batting or bowling statistics. It can omit appearances without a recorded contribution. |
| Bowling and dismissals | All 354,596 split rows agree with the original player-match statistics on legal balls, runs charged, wickets credited and whether the player was dismissed. A missing split can occur for a batter who stayed in and did not bowl. |
| Independent recomputation | Twenty eligible matches per format and gender, selected by ascending SHA-256 of match ID. All 3,219 player rows in these 160 matches matched direct calculations for every phase, dismissal type and late chase count and runs. |
| Historical lookup | For the most frequently recorded batter in each of eight eligible groups, tested first, middle and latest dates. All 24 comparisons matched independently filtered prior innings and late-chase figures. Same-day matches were excluded. |

The original index records 11,877,036 delivery attempts from 19 December 2001 through 14 December 2026. No game ends before its first listed date or after the review date. The original [Cricsheet downloads](https://cricsheet.org/downloads/) and [people and venues register](https://cricsheet.org/register/) are separate inputs. The local register files matched their stored hashes. Matching a file establishes continuity of these copies, without validating each on-field scoring decision.

## Coverage and selection

| Format | All games | Eligible for regular splits |
|---|---:|---:|
| T20 | 14,659 | 13,091 |
| ODI | 3,268 | 2,601 |
| List A | 2,097 | 1,572 |
| Hundred | 389 | 364 |
| Test | 932 | 0 |
| Other first-class | 2,260 | 0 |
| T10 | 0 | 0 |
| **Total** | **23,605** | **17,628** |

These 17,628 matches follow the limited-overs eligibility rule. Long-form models have separate evaluation rules. The direct archive includes just 25 women's Tests, and no other women's first-class matches. It contains 4,806 women's matches overall. Standard-length completed matches are overrepresented in split statistics. Excluded cases include shortened games, revised targets, unresolved outcomes, special innings and super overs. Late-chase counts cover non-wide attempts in the last 30 legal balls with at least eight runs needed per six balls, including in the Hundred. Phase boundaries are fixed analytical windows. They may differ from the official fielding restrictions in a particular season.

The supplement has **1,140 match summaries across 13 competitions** dated 1 April 2008 through 5 November 2026. Only 31 represent women's games, in two competitions, with none after December 2024. All 48 T10 summaries come from the 2023 and 2024 Zim Afro T10. Separate season records include **403 honours across 16 competition names**, 39 for women and 180 seasons beginning before 2000. The earliest is the 1934–35 Ranji Trophy. A title record supplies neither historical match sequences nor innings data.

The importer reads selected English Wikipedia competition and season tables. All 108 attributed HTML files matched their saved digests. Of these, 83 contributed at least one displayed record. Every summary and honour had an attributed source. No duplicate summary remained by competition, gender, date and unordered team names. No exact same-day team-pair match was found in the original games index. Spelling variants and multi-day date conventions limit this comparison. No duplicate season key remained by competition and gender.

## Source limitations

- Coverage favors recent seasons, finals and competitions with readable scorecards. Pages may change, use inconsistent spellings or omit a ground. Forty summaries lack a usable venue. The calendar label can represent the last date in a published range. It does not establish the precise completion or publication time.
- Review identified dropped second innings in compact first-class tables and inconsistent published margins. The importer now reads inline second innings and screens unadjusted wins against the stated totals and margins. As a conservative data filter, it drops ordinary wicket wins when the winner finishes more than six runs ahead. This may exclude unusual legitimate finishes. Contradictory rows are excluded without guessing corrected scores.
- In 13 List A and seven T20 summaries a winning side has fewer runs. The corresponding published result lines contain an adjustment or method qualifier. Consult the linked scorecard for the revised target. Eight regulation ties include five games with a separate tiebreak winner. Treat a tie as the regulation result only.
- Full-career directory profiles and honours can reveal later results. Use only the date-filtered split lookup to interpret a historical batter or bowler. It limits history to the last 50 relevant prior games of the same format and gender. These tests do not establish when a scorecard or later correction was first published.

## Checks against official reports

These selected checks verify specific facts. They do not estimate an error rate for the remaining archive.

- The [Pakistan Cricket Board's 2023 Pakistan Cup final report](https://www.pcb.com.pk/news-detail/peshawar-defeat-karachi-whites-to-win-pakistan-cup-2023-24.html) confirms 19 November, Peshawar's 108/5 and Karachi Whites' 103. The displayed team order need not be the batting order.
- The [PCB's 2025–26 Quaid-e-Azam Trophy report](https://www.pcb.com.pk/news-detail/karachi-blues-clinch-quaid-e-azam-trophy-2025-26-title-with-218-run-win-over-sialkot.html) confirms Karachi Blues' 340 and 458 against Sialkot's 266 and 314. The final was the tournament's 46th match. The supplement retains only 43 games from this season.
- The ICC confirms the men's Under-19 winners and runners-up in [2024](https://www.icc-cricket.com/news/australia-clinch-u19-men-s-cricket-world-cup-crown-with-emphatic-win-over-india) and [2026](https://www.icc-cricket.com/tournaments/u19-cricket-worldcup-2026/news/dominant-india-beat-england-to-lift-the-u19-world-cup). Australia beat India in 2024 and India beat England in 2026.
- The [official Zim Afro T10 site](https://zimafrot10.com/) identifies Joburg Bangla Tigers as 2024 champions and Cape Town Samp Army as the other finalist. This check covers the two teams and winner only.

## Reproduction

The developer workspace includes data_audit04.py. Run it from the 0.4 source folder with the 0.3 source folder and the build-time HTML and CSV cache as arguments. It requires all_json.zip in the current source folder, opens each database read-only and prints JSON. The two end-user ZIPs omit the build-time inputs. Official fact checks and review of the original result phrases were performed separately.

~~~powershell
.\runtime\python.exe -B data_audit04.py ..\..\v0.3\CreaseGlobal ..\..\..\work\references04
~~~
