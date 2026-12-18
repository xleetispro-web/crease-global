# Windows deployment hold for v20.23

Reviewed source at `eb4495d44c67075894910dc265b4063320c363b7`. Deployment remains pending. The GitHub release list and Actions artifact list were empty at review. Source excludes the signed runtime and production data.

## Reproducible checks

Run [Test-Launcher.cmd](Test-Launcher.cmd) beside [Deploy-from-GitHub.cmd](Deploy-from-GitHub.cmd) in a trusted directory. On Windows Server 2025 the launcher returned 1 for missing inputs, 1 for a deliberately invalid installer and 2 for an existing destination. The test isolates the cache and disables GitHub CLI discovery. These checks cover refusal paths only. No successful install, restore, HTTPS or load result has been established.

## One-click staging and acceptance

1. Preserve the source installation and independently verified recovery copies. Use the same dedicated standard Windows identity for staging, DPAPI setup and service operation. Put the original CreaseGlobal-ServerSetup.exe, CreaseGlobal-Data.zip and pitch-profiles.sqlite beside the launcher. Keep them out of source control. Verify the trusted release fingerprints. Leave the ZIP intact.
2. Run `Deploy-from-GitHub.cmd --check` to validate all three pins. If it fails, inspect the per-user CreaseRelease-v20.23 cache before retrying. The launcher reuses cached files. Never bypass a failed check. Follow [Windows staging](WindowsSetup/README.md) for rehearsal and publisher verification.
3. Double-click **Deploy-from-GitHub.cmd** for fresh staging. Use **Deploy43.cmd** option 1 in the staged installation for the report. Protected setup remains separate. Compare history counts and coverage, pitch records, champion identities, hashes and offline predictions against the trusted source. Use [encrypted recovery](RECOVERY40.md) for later state. Retain the prior installation for rollback.
4. Follow [hosting](HOSTING43.md). Keep admin private. Verify service restart, restricted credentials, isolated customer HTTPS, certificate renewal and firewall isolation. Validate customer and owner access boundaries, prediction ledger and sustained CPU, memory and latency under representative load. Keep registration, beta and payments disabled pending validation. Preserve the ₹9,000 monthly ceiling.
5. The staging kit defaults to inference only. Require a supported role, explicit data rights and measured resource headroom before starting any existing authorized research workers. No training runs during deployment.

## Pending upgrade — Dynamic Context-Aware Engine Gating

Track adaptive engine weights by match format and match phase. Evaluate batting behaviour, player matchups, pitch, weather and dew using only information available at prediction time. Consider automatic weight learning with time-ordered validation against frozen champions, versioned weights and rollback to the last approved set. No implementation, weight changes or training in this deployment.
