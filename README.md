# Crease Global

Windows application source and tests for Crease Global. See the [PC training guide](Operations/README.md) for the local manager, three-day relay, scheduled worker, validation and recovery. The [signed Windows update](https://github.com/xleetispro-web/crease-global/releases/tag/v20.29) is versioned separately from these operations tools.

## Source and validation

The private-browser change on main is pending a signed release. It is absent from v20.29. Never overlay a source checkout on an installed service.

With a compatible signed build, use the Security panel on the server's private HTTPS origin. The owner must already have approved local password-only sign-in. Authorizing one browser requires a current owner session, password, fresh factor and explicit consent. Only a personal Windows browser profile should be trusted. Anyone who can use that unlocked profile can open the panel. The optional one-click login uses a non-exportable Ed25519 browser key and one-use server challenges. Trust expires after seven days. Signing out as owner, revoking the browser, changing the password or restoring mandatory local verification ends trust. Sensitive operations retain their usual reauthentication. A locked-out owner still needs the existing Windows or owner recovery process.

- Compare the CreaseGlobal Git tree with the source tree of the reviewed local release. Versioned manifests, trained artifacts and the Windows runtime remain on the private host.
- The continuous Sportmonks reader and the independent paired research path have different permissions. A provider key does not confer model training, retention or commercial rights.
- Use the existing isolated test installation for automated tests and leave external requests disabled during replay. Install only an independently reviewed, digest-pinned package using the local backup and verification procedure.

## Branches

The main branch records the reviewed source. A signed release identifies its own exact commit and supported installation manifests. A push does not deploy the server or grant application administration rights.

## Exclusions

Keep all credentials, customer and provider configuration, databases, replay material, model artifacts, operational logs, confidential reports, encrypted secrets and backups out of this public source repository. Check content before adding new files.
