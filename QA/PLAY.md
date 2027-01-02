# CREASE Play • engineering handoff

Local review branch `feature/crease-play`. Base `9455df72932704d2d92386adfd11b1c0a4a523cf` (20.87). This is an unsigned candidate for review. No change to the installed version string, distribution channels, existing subscription decisions, provider limits, professional account records or champion.

## Test locally

Start in this checkout on Windows with Python 3.11+ and a free loopback port range. Only the synthetic preview may use HTTP. It creates its own disposable SQLite file, three fixed simulated identities and a new match. It exits after 90 minutes. Do not expose these ports, share a proxy to them, or use real credentials.

```powershell
$env:CREASE_OFFLINE = '1'
python -B QA/play_preview.py
```

Use http://127.0.0.1:18786/play as spectator, http://127.0.0.1:18787/play as organizer and http://127.0.0.1:18788/play as umpire. With Chrome and playwright-core available on NODE_PATH, run `node QA/play_browser.cjs` from a scratch output folder using the absolute path of that script. Start with a fresh preview. The script writes screenshots to the working directory. It exercises HTTP polling. The separate socket test in test_play uses the actual stream handler with a simulated trusted front end.

For integration use an isolated projection onto the verified 20.87 Windows runtime, including its standard read-only data files. Rebuild the candidate FILES.sha256 in the lab only. Do not edit an installed manifest. From the projected CreaseGlobal directory, with CREASE_OFFLINE=1 and CREASE_DATA pointing to a new empty private test directory, run the following using the lab interpreter.

```powershell
.\runtime\python.exe -B -c "import os,sys;sys.path.insert(0,os.getcwd());import bootstrap;bootstrap.prepare();import unittest;unittest.main(module=None,verbosity=2)" test_play test_pc_follow test_desk40 test_stream43 test_relay38
.\runtime\python.exe -B <checkout>\QA\play_benchmark.py
.\runtime\python.exe -B <checkout>\QA\play_mixed.py
```

Replace <checkout> with the absolute checkout path. The benchmark selects its added workload when 'after' is a directory in the projection path. It uses a new temporary database. Mixed test measures in-process fanout, with 10 reader threads, up to 10 writer threads, 4 chat threads and an HTML render worker. Each burst verifies six consecutive deliveries per fixture and an exact state comparison for every logical reader. These timings exclude gateway, TLS, WAN and rendering on spectator devices. Compare them separately to the three-browser exercise.

Android directory uses Gradle, Android Gradle Plugin 8.9.2, JDK 17+ and SDK 35. Run `gradle :app:assembleDebug` from Android. For the debug QA application run the preview, then `adb reverse tcp:18786 tcp:18786` on the selected test device and `gradle :app:connectedDebugAndroidTest`. The .qa package is isolated from release. Release needs an approved HTTPS -PcreaseHost, normal publisher review and signing. Do not send users the debug APK as a production download.

## Service, roles and data

* Owner uses the local private console link to /play/owner. Keep this path off all public proxies. Use the existing owner login, then review metric counts, moderation queues and recent actions. A reason and fresh owner proof are required for control changes. Flags start off. Enable Play on an isolated review system before testing its individual create, scoring, tournament, export, import or chat switches. The voice switch rejects enablement. Public creation and chat require final owner review.
* Guest /play and /play/matches/CR-M-######## are independent of paid forecasts. Public explorer includes players, teams, tournaments and grounds. TV and overlay are read-only displays. Management links carry no rights. A signed-in verified member must enrol separately. Participant roles and session checks run on the server. Guests cannot write. A captain is not automatically a match official.
* Use GET /api/play/v1?op=home or op=search&query=... . For record, revision, history, export and messages supply id. Requests are restricted to the configured site. POST the JSON object directly to the same endpoint with op, same-origin cookie and X-Crease-Client set to web. No credentials in URLs. Body limit 64 KiB. Failed access, expired lease, reused keys, rate limits and busy storage return explicit failures. Private inspection and decisions remain separate.
* Fixture creation persists team selections, ground, start instant, timezone and playing rules. MatchFlow records start, ball, replace, retire, swap, interruption and result events. Use acquire, heartbeat and release. The 45-second lease is tied to the writer, session and epoch. Handover invalidates the prior authority. Invitations issue random 32-byte secrets in a URL fragment with a 1–72 hour expiry. Only hashes are stored. Redemption requires a matching verified user and explicit request.
* A commit carries match id, unique UUID key, base rev, epoch, type and data. ReSync previews edit, insert, void, over, batch and undo/redo changes before committing against the same revision. A stale writer must refresh and reconcile. The server replays historical changes, validates state, persists ledger, checkpoints and outbox atomically, then returns the authoritative revision. Manual offline recovery requires a matching base and authority. Verified native totals are projected at lock, invalidated at reopen and replaced at re-verification. No arbitrary writes into the professional cricket data.
* Public HTTPS event stream /play/change/{match-id} sends revisions. One watch per public match, bounded to 12 watched matches, 64 Play connections or one quarter of the hub limit, whichever connection ceiling is smaller, and five per address shared with visitor accounting. The client fetches a snapshot on change and polls on fallback. Use the existing verified proxy headers only. Keep limits in place pending real network tests. Anonymous match snapshots are bounded, read-only and keyed by record, operation, database identity and SQLite data_version. A visibility check can satisfy readers already waiting. New arrivals require fresh validation. The menu cache does not grant read/write access.
* Imports allow up to 100 authorized structured rows per request, with team/player roster links and a permission reference. Inspect the source and rights before approving. An external key uses source, game and player. Same-source rows submitted from team and player views cannot both count. Withdrawal removes published contributions. Do not approve unresolved identities, overlapping sources or aggregates that could duplicate native matches. Scores, contacts, messages and external records remain outside professional engine inputs.
* Connect supports text rooms, DM consent, unread/read, mute, block, reporting and review. Do not paste sensitive material in reasons. Admin evidence review is limited to the report and submitted fields. Guardian consent, full deletion, content retention and role delegation need review before public operation.

