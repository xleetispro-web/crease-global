# Crease Global

Private application source for the Windows installation. The CreaseGlobal directory tracks the reviewed source and tests. The baseline and current release are separate commits. This repository contains no live deployment credentials.

## Source and validation

- Compare the CreaseGlobal Git tree with the source tree of the reviewed local release. Versioned manifests, trained artifacts and the Windows runtime remain on the private host.
- The continuous Sportmonks reader and the independent paired research path have different permissions. A provider key does not confer model training, retention or commercial rights.
- Use the existing isolated test installation for automated tests and leave external requests disabled during replay. Install only an independently reviewed, digest-pinned package using the local backup and verification procedure.

## Branches

The main branch records the installed source. The staging branch starts at the same verified revision. Neither branch deploys directly to the server. Repository access alone does not confer application administration rights.

## Exclusions

Keep all credentials, configuration with customer or provider data, databases, replay material, model artifacts, operational logs, reports, encrypted secrets and backups outside Git. The ignore rules permit only the source types already reviewed here. Check content before adding any new files.
