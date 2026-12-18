# Optional GNews headlines

GNews is off by default. Saving a credential or fixture makes no request. After approval, a running online worker can start fetching automatically, including before any manual check. Use a daily limit of zero to keep scheduled feeds paused throughout setup.

## Before activation

Use an active prepaid GNews Essential subscription only when it allows this use without incremental charges. The [provider’s pricing](https://gnews.io/pricing) listed Essential at €49.99 per month on monthly billing with real-time results and 1,000 daily requests when checked on 15 December 2026. Confirm current account limits, prices and renewal dates directly with the provider. A free account or trial does not meet this setup requirement.

Review [GNews terms](https://gnews.io/legal/terms-of-service) and the applicable publisher permissions. Approve only if you can send the selected search phrases to GNews, retain the headlines and attribution links, display them to your intended audience and keep any necessary local copies and backups. Limit the audience accordingly. The application relies on your confirmation and cannot verify a plan, invoice, publisher rights or other clients’ usage. It has no purchase, signup or cancellation function.

## Configure one innings at a time

1. Sign in as owner under the Windows account that runs Crease Global. Save the GNews API key through the private credential form. Never paste it into a rights reference, search term or URL.
2. Choose a current live innings. Enter its exact `live-…` ID and the two team names from that match as the first two search phrases in either order. For a fixture named *New Zealand vs India*, use `New Zealand` and `India`. Add up to three optional phrases such as the stadium or competition. Each must be 2–60 characters and distinct. The finished search, including operators, quotes and the automatic word *cricket*, must fit 200 characters.
3. Supply a nonsecret document reference for your permission and a future expiry including its time zone. Confirm prepaid access, the intended use and no overage. Approve each fixture separately. The same ID updates an approval. There can be up to 16 approved innings on this account. A new innings, changed match identity or a replacement key requires fresh approval.
4. Set a daily request limit that leaves enough capacity for higher priority sources. Run the private application online with the worker enabled. A manual GNews check can use one real request under the same permissions, schedule and limits as background retrieval.
5. Review the fixture’s evidence and the worker counts. A local **Ready** state indicates saved permissions. **Checked** can also mean the worker had nothing due. An attempt consumes a slot even if the connection or response fails. Zero inserted headlines can reflect missing exact phrases, duplicates or rejected links. **Blocked** calls for reviewing the key, rights, remaining daily allowance and connectivity. No live delivery check was performed during development.

## Scope and limits

The worker accepts a fresh live record up to 90 seconds old that matches the approved identity. It checks the queue once per minute, selects the least recently attempted eligible fixture, and allows one search per fixture every 30 minutes. An installation-wide 55-second minimum separates attempts. The scheduler retains this history across restarts. An additional 800-request UTC-day ceiling applies to GNews alongside the shared daily budget. A check cannot bypass either. Reserve quota separately for other users of the same account.

Only the fixed [GNews Search endpoint](https://docs.gnews.io/endpoints/search-endpoint) receives the request. The key uses [header authentication](https://docs.gnews.io/authentication). The search contains the approved phrases and *cricket*, all quoted and joined with AND. It requests English titles from the previous 48 hours, newest first, capped at ten. The provider may return additional fields, including abbreviated article content. Those fields stay out of storage. The worker never opens publisher pages.

A matching title can still refer to another match. Abbreviations and headlines that omit *cricket* may be missed. An explicit publication time with a time zone and an HTTPS article link without query parameters or a fragment are required. Accepted titles, links, publication and receipt times, duplicate detection data and a fixed “Unverified headline via GNews” label enter the evidence database. No claim or stance is generated. This connector does not alter a forecast or train the model.

## Pause, replacement and retention

Turn GNews off to remove approvals. Remove the key in the credential form if it is no longer needed, and revoke it with the provider when appropriate. Saving the same key again also requires reapproval because the protected key file changes. Both `providers/gnews.dpapi` and `gnews-access.dpapi` use Windows current-account protection. Scheduled access stops in offline mode and while a restore review is pending.

A revoked approval stops further searches. An in-flight request may already have reached the provider. The worker checks access again after receipt and before storing each result. Previous evidence can still be displayed for up to 48 hours from publication. Its storage, including backups, can last longer. Approve use only when those retention terms are allowed. Arrange any required removal from private data and backups separately.

## Offline verification

From the application folder, run `runtime\python.exe -B -m unittest -v test_activation_gnews`. The tests use disposable Windows-protected credentials, synthetic responses and a local test database. No GNews account is contacted.
