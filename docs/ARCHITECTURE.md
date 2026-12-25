# Tomato Live architecture

One Python process serves HTTP and runs a dispatch worker thread. Peewee models in `tomato_live/storage/models.py` map application queries onto the existing schema. Versioned SQL migrations retain SQLite-specific triggers and the RTree virtual table. SQLite persists orders, dispatch work and tracking events across process restarts.

```mermaid
flowchart LR
    Customer -->|create, read, support| API
    Restaurant -->|status| API
    Rider -->|location, offers, accept| API
    PaymentProvider -->|signed webhook| API
    API -->|state and replay events| DB[(SQLite WAL)]
    API -->|READY transaction| Jobs[(jobs in SQLite)]
    Jobs -->|leased job| Worker
    Worker -->|nearest eligible rider offer| DB
    DB -->|ordered events| SSE
    SSE -->|status, location, ETA| Customer
    API -->|question and tool definition| Model
    Model -->|lookup_order request| API
```

## Source layout

| Module in `tomato_live/` | Responsibility |
|---|---|
| `app.py`, `core/config.py`, `core/signals.py` | Process startup, environment configuration, worker wakeup and shutdown |
| `api/http.py`, `core/auth.py`, `api/openapi.py` | HTTP routing, request and response handling, JWTs and the published contract |
| `commerce/orders.py`, `commerce/menu.py`, `commerce/payments.py`, `api/fixtures.py` | Order lifecycle, menu pricing, signed payments and evaluator identities |
| `delivery/dispatch.py`, `delivery/riders.py`, `delivery/geo.py` | Queue processing, proximity search, rider presence and transactional offer acceptance |
| `storage/events.py`, `delivery/tracking.py`, `assistance/support.py` | Transactional event writes, SSE replay and authorized support lookup |
| `storage/database.py` | SQLite connections, versioned schema and legacy upgrades |

The repository-root `server.py` starts the application. The simulator and integration tests exercise the public HTTP contract.

## Data model

| Tables | Relationships and purpose |
|---|---|
| actors, orders | Each order has one customer, one restaurant and at most one assigned rider. Rider records track active load and capacity. |
| menu_items, order_items | A restaurant owns its menu. An order item snapshots price, name and quantity at purchase. |
| idem, payments | A customer and idempotency key identify a creation request. A provider event ID identifies a payment notification. |
| locations, location_index | The latest point and timestamp belong to one rider. An RTree narrows the rider search before exact distance ranking. |
| jobs, offers, dispatch_metrics | A leased job drives dispatch for an order. Offers identify the rider, expiration and optional batch. Metrics record offer and acceptance times. |
| tracking_events, schema_migrations | Events have ordered IDs for SSE replay. Migration versions record the database upgrade history. |

## Decisions and trade-offs

- Marking an order READY also queues it in the same transaction. The worker creates offers asynchronously. Acceptance checks expiry, assignment and rider capacity under a SQLite write transaction. A batch of two orders commits together.
- Rider presence expires after 60 seconds. An offer expires after 30 seconds. Dispatch prefers untried riders and can offer again to a previously tried rider after a further 30 seconds. A late accept still refers to the expired offer ID.
- Routine pings update rider presence and tracking. A first ping or a ping after 60 seconds offline also expedites nearby queued orders.
- SQLite WAL and the spatial index keep a single-city demo easy to run. SQLite serializes writers, and the worker runs on one host. Higher sustained load requires measuring write contention and dispatch lag on the target infrastructure.
- Business changes and SSE events commit together. A client can resume using Last-Event-ID within the event retention period. ETA uses straight-line distance and an assumed speed, so it cannot account for road geometry or live traffic.
- Support checks order access before contacting the optional model. The tool reads the authorized order and the server renders its status, known delay category and latest location. This limits answers to facts the service can verify.
