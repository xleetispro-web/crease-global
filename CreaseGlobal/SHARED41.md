# Crease Global 20.41 · Sportradar account controls

The signed transition starts at 20.40. Existing credentials, account window, allocation timestamp, expiry, reservations and permission references stay in their original private locations. No model, profile or database is packaged. Keep the encrypted pre-update backup and use the signed reverse update to roll back.

## One owner entry

Use Admin → APIs → Sportradar → Automatic checks. The server accepts an owner-declared Cricket v2 allocation. Enter either usage for the period or the unused amount assigned to this installation. Use the latter when other clients consume the account. Keep an existing allocation by leaving Replace unchecked. Refresh only for a genuinely new reading, a key change or expiry. The estimate is reduced by this installation's attempts. It cannot see other clients. A local daily safety limit can only reduce use. No external account connection is required to save the form.

## Request accounting

The same protected ledger counts schedule, trial, diagnostic and paired reservations, including failures. Transactions serialize the count and reservation. Local limits, private scope, provider pacing, 429 cooldown, the narrower study limit where present, the spending guard and the automatic 10% live reserve remain applicable. Automatic schedule sampling needs capacity for a schedule and an optional timeline after that reserve. Unused capacity is not a target.

A saved account takes precedence over the old daily pilot pacing. A pre-allocation pilot keeps its five-minute freshness protection. Within a sampling cycle the worker reuses fresh checks and slows down after schedules without eligible matches. The status page reports the last receipt separately from the current estimate. The expiry is converted from epoch seconds for browser display.

Pausing automation retains the counter baseline. A rejected or throttled response can pause sampling without resetting allowance. An old browser session cannot replace a reading after more reservations have been recorded. Unknown event identity, missing credentials or permission, no coverage, untrusted event timing and no independent result each keep their separate restrictions. This update does not grant publishing, training or transfer rights.

## Verification

Run test_shared41, test_private27.Audit, test_radar19, test_radar22, test_providers and test_collector34 on a disposable profile. Check a synthetic small account with earlier pilot usage, two competing reads, pause and resume, failed attempts, expiry, credential change and the separate fixture approval. After install, use the receipt in APIs before requesting another test. The source migration requires no re-entry for an already saved valid account.
