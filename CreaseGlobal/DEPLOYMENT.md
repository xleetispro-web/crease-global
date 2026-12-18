**16 December 2026 update** · [Live intelligence guide](LIVE_PHASE.md) and [current provider comparison](LIVE_PROVIDERS.md) take precedence for provider order, discovery, budget controls and study setup. [Rolling forecast tests](LIVE_FORECASTS.md) and [news measurements](NEWS_AI.md) are offline evidence only.

# Private deployment and recovery for 0.5

**0.5 conditions update** · Use the [conditions checklist](CONDITIONS_READINESS.md) before activating any condition input or candidate. The same-account [migration](SETUP.md) is optional. The research journal contains immutable source evidence, so permissions must cover retention, backups and derived use. The [paired clock policy](CONDITION_CLOCKS.md) is separate from score polling. The official estimator has no new weather or dew adjustment.

## Windows Server 2025 acceptance

Use a dedicated standard Windows account in a private desktop session. Choose local NTFS storage with restricted access, encrypted volumes and a trusted Windows clock. Keep loopback ports 8765 and 8443 inaccessible to other machines. Do not add port forwarding or inbound firewall rules. No Docker, public DNS or remote access is required.

1. Follow [SETUP.md](SETUP.md) in a fresh folder. Keep independent copies of the two release ZIPs and their verified digests. Package checksums detect content mismatches but cannot establish publisher identity on their own.
2. Run **Check files.cmd**, **Verify.cmd** and **Check server.cmd**. Record the OS build, server flag, logical CPU count, available memory, free disk and whether the account is elevated. Recheck during a typical workload. The target server has not been inspected. Desktop CPU and memory readings do not describe it.
3. Start the site, test owner and viewer boundaries, open historical matches from different formats and verify the prediction ledger. Run **Check server.cmd** again. A successful local response measures process liveness. Verify feed age, independent agreement, worker activity and prediction abstentions separately.
4. Stage multiple concurrent local replays before enabling any live adapter. Record peak working set, disk growth, delivery queue delay, worst request times and recovery time. Measure alongside normal backup and update windows. Keep large training jobs off the 8 GB inference machine. No capacity purchase is justified without measurements.
5. Perform the recovery rehearsal below. Before approving unattended use, test Windows sign-in and sign-out, reboot, expired credentials, network loss and a controlled child-process restart on the actual server.

## Startup and monitoring

**Start.cmd** applies a private-directory ACL for the current Windows account and runs the foreground monitor. Inspect explicit filesystem permissions if reusing a folder. **Recover.cmd** runs a monitored server without opening a browser after initialization. Stop either from its console using Ctrl+C.

The supervisor checks the local health route approximately every ten seconds, allows four consecutive misses, checks for an unexpected process exit and retries after 3, 6, 12, 24 and 48 seconds. A stable five-minute run resets the failure count on the next exit. Six rapid failures stop retries for inspection. Port collisions, invalid release hashes and unusable HTTPS settings halt startup. The monitor records status in private/monitor.json and rotates private/monitor.log. Review the heartbeat age because an old record does not prove the monitor is still running.

**Enable logon start.cmd** explicitly offers to register a task for this installation and Windows account. The generated [Task Scheduler definition](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/schtasks-create) uses the current user's interactive token and least privilege. It omits stored passwords and sets no execution time limit. Registration may be denied by machine policy. It starts at the next sign-in. **Disable logon start.cmd** checks the registered command and removes the matching task. Allow the running monitor to stop before moving the folder or performing maintenance.

This is an interactive sign-in task. A true pre-logon service would need separate service-account configuration and recovery testing for that identity. Windows [Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) bind the server and authorized proxy child to their respective parent process lifetimes. No scheduled task, service, server policy or firewall change was activated during development.

## Complete private-state recovery

**Backup complete.cmd** snapshots the ordinary files and directories under private, including credentials, active and historic databases, user records, downloaded updates, worker configuration, inbox, local evidence, logs and database backups present there. It does not copy the application, original data pack, certificate files held elsewhere, Windows task settings or external accounts. Hard links, junctions, other reparse points and unresolved SQLite journals stop the process. It recreates directory contents under a new restrictive ACL. It is not an NTFS image and does not preserve security descriptors, alternate streams or file timestamps.

1. Disable scheduled startup if active. Stop the foreground monitor, Telegram bot, collectors, database tools and all writers. Keep the original folder intact. Run **Backup complete.cmd** and type **BACKUP**.
2. Save the .cgb file from protected-backups in access-controlled offline storage. Keep its printed SHA-256 digest and ledger head **independently**. The backup verifies the encrypted records before reporting success. It cannot be decrypted after loss of the original Windows account's DPAPI keys. Preserve a separately tested Windows disaster-recovery plan.
3. For a rehearsal or actual restore, extract the **identical** release and data pack into another fresh folder under the same account on the same machine. Do not run Start.cmd first. The destination must have no private directory. Keep every existing installation stopped.
4. In the new copy run **Restore complete.cmd**. Enter the absolute path to the .cgb file, the independently retained SHA-256 digest and **RESTORE NEW**. The loader checks both release manifest pins and validates encrypted records, content digests, database integrity, owner identity and the ledger. It publishes a staged directory only after verification. A mismatched or already initialized destination is refused.
5. Compare the ledger with your separately retained record. Before resuming, review restored users, provider permissions, scheduled sources, inbox and pending notifications offline. Restoring an older copy may revive previously revoked credentials or outdated access permissions. Keep external writers and outbound traffic disabled until reconciliation. Run **Review restore.cmd** and type **REVIEWED** to clear the startup hold. Start the new copy privately, rotate stale access, recheck the ledger and confirm the correct snapshot date. Keep the original until acceptance is complete.

A local snapshot cannot provide independent proof of the latest state or protect against account loss. Test restores regularly. A backup from an older release cannot be used as a cross-version import.

## Database-only recovery

Admin database backups cover only crease.db. They are local SQLite copies protected by filesystem permissions. They omit the account's DPAPI files, external data and other settings. For a rollback, first retain a full protected snapshot. Stop all writers. **Restore.cmd** selects the newest database snapshot, accepts an independently retained SHA-256 if available and requires **RESTORE**. A blank digest performs a less reliable unpinned local restore. The tool verifies schema and ledger, retires viewer accounts, resets the owner token to this installation's key and suspends live records. It preserves a checked before-*.db copy before swapping the database. Treat both copies as sensitive. Keep conflicts on hold until provider state is reconciled. Historical positions must not be reported as new live forecasts.