## Migration, backup and recovery

1. Keep Play flags off and let the private owner service initialize the standalone private/play.db. playdb.connect installs schema 1 and ledger/checkpoint/audit guards transactionally. Unknown schema versions fail closed. No ALTER of professional tables. An absent database or disabled service does not grant visitor access.
2. Pause scoring and other writes. Use playdb.backup(src, dest) to create an independent SQLite snapshot at a fresh protected private destination. It uses the SQLite backup API and checks integrity plus ledger count. Do not copy just the live WAL database file. Verify a restore into an empty isolated directory, compare committed counts and replay organizer history before rollout. Use an approved independent backup volume for disk-loss coverage.
3. For rollback disable Play, close writers and the read pool, stop only the appropriate maintenance instance and preserve the complete Play store. Use the existing authenticated release rollback for the app and keep the isolated Play database intact with flags disabled. A previous build ignores it. For data recovery restore a verified consistent snapshot while stopped, isolate newer WAL files with their original database and reconcile post-backup writes before reopening. No down migration deletes data.
4. Publish only through reviewed release tooling. The offline projection and SHA list are evidence, not an installable release. Verify package, rollback, old client compatibility and resource headroom again on a production-like host before any enablement.

## Paired laptop release control

The future connector switch is on the server's private Training / Connector page. It is off by default, protected by existing local owner reauthentication and bound to the current pairing. Re-pairing invalidates opt-in. Only a healthy server advertises its own target. The PC accepts a fresh authenticated higher version and downloads the exact matching public tag directly from the existing repository. No commands, keys or executable files are accepted from Exchange. Normal model and data channels still require identical manifests.

For the first deployment both sides must first receive a reviewed version containing this coordinator and the laptop Operations scripts. For each later compatible base, prepare the normal signed delta, matching worker proof and pinned Operations files. The approved publisher calls Operations/package_pc.py package(repo, root, archive, workers, out) with Path objects and a fresh output named CreaseGlobal-PC.json, from the approved clean tree. Publish the companion with the matching archive, after signature and restore rehearsal. The current receiver expects the single canonical archive and companion for the installed base. A laptop missing intermediate versions needs a compatible signed base or approved catch-up. Do not alter previous tags.

The PC checks worker signatures, package and manifest hashes and healthy startup. Companion file snapshots are kept in Operations history. Training and supervisor tasks share a lock outside private so release backup can read its files. In-process update errors restore the previous files with release recovery. A hard power loss between two sets of file replacements still needs a recovery drill. Do not enable automatic rollout before a real cross-version rehearsal. Transport reachability is independent of this feature. A stale firewall address must be repaired on the server.

## Acceptance boundary

A–C. Offline suite and functional checks cover role separation, guest restrictions, invitations, idempotency and fencing. Review real HTTPS sign-in, proxy limits, hostile sessions and delegated moderation before release.

D–F. Limited-overs rules, corrections, restart, three clients and local mixed workloads have tests. Remaining coverage includes validated reference scorebooks, comprehensive substitution and wicket dependency scenarios, crash injection through OS restarts, physical devices, sustained remote delivery and projection lag. No universal rules certification. See [MCC no-ball law](https://www.lords.org/mcc/the-laws-of-cricket/no-ball) and [ICC free-hit example](https://www.icc-cricket.com/news/mens-t20i-match-clause-21-no-ball).

G–J. Core captain, membership, points, player lookup, tournament, structured imports and chat flows have automated coverage. Full cross-provider resolution, duplicate native mapping across different IDs, file import parsers, richer tournament formats, redaction and deletion workflows, attachment scanning, push delivery, complete multilingual coverage, QR sharing, voice, and screen-reader and physical Android proof remain outstanding. Keep unsupported integrations disabled. No live customer enrollment, credentials or public deployment were used for these checks.

Weather mapping references for reviewer verification include [PVG Raju](https://dr-pvg-raju-sports-complex.cricketground.in/), [ACA-VDCA](https://sportscafe.in/cricket/stadiums/dr-y-s-rajasekhara-reddy-acavdca-cricket-stadium-175), [Seddon Park](https://en.wikipedia.org/wiki/Seddon_Park) and [Molyneux Park](https://mapcarta.com/W133268532). Matching these labels does not certify fresh forecasts.
