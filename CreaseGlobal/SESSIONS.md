# Session controls and local regression tests

The v0.4 run passed **17 tests** in test_sessions04.py. Thirteen exercise application sessions and authorization. Four exercise independent forecast checks. They use in-memory WSGI requests, disposable user profiles and local replay data. No listener, network account, external service, real customer record or payment is involved.

## Access and expiry

| Operation | Standard | Research | Owner |
|---|---|---|---|
| Match search, completed scorecard, coverage and fixtures | Yes | Yes | Yes |
| Forecasts, scorecard, timeline and switching between open replays | Yes | Yes | Yes |
| Player or ground directory, profiles, research and settled metrics | No | Yes | Yes |
| Intelligence, engine details and source reviews | No | Yes | Yes |
| Virtual entries | No | Owner can disable | Yes |
| Open a replay, advance it or submit a source | No | No | Yes |
| Manage access, change settings, verify ledger or create backup | No | No | Yes |

The default viewer tier is Research. Set the intended tier in Admin before sharing a viewer key. A saved change of tier or expiry invalidates existing viewer sessions. Rotation replaces the key. Revocation retires the account. Suspension blocks data access until reinstatement. A date entered as active through remains inclusive in UTC. Expiry is checked on authenticated requests, including requests on a previously authorized session. Logout can still close an expired session.

A one-time browser launch credential is separate from the account key. Sessions expire after 30 minutes of inactivity or four hours from issuance. Signing out ends that session. Other sessions and the original account key remain available until separately invalidated. Browser cookies are HttpOnly, SameSite Strict and scoped to the root path. The optional HTTPS gateway uses the Secure flag and a host-scoped cookie name. The tests simulate the gateway boundary in memory. They do not establish a TLS connection or certify a deployed gateway.

## Backup checks

An owner can request a local database snapshot. The test recomputes SHA-256 on the file named by backupProof and independently checks SQLite integrity and the ledger chain. It verifies that viewer responses omit the proof and that a changed ledger cannot receive a successful proof. Keep the digest separately and verify it before trusting a snapshot. A database snapshot alone excludes other private files. Use the protected full-profile backup procedure for recovery of those files.

## Forecast checks

The tests exercise clock mismatch, invalid candidate counts, invalid probability mass, baseline and score failures, unsupported chase bounds, disagreement in future research and withdrawal of intervals with weak subgroup coverage. They also check regulation-result probabilities, rejection of first-innings intervals during a chase and exclusion of future match fields from a pre-toss preview. These checks test release logic. Predictive performance is measured separately in MATCH.md and HORIZONS.md.

## Repeat locally

From the release directory, run the command below in PowerShell.

    .\runtime\python.exe -B -m unittest -v test_sessions04

The scope is application behavior under controlled inputs. The suite does not evaluate live transport, concurrent user capacity, external identity services or a production installation.

