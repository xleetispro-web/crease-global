# Crease Global release reader — review branch

The running baseline is v20.23. Its owner page accepts a previously staged folder. This branch adds GitHub release discovery, download and approval. The first upgrade still requires the installed signed package receiver. Check the original publisher independently before any deployment.

## Publisher procedure

The original Windows signature verifies against the exact Git blob for Release/SHA256SUMS.txt. Git autocrlf can change the bytes in a checkout. The trust anchor is accac75eae436d08fa2fbb16f8e9fa29a06588966b2203895b799ae0f682d80a. WindowsSetup/Build.cmd embeds an existing signature. RECOVERY40.md identifies a trusted Windows staging host without naming the machine. The repository does not establish that the generic delta packer uses the Windows publisher. Its pack option can generate another identity when its key is missing. Do not invoke that fallback.

1. Review the diff, scan for secrets and verify matching main and staging trees. Update version44.py for each release. Use the clean verified previous Windows runtime on the staging host. From its application directory run `runtime\python.exe -B PATH_TO_REVIEWED_PREPARE44.py prepare REPO REVIEWED_TREE NEW_FOLDER`. The output is an unsigned delta and a sibling .request. Review the manifest and source hashes.
2. On the original authorized publisher host, independently recompute the request with releasepack40.proof using the reviewed tree, installed manifest hash and new manifest hash. Only if the original signing workflow authorizes this domain, sign those exact bytes with Ed25519. The public proof JSON needs tree, base, target, key (public hex) and sig (signature hex). Keep the signing identity on its original host.
3. Run `runtime\python.exe -B PATH_TO_REVIEWED_PREPARE44.py seal NEW_FOLDER PROOF_JSON` against the same base. Rehearse receive, apply, health, restoration and rollback on isolated Windows staging. After review, publish CreaseGlobal-update.zip and SHA256SUMS-update.txt against the reviewed commit using a separate release publisher. Include changelog, supported base and original data licensing. Full setup binaries require the original Windows build and signing channel.
4. For the first update use releasepack40.py receive with the independently verified tree and publisher fingerprint, then approve through Software Updates. Following releases use the dedicated repository reader. Daily checks and a single scheduled installation are optional. A schedule expires five minutes after the selected time. Review failed or stale staging folders manually.
5. The supervisor stops and restarts the application process, keeps the service alive, verifies a private backup, applies only additive extension tables and recovers prior code on failed startup. Immutable models and history stay in place. Keep independent verified copies of these assets. Never distribute private state, credentials or signing material.

## Verification limits

The original signed checklist, GitHub App access and negative package tests can be verified without a new publisher signature. A successful signed v20.24 installation and full end-to-end UI rehearsal require the authorized signer.
