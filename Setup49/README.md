# Private Windows installation · 20.30

This installer is for a separate, private Windows Server instance. It leaves the existing account, service and installation intact. It never configures a public endpoint, DNS, firewall exception, payment plan or third-party service. The Windows launcher has a detached publisher signature over its checksum manifest. It has no Windows Authenticode signature. Compare the SHA-256 with the verified publisher checklist before running it.

## Preparation

Use the signed release from the project publisher. The public setup includes code, the Windows runtime, the unmodified Caddy package with notices, and a signed application manifest. The installer uses only hash-matching immutable assets from the reviewed 20.23 installation or the separately delivered private CreaseGlobal-Assets30.zip. A clean machine needs that offline pack beside the executable. Keep the offline pack and any unsealed service data out of source control.

The fixed private location is Program Files / CreaseGlobal30 / CreasePrivate30. The service uses its own Windows virtual account, automatic startup and bounded restart recovery. The private HTTPS port is 9443. Backend 9765 and stream 9766 bind to loopback. Only the service SID, administrators and SYSTEM have access to the tree. The service has read access to the gateway folder and modify access to its own application and data. The administrator-only Recovery folder holds separate, verified SQLite snapshots when readable. The snapshots include sensitive data. Apply the applicable retention policy and do not upload them. Existing identities, passwords and service-protected settings are never imported as new credentials.

## Owner procedure

1. Run the verified setup as administrator. Choose **Install separately**. Verify the source inventory, snapshot and service results before proceeding. Existing installations are never overwritten. Review any failed installation before using its partial directory.
2. Choose **Private HTTPS**. Inspect and approve the new loopback leaf in the current Windows user's trust store. Do not continue through browser certificate warnings. The one-year private certificate is separate from public domain renewal. Monitor its expiry and plan certificate replacement before that date.
3. Use **Windows code** and **Open admin** on the server. Set a new private passphrase of at least 15 characters. The first one-use Windows code expires after 180 seconds. Keep the passphrase for sensitive changes. The initial trust lasts 30 days. Reopen admin and choose **Continue with this private browser**. For Windows-mode confirmations use the same signed setup for a fresh Windows code. Keep it on the server. An optional authenticator, if linked, requires its own protected recovery kit.
4. Security shows expiry and renewal or replacement for one trusted browser. Renewal requires an authenticated owner session, passphrase and fresh verification. Select 7, 30 or 90 days. Sign-out revokes browser trust. Changing browsers or losing browser storage requires reauthentication. The idle lock applies to a local authorized session and its absolute ceiling remains four hours. A trusted unlocked Windows browser can administer the service. Keep it private.
5. Verify the new version and manifest using **Check service**. Verify an actual service restart and an owner-approved browser restart. Verify public isolation and exercise revocation before handover. Inspect private/verified49.json for database counts, model hashes and the historical replay probe. Review credential, billing and rights gaps before collection. Maintain the prior app for rollback. Never merge application credentials or write two services into one profile.

## Training and rollback

Pair only after installing the same signed manifest on both hosts. Use the laptop Training Manager to generate the private key. Configure an approved private encrypted folder transport between the PC exchange and the server service's Exchange subdirectory. Never expose the full application or private directory. Enter the key only in the secure pairing form. Reviewed permissions on both sides are required for each channel. Check actual peer timestamps and both directions of delivery. Unsent rows can outlast the three-day queue until receipt or grant expiry.

Until acceptance, keep public access closed on the replacement. If the replacement fails, stop only its service and continue using the untouched original service. No registry or routing flip is implied. After a later cutover restore the prior Crease-only binding before resuming the previous service. An applied signed update supports the normal Software Updates rollback path. Snapshots and encrypted credentials are separate from the tested code rollback.

## Build and validation

Use the reviewed prepare44 and seal workflow from a verified base. Sign the manifest transition using the original publisher. Compile Install.cs and Snapshot.cs for .NET Framework x64 with the pins, app, proxy, proof and assets resources. Test staging without SCM changes using Rehearse.cs as a separate entry point. Publisher signing material and private bundles must stay on the original secured host.
