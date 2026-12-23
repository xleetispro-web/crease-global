# Update 20.28

The update keeps the owner's sign-in settings. When the owner is signed in at the private server console, **Sign-in protection** offers a choice when removing the authenticator. Check **Use only my owner password** before confirming removal to keep local password login after a restart. The original password, a fresh second factor and explicit confirmation are required. A saved recovery code can be used once. If one was used to sign in, use a different one to confirm the change. An owner signed into the original Windows service profile can also use the installed Owner security recovery option. The updater never prompts for a password.

Removing the authenticator revokes the previous codes and restores the idle lock. Remote sign-in, access keys and resets still require a Windows code. Public launch preflight requires an enrolled authenticator with recovery codes. To retain enrollment, use **Allow password-only sign-in on this PC** instead. Linking a new authenticator requires a code at local sign-in again.

For an existing supervised Windows installation only. Never switch Windows identities or service folders to work around a protected profile. Launch the published helper under the Windows identity already running Crease. Use the Windows Run as different user dialog when the desktop account differs. The file must be readable by that account. No password goes into the utility.

The launcher looks for one automatic, running, directory-bound Crease service in that profile. It checks the known base manifests and verifies the files before starting the installed runtime. Unknown bases, modified files, wrong owner binding, a stale supervisor, a pending update or a signature failure block the upgrade. Only the existing supervisor applies a request. It verifies the encrypted private backup and restarts the Crease child. No Windows service command, credentials, firewall, DNS or unrelated application changes are made. The original directory name is retained. Verify the service parent, manifest, runtime, configured data paths and rollback under Software Updates. Use Rollback there to request the previous verified code. For a failed start the supervisor recovers the previous files and keeps private history.

The helper is a Windows launcher with embedded Ed25519-signed deltas. Windows Authenticode is separate. Follow RELEASE44.md on the same tree for 20.26, 20.23 under the direct subdirectory and 20.27 under prior. Run Build.ps1 with that output directory. Verify the embedded packages, signatures, mounted health, backup restore and rollback paths on staging. Publish checksums and detached publisher proof. No publisher material belongs in a checkout.

## Owner controls

Use Live Matches & Results to start, pause, stop or schedule the approved workers. All-day is represented by equal UTC hours. Provider approval, budget, trial expiry and study authorization still apply. Live capture records an index for 30 days and never derives a ball from aggregates. Three additional recovery attempts can be scheduled per incomplete recent result. New records preserve publication, receipt and reconciliation times. Only approved distinct clock sources and a matching pre-event publication can enter independent scoring. Missing historical timestamps remain unavailable. Old single-source evidence receives no retroactive credit.

Use API Providers for connection limits and Budget & Usage for monthly policy, rates and invoices. The ledger shows tracked estimates and excludes unknown external charges. A local pause cannot change a subscription. Software Updates checks public GitHub first and authenticates private releases only with an existing reader. Release notes may map an exact base to an asset. Signatures, package identity and installed files remain mandatory.

Under Security, local pairing requires the owner password, a Windows code and a new authenticator response. Store the recovery list offline before enabling. The idle lock and second factor settings are independent. Local password-only sign-in never opens public admin access. Use the existing Windows recovery tools in the original profile if access is lost.

AI & Learning shows historical execution and source-specific evidence. A voter running is distinct from a positive selected weight. Sixth Sense is evaluated as a historical challenger only with a verified local artifact. No production weights or study grants change.

## Earlier launcher revision 2 for v20.27

Use CreaseGlobal-Repair-20.27-r2.exe if the verified in-app update route is unavailable and you already have access to the original service account. The initial helper could display an error behind its waiting window. Revision 2 shows the result and a Close button inside the same window. A wrong Windows identity stops before installation. Repeated launches are refused while another helper is open. There is no password input in this program.

This is a launcher-only revision. Both application packages, receiver, target and trust anchor remain identical. The detached Ed25519 proof covers SHA256SUMS-Repair-20.27-r2.txt as exact bytes. This does not add Windows Authenticode. The FormChecks.cs harness tests the final executable's form with controlled success, account rejection and failure results, without starting an update or reading personal data.
