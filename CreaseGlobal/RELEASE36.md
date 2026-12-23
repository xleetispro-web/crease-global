# Crease Global v20.36

This signed, code-only update applies to v20.35. Use Software Updates on the private admin page. Keep the original recovery material and the working installation.

When the owner enabled the guest HTTP redirect, Caddy uses HTTP-01 for certificate challenges on that same address. A guest site with only TCP 443 continues to use TLS-ALPN-01. This does not add listeners or firewall rules. Certificate state stays in the existing service profile. Public access still requires a verified address, a current launch approval and a trusted certificate. Data display grants remain separate.

Domain & Hosting shows recent certificate checks for the current guest binding. The broker stores up to eight timestamps and allowlisted codes from the current run, with a 24-hour display window. It discards raw log text. An authority response does not establish end-to-end availability. Verify an external HTTPS GET with hostname validation, the expected HTTP redirect when enabled, and denial of private routes. Check issuance limits and DNS when indicated. Avoid repeated restarts during authority backoff.

The update preserves the existing publisher pin, backup, startup verification and rollback checks. There are no model, schema, account, billing or data rights changes.
