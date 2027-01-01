# Crease Global · Obsidian Gold review candidate

Based on `a7bff4c594699b629a3ae82721d9de1539baf1ce` (source 20.86). Windows candidate 20.87 uses the existing updater and the original publisher pin. The release notes in [QA/RELEASE-20.87.md](QA/RELEASE-20.87.md) restrict update discovery to the signed 20.86 base. Publish those notes only with a separately approved, sealed and rehearsed update through [RELEASE44](CreaseGlobal/RELEASE44.md). The Android workflow attests a review-only archive and the debug APK. Neither file is a Windows update.

The supplied artwork is stored in `brand87.py` so the existing code-only delta can deliver all three files without a separate asset installation. The 11 KB mark is shared with the Android launcher. The home poster is about 57 KB. The 226 KB muted video runs inline with a still fallback. Custom member branding retains priority. Repeated automatic playback is suppressed by the current intro preference. The private owner can still inspect feed metrics. The customer page only flags delays, lost connections and relevant forecast timing.

## Change map

| Area | Behavior and boundary |
| --- | --- |
| Guest site | `guest44.py`, `view34.js`, `view34.css` and `look50.css` use the existing guest HTML, account availability, theme selection, same-origin assets and feed. The separate member portal and private owner gateway keep their existing access checks. |
| Matches | Status, search, pagination and competition scope run on the public projection. Scope is a convenience filter based on explicit labels, format and recognizable competition names. Unknown competitions stay under All. Gender and exact format remain separate. Name searches include only publicly indexed confirmed players. The open calendar has fewer filters. |
| Discovery | Series, team, venue and team history links group the current published pages. These directories do not imply an all-time index. Member directory searches retain the existing ACL. Open a match squad to view a player book. All widths use the same edition, lease, identity, cohort and cutoff checks. No cohorts are summed. |
| Match views | Nine views with lazy graph reads, available scorecards, over paging, authorized delivery details, standings availability and existing forecast renderers. Forecast clocks, holds, publication references and Sixth Sense remain authoritative. The original replay route remains separate. |
| Ingestion | Existing central collector, reconciliation, shared cache, SSE and fallback polling remain in use. Network failures increase the interval up to 90 seconds. No new provider requests, training, ledger writes, prediction engines or quota changes. |
| Charts | `rz_match69.py` and `rz_live66.py` project public names and per-over rows. The graph query uses the existing match path with `curve87=1&at=<score revision>`. Display and delivery permission, current fixture, publication and reconciliation must agree. Per-innings points contain legal balls, cumulative runs, wickets and runs since the last wicket. A partial final over is included. Momentum normalizes runs over up to three over segments to six legal balls. No synthetic points, win history or assumed points rules. |
| Owner | Branding and Experience publishes an optional `centre87` setting through confirmed, password-checked, revision-guarded publication with audit and undo. Old policies without this key still work. Public announcements, service notices, fixture priorities, list exclusions, section switches, on-page alerts and version advisories affect presentation after reload. Listed IDs and labels are public. Unlisting does not revoke direct access. Use existing provider policy to change rights or take a site offline. Private diagnostics, feed quota and health remain separate. |
| Android | The Android client displays the same customer site and contract in a restricted WebView. Settings and saved IDs are local, cookies stay with the authorized origin. No second provider connection, push registration, JS bridge, file upload or URL from an intent. Foreground page alerts are optional. A disconnected open page can show a delayed snapshot until expiry. A cold offline launch shows Retry. Persistent storage of sports snapshots requires independent permission and revocation design. |

## Rights review

Validate each category for the actual domain, Android distribution, territory, commercial use and retention period before enabling it. The repository supplies code, not a current customer licence.

- Fixtures, schedules, scores and history depend on existing publication flags and source terms. Preserve Cricsheet and calendar attribution. Verify each provider independently.
- Check delivery data and commentary separately. The existing display and commentary gates apply to over-level charts too. Missing or mismatched overs hold the graph. Never replace an unknown event with a zero.
- A complete licensed ICC standings source, series leaderboard contract, competition-specific official points tables and historical published win probabilities are absent. Use the unavailable views. Individual dated ranking evidence and covered competition trends may still be present.
- Team initials stand in for crests. Verify trademark and logo rights before adding assets. News links require source approval. Forecast use, model transfer, training and retention are separate grants.
- No app-store listing, signed Windows update or production data licence is implied by a successful QA run.

## Reproduce offline QA

Use an isolated Windows checkout with the approved Windows runtime, matching OpenSSL library and the pinned Waitress wheel from the project's requirements. Keep the runtime, model assets, historical database, private configuration and all reports outside Git. Set `CREASE_OFFLINE=1` and a disposable `CREASE_DATA`. Run in the reviewed test installation with its matching manifest for cross-device tests.

```powershell
Set-Location CreaseGlobal
python -m unittest test_brand87 test_github44.ReleaseReader test_centre87 test_parity86 test_reports84 test_profiles83 test_closure80 test_experience53
python -m unittest discover -p "test*.py"
Set-Location ..
node QA/updates87.cjs
python QA/preview.py --verify
```

The last command needs Node, Playwright Core 1.56.1 and Edge. It starts an ephemeral loopback listener, uses isolated fixtures and closes it after browser and performance checks. Set `QA_OUTPUT` to a private folder outside the checkout. Launch `python QA/preview.py` separately for an interactive QA preview on port 18786. This is a fixture server with read-only routes. Do not enter account credentials. Never publish the QA directory. The browser harness tests member-independent UI paths. It does not exercise real login or live models. Validate both again under the actual host rules. See [Android build instructions](ANDROID_QA.md).

## Installation gate and rollback

1. Obtain read-only evidence from the actual Windows host. Record service identity, exact installed build, private health response, trusted publisher, application manifest digest, companion version, peer receipt, gateway bindings, TLS renewal status and current data backup. Compare those with the publisher's supported source and target manifests. Neither the README's historic package nor a matching Git tag establishes what is installed.
2. Stop if the releases do not form an approved upgrade path. Follow [PARITY86](CreaseGlobal/PARITY86.md) for the 20.85 to 20.86 prerequisite and companion ordering. Compare the exact reviewed candidate tree against the new signed package. Never overlay this checkout, its QA runtime or test data on the Windows service.
3. On disposable isolated staging, verify signed updater backup and restore, application access, audit and transaction rollback. Check the owner path is inaccessible from the external host. Test both browser origins, all supported themes, HTTPS, CSP, failed login, entitlements, cache expiry, event ordering, source rights, all six engines and an identical player edition across devices. Measure the live collector interval and prediction time against the approved release under equivalent load.
4. Obtain explicit owner approval for a maintenance window outside live play. Install only through the trusted signed updater. Preserve Caddy, certificates, protected storage, service identity and publisher keys. Upgrade the laptop only after matching server advertisement. Require independent receipt before counting a publication.
5. To revert presentation changes first use the existing authenticated Branding undo. Before downgrading to a build that does not understand `centre87`, restore the backed-up legacy policy with the reviewed rollback procedure. The branch introduces no database schema change. Roll back with the updater's verified previous application and compatible protected backup. Coordinate any database restore to avoid losing newer account, score or training activity. Restore matching companion versions. Verify private health, public TLS, canonical score, access, engine status, publication generation and lease expiry again. Hold new releases if any check fails.
