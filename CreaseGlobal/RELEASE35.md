# v20.35 deployment correction

Use v20.35 directly from a verified v20.33 installation, including one that shows Rolled back after v20.34. A laptop already on v20.34 uses its own signed delta. Both must end at the same manifest. The Software Updates screen chooses by installed manifest. The v20.34 package is superseded.

The older supervisor fingerprints the private database schema after applying signed migrations. In v20.34 the first live scheduler run created pacing34 and removed34 later, changing that fingerprint during the confirmation window. A cold restart rehearsal with the scheduler reproduced rejection by the unmodified receiver. In v20.35 both settings use the approved cg_ext migration before the worker starts. Earlier table contents, if present, are read once and left intact. Neither the supervision window nor the schema check has been relaxed.

Retain all normal backup and owner confirmation steps. Confirm Healthy and the correct version after at least three supervisor checks. The provider, guest access, deployment and licensing details in RELEASE34.md and COLLECTION34.md still apply. Keep a writeable protected backup location. A service resume or successful API call does not confirm an upgrade.
