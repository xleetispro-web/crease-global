# Crease Global

[Obsidian Gold review candidate](OBSIDIAN_QA.md) · [Android QA build](ANDROID_QA.md). This branch requires isolated validation and a separate publisher release.

Windows application source and tests for Crease Global. See the [PC training guide](Operations/README.md) for the local manager, three-day relay, scheduled worker, validation and recovery. The [signed Windows update](https://github.com/xleetispro-web/crease-global/releases/tag/v20.53) is versioned separately from these operations tools.

[v20.53 changes and operating limits](CreaseGlobal/CANDIDATE53.md) · [Matchup Intelligence](CreaseGlobal/MATCHUP53.md) · [Stadium weather](CreaseGlobal/STADIUM53.md)

## Source and validation

The private-browser change starts in v20.30. It is absent from v20.29. See the [Windows staging and setup guide](Setup49/README.md). Never overlay a source checkout on an installed service.

On an existing installation, browser enrollment requires a current owner session, local password-only permission, password and fresh verification. A separate fresh profile has its own one-time Windows onboarding. Only trust a private browser. Anyone using that unlocked profile can open the panel. One-click login uses a non-exportable Ed25519 browser key, single-use challenges and 7, 30 or 90 days of trust. Sign-out, password changes and revocation end browser trust. Sensitive operations retain their own verification. This feature cannot recover the old account.

- Compare the CreaseGlobal Git tree with the source tree of the reviewed local release. Versioned manifests, trained artifacts and the Windows runtime remain on the private host.
- The continuous Sportmonks reader and the independent paired research path have different permissions. A provider key does not confer model training, retention or commercial rights.
- Use the existing isolated test installation for automated tests and leave external requests disabled during replay. Install only an independently reviewed, digest-pinned package using the local backup and verification procedure.

## Branches

The main branch records the reviewed source. A signed release identifies its own exact commit and supported installation manifests. A push does not deploy the server or grant application administration rights.

## Exclusions

Keep all credentials, customer and provider configuration, databases, replay material, model artifacts, operational logs, confidential reports, encrypted secrets and backups out of this public source repository. Check content before adding new files.
