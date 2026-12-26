# Tomato Live

Backend implementation of the India AI Open “Tomato Live” brief. This project uses Peewee ORM with SQLite and runs locally with Python 3.11+. The HTTP API is the main deliverable; no frontend is required by the brief.

## Repository layout

| Folder | Contents |
|---|---|
| `tomato_live/` | Application entry point and packages for HTTP, configuration, storage, commerce, delivery and support |
| `migrations/` | Versioned SQL schema |
| `tests/` | HTTP integration tests |
| `tools/` | Moving-rider simulator |
| `postman/` | Importable Postman collections |
| `docs/` | Architecture and data model in [`ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| `reports/` | Evaluation reports and captured API verification logs |

## Setup and run

```sh
cd /path/to/AccioJob
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
# Replace JWT_SECRET with a private random value of at least 32 characters.
python3 server.py
```

The service listens on `0.0.0.0:3000`. It applies versioned SQLite migrations on startup and creates `tomato.db`. `GET /health` checks the DB connection. `GET /docs` and `/openapi.json` return the OpenAPI 3.0.3 JSON document.

For a local terminal session without a `.env` file, provide configuration in the environment:

```sh
JWT_SECRET='replace-with-a-private-random-value-at-least-32-chars' \
WEBHOOK_SECRET='whsec_aiopen_r2_test' \
EVAL_ACTORS_ENABLED=true \
python3 server.py
```

## Configuration

| Variable | Default | Description |
|---|---|---|
| `PORT` | `3000` | HTTP port |
| `DATABASE_PATH` | `tomato.db` | SQLite database path |
| `JWT_SECRET` | none | Required, minimum 32 chars; signs one-hour HS256 JWTs |
| `WEBHOOK_SECRET` | none | Required, minimum 16 characters for the webhook HMAC-SHA256 secret |
| `SUPPORT_AI_URL` | empty | Optional full OpenAI-compatible chat completions URL. When configured with `SUPPORT_AI_MODEL`, support makes a required `lookup_order` model tool call. |
| `SUPPORT_AI_API_KEY` | empty | Optional bearer credential for the configured support provider; keep it in a secret manager. |
| `SUPPORT_AI_MODEL` | empty | Model identifier for the configured support provider. |
| `EVAL_ACTORS_ENABLED` | `false` | Enables unauthenticated evaluation fixture creation. Enable only on the evaluator deployment. |
| `DISPATCH_RADIUS_KM` | `5` | Base rider search radius |
| `MAX_DISPATCH_RADIUS_KM` | `10` | Surge-mode maximum radius |
| `SURGE_BACKLOG_THRESHOLD` | `20` | READY unassigned orders that activate surge radius growth |
| `SURGE_ASSIGNMENT_ENABLED` | `true` | Expands radius under backlog while still choosing the nearest eligible rider |
| `BATCHING_ENABLED` | `true` | Offers up to two nearby READY orders together when rider capacity permits |
| `BATCH_DISTANCE_KM` | `1` | Maximum separation between batched delivery points |
| `BATCH_WINDOW_MS` | `250` | Brief dispatch collection window for nearby READY orders |
| `CORS_ORIGINS` | localhost ports 3000 and 8081 | Comma-separated browser origins |
| `TRACKING_RETENTION_DAYS` | `30` | Tracking event retention; stale rider points are removed after 60 seconds |

Use secret-manager values for deployment. The sample `.env.example` JWT value is a placeholder. The requested evaluation deployment webhook secret is `whsec_aiopen_r2_test`; use it only for that deployment. Set `EVAL_ACTORS_ENABLED=true` only on the dedicated evaluation deployment because the required test hook creates credential-bearing fixtures. `.env`, the default tomato.db and SQLite WAL/SHM sidecars are ignored by Git. The server does not log request bodies, authorization headers, precise location, or webhook payloads. Deploy behind an HTTPS reverse proxy.

Rider location limiting is per authenticated rider (60 pings/minute) plus a 6,000 requests/minute aggregate per-source-IP ceiling. This allows 100 riders behind one NAT to ping every five seconds while limiting a single rider that exceeds its allowance. Invalid or mismatched rider credentials remain under a per-IP fallback limit.

## Database and migrations

Migrations are versioned in `tomato_live/storage/database.py` (`MIGRATIONS`) and mirrored in [`migrations/`](migrations/). Startup records applied versions in `schema_migrations`; it also upgrades the first prototype schema in place without dropping rows. The migrations add dispatch/tracking indexes, RTree location lookup, state/relationship guards, and offer-batch metrics. Back up the SQLite file before upgrades. Verify an upgrade with `python3 -m unittest -v` (includes legacy-row and constraint checks).

## API walkthrough

Start the server, then create evaluation identities (the fixture route returns credentials only when explicitly enabled):

```sh
curl -s http://localhost:3000/api/eval/actors -H 'Content-Type: application/json' \
  -d '{"riders":2,"restaurants":1,"customers":1,"near":{"lat":12.9716,"lng":77.5946},"rider_capacity":2}'
```

Save a customer, restaurant, and rider `token` and ID from the response. A rider location is initialized near the requested `near` point; normal clients can send pings every five seconds:

```sh
curl -s http://localhost:3000/api/riders/RIDER_ID/location -H 'Authorization: Bearer RIDER_TOKEN' \
  -H 'Content-Type: application/json' -d '{"lat":12.9716,"lng":77.5946}'
```

The restaurant first adds menu entries using `POST /api/restaurants/RESTAURANT_ID/menu` with its own token and `{"name":"Masala dosa","unit_price":425}`. Customers can read active menu entries with `GET /api/restaurants/RESTAURANT_ID/menu`. Create an order with item IDs and quantities; the API snapshots item names and prices and computes the total server-side. A retry with the same `Idempotency-Key` and same body returns the original order; a changed body returns 409.

```sh
curl -s http://localhost:3000/api/orders -X POST -H 'Authorization: Bearer CUSTOMER_TOKEN' \
  -H 'Idempotency-Key: a-unique-request-key' -H 'Content-Type: application/json' \
  -d '{"restaurant_id":"RESTAURANT_ID","items":[{"item_id":"MENU_ITEM_ID","quantity":2}],"lat":12.9716,"lng":77.5946}'
```

The provider signs the exact raw webhook bytes as `HMAC-SHA256(secret, "<unix timestamp>.<raw body>")` and sends `X-Signature: t=<unix timestamp>,v1=<64 lowercase hex chars>`. Then the restaurant can advance `PLACED → ACCEPTED → READY`. READY dispatch runs asynchronously. Under brief batching rules, up to two nearby orders have separate offers with a shared batch ID and are assigned atomically when the rider accepts either offer. Surge increases the configured search radius as READY backlog grows while preferring untried riders and choosing the nearest within each priority group. A rider polls `GET /api/riders/RIDER_ID/offers` and accepts `POST /api/riders/RIDER_ID/offers/OFFER_ID/accept`. Once assigned, the restaurant advances to `PICKED_UP → DELIVERED`. The customer may cancel while status is PLACED or ACCEPTED.

Customers and assigned participants can read `GET /api/orders/ORDER_ID` or subscribe to `GET /api/orders/ORDER_ID/track` (SSE). SSE events have `id:` values and can resume with `Last-Event-ID`. Support uses `POST /api/support/ask` with `{"order_id":"...","question":"Why is it late?"}`. When the model URL and model name are configured, the model must call the scoped `lookup_order` tool and the server renders the answer directly from authorized order/payment/location facts. Status and ops delay category are calculated from stored records. If no provider is configured or a provider call fails validation, the API uses its deterministic grounded response. Missing/unauthorized orders return 404 before invoking a provider.

## Checks

```sh
python3 -m compileall -q server.py tomato_live tests tools
python3 -m unittest -v
```

The tests start the real HTTP service and cover sequential/concurrent idempotency, signed payment, role/ownership paths, state transitions, concurrent acceptance, rider capacity, timeout retry, cancellation, SSE ETA and resume, docs, legacy migration/constraints, stale rider presence, CORS, rate limiting, batch/surge behavior, and simulator smoke. There is no separate linter/build tool configured; Python compilation is the build/syntax check.

## Simulator

With a local API configured for evaluation and a fresh disposable database, run each scenario separately. Each run keeps 100 riders pinging every five seconds through the complete two-minute window even after order assignment finishes. Start one API in terminal 1, run its scenario from terminal 2, stop it, then use a new database and port for the second scenario:

```sh
# 200-order run, terminal 1
EVAL_ACTORS_ENABLED=true DATABASE_PATH=/tmp/tomato-200.db PORT=3001 python3 server.py
# 200-order run, terminal 2
python3 tools/simulator.py --url http://localhost:3001 --orders 200 --riders 100 --duration 120

# after stopping the first API, 300-order run, terminal 1
EVAL_ACTORS_ENABLED=true DATABASE_PATH=/tmp/tomato-300.db PORT=3002 python3 server.py
# 300-order run, terminal 2
python3 tools/simulator.py --url http://localhost:3002 --orders 300 --riders 100 --duration 120
```

It creates actors and orders, signs mock payment events, sends moving rider locations every five seconds, advances the restaurant workflow, accepts offers, completes deliveries, and reports submissions, assignment time, ping attempts/failures, duplicate assignments, and observed peak rider load/capacity violations. A small smoke run is included in the automated test suite. Latest recorded local measurements for each workload. The 200-order run predates the latest dispatch changes.

| Workload | Window | Submitted | Assigned | Unassigned | Assignment complete | Ping rounds / attempts | Ping failures | Double assignments | Capacity violations | Peak simulated load |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 200 orders / 100 riders | 120.01s | 200 | 200 | 0 | 19.31s | 23 / 2,300 | 0 | 0 | 0 | 2 |
| 300 orders / 100 riders | 120.00s | 300 | 300 | 0 | 10.70s | 23 / 2,300 | 0 | 0 | 0 | 2 |

The 200-order result is an earlier local run. The latest 300-order local and public runs are recorded in Feature status and the linked JSON evidence. Simulator results are not official evaluator results and do not establish 50,000 orders/day production performance.

## Deployment and limits

`Dockerfile` and `compose.yaml` prepare a non-root container with persistent SQLite volume and health check. With Docker available, configure secrets in `.env` and run `docker compose up --build`. The public API and repository were verified during the hosted simulator run. The exact brief unlock timestamp is not available here, so repository creation-time eligibility remains unverified. Container deployment was not part of the hosted simulator check.

The implementation uses SQLite WAL transactions, an in-database durable queue, an RTree spatial index, and one worker thread. A FIFO writer queue batches writes into durable commits while isolating each request with a savepoint. Stale rider points are removed after 60 seconds and tracking events after the configured retention interval. It remains a single-node demo architecture. Before a 50,000-orders/day production launch, move to managed PostgreSQL/PostGIS and a shared durable queue, run the full simulator on the target, add service monitoring and backups/restore drills, and define business/legal order retention. TLS must terminate at the deployment proxy. No live support-model provider is configured in this workspace; the optional OpenAI-compatible tool-call path is covered with a local mock provider. Live provider behavior requires provider URL/model configuration and credentials.

Dispatch tries fresh candidates first. A rider can receive a new offer 30 seconds after their previous offer expires. Location pings update the spatial index and tracking for assigned orders; the queue worker handles unassigned orders. Business changes and their SSE replay events commit in one transaction.

## Test logins

Set `EVAL_ACTORS_ENABLED=true` before starting the evaluator instance. Run the actor creation command in **API walkthrough**. Each customer, restaurant and rider receives an ID and a JWT. Use that role's token in `Authorization: Bearer <token>`. These are generated test logins with no shared username or password. The fixture does not issue admin credentials. The integration suite tests admin access using its isolated signing configuration.

## Required contract

| Method | Path |
|---|---|
| POST | `/api/orders` (requires `Idempotency-Key`) |
| POST | `/api/orders/:id/status` |
| POST | `/api/riders/:id/location` |
| POST | `/api/riders/:id/offers/:offerId/accept` |
| GET | `/api/orders/:id` |
| GET | `/api/orders/:id/track` (SSE) |
| POST | `/api/eval/actors` |
| GET | `/api/riders/:id/offers` |
| POST | `/api/payments/webhook` |
| POST | `/api/support/ask` |
| GET | `/docs` |

The evaluator-facing route names above and the required tool name `lookup_order` are preserved exactly.

Replace path parameters with actual IDs. The implemented model tool is `lookup_order` with argument `order_id`. The supplied brief specifies tool calls but does not prescribe a literal tool name.

## Feature status

M1–M6, dispatch race tests, moving-rider simulator, batching, surge and rate limiting passed local checks. M7 has a verified local lookup and a tool-call integration tested with a mock provider. The 17-test suite passes. The latest two-minute local run delivered all 300 orders in 6.60 seconds with 2,300 successful rider pings. The latest public Render run delivered all 300 orders in 69.39 seconds with 2,300 successful pings, zero duplicate assignments, and zero capacity violations. These are simulator checks, not an official evaluator result or a production-scale guarantee. See [public verification evidence](reports/hosted-51974735793.json), [local verification evidence](reports/local-fleet-optimized.json), [evaluation evidence](reports/PROJECT_EVALUATION.md), and [architecture](docs/ARCHITECTURE.md).

## AI usage log

| Use | Contribution | Verification |
|---|---|---|
| Development assistance | Codex reviewed the brief and code, edited dispatch retries, tracking persistence, support answers and validation, and added regression coverage. | Real HTTP audit, integration tests and a two-minute simulator run. |
| Runtime support | A configured model requests `lookup_order`. The server checks ownership and renders factual answers from the lookup result. Without provider configuration, the same lookup and rendering run locally. | Mock-provider tool call and denied-access tests. A hosted provider has not been verified. |
