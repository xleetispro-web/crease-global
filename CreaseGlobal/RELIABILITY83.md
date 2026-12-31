# Profile refresh and live consistency

Use the built-in signed updater on **both** peers, starting from v20.82. The app checks the exact installed manifest on every exchange. Mixed-version packets stay on hold. Leave the original pairing, user credentials, production models and service account unchanged.

## Refresh

* Delivery receipts and profile publications have independent IDs. A control packet on the existing encrypted Roanuz exchange can carry a profile acknowledgement with no new match deliveries. A profile-only packet never creates a delivery, a raw-import acknowledgement or a training job.
* Laptop projection runs after processing, even on an already accepted ticket. Expiring outbox entries survive worker restarts. The server applies accepted profiles and receipts transactionally and rejects mismatched rosters, superseded sequences and expired records. A withdrawn mapping can remove a biography.
* For diagnosis compare the laptop outbox83 and last83 counters with the server applied83 and generation83 markers through the private service. The customer detail should expose the same edition83 as the selected published player profile. Verify the player ID and nonempty blocks, not just a connection heartbeat. Never share raw receipts.
* The underlying historical source, rights and leased licensed profiles remain separate. DRS-only omissions are explicitly recorded when reconciled career data are usable. Incomplete innings and ambiguous identities remain excluded.
* Current pairing uses the confirmed IDs for both roles. Reports are descriptive only. The reviewer binding covers the current revision, player evidence and conditions. Context does not change the production numerical weights.

## Verification and recovery

Run the profile, history, live roles, voting, stream, reviewer, account and hosting suites in an isolated installation. Verify scorecard and squad links from a customer browser after the paired acknowledgement. Record provider receipt, state write and browser render separately. Elapsed times across hosts require synchronized clocks.

Before updating use the normal private backup and signed restore procedure in RECOVERY40.md. Restore with collectors and messaging disabled, the original Windows identity or an authorized recovery method and the matching software manifest. Confirm the account and historical model probe before resuming collection. Do not copy live databases into the relay or distribute them with releases. A local restore rehearsal cannot certify an off-host restore. An isolated subscriber replay cannot certify the public gateway.
