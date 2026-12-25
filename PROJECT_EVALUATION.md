# Tomato Live evaluator report

## Current verification after fixes

Independent estimate **94/100 base**, previously 88. API/auth 10, state/idempotency 15, location 10, dispatch 20, tracking 14, payment 10, AI support 9, engineering 6. Remaining deductions reflect a straight-line ETA, unverified live model integration and missing public deployment evidence. Bonus features passed locally; the separate award is decided by the evaluator.

The final HTTP integration suite passed 17 tests in 18.659 seconds. The fresh endpoint audit logged 158 successful scenario checks, including expected error responses, in API_POSTFIX_CALLS.jsonl. With 100 moving riders, all 300 orders were assigned by 10.70 seconds. Submission took 6.67 seconds. Across 120 seconds there were zero unassigned orders, duplicate assignments, capacity violations or rejected valid pings (2,300 attempts).

The updated implementation retries previously offered riders after a cooldown, expedites nearby queued work when a rider returns online, and commits replay events with the associated data. Regression tests cover a sole returning candidate, late acceptance, failed event persistence, cancelled support, unknown location fields and JSON unsupported-method errors. Model tool results are rendered directly from authorized records.

Submission still requires a verified public repository URL, the brief unlock timestamp and a reachable deployed API with the evaluator configuration. The local Docker daemon was unavailable. For an external support-model check, configure SUPPORT_AI_URL, SUPPORT_AI_MODEL and the provider credential if required. Local tests use a mock provider.

## Historical evaluation before these fixes


## Source and scope

Rubric from the supplied AccioJob screenshot. Base points total 100 and the bonus is a separate 30-point opportunity. Scores below are independent estimates. Fresh local checks used the normal Python entry point, isolated SQLite records, evaluator fixtures, and HTTP. The earlier API_VERIFICATION_REPORT.md and its JSONL files provide the detailed historical endpoint matrix. No public URL or official evaluator output was supplied.

## Scoring rationale

| Area | Estimated points | Evidence and limitation |
|---|---:|---|
| API design and auth | 9/10 | Role and owner checks, JSON business errors, validated coordinates, fixtures and OpenAPI work. Some schemas forbid additional properties while handlers such as location read only named fields and ignore extras. |
| State and idempotency | 15/15 | Tests create concurrent requests with the same key, reject changed payloads and illegal transitions, require payment, check cancellation and complete delivery. |
| Location | 8/10 | Spatial RTree, freshness cutoff and distance ranking exist. Every ping selects all unassigned READY orders and separately enqueues each one. Write cost rises with both rider count and backlog. |
| Dispatch | See measured result below | Durable jobs run outside HTTP. Acceptance holds a SQLite write transaction, checks offer expiry, rider capacity and READY state, and conditionally writes the assignment. Late acceptance returns 409. The worker excludes every previously offered rider, so an order can wait indefinitely after exhausting its candidates. |
| Tracking and ETA | 13/15 | Real SSE, replay IDs and access checks. ETA uses straight-line distance at 25 km/h. Changes and tracking inserts commit separately, so a crash in between can leave a committed change absent from replay. |
| Payments | 10/10 | Signature and amount checked. Conflicting reuse receives 409. Identical signed redelivery receives 200 with duplicate=true and no second effect. This fulfills idempotency; if the evaluator literally requires non-2xx for identical replays, its expectation still needs confirmation. |
| AI support | 8/10 | Local fake provider exercises the authorized lookup and both support scenarios. Generated text is checked for known status words and selected coordinates, but an unsupported ETA or explanation can still pass. External model behavior unverified. |
| Engineering | 6/10 | Python compilation, integration tests, migration execution and Compose config passed. ResourceWarnings identify cleanup work. Docker daemon unavailable. No Git metadata here to verify public visibility or creation time, and no deployed API URL. |
| Bonus | Eligible locally, up to +30 | Tests exercise two-order batching, surge radius and throttling. Public bonus demonstration pending. The screenshot gives no per-feature allocation. |

## File review

