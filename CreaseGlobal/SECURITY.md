# Private security guide for Crease Global 0.5

**0.5 conditions update** · Use the [conditions checklist](CONDITIONS_READINESS.md) before activating any condition input or candidate. The same-account [migration](SETUP.md) is optional. The research journal contains immutable source evidence, so permissions must cover retention, backups and derived use. The [paired clock policy](CONDITION_CLOCKS.md) is separate from score polling. The official estimator has no new weather or dew adjustment.

Use one trusted Windows account on a private, maintained, encrypted computer. HTTP is available by default at [the local site](http://127.0.0.1:8765/) on this computer only. Public hosting, shared Windows accounts, remote tunnels, billing and commercial deployment remain outside this setup. Other processes on the same computer can attempt local requests. Keep the browser, operating system and runtime patched. Do not run as administrator.

## Optional private HTTPS

The installer supplies the proxy configuration in tls_settings.py. It supplies no proxy executable, certificate, private key or trusted root. Use this option only with approved files and authority to use the key. The configuration keeps the site local.

1. Obtain an approved Windows x64 Caddy build from a separately authenticated source. Confirm the official release archive checksum and provenance before extraction. Record the SHA-256 of the verified extracted caddy.exe independently. The two hashes cover different files. For the tested build see [Caddy 2.11.9](https://github.com/caddyserver/caddy/releases/tag/v2.11.9). Review current advisories before choosing a build.
2. Obtain an existing, locally trusted server certificate chain in PEM form with **127.0.0.1 as an IP subject alternative name** and its matching unencrypted PEM private key. Keep the key outside this installation, on an encrypted local volume with restrictive NTFS permissions. Only the approved account should have access. Protect the certificate, proxy executable and parent directories against changes by other accounts. Do not send or paste key contents into the app.
3. Initialize using **Start.cmd** once. Stop the monitor and any scheduled startup. Run **Enable private HTTPS.cmd**. Enter the full local paths without placeholders or braces, followed by the independently recorded executable SHA-256. Type **AUTHORIZE LOCAL TLS** only after reviewing the inputs. This authorizes execution of the named proxy. The setup checks the chain, dates, IP identity and key through an in-memory handshake. It validates the [Caddy configuration](https://caddyserver.com/docs/command-line) and saves paths, file hashes and a certificate fingerprint in an account-protected profile.
4. Run **Check HTTPS.cmd** to repeat the checks without opening a site. Then use **Start.cmd**, open [the private HTTPS site](https://127.0.0.1:8443/) and run **Check server.cmd**. Confirm the browser trusts the intended certificate. Stop if it reports any warning. The browser and runtime can have different trust settings.
5. Track expiry and revocation independently. There is no automatic renewal, certificate acquisition, trust installation or OCSP stapling. Repeat explicit authorization for any proxy, certificate or key change. If a check fails, stop and investigate. To return deliberately to local HTTP, stop supervision and run **Disable private HTTPS.cmd**, then type **DISABLE HTTPS**. This removes the local profile and leaves the external files untouched.

The [proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy) uses loopback exclusively, [TLS 1.2 or 1.3](https://caddyserver.com/docs/caddyfile/directives/tls) and HTTP/1.1 or HTTP/2. Its [global options](https://caddyserver.com/docs/caddyfile/options) turn off administration and configuration persistence. A fresh random process secret reaches Caddy through standard input. The application requires this proof for every secure-mode request, including health checks. It validates the exact host and port, loopback peer and any supplied Origin. Forwarding headers are discarded or rejected. The server will not silently fall back to HTTP on a broken profile.

### What was exercised

An isolated Windows smoke test used the official portable Caddy 2.11.9 build and a temporary certificate on alternative loopback ports. Normal trust rejected the certificate. A test-only trust context exercised the proxy and a small Waitress application. Valid HTTPS and health succeeded. An incorrect host, wrong port, wrong origin and a direct backend request missing the proxy proof received 403. Injected forwarding headers were stripped. No system trust settings, firewall rules or deployed services changed. This test does not establish trust for an operator's certificate or validate a target server.

## Data and credentials

- Windows [DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata) protects account secrets and whole-state backups. Code running as that account may still decrypt them. Protect the Windows sign-in, clipboard, profile and recovery keys. Never share startup links, credential files or browser session material. Sign out after use.
- Treat all private files, database-only snapshots and logs as sensitive. Review [recovery instructions](DEPLOYMENT.md) before reverting anything. Older backups can revive retired credentials and pending actions. Protect any external certificate key separately.
- Package hashes detect changes relative to the supplied manifests. Pin trusted release digests externally. A privileged local writer can rewrite manifests or the forecast ledger. Retain authenticated ledger heads independently. A local receipt timestamp cannot establish actual event time.
- Preserve the application database's DELETE journal mode. Review the [SQLite WAL-reset advisory](https://www.sqlite.org/wal.html#the_wal_reset_bug) and retest the runtime before any change to WAL.
- Restrict outbound access. Verify provider rights, independence, consent, quotas and publication terms before using external sources. Treat source text, links, timestamps and identity claims as untrusted. Review [SSRF prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) when adding network adapters.

This release has no independent penetration test, complete supply-chain audit, code-signing attestation, public-service accreditation or live server acceptance. Continue using the loopback boundary.

## Release audit and disposition

| Control | Evidence | Residual risk |
|---|---|---|
| Session exposure | [Regression tests](SESSIONS.md) and a real Edge cookie inspection verified HttpOnly, strict same-site handling and no reusable session in JS web storage. Web calls check exact Origin and JSON type. | The owner auto-launch fragment has a single use and short lifetime. Other software under the same account can observe local data. |
| Account and privileges | Every API dispatch checks the active tier. Changing access, rotating or revoking a viewer invalidates old sessions. Unknown or expired credentials fail closed. | Private bearer keys and local access controls are insufficient for a public multi-tenant service. No public identity provider or MFA is included. |
| Transport and network input | Private HTTPS tested in isolation. Explicit source configuration, fixed routes, disabled redirects, checked public destinations and DNS pinning on scheduled fetch paths. | Verify source rights and any new host separately. The default local website uses loopback HTTP. External gateways and the operator trust store are untested. |
| Data and backup | Database-only copies use a temporary name, SQLite checks, chain verification and digest before publication. Full backups use DPAPI and an offline restore review. | A machine failure can take local copies and account keys with it. Rehearse independent recovery. |
| Availability | Four web threads, bounded requests, per-session and process limits, supervisor and rolling logs. | Correct throttling can also deny legitimate requests during a flood. No Internet perimeter or sustained capacity test. |
| Commercial operations | Subscription access is local and manual. No merchant keys or real-money interfaces. | Before any external use, complete contractual, privacy, retention, incident response, payment and independent security reviews. |

Review browser session changes using the [OWASP session guidance](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html). The bundle checks digests, without a publisher signature. Retain a separately authenticated release hash.
