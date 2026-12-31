# Squad and player reports, 20.84

The guest match route resolves a player from the roster for that fixture. The lookup is local and read-only. A verified archive link is optional. Names are never used to infer identity. If both squads list one ID, the UI shows a single unassigned profile until a confirmed XI resolves the team. A scorecard substitute can be identified from an unambiguous inning even without a prior squad entry.

The report separates the selected match, covered batting cards for this team and format, current tournament records and the older pre-match career archive. Never sum these overlapping samples. Team aggregates use provider IDs, format, gender, circuit (or competition if unknown) and retained final cards. Only recorded individual batting innings contribute. A missing line never counts as zero. A corrected card invalidates its index atomically. First recorded appearance is not proof of an official debut.

The existing server collector prioritizes live tasks, then indexes in small chunks and checks the shared reference queue. It requests exact tournament, team, tournament statistics and tournament player statistics resources through the existing authenticated budget and retry controls. A leaderboard entry counts for team and format only with the exact team and player keys and a single confirmed tournament format. Individual tournament totals remain separate. Current figures are for display only. They do not enter pre-match training, live predictions or backtests.

Reference projections are encrypted in the existing Roanuz store and purged by its ordinary sweep. No personal contacts, legal names, dates of birth or credentials are projected. The host, project, account, display permissions, source leases and identifier checks remain in force. Status counters use the existing authenticated control message. The update introduces no public trigger for requests.

Local verification used recorded match evidence, isolated provider contracts, mobile and desktop browser tests. An API contract test does not prove a particular subscription includes the resource. Verify actual HTTP counters and customer reports after deployment.

## 20.85 player collector recovery

The player queue uses its own retry clock. A bad player record no longer delays the tournament and team queues. Repeated malformed responses slow the individual lane after three failures. Shared authorization, quota and provider backoff still take precedence. The player must be explicitly identified in the response. All supplied player and tournament keys must agree. Empty or conflicting records never generate statistics.

The encrypted control receipt includes cumulative categories and the last failure's permitted field names and types. No raw body, identifier value, provider error message, URL or header is included in this diagnostic. Verify the increase in accepted player statistics separately from biographies, team rosters and tournament leaderboards. Confirm an exact player's nonempty tournament row on the website before claiming live acceptance.
