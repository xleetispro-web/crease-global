# Windows staging kit for 20.23

The application and its existing private installation stay on the signed 20.23 payload. This companion stages a new inference-only Windows directory. It performs no in-place upgrade and no public activation.

## Operator

Use the published executable from the verified release channel. Check its SHA-256 against the separately supplied fingerprint. The launcher itself has no Authenticode signature. It verifies the embedded application pin before invoking its protected Python runtime, then verifies the pinned publisher and the signed release checklist. Keep the two separate files `CreaseGlobal-Data.zip` and `pitch-profiles.sqlite` alongside the executable. Do not unzip the history file.

Double-click `CreaseGlobal-ServerSetup.exe` as the intended non-administrator service identity in an approved local Windows folder. It stages into `%LOCALAPPDATA%\CreaseGlobal-20.23-Server` with a restricted ACL and an inference-only role. Existing destinations stay intact. Use `--check` for read-only Windows diagnostics or `--rehearse` for a disposable staging and signature check. A successful rehearsal supplies no authorization to operate publicly.

For the target host follow HOSTING43.md from the installed package and use Deploy43.cmd. Configure only a separate IP and hostname. Keep existing certificates, sites and firewall rules unchanged. Where Windows denies scripts, use a hosting administrator's approved deployment channel. This kit changes no machine trust, enrollment, execution policy or firewall rules. It does not migrate DPAPI data, copy private databases or create accounts. Keep the earlier installation and its recovery material until the new service identity and remote recovery have been verified.

## Rebuild and test

On a clean Windows x64 build host with .NET Framework 4.8, run `Build.cmd "path to release directory"` against a verified release containing the application ZIP, both external data inputs, SHA256SUMS.txt and Windows-20.23-signature.json. The build refuses to replace a launcher. A newly compiled executable needs its own out-of-band fingerprint. Run `TestSetup.py` with the release directory as its only argument for rejection and valid staging cases.

From the extracted application directory, run its bundled Python with `-B` and the full path to the selected script.

- JournalCheck.py takes a numeric Sportmonks fixture ID. It checks the local publication and review seals, five base engine traces, positions and weights. It cannot establish provider independence, delivery time or accuracy. Keep the output private.
- EdgeTest.py takes the path to the pinned official Caddy 2.11.9 Windows AMD64 executable followed by a disposable PEM certificate and its matching disposable key. Include IP 127.0.0.1 and DNS crease.example.test in the SANs. Use disposable material only. The test trusts it in process and writes no Windows trust records. It validates the two-site configuration, then runs a disposable fixture with loopback-only bindings on 19443–19446 and a synthetic 24-stream limit. Test users, replay clocks and simulated subscriptions never qualify for live validation. Never use a production key for this test.
- Obtain the original [Caddy release](https://github.com/caddyserver/caddy/releases/tag/v2.11.9) and compare the archive with its published checksum before running. The harness pins the executable itself as well. For public hosting evaluate the approved, patched version on the actual target host.
