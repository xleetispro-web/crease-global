# Crease Global 20.23 | Windows private release

[Local site](http://127.0.0.1:8765/) · [Owner dashboard](http://localhost:8765/admin) · [Training Manager](MANAGER35.md) · [Verified subscriptions](COMMERCE40.md) · [Updates and recovery](RECOVERY40.md)

## Private access and release boundary

Open the owner dashboard link above from this Windows desktop. The customer origin is separate. Use your existing password or access key and a fresh code from **Owner security.cmd**. Set a password first with **Owner password.cmd** if needed. Password recovery still requires a second factor. Open a terminal in the installation directory and run the PowerShell command `& '.\Owner security.cmd' setup` to link an authenticator and save the single-use recovery kit offline. Use the recover or unlock argument only on the trusted Windows desktop. These console steps require the local owner profile and password.

The default private path is /admin. To customize it place a single lowercase path segment in private/portal41.txt using 4 to 49 letters, digits or hyphens starting with a letter. Use the private loopback IP on port 8443 when pinned TLS is enabled. The external virtual host cannot serve owner routes. Never forward the private listener to customers. Use Server guard41.ps1 in inspection mode on the intended server, without arguments. After reviewing ownership, its optional -ProtectInternalListener switch adds a local firewall rule scoped to the internal Python executable and port, subject to Windows confirmation. Verify NLA, trusted RDP source ranges, application folder ACLs and reboot recovery before enabling a public vhost.

A protected local recovery copy drops older authenticator seeds and recovery codes. Before accepting a restore that includes the shield, run Owner security.cmd setup in the restored copy. A new authenticator is required. Keep the archive and digest offline. Do not expose any backup through a web root.

Use Gemini Admin Assistant to stage a constrained website change. Approve only after reviewing the preview and the price impact. The initial INR 100 cap is shared within the existing Gemini allowance. Only typed settings and preset components can be published. Source changes require the signed software workflow. No unrestricted shell is available. Existing checkout prices remain attached to their original order.

Use the installed profile. Never extract over an existing installation. For another PC unpack the code ZIP to a new private folder and provision the matching, separately verified history and pitch files before Install.cmd. Keep database files, cryptographic keys and the trained model store off GitHub. Follow the current safeguards below in preference to older migration and pilot notes.

1. Start.cmd opens the private customer site. Owner password.cmd provides one-time local recovery. Owner access and public accounts are separate. Open Users & Subscriptions to review private requests or limit sharing. Public registration needs a verified sender and an authorized HTTPS host. Scores and commentary need display rights. Three distinct AI matches can be unlocked per account. Monthly access costs INR 199 only after a verified web payment. Hosted checkout and advertising start off.
2. On the approved Windows Server create a dedicated standard service profile, restore eligible history and re-enter secrets securely. Keep the 8 GB production machine in Server mode using **Start Training.cmd → Pair and sync**. Keep permanent training and the other role on the laptop. Confirm transfer and retention rights, capacity and acknowledgements. Leave the machine unpaired until both ends are approved.
3. Check server.cmd and Check files.cmd first. Reserve loopback 8765 for the application and 8443 for private HTTPS. Use Enable private HTTPS.cmd and verify the certificate. Before public setup coordinate the DNS host and TLS listener with the existing website. If that website owns 443, use a separate isolated address or the existing administrator-managed proxy with the same host, edge allowlist, gateway proof and header replacement. Do not take over or stop that listener. Check the companion website before and after changes.
4. After startup checks on the paired server, Owner setup.cmd option 1 prepares private/CreaseGlobal-Startup.xml. In Windows Task Scheduler choose Import Task, name it CreaseGlobal-Server and use that same standard account. Select run whether logged on or not and enter credentials only in Windows. Do not enable a second logon task. Test reboot, restart on failure, /health, worker timestamps, certificate expiry and available RAM. A scheduled supervisor provides boot startup, without installing an SCM service. No task is registered by extracting this package.
5. With the supervisor stopped and the public TLS port cleared by the host administrator, use Owner setup.cmd option 2 for a pinned host and option 3 for verified TLS email. Leave closed until public permissions, privacy terms, backups and load tests pass. Option 4 is for a separately approved merchant. Keep credentials out of support messages. Validate sandbox receipts first. See COMMERCE40.md. Owner actions require an existing password. Use the Windows reset code to set one if needed.
6. Use Offsite Backup.cmd and RECOVERY40.md for the separate recovery key, retention and cloud setup. Confirm a fresh restore outside production before opening public access. Verify a signed compatible update in Software Updates. Software rollout and experimental model training are separate.

Current API budget is INR 9,000, warning at INR 7,200 and Gemini capped at INR 500 within that total. Respect provider reset periods. Never assume the 1,000-call allowance resets daily. Keep all single-source research separate from live validation. No new spend is authorized by this package.

## Earlier version notes for existing owners

# Controlled beta 20.3 • 17 December 2026

The local home page accepts beta registration. Select Owner sign-in to reuse an owner password or open /admin. Manage five default seats under /admin/users. Email is unverified. Confirm identity out of band. Owner access recovery stays under /admin/account/security. Beta sharing is off until rights are confirmed. Only the two labelled historical samples are available by default. Budget and validation remain separate from the six-component dashboard.

For an authorized Windows target configure private HTTPS first. Stop the supervisor, run runtime\python.exe -B beta_edge.py from the installation, supply the authorized DNS name and trusted certificate and key paths, validate and restart. Public beta routes use HTTPS 443. Administration stays on local HTTPS 8443. Keep 8765 internal. Remove the listener via the same script. Do not expose a machine or move DPAPI credentials between machines without an approved target and secure re-entry. Review access rights, invitations, terms, backups and monitoring before opening the firewall. No beta listener is enabled by default.

[Match centre](http://127.0.0.1:8765/) and [owner administration](http://localhost:8765/admin) now have separate navigation. [API setup & coverage](http://localhost:8765/admin/api-setup) holds masked provider credentials and field checks. Use the existing owner login. Authentication and recovery stay enabled. The normal site uses a restricted read-only match projection. The private live feed remains owner-only under the current licence. Archive viewers retain their tier permissions. Find publication records on Live feeds & traces and reconstructed evidence under Records used.

The maximum API ceiling is ₹9,000 monthly. The default 80% alert is ₹7,200. Gemini has a ₹500 limit within the total. A ₹3,625 declared Sportmonks provision rolls forward until replaced or explicitly cleared. Account invoices and third-party use require separate reconciliation. These limits supersede older budget examples. Keep the separate pitch-profiles.sqlite alongside the three databases for ground features. Do not extract over a running installation.

**Private 20.2 controls** • In API setup, use **Gemini, RSS & weather** to see the existing-credit queue. It requires unexpired approval and a successful sample after activation. A zero shared limit pauses scheduling. The separate Gemini queue observes both the UTC daily cap and a rolling 25-hour cap. Check project limits in AI Studio. No publisher headline enters that queue without specific permission. For permitted owner evidence use Live feeds & traces, select a fresh fixture and choose Record permitted observation. Evidence remains local. Expert opinions are descriptive.

For a free Sportradar evaluation use **Overview & API keys → Sportradar Cricket v2 → Save & evaluate trial** only after confirming included calls and rights. At most two attempts daily and six in 30 days. No automatic paid activation or independent verification credit. A historical score during recovery is timestamped with its original local receipt. Corrected results can confirm the final recorded delivery sequence without publishing a new forecast.

**Live review update · 16 December 2026** · Sign in to open **Match centre**. Live, Upcoming and Results use the owner’s private Sportmonks cache. No fixtures in the latest completed, fresh sweep means the feed reported none within its scope. Refresh reads the local cache. Check the connection under **Feed settings**. The trial worker stops at the start of 30 December IST. Check automatic renewal separately in the provider account.

**Replays** reconstructs two historical IPL positions and, on profiles with the original receipt and enabled provider permission, a recorded women’s ODI. Use **Engines** and **Records used** for effective weights and evidence. A warning can identify pooled priors, withheld windows, incomplete timing or interval limitations. AI Review & Explanation checks consistency locally. Optional Gemini wording needs explicit in-app permission and an eligible free or prepaid project. Do not certify an account with billing enabled as free. No review counts as an independently verified outcome.

**News and weather update · 16 December 2026** · [Combined owner setup](NEWS_WEATHER_SETUP.md) supersedes earlier instructions on hosted news analysis, manual free checks and weather mapping. The [Gemini guide](GEMINI_LIVE.md) explains eligibility. A key and a successful probe are required. No gain in match prediction accuracy has been established.

**16 December 2026 update** · [Live intelligence guide](LIVE_PHASE.md) and [current provider comparison](LIVE_PROVIDERS.md) take precedence for provider order, discovery, budget controls and study setup. [Rolling forecast tests](LIVE_FORECASTS.md) and [news measurements](NEWS_AI.md) are offline evidence only.

**Live API update** · [Owner setup, subscriptions and protected credentials](LIVE_SETUP.md) is available in Admin. It takes precedence over earlier console-only setup directions below.

# Crease Global 0.5 on Windows

## New install or migration

If you have a running 0.4 installation with private accounts or audit history, follow the migration steps below **before first startup**. Otherwise follow First start. The data archive has the same SHA-256 digest as 0.4. The two supplied 0.5 files have been paired for distribution. An existing byte-identical data archive works too.

### Optional migration for an existing 0.4 operator

1. Use the same Windows account and computer. Save an independently protected full 0.4 backup, its digest and the ledger head. Stop the earlier instance, Telegram, scheduled jobs and other writers.
2. Extract 0.5 in a new local directory. Keep the data ZIP beside it. Do not start it yet. The destination must have no private folder.
3. Open **Migrate 0.4.cmd** and enter the absolute folder containing the earlier Start.cmd. The tool checks the pinned release manifest, owner identity and ledger. It stages a protected copy, disables scheduled network requests in the copy, installs the additive tables, verifies the head and requires a review before startup. The old profile is never overwritten. A failure leaves the earlier installation intact.
4. Check the copied ledger against the independent head. Review copied provider permissions, inbox files, scheduled transports, HTTPS profile, viewers and credentials before running **Review restore.cmd**. Start 0.5 with **Start.cmd** only when the review is complete. Archive the previous installation separately. Never operate two active copies against the same feed.

The migrator supports the intact, supplied 0.4 manifest under the same DPAPI identity. Full backup containers stay bound to their original release. Restore a 0.4 backup into a fresh 0.4 installation first if that is your only source. The SQLite migrations are idempotent. They do not attach conditions to older forecasts.

Use a 64-bit Windows PC, your own standard Windows account and a writable local NTFS folder outside cloud sync. The Python runtime is included. The two ZIPs from this release let you start offline.

## First start

1. Save **CreaseGlobal-Windows-x64.zip** and **CreaseGlobal-Data.zip** together. Keep their names unchanged. Do not mix versions.
2. Right-click **CreaseGlobal-Windows-x64.zip** and choose **Extract All** into a fresh folder. Leave the data ZIP closed. Never extract over an existing installation.
3. Open the extracted CreaseGlobal folder and double-click **Start.cmd**. It checks the app and looks for the data ZIP beside Start.cmd or up to two folders above. It verifies all three databases before making them available.
4. Leave the window open. If the browser does not open automatically, visit [the private website](http://127.0.0.1:8765/) on the same computer. If sign-in is needed, run **Copy access key.cmd**, paste only into this local Crease site and clear clipboard history. Never share the key or automatic sign-in link.
5. To stop, press **Ctrl+C** in the startup window. Use **Start.cmd** in the same folder next time. It verifies existing databases directly. The monitor retries unexpected exits. After a restart, sign in again if necessary.

**Check server.cmd** reports local system resources, storage, setup state and website health. A stopped server will show no health response. **Check files.cmd** reads the checksums. **Verify.cmd** prepares missing data and runs packaged tests in temporary storage. Skips indicate unavailable optional research assets.

## Optional permanent copy

To install in your account, use **Install.cmd** after step 2 and type **INSTALL**. Use Start.cmd only in the new folder that opens. To find it later press **Windows+R** and enter `%LOCALAPPDATA%\CreaseGlobal-0.4`. The installer verifies a separate staged copy. It refuses an existing destination and never copies earlier private records. A prior installation is independent. Do not start two copies at once.

## Keep your records recoverable

Stop Crease and all writers. Use **Backup complete.cmd** and keep the encrypted file, its printed SHA-256 and ledger head in separate safe locations. Keep both matching release ZIPs. Recovery requires the original Windows account and machine. Test a fresh-folder recovery before relying on a backup. [Deployment and recovery](DEPLOYMENT.md) covers the full procedure, the separate database-only rollback and sign-in startup. [Private HTTPS](SECURITY.md) is optional. Public access and commercial billing remain off.

## Problems

- If the data ZIP cannot be found, move it beside Start.cmd. Check the filename for an added number or duplicate extension.
- If a checksum differs, preserve your existing folder and private data. Use both matching ZIPs in a fresh folder. Replacing the hash lists to bypass a check defeats verification.
- If first extraction stopped, retry. A valid partial set can be completed. Existing database files are never overwritten by the installer.
- If a port is in use, check for another active Crease instance. If the monitor reports repeated failures, review private/monitor.log and private/server.log locally. Remove sensitive information before sharing diagnostics.
- If HTTPS was previously authorized, use [the private HTTPS address](https://127.0.0.1:8443/). Never bypass a certificate warning. See [the security guide](SECURITY.md).
