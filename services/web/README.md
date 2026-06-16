# Real-Time Analytics — Web Dashboard

A polished Next.js 14 (App Router) dashboard for the **Real-Time Analytics
Stack** FastAPI backend. It connects to the live event stream over
`WS /ws/live`, renders live-updating cards and charts, and provides views for
rolling aggregates, alert rules, historical queries, event emission, and replay.

> **Demo mode is built in.** Every view is fully explorable with **no backend
> running** — the app falls back to bundled mock data and a client-side event
> simulator, and shows a visible **Demo mode** indicator.

## Pages

| Route         | What it shows                                                                 |
| ------------- | ----------------------------------------------------------------------------- |
| `/`           | **Live dashboard** — WebSocket-driven cards (events, unique users, events/sec, error rate), live events-over-time + by-type charts, and a live event feed. |
| `/aggregates` | **Rolling aggregates** — 1m / 5m windows + all-time summary from `GET /query/aggregates`. |
| `/alerts`     | **Alerts** — rules, recent/active fired alerts (`GET /alerts`) and a create-rule form (`POST /alerts`). |
| `/query`      | **Historical query** — filter by event type / user / time range (`GET /query/events/{type}`), plus a **Replay** button (`POST /replay`). |
| `/emit`       | **Emit event** — author and send a single event (`POST /events`). |

## Endpoints consumed

- `GET /query/aggregates` — rolling 1m/5m windows + all-time summary
- `GET /query/recent` — recent events for the live feed
- `GET /query/events/{event_name}` — filtered historical query (`user_id`, `start`, `end`)
- `GET /alerts` / `POST /alerts` — list rules + fired alerts / create a rule
- `POST /events` — ingest a single event
- `POST /replay` — re-hydrate the buffer from the durable JSONL log
- `WS /ws/live` — live snapshot stream (events received, unique users, error rate, by-type, …)

## Getting started

```bash
cd services/web
npm install
npm run dev
# open http://localhost:3000
```

By default the app targets the backend at `http://localhost:8000`. With the
FastAPI service running (`make dev` / `uvicorn` at the repo root, on port 8000),
the dashboard is **live**. With nothing running, it drops into **demo mode**.

### Environment

Copy `.env.example` to `.env.local` and adjust as needed:

```bash
# Base URL of the FastAPI backend; the ws://…/ws/live URL is derived from it.
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## Demo mode (how it works)

The dashboard is **live-first** and degrades gracefully:

- **Live:** the WebSocket connects and HTTP fetches succeed → real data, no badge.
- **Backend unreachable** (connection refused / offline): a `fetch` rejection
  (or a WS that never opens) is treated as a `NetworkError`. The view swaps in
  **bundled mock data** and a **client-side simulator** that mints events on an
  interval, recomputes the rolling windows locally (a faithful port of the
  server's `aggregator.py`), and shows a **Demo mode** badge.
- **Real HTTP errors** (4xx/5xx) are **not masked** — they surface as explicit
  error states with the status code, so a genuinely broken backend is visible.
- **Writes** (create alert rule, emit event, replay) made while in demo mode
  succeed locally and show a **"demo — not persisted"** notice.

This means a reviewer can open every screen, watch the live feed tick, run a
query, create an alert, and replay — all with zero infrastructure.

## Testing

Component/unit tests (Vitest + Testing Library, **no backend required**):

```bash
npm run test          # vitest run
npm run test:watch
```

End-to-end smoke tests (Playwright, over the demo-mode UI):

```bash
npx playwright install   # first run only
npm run test:e2e
```

## Build & typecheck

```bash
npx tsc --noEmit      # typecheck
npm run build         # next build
```

## Docker

A `web` service is wired into the repo-root `docker-compose.yml`:

```bash
docker compose up web    # serves the dashboard on http://localhost:3000
```

The image targets the `dev` stage by default; `NEXT_PUBLIC_API_URL` points at
the `api` service inside the compose network.
