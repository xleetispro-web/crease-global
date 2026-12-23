# Crease Global

Windows application source and tests for Crease Global. See the [PC training guide](Operations/README.md) for the local manager, three-day relay, scheduled worker, validation and recovery. The [signed Windows update](https://github.com/xleetispro-web/crease-global/releases/tag/v20.29) is versioned separately from these operations tools.

## Source and validation

- Compare the CreaseGlobal Git tree with the source tree of the reviewed local release. Versioned manifests, trained artifacts and the Windows runtime remain on the private host.
- The continuous Sportmonks reader and the independent paired research path have different permissions. A provider key does not confer model training, retention or commercial rights.
- Use the existing isolated test installation for automated tests and leave external requests disabled during replay. Install only an independently reviewed, digest-pinned package using the local backup and verification procedure.

## Branches

The main branch records the reviewed source. A signed release identifies its own exact commit and supported installation manifests. A push does not deploy the server or grant application administration rights.

## Exclusions

Keep all credentials, customer and provider configuration, databases, replay material, model artifacts, operational logs, confidential reports, encrypted secrets and backups out of this public source repository. Check content before adding new files.
