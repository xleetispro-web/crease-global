**Live API update** · [Owner setup, subscriptions and protected credentials](LIVE_SETUP.md) is available in Admin. It takes precedence over earlier console-only setup directions below.

# Owner decisions and activation checklist

**0.5 conditions update** · Use the [conditions checklist](CONDITIONS_READINESS.md) before activating any condition input or candidate. The same-account [migration](SETUP.md) is optional. The research journal contains immutable source evidence, so permissions must cover retention, backups and derived use. The [paired clock policy](CONDITION_CLOCKS.md) is separate from score polling. The official estimator has no new weather or dew adjustment.

**Current state** · The local archive, website, replay simulator, model checks and operator tools can be used offline. The older installation can stay intact. No licence, account, server login or payment is needed to open the sample preview. No external approval has been assumed.

## One consolidated set of external dependencies

| Required for | What the operator needs | Current boundary |
|---|---|---|
| Licensed delivery feeds | Written permission covering the exact competitions, seasons, gender divisions, ball-level retention, derivation, training, private display, redistribution, correction policy, territory and overages. Obtain per-source keys through approved storage and independent scorer lineage. | [Sportradar and Sportmonks](FEEDS.md) have controlled adapters. [Opta](PROVIDERS.md) needs its actual contracted schema, test payloads and an adapter if selected. Obtain quotes before approving any spend. |
| Additional competitions | Delivery histories and verified rules for T10, Indian domestic tournaments, under-19, women’s multi-day and other missing groups. Obtain stable team, player, historical ground IDs and revised-innings metadata. | The [coverage report](COVERAGE.md) distinguishes results, titles, full deliveries and prediction support. No additional match is presumed available. |
| News and conditions | Permitted reporting feeds with exact publisher families, editorial ownership and archival timestamps. Obtain independently checked stadium coordinates, pitch records, lineups and applicable weather rights. | The [news ledger](NEWS.md) and [weather intake](EVIDENCE.md) are opt-in. The free weather route is limited to qualifying noncommercial use. Review rights separately before any commercial deployment. |
| Hosted AI comparison | Optional provider accounts, spending approval, a licensed evaluation corpus, and data-processing approval per provider. | [AI study](AI.md) includes local results and opt-in OpenAI, Google and Anthropic runners. Current evidence gives no reason to activate automatic hosted inference. |
| Telegram | Bot owner authorization, a private bot token, numeric allowlist, sole polling worker and supplier permission for messaging. | Follow [BOT.md](BOT.md). The test used a local fake transport. No real messages were sent. |
| Target host and backups | Authorized access to Windows Server 2025, a standard service operator account, NTFS storage and ACLs, encrypted offline backup destination, recovery operator and system clock checks. | Local desktop results cannot certify the host. [Deployment](DEPLOYMENT.md) includes recovery checks and startup conditions. |
| HTTPS and broader access | For private HTTPS, approved Caddy binary and digest, restricted PEM key and trusted certificate for 127.0.0.1. For public service, separately approve domain, DNS, public certificates, edge, identity, retention, security testing and incident response. | Bundled gateway is loopback only. Public exposure requires additional engineering and review. Do not forward the application port. |
| Customer subscriptions | Rights to sell access, terms, privacy and tax review, identity service, payment provider and account authorization. | The owner can set tiers, expiration and an indicative price. No checkout, payment collection, webhook, settlement or paid entitlement sync exists. Virtual credits have no monetary value. |

Enter approved secrets locally as specified in the linked guides. Do not put keys in chat, archives or source control.

## Acceptance order

1. **Preserve** the earlier installation, private profile, data hashes and independent ledger head. Stop the earlier instance before launching this one. Extract the application in a fresh directory, leave its matching data ZIP closed and follow [SETUP.md](SETUP.md). Use Migrate 0.4.cmd in a fresh installation for an explicit same-account copy.
2. **Verify locally** with Check files.cmd, Verify.cmd and Check server.cmd. Exercise a replay, a withheld forecast, a viewer suspension, key rotation and a virtual settlement. Confirm no historical file is served to the browser.
3. **Exercise recovery** on the target account. Verify a protected full backup in an isolated directory. Reconcile the saved ledger head and database digests. Copy protected backups to independent storage. Rehearse restart, reboot, expired certificates and quota exhaustion. Enable logon startup only after acceptance.
4. **Connect one licensed trial at a time** in a private environment. Validate event identifiers, clocks and corrections against a trusted scorebook. Reconcile two independent sources and confirm disagreements suspend publication. Verify admin freshness, quota and latency counters against transport records. Schedule discovery alone cannot authorize a match.
5. **Run a prospective study** with frozen model hashes and eligibility rules before first delivery. Timestamp publication independently of local receipt. Include lost feeds and suspended matches in the operational denominator. Compare per-group loss, calibration, interval coverage, drift and latency with the strongest simple alternative. Record ties, DLS, abandonments and rule changes separately. Use match-level or day-level uncertainty, never treat adjacent deliveries as independent games.
6. **Review promotion** per format, division, competition and horizon. Continue abstaining when evidence is sparse or contradictory. Revert a failed candidate to its last accepted baseline. Repeat the benchmark at actual peak load with backups and scheduled updates, then obtain operational and rights sign-off before expanding access.

No automatic promotion to public production follows these checks. See [task register](TASKS.md) for the unresolved work.
