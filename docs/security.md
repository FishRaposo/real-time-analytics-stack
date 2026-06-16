# Security — Real-Time Analytics Stack

Security posture, what is enforced today, and the planned hardening. This is a showcase project: the API is intentionally unauthenticated, but the boundaries below document the production path.

---

## 1. Input validation & PII hygiene (enforced)

- **Typed schema.** Every ingested event is validated by `EventPayload` (`schemas.py`): non-blank `event_name`/`user_id`, non-negative `timestamp`, bounded lengths. Invalid payloads are rejected with HTTP 422 before entering the pipeline.
- **PII blocklist.** Event `properties` containing reserved keys (`password`, `credit_card`, `ssn`, `card_number`) are rejected. This enforces the "no PII ingestion" rule at the edge.
- **Replay validation.** `POST /replay` re-validates each JSONL record and skips malformed/unsafe entries rather than trusting the log blindly.
- **Defensive parsing.** Corrupt JSONL lines are skipped, not fatal.

---

## 2. WebSocket security (planned)

- **CSWSH prevention.** WebSockets bypass the same-origin policy that protects REST routes. Production must validate the `Origin` header during the handshake against an allowlist. *(Not yet enforced — single-origin demo.)*
- **Handshake auth.** Dashboard connections should present a short-lived token (query param or header) authorized at connect time. *(Planned — Phase 4.)*
- **Log masking.** Handshake tokens must never be logged; the request-logging middleware logs method/path/status only, not query secrets.

---

## 3. Denial of service & limits (planned)

- **Ingress rate limiting.** `POST /events` is the high-throughput surface; production should cap requests per token (`shared_core.ratelimit`).
- **Connection limits per IP.** Bound concurrent WebSocket connections per source to prevent socket starvation.
- **Keep-alive culling.** uvicorn-level ping/pong timeouts to reap dead sockets (complements the in-app dead-socket pruning that already exists).
- **Bounded buffers.** The ring buffer is capped (`BUFFER_MAX_SIZE`, default 1000) and the alert history is capped, so memory cannot grow without bound from event volume.

---

## 4. Data handling

- **Least-surprise persistence.** Events persist to a relational `events` table (Postgres) and an append-only JSONL log. No event data is sent to third parties; there are no outbound API calls in the core path.
- **Secrets.** Database/Redis URLs and any API keys load from environment/`.env` via `shared_core.config`; `.env` is gitignored. No secrets are hardcoded.
- **Health endpoint.** `/health` reports dependency status only (online/offline), never connection strings or credentials.

---

## 5. Current limitations (explicit)

- **No authentication / authorization** on any route. Anyone who can reach the service can post events and read aggregates. This is acceptable for a local showcase, not for production — auth is the first Phase 4 item.
- **No TLS termination** in-process; expect a reverse proxy (nginx) to terminate TLS in any real deployment.
- **No tenant isolation**; all events share one namespace.
