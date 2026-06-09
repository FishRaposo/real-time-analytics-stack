# Security Boundaries & Rules - Real-Time Analytics Stack

This document defines the security parameters, connection rules, and threat mitigation models for the Real-Time Analytics Stack.

---

## 1. WebSocket Security (CSWSH Prevention)

- **Cross-Site WebSocket Hijacking (CSWSH)**: Attackers can exploit WebSockets because they bypass normal Same-Origin Policies (SOP) enforced on REST routes. The server must check the `Origin` header during the HTTP handshake request and verify it matches the approved domain.
- **Token Authentication Handshake**: Dashboard connections must supply an authentication token (such as a JWT or short-lived token) as a query parameter or header during the initial WebSocket handshake to authorize connection access.

---

## 2. Denial of Service (DoS) & Connection Limits

- **Connection Limits per IP**: Protect against socket starvation attacks by restricting the maximum number of concurrent WebSocket connections allowed from a single IP address.
- **Active Keep-Alive & Dead Connection Cull**: Enforce Uvicorn-level WebSocket ping/pong timeouts. If a client fails to reply to ping frames within 60 seconds, the socket must be torn down.
- **Ingress Rate Limiting**: The high-throughput `POST /events` route must be limited by rate-limiting filters (e.g. limit to 100 requests/sec per client token) to prevent queue starvation on the API.

---

## 3. Data Privacy & Log Sanitization

- **No PII Ingestion**: Event payloads must exclude sensitive personal fields (like passwords, credit cards, or physical addresses). Telemetry schemas should enforce simple identifiers (e.g. hashed user IDs) and event types.
- **Log Masking**: System logs must not capture token values passed during WebSocket handshakes.