| File | Evaluation |
|---|---|
| server.py | Dispatch at 222, location at 553, status at 570, acceptance at 596, webhook at 616, model validation near 690. Queue, API and gateway share a process. Prioritize the ping fan-out and atomic tracking fixes above. |
| simulator.py | Uses real fixture, order, payment, location and offer endpoints. The driver submits orders then polls offers, accepts and quickly delivers. Its duplicate counter observes accepted responses and it skips offers for IDs already assigned. Keep the separate competing-accept test and add DB invariant checks to each load run. |
| test_api.py | 14 integration tests passed in 18.863 seconds including race, migration, auth, idle rider, expiry, payment, model tool and bonus behavior. Close SQLite connections explicitly and close HTTP responses on every path to clear the warnings. |
| migrations/001_core.sql | Fresh baseline tables, foreign keys, idempotency and bounds. Executed successfully in memory. |
| migrations/002_dispatch_tracking.sql | Offer, queue, order, event and spatial indexes. Executed on baseline. |
| migrations/003_legacy_guards.sql | Legacy status conversion and integrity triggers. Executed after 002. Separate test preserves representative legacy rows through startup. |
| migrations/004_dispatch_metrics.sql | Batch index and timing table created successfully. |
| migrations/005_menu_pricing.sql | Price snapshots, item quantities and indexes created successfully. HTTP order test verified restaurant menu pricing. |
| Dockerfile | Non-root user, data volume path, Python entry point and health check defined. Image build and startup unverified. |
| compose.yaml | Persistent named volume, secrets from environment, health check. Compose configuration validated using the sample environment. |
| .env.example | Includes application, dispatch, evaluator and AI settings. Use fresh private credentials for the deployment. |
| .gitignore | Ignores .env and default tomato.db. Extend to other local *.db names before publication. |
| .dockerignore | Excludes local DBs, caches, Git metadata and .env from build context. |
| README.md | Setup, API examples, migrations and workload commands supplied. Add actual repository and deployment URLs after provisioning. |
| API_VERIFICATION_REPORT.md | Historical audit reports 148 passing HTTP checks across 17 operations. Its inventory text incorrectly lists /health among OpenAPI omissions; /health is in the current paths. |
| API_VERIFICATION_CALLS.jsonl | Historical sanitized manual HTTP evidence, including missing-menu 404 and stream events. |
| API_VERIFICATION_SUITE_CALLS.jsonl | Historical instrumented suite capture. The fresh suite result above is independent. |
| __pycache__/*.pyc | Generated interpreter caches for the three Python files. Compilation succeeded. |

## HTTP operations

The suite creates fixture actors, inserts a menu item and orders via POST, reads the same menu and orders via GET, signs mock payments, updates order status, posts rider coordinates, polls offers, accepts, tracks through SSE and calls support. DELETE /api/orders returned 501. PUT, PATCH and HEAD also returned 501; OPTIONS returned 204. The brief defines cancellation via a state transition and requires no deletion API. The 501s are expected. The prior JSONL matrix gives individual URLs, request bodies, IDs and responses.

## Reproduction

Run `python3 -m py_compile server.py test_api.py simulator.py`, `python3 -m unittest -v`, and `docker compose --env-file .env.example config --quiet`. For load testing start `python3 server.py` with a new DATABASE_PATH, PORT=39473, EVAL_ACTORS_ENABLED=true, private JWT_SECRET and test WEBHOOK_SECRET. In another terminal with matching webhook configuration run `python3 simulator.py --url http://localhost:39473 --orders 300 --riders 100 --duration 120`.

## Priority before submission

1. Verify a clean Docker build and start, persistent restart, public repository date and visibility, and deployed /health, /docs, evaluator actor and signed payment flow.
2. Replace per-ping global enqueue with targeted dispatch wakeups. Test with a long-lived unassigned backlog and measure ping and assignment latency. Define when previously timed-out riders become eligible again.
3. Write the tracking event in the same transaction as the state change. Verify replay across a service restart.
4. Render factual support answers from validated structured fields. Check unknown delay evidence and actual provider behavior. Align extra-field validation with OpenAPI and close test resources.

## Measured result and verdict

Dispatch earns an estimated 19/20. All 300 orders with 100 moving riders were assigned by 35.20 seconds. The workload ran 120.01 seconds, with 15.64 seconds submitting and 19.56 seconds completing assignment after submission. There were zero unassigned orders, zero observed duplicates, zero observed capacity violations and zero failures in 2,300 pings over 23 rounds. Peak observed rider load was two. A read-only query of the disposable database independently found 300 DELIVERED rows and zero orders with more than one accepted offer. One point is withheld for the exhausted-candidate recovery gap.

Estimated base score **88/100**. Local functional verdict: passes the measured workload and tested API scenarios. Submission verdict: pending public repository and deployed verification. The current local tests support bonus consideration up to 30 points; the official award depends on the live demonstration.

## Follow-up against the full brief

The 200-order / 100-moving-rider simulator passed separately. Over 120.01 seconds it submitted 200 orders in 4.95 seconds and assigned all by 19.31 seconds. Zero unassigned, duplicate assignments, capacity violations or valid ping failures across 2,300 pings. Peak measured load was two.

A new disposable HTTP scenario exposed an M7 classification defect. Cancelling a PLACED unpaid order returned 200. Asking why it was late returned 200 with status CANCELLED and delay_reason payment_pending. In server.py support_result, handle cancellation before the unpaid branch and add a regression test. The existing suite passes despite this gap.

The six required HTTP routes, OpenAPI JSON at /docs, fixture actor response shape, rider-scoped offer list and raw-body signed payment hook have local coverage. Order reads include id, status and total. Public fixture enablement, deployed signing configuration and repository creation after unlock still require external verification.
