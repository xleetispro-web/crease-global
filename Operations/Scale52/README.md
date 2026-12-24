# Optional public SSE fan-out

The signed v20.52 application runs on its own. This separate Node 24 reference gateway runs only when provisioned. It listens on loopback. It requires a dedicated, trusted, same-host TLS proxy that limits request rate, overwrites X-Crease-Peer with the real address, strips cookies and authorization headers, validates the browser Origin and forwards only the exact GET /guest/events?match=positive-integer route from the existing approved hostname. All private, paid, account, feed snapshot and admin requests must stay on their original authorized paths. Use a fixed, certificate-verified HTTPS public origin without paths. Never point the upstream back at the relay route. Use a split internal DNS route to the original public listener retaining the approved hostname, TLS SNI and public grant checks. Disable intermediary event buffering and caching. Use a CDN only for versioned static files after verifying asset rights. No streaming, entitlement or session caching at a CDN.

Run node edge.cjs with CREASE_PUBLIC_ORIGIN set to the approved origin and optionally CREASE_EDGE_PORT (9276) and CREASE_EDGE_LIMIT (5000). One shard shares a single stream per active authorized match, keeps only a current volatile packet, rejects arbitrary topics and drops stalled clients. Heartbeats, malformed packets, disconnect and expiry all rely on the standard origin protocol. Loss of the origin closes affected client streams. A new session re-fetches a current snapshot. There is no collector, provider secret, user account, model, license or training job here. Do not use the optional tier until redistribution scope, TLS, front proxy, aggregate connection limits, revocation timing and representative full-frame sizes have been verified. For many shards use a private subscription hub within authorized origin limits. Never bypass rate or per-IP safeguards.

## Local load harness

Run node load.cjs 100 then 1000 then 10000 then 100000 on a dedicated load host, checking memory, CPU, latency and errors between stages. Each command starts an in-memory loopback synthetic origin and one separate client generator and edge process per 5000 sockets. Each client follows one of two synthetic matches. Initial admission, snapshot, six 2-second delta rounds, client-side receipt timing and order checks are measured. Real Windows TCP, HTTP/1.1 and SSE framing. No origin model, remote TLS, proxy, mobile rendering or paid traffic. A stage aborts on connection errors, sustained high CPU or less than 6 GiB free. Do not run on the production server.

Observed on the development laptop for about 12 seconds per completed stage.

| Sockets | Messages | p50 / p95 / p99 ms | Shard RSS MiB | Client RSS MiB | Peak host CPU | Lost / reordered |
|---:|---:|---|---:|---:|---:|---:|
| 100 | 600 | 9 / 31 / 33 | 49 | 44 | 30% | 0 / 0 |
| 1,000 | 6,000 | 71 / 191 / 219 | 67 | 50 | 55% | 0 / 0 |
| 10,000 | 60,000 | 332 / 547 / 612 | 266 | 136 | 80% | 0 / 0 |
| 100,000 | Aborted on host CPU guard | Unknown | Unknown | Unknown | 100% | Unknown |

At 10k, measured edge payload was 16.5 MB across six bursts, with 4 local upstream subscriptions. Shard CPU averaged 0.58 cores excluding generators. This is a short delivery-only sample. At the same 275-byte delta and one event per 15 seconds, 100k continuously connected viewers would consume about 4.75 TB per 30 days before snapshots, HTTP, TLS, intro videos and retries. At a 2-second cadence the estimate is 35.64 TB. Monthly variable cost equals billable GB beyond the included transfer multiplied by the contracted price per GB plus gateway compute, load balancers and monitoring. Contract rates are unknown. No additional service was purchased.

Neither 100k monthly users nor daily users nor simultaneous users has been validated. A next test needs independent generator hosts, a load balancer, TLS and multiple isolated gateways, realistic payload distribution, entitlement expiry and soak testing. The optional tier is not installed or enabled by the signed update. Retain the origin fallback.
