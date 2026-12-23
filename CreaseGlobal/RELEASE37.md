# Crease Global v20.37

Signed guest HTTPS repair from v20.36. Install from the protected Software Updates page. The previous version reported that its managed issuer could not build an upstream trust chain on a Windows service profile.

The public guest listener now specifies the [Let's Encrypt ACME directory](https://letsencrypt.org/docs/acme-protocol-updates/) and a dedicated [Caddy trust root](https://caddyserver.com/docs/caddyfile/directives/tls). The signed code carries the public [ISRG Root X1 certificate](https://letsencrypt.org/certificates/). Its SHA-256 fingerprint is 96bcec06264976f37460779acf28c5a7cfe8a3c0aae11a8ffcee05c0bddf08c6. The file in the private service directory is checked before use. A mismatched file or an explicitly disallowed root fails closed. The same public trust anchor is used for the guest site's internal HTTPS probe. Hostname and chain checks remain required. No machine trust store, browser, private admin, signing key, model, database schema or provider setting is changed.

Guest sites that allow the HTTP redirect can use either supported ACME challenge. HTTPS-only sites keep TLS-ALPN-01. Confirm the active mode and recent events in Domain & Hosting. Check unauthenticated viewing from a separate network and verify that private routes are denied. A healthy updater cannot certify public access. Use the existing rollback control if recovery is needed.

Renewal is managed by Caddy. Verify that the issuer still chains to the bundled root when planning a future trust rotation. If the authority changes its chains, ship a reviewed signed trust update before the change takes effect.
