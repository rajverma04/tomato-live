# Tomato Live API Verification Report

**Coverage summary (2026-12-21):** 17 implemented method/path operations discovered from the server and brief; 17 called through real HTTP; 17 operations passed all sampled contract assertions; 0 operations had a contract failure; 0 operations were uncalled. In addition, 4 unsupported methods were explicitly called and returned 501. The full manual matrix contains 148 calls (148 PASS, 0 FAIL). The instrumented suite capture contains 489 calls.

**Suite:** `python3 -m unittest -v` — 14 tests passed in 18.848s (exit 0). The suite was run with loopback permission for its disposable fake provider and API server.

**Environment:** server launched using `python3 server.py`, isolated `DATABASE_PATH=/private/tmp/tomato-full-live-audit.sqlite`, ephemeral loopback port 39211, evaluator fixture flag enabled, random process-only JWT/webhook secrets, and disposable fixture data. Process and database were cleaned up by the harness. No production database was opened or changed. Authentication credentials and webhook signatures are redacted in both logs.

**High-volume simulation:** no standalone 200-order or 300-order simulator was run in this verification task. The automated suite’s simulator smoke HTTP calls are included in the suite capture; they are not a substitute for those high-volume runs. No simulator request/response JSONL for 200/300 orders exists from this run.

## Endpoint inventory and result

| Method + path | Evidence / scenarios | Result | Notes |
|---|---|---|---|
| `GET /health` | healthy JSON response; 1 call(s) | PASS | 200 status codes observed |
| `GET /docs` | OpenAPI JSON served at docs alias; 1 call(s) | PASS | 200 status codes observed |
| `GET /openapi.json` | OpenAPI JSON served; 1 call(s) | PASS | 200 status codes observed |
| `OPTIONS /api/orders` | CORS preflight allowed and denied origins; 2 call(s) | PASS | 204 status codes observed |
| `POST /api/eval/actors` | exact evaluator fixture request/response and invalid counts; 3 call(s) | PASS | 201; 400 status codes observed |
| `POST /api/payments/webhook` | bad signature, wrong amount, success, idempotent replay; 9 call(s) | PASS | 200; 400; 401 status codes observed |
| `POST /api/orders` | validation, missing key, create, retry, payload mismatch, ownership reads; 13 call(s) | PASS | 200; 201; 400; 401; 403; 409 status codes observed |
| `POST /api/support/ask` | auth, live where/late answers, missing/unauthorized order; 6 call(s) | PASS | 200; 400; 401; 404 status codes observed |
| `POST /api/restaurants/{id}/menu` | restaurant owner create, role and missing-restaurant checks; 4 call(s) | PASS | 201; 400; 403; 404 status codes observed |
| `GET /api/restaurants/{id}/menu` | authenticated menu read; existing and missing restaurant behavior; 3 call(s) | PASS | Existing restaurant returned 200; unknown restaurant returned documented JSON 404. |
| `GET /api/orders/{id}` | owner/admin read, denied owner, not found, final delivery read; 6 call(s) | PASS | 200; 404 status codes observed |
| `GET /api/orders/{id}/track` | SSE event stream, Last-Event-ID replay, other-customer denial; 3 call(s) | PASS | 200; 404 status codes observed |
| `POST /api/riders/{id}/location` | auth/role/coordinate validation and accepted ping; 5 call(s) | PASS | 200; 400; 401; 403 status codes observed |
| `POST /api/orders/{id}/status` | payment gate, restaurant role, legal/illegal transitions, status workflow; 26 call(s) | PASS | 200; 403; 404; 409 status codes observed |
| `POST /api/orders/{id}/cancel` | owner cancellation, repeated/late and unauthorized cancellation; 3 call(s) | PASS | 200; 404; 409 status codes observed |
| `GET /api/riders/{id}/offers` | rider-scoped offers, timeout/reassignment and offline behavior; 45 call(s) | PASS | 200 status codes observed |
| `POST /api/riders/{id}/offers/{offerId}/accept` | wrong role/subject, wrong rider, valid accept, timeout, parallel, capacity; 11 call(s) | PASS | 200; 403; 409 status codes observed |
| `PUT /api/orders/{id}` (unsupported probe) | Explicit unsupported-method probe; 1 call | PASS (expected 501) | Not a registered business endpoint; response is base-handler HTML, not the API JSON error shape. |
| `PATCH /api/orders/{id}` (unsupported probe) | Explicit unsupported-method probe; 1 call | PASS (expected 501) | Not a registered business endpoint; response is base-handler HTML, not the API JSON error shape. |
| `DELETE /api/orders/{id}` (unsupported probe) | Explicit unsupported-method probe; 1 call | PASS (expected 501) | Not a registered business endpoint; response is base-handler HTML, not the API JSON error shape. |
| `HEAD /api/orders/{id}` (unsupported probe) | Explicit unsupported-method probe; 1 call | PASS (expected 501) | Not a registered business endpoint; response is base-handler HTML, not the API JSON error shape. |

### Inventory reconciliation

The brief-required business routes are present: order create/read/status/cancel/track, rider location/offers/accept, payment webhook, support, evaluator actors, and restaurant menu. Meta routes `/health`, `/docs`, and `/openapi.json` also work. OpenAPI lists business endpoints but omits `/health`, `/docs`, `/openapi.json`, and OPTIONS. OPTIONS is implemented as a wildcard preflight handler and was tested for allowed and blocked origins. `GET /api/restaurants/{id}/menu` returns 404 for an unknown restaurant and 200 for a known restaurant, matching OpenAPI. Unknown route probes return JSON 404. Unsupported PUT/PATCH/DELETE/HEAD returned 501 HTML.

## Workflow trace

- Actor fixture: **L006** exact evaluator request and response (201). Actor IDs from that response are reused by subsequent requests.
- Order creation and retry: **L020** creates order `640d6928-af6c-472a-822e-748b886488d9`; **L021** replays the same idempotency key and returns the same order (200). Payload mismatch is separately asserted in the nearby order-create calls.
- Payment gate and webhook: **L027** proves ACCEPTED is rejected before payment (409); **L034** forged signature is rejected (401); **L035** valid signed webhook succeeds (200); **L036** replay has no duplicate effect (200); **L033** wrong amount is rejected (400).
- Status and dispatch: **L037–L038** move the order through accepted/readiness; rider-specific offers are read at **L039–L048**; eligible rider accepts at **L052**. Unauthorized, wrong-subject, wrong-rider and nonexistent-offer cases are **L049–L053**. Rider ping is **L057**.
- Tracking: SSE was opened before changes at **L032**. The captured response contains event IDs 1–9 for PLACED, PAID, ACCEPTED, READY, offer, assignment, location/ETA, PICKED_UP, and DELIVERED; replay from `Last-Event-ID` is **L072** and yielded IDs 2–9. Another customer’s subscription is denied at **L073** (404). Actual timestamped raw event data is in the call record.
- Delivery and final read: **L069–L070** advance PICKED_UP and DELIVERED; **L071** reads final state.
- Cancellation: separate disposable order calls cover owner cancellation, repeat/invalid cancellation, and another customer denial (see `cancel` scenarios in the log).
- Timeout/reassignment: separate order `2e6a69f1-10d7-4f26-b0df-e113ef92b083`; **L111** rejects the timed-out rider after reassignment (409), **L112** accepts as the next rider (200), then **L113–L114** complete delivery. The harness waited the real offer timeout before these calls.
- Parallel acceptance, rider capacity, and offline presence are separate disposable scenarios documented in their numbered log entries. Capacity/offline setup used only the disposable SQLite database; resulting API responses and follow-up checks are logged.

## Verification commands and outcomes

```sh
python3 -m py_compile server.py test_api.py simulator.py
python3 -m unittest -v
```

The compile command passed in final verification. The latest instrumented test command passed all 14 tests (18.848 seconds, exit 0). Python emitted non-fatal ResourceWarning messages for unclosed SQLite connections and a socket in the test/capture fixture. The live server was launched with the normal `python3 server.py` entry point and accessed over `http://127.0.0.1:39211` using a temporary harness. Reproduce the full matrix by invoking the same local audit harness used for this run (it was kept in `/private/tmp/tomato_full_live_audit.py`); it creates and cleans its own disposable database and binds loopback.

## Numbered request/response log

Each block below is a complete sanitized JSON record from the captured call: scenario, actor role, IDs, full URL/query, request headers and exact body, actual status, response headers/body, assertion/result, timestamps, and any recorded state notes. The SSE record includes captured stream events. For request bodies absent from a call, the record says `none`; empty server bodies are represented explicitly. Suite calls are renumbered `SUITE-0001...` because the capture hook’s per-process IDs repeat.

### Manual live HTTP calls

#### L001 — public health check

```json
{
  "call_id": "L001",
  "scenario": "public health check",
  "actor_role": "none",
  "entities": {},
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/health",
    "headers": {},
    "body": "none"
  },
  "expected": 200,
  "assertion": "public health check",
  "started_at": "2026-12-21T14:00:39.450962+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "15"
  },
  "response_body": {
    "status": "ok"
  },
  "finished_at": "2026-12-21T14:00:39.452976+00:00",
  "result": "PASS"
}
```

#### L002 — OpenAPI docs route

```json
{
  "call_id": "L002",
  "scenario": "OpenAPI docs route",
  "actor_role": "none",
  "entities": {},
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/docs",
    "headers": {},
    "body": "none"
  },
  "expected": 200,
  "assertion": "OpenAPI docs route",
  "started_at": "2026-12-21T14:00:39.452996+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "15502"
  },
  "response_body": {
    "openapi": "3.0.3",
    "info": {
      "title": "Tomato Live API",
      "version": "1.2.0"
    },
    "components": {
      "securitySchemes": {
        "bearerAuth": {
          "type": "http",
          "scheme": "bearer",
          "bearerFormat": "JWT"
        }
      },
      "schemas": {
        "Order": {
          "type": "object",
          "required": [
            "id",
            "status",
            "total",
            "items"
          ],
          "properties": {
            "id": {
              "type": "string"
            },
            "customer": {
              "type": "string"
            },
            "restaurant": {
              "type": "string"
            },
            "rider": {
              "type": "string",
              "nullable": true
            },
            "status": {
              "type": "string",
              "enum": [
                "PLACED",
                "ACCEPTED",
                "READY",
                "PICKED_UP",
                "DELIVERED",
                "CANCELLED"
              ]
            },
            "total": {
              "type": "integer",
              "minimum": 0
            },
            "payment": {
              "type": "string",
              "enum": [
                "PENDING",
                "PAID"
              ]
            },
            "lat": {
              "type": "number",
              "minimum": -90,
              "maximum": 90
            },
            "lng": {
              "type": "number",
              "minimum": -180,
              "maximum": 180
            },
            "items": {
              "type": "array",
              "items": {
                "$ref": "#/components/schemas/OrderItem"
              }
            }
          }
        },
        "OrderItem": {
          "type": "object",
          "required": [
            "item_id",
            "name",
            "unit_price",
            "quantity"
          ],
          "properties": {
            "item_id": {
              "type": "string"
            },
            "name": {
              "type": "string"
            },
            "unit_price": {
              "type": "integer",
              "minimum": 1
            },
            "quantity": {
              "type": "integer",
              "minimum": 1,
              "maximum": 20
            }
          }
        },
        "MenuItemCreate": {
          "type": "object",
          "required": [
            "name",
            "unit_price"
          ],
          "additionalProperties": false,
          "properties": {
            "name": {
              "type": "string",
              "minLength": 1,
              "maxLength": 120
            },
            "unit_price": {
              "type": "integer",
              "minimum": 1,
              "maximum": 100000000
            }
          }
        },
        "MenuResponse": {
          "type": "object",
          "required": [
            "items"
          ],
          "properties": {
            "items": {
              "type": "array",
              "items": {
                "type": "object",
                "required": [
                  "id",
                  "name",
                  "unit_price"
                ],
                "properties": {
                  "id": {
                    "type": "string"
                  },
                  "name": {
                    "type": "string"
                  },
                  "unit_price": {
                    "type": "integer"
                  }
                }
              }
            }
          }
        },
        "OrderCreate": {
          "type": "object",
          "required": [
            "restaurant_id",
            "lat",
            "lng"
          ],
          "additionalProperties": false,
          "properties": {
            "restaurant_id": {
              "type": "string",
              "minLength": 1
            },
            "items": {
              "type": "array",
              "minItems": 1,
              "maxItems": 30,
              "items": {
                "type": "object",
                "required": [
                  "item_id",
                  "quantity"
                ],
                "properties": {
                  "item_id": {
                    "type": "string"
                  },
                  "quantity": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 20
                  }
                }
              }
            },
            "total": {
              "type": "integer",
              "description": "Optional consistency check; the server computes the total from menu prices. Total-only creation is enabled only on the evaluator fixture deployment."
            },
            "lat": {
              "type": "number",
              "minimum": -90,
              "maximum": 90
            },
            "lng": {
              "type": "number",
              "minimum": -180,
              "maximum": 180
            }
          }
        },
        "StatusUpdate": {
          "type": "object",
          "required": [
            "status"
          ],
          "additionalProperties": false,
          "properties": {
            "status": {
              "type": "string",
              "enum": [
                "ACCEPTED",
                "READY",
                "PICKED_UP",
                "DELIVERED"
              ]
            }
          }
        },
        "LocationUpdate": {
          "type": "object",
          "required": [
            "lat",
            "lng"
          ],
          "additionalProperties": false,
          "properties": {
            "lat": {
              "type": "number",
              "minimum": -90,
              "maximum": 90
            },
            "lng": {
              "type": "number",
              "minimum": -180,
              "maximum": 180
            }
          }
        },
        "EvalActorsRequest": {
          "type": "object",
          "required": [
            "riders",
            "restaurants",
            "customers"
          ],
          "description": "The brief-shaped request supplies near and rider_capacity. For compatibility, the handler defaults near to {lat: 0, lng: 0} and rider_capacity to 2 when omitted.",
          "properties": {
            "riders": {
              "type": "integer",
              "minimum": 0,
              "maximum": 300
            },
            "restaurants": {
              "type": "integer",
              "minimum": 0,
              "maximum": 300
            },
            "customers": {
              "type": "integer",
              "minimum": 0,
              "maximum": 300
            },
            "near": {
              "type": "object",
              "required": [
                "lat",
                "lng"
              ],
              "default": {
                "lat": 0,
                "lng": 0
              },
              "properties": {
                "lat": {
                  "type": "number"
                },
                "lng": {
                  "type": "number"
                }
              }
            },
            "rider_capacity": {
              "type": "integer",
              "minimum": 1,
              "maximum": 20,
              "default": 2
            }
          }
        },
        "Actor": {
          "type": "object",
          "required": [
            "id",
            "token"
          ],
          "properties": {
            "id": {
              "type": "string"
            },
            "token": "<REDACTED>",
            "capacity": {
              "type": "integer"
            }
          }
        },
        "EvalActorsResponse": {
          "type": "object",
          "required": [
            "riders",
            "restaurants",
            "customers"
          ],
          "properties": {
            "riders": {
              "type": "array",
              "items": {
                "$ref": "#/components/schemas/Actor"
              }
            },
            "restaurants": {
              "type": "array",
              "items": {
                "$ref": "#/components/schemas/Actor"
              }
            },
            "customers": {
              "type": "array",
              "items": {
                "$ref": "#/components/schemas/Actor"
              }
            }
          }
        },
        "OffersResponse": {
          "type": "object",
          "required": [
            "offers"
          ],
          "properties": {
            "offers": {
              "type": "array",
              "items": {
                "type": "object",
                "required": [
                  "offer_id",
                  "order_id"
                ],
                "properties": {
                  "offer_id": {
                    "type": "string"
                  },
                  "order_id": {
                    "type": "string"
                  }
                }
              }
            }
          }
        },
        "SupportRequest": {
          "type": "object",
          "required": [
            "order_id",
            "question"
          ],
          "properties": {
            "order_id": {
              "type": "string"
            },
            "question": {
              "type": "string",
              "minLength": 1,
              "maxLength": 1000
            }
          }
        },
        "SupportResponse": {
          "type": "object",
          "required": [
            "answer",
            "status",
            "delay_reason",
            "rider_location"
          ],
          "properties": {
            "answer": {
              "type": "string"
            },
            "status": {
              "type": "string"
            },
            "delay_reason": {
              "type": "string"
            },
            "rider_location": {
              "type": "object",
              "nullable": true,
              "properties": {
                "lat": {
                  "type": "number"
                },
                "lng": {
                  "type": "number"
                },
                "updated_at": {
                  "type": "number"
                }
              }
            }
          }
        },
        "AssignmentResponse": {
          "type": "object",
          "required": [
            "order_id",
            "order_ids",
            "status"
          ],
          "properties": {
            "order_id": {
              "type": "string"
            },
            "order_ids": {
              "type": "array",
              "maxItems": 2,
              "items": {
                "type": "string"
              }
            },
            "status": {
              "type": "string"
            }
          }
        },
        "LocationResponse": {
          "type": "object",
          "required": [
            "accepted",
            "received_at"
          ],
          "properties": {
            "accepted": {
              "type": "boolean"
            },
            "received_at": {
              "type": "number"
            }
          }
        },
        "PaymentEvent": {
          "type": "object",
          "required": [
            "id",
            "type",
            "data"
          ],
          "properties": {
            "id": {
              "type": "string"
            },
            "type": {
              "type": "string",
              "enum": [
                "payment.succeeded"
              ]
            },
            "data": {
              "type": "object",
              "required": [
                "order_id",
                "amount"
              ],
              "properties": {
                "order_id": {
                  "type": "string"
                },
                "amount": {
                  "type": "integer",
                  "minimum": 0
                }
              }
            }
          }
        },
        "Error": {
          "type": "object",
          "required": [
            "error",
            "message"
          ],
          "properties": {
            "error": {
              "type": "string"
            },
            "message": {
              "type": "string"
            }
          }
        }
      }
    },
    "paths": {
      "/health": {
        "get": {
          "responses": {
            "200": {
              "description": "Ready"
            },
            "503": {
              "description": "Database unavailable",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer"
          ],
          "parameters": [
            {
              "in": "header",
              "name": "Idempotency-Key",
              "required": true,
              "schema": {
                "type": "string",
                "minLength": 1,
                "maxLength": 200
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/OrderCreate"
                }
              }
            }
          },
          "responses": {
            "201": {
              "description": "Created",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "200": {
              "description": "Idempotent replay",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid request",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Key reused with different payload",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/restaurants/{id}/menu": {
        "get": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "authenticated"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Available menu items",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/MenuResponse"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Restaurant not found",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        },
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "restaurant owner"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/MenuItemCreate"
                }
              }
            }
          },
          "responses": {
            "201": {
              "description": "Menu item created"
            },
            "400": {
              "description": "Invalid item",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Not restaurant owner",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Restaurant not found",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders/{id}": {
        "get": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer owner",
            "restaurant owner",
            "assigned rider",
            "admin"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Order",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found or not authorized",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders/{id}/status": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "restaurant owner"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/StatusUpdate"
                }
              }
            }
          },
          "responses": {
            "200": {
              "description": "Updated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid request",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Forbidden",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Illegal transition, payment incomplete, rider missing, or concurrent update",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders/{id}/cancel": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer owner"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Cancelled",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Forbidden",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Cannot cancel at this state",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders/{id}/track": {
        "get": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer owner",
            "restaurant owner",
            "assigned rider",
            "admin"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            },
            {
              "in": "header",
              "name": "Last-Event-ID",
              "required": false,
              "schema": {
                "type": "integer",
                "minimum": 0
              }
            }
          ],
          "responses": {
            "200": {
              "description": "SSE. Each event has an id and JSON data. Send Last-Event-ID to resume.",
              "content": {
                "text/event-stream": {
                  "schema": {
                    "type": "string"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found or not authorized",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/riders/{id}/location": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "rider matching path id"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/LocationUpdate"
                }
              }
            }
          },
          "responses": {
            "200": {
              "description": "Location accepted",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/LocationResponse"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid coordinates",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Wrong rider",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "429": {
              "description": "Rate limited",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/riders/{id}/offers": {
        "get": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "rider matching path id"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Offers",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/OffersResponse"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Wrong rider",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/riders/{id}/offers/{offerId}/accept": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "offered rider matching path id"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            },
            {
              "in": "path",
              "name": "offerId",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Accepted one order or a two-order batch",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/AssignmentResponse"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Wrong rider",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Offer expired, claimed, or capacity reached",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/payments/webhook": {
        "post": {
          "parameters": [
            {
              "in": "header",
              "name": "X-Signature",
              "required": true,
              "description": "t=<unix seconds>,v1=<hex HMAC-SHA256(secret, timestamp + \".\" + raw body)>",
              "schema": {
                "type": "string"
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/PaymentEvent"
                }
              }
            }
          },
          "responses": {
            "200": {
              "description": "Accepted or duplicate event"
            },
            "400": {
              "description": "Invalid event or amount mismatch",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Invalid or stale signature",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Event ID reuse",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/eval/actors": {
        "post": {
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/EvalActorsRequest"
                }
              }
            }
          },
          "responses": {
            "201": {
              "description": "Actor fixture",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/EvalActorsResponse"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid fixture",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Disabled outside evaluation",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/support/ask": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer owner",
            "admin"
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/SupportRequest"
                }
              }
            }
          },
          "responses": {
            "200": {
              "description": "Grounded support answer",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/SupportResponse"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid request",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found or not authorized",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      }
    }
  },
  "finished_at": "2026-12-21T14:00:39.454536+00:00",
  "result": "PASS"
}
```

#### L003 — OpenAPI JSON alias

```json
{
  "call_id": "L003",
  "scenario": "OpenAPI JSON alias",
  "actor_role": "none",
  "entities": {},
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/openapi.json",
    "headers": {},
    "body": "none"
  },
  "expected": 200,
  "assertion": "OpenAPI JSON alias",
  "started_at": "2026-12-21T14:00:39.454551+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "15502"
  },
  "response_body": {
    "openapi": "3.0.3",
    "info": {
      "title": "Tomato Live API",
      "version": "1.2.0"
    },
    "components": {
      "securitySchemes": {
        "bearerAuth": {
          "type": "http",
          "scheme": "bearer",
          "bearerFormat": "JWT"
        }
      },
      "schemas": {
        "Order": {
          "type": "object",
          "required": [
            "id",
            "status",
            "total",
            "items"
          ],
          "properties": {
            "id": {
              "type": "string"
            },
            "customer": {
              "type": "string"
            },
            "restaurant": {
              "type": "string"
            },
            "rider": {
              "type": "string",
              "nullable": true
            },
            "status": {
              "type": "string",
              "enum": [
                "PLACED",
                "ACCEPTED",
                "READY",
                "PICKED_UP",
                "DELIVERED",
                "CANCELLED"
              ]
            },
            "total": {
              "type": "integer",
              "minimum": 0
            },
            "payment": {
              "type": "string",
              "enum": [
                "PENDING",
                "PAID"
              ]
            },
            "lat": {
              "type": "number",
              "minimum": -90,
              "maximum": 90
            },
            "lng": {
              "type": "number",
              "minimum": -180,
              "maximum": 180
            },
            "items": {
              "type": "array",
              "items": {
                "$ref": "#/components/schemas/OrderItem"
              }
            }
          }
        },
        "OrderItem": {
          "type": "object",
          "required": [
            "item_id",
            "name",
            "unit_price",
            "quantity"
          ],
          "properties": {
            "item_id": {
              "type": "string"
            },
            "name": {
              "type": "string"
            },
            "unit_price": {
              "type": "integer",
              "minimum": 1
            },
            "quantity": {
              "type": "integer",
              "minimum": 1,
              "maximum": 20
            }
          }
        },
        "MenuItemCreate": {
          "type": "object",
          "required": [
            "name",
            "unit_price"
          ],
          "additionalProperties": false,
          "properties": {
            "name": {
              "type": "string",
              "minLength": 1,
              "maxLength": 120
            },
            "unit_price": {
              "type": "integer",
              "minimum": 1,
              "maximum": 100000000
            }
          }
        },
        "MenuResponse": {
          "type": "object",
          "required": [
            "items"
          ],
          "properties": {
            "items": {
              "type": "array",
              "items": {
                "type": "object",
                "required": [
                  "id",
                  "name",
                  "unit_price"
                ],
                "properties": {
                  "id": {
                    "type": "string"
                  },
                  "name": {
                    "type": "string"
                  },
                  "unit_price": {
                    "type": "integer"
                  }
                }
              }
            }
          }
        },
        "OrderCreate": {
          "type": "object",
          "required": [
            "restaurant_id",
            "lat",
            "lng"
          ],
          "additionalProperties": false,
          "properties": {
            "restaurant_id": {
              "type": "string",
              "minLength": 1
            },
            "items": {
              "type": "array",
              "minItems": 1,
              "maxItems": 30,
              "items": {
                "type": "object",
                "required": [
                  "item_id",
                  "quantity"
                ],
                "properties": {
                  "item_id": {
                    "type": "string"
                  },
                  "quantity": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 20
                  }
                }
              }
            },
            "total": {
              "type": "integer",
              "description": "Optional consistency check; the server computes the total from menu prices. Total-only creation is enabled only on the evaluator fixture deployment."
            },
            "lat": {
              "type": "number",
              "minimum": -90,
              "maximum": 90
            },
            "lng": {
              "type": "number",
              "minimum": -180,
              "maximum": 180
            }
          }
        },
        "StatusUpdate": {
          "type": "object",
          "required": [
            "status"
          ],
          "additionalProperties": false,
          "properties": {
            "status": {
              "type": "string",
              "enum": [
                "ACCEPTED",
                "READY",
                "PICKED_UP",
                "DELIVERED"
              ]
            }
          }
        },
        "LocationUpdate": {
          "type": "object",
          "required": [
            "lat",
            "lng"
          ],
          "additionalProperties": false,
          "properties": {
            "lat": {
              "type": "number",
              "minimum": -90,
              "maximum": 90
            },
            "lng": {
              "type": "number",
              "minimum": -180,
              "maximum": 180
            }
          }
        },
        "EvalActorsRequest": {
          "type": "object",
          "required": [
            "riders",
            "restaurants",
            "customers"
          ],
          "description": "The brief-shaped request supplies near and rider_capacity. For compatibility, the handler defaults near to {lat: 0, lng: 0} and rider_capacity to 2 when omitted.",
          "properties": {
            "riders": {
              "type": "integer",
              "minimum": 0,
              "maximum": 300
            },
            "restaurants": {
              "type": "integer",
              "minimum": 0,
              "maximum": 300
            },
            "customers": {
              "type": "integer",
              "minimum": 0,
              "maximum": 300
            },
            "near": {
              "type": "object",
              "required": [
                "lat",
                "lng"
              ],
              "default": {
                "lat": 0,
                "lng": 0
              },
              "properties": {
                "lat": {
                  "type": "number"
                },
                "lng": {
                  "type": "number"
                }
              }
            },
            "rider_capacity": {
              "type": "integer",
              "minimum": 1,
              "maximum": 20,
              "default": 2
            }
          }
        },
        "Actor": {
          "type": "object",
          "required": [
            "id",
            "token"
          ],
          "properties": {
            "id": {
              "type": "string"
            },
            "token": "<REDACTED>",
            "capacity": {
              "type": "integer"
            }
          }
        },
        "EvalActorsResponse": {
          "type": "object",
          "required": [
            "riders",
            "restaurants",
            "customers"
          ],
          "properties": {
            "riders": {
              "type": "array",
              "items": {
                "$ref": "#/components/schemas/Actor"
              }
            },
            "restaurants": {
              "type": "array",
              "items": {
                "$ref": "#/components/schemas/Actor"
              }
            },
            "customers": {
              "type": "array",
              "items": {
                "$ref": "#/components/schemas/Actor"
              }
            }
          }
        },
        "OffersResponse": {
          "type": "object",
          "required": [
            "offers"
          ],
          "properties": {
            "offers": {
              "type": "array",
              "items": {
                "type": "object",
                "required": [
                  "offer_id",
                  "order_id"
                ],
                "properties": {
                  "offer_id": {
                    "type": "string"
                  },
                  "order_id": {
                    "type": "string"
                  }
                }
              }
            }
          }
        },
        "SupportRequest": {
          "type": "object",
          "required": [
            "order_id",
            "question"
          ],
          "properties": {
            "order_id": {
              "type": "string"
            },
            "question": {
              "type": "string",
              "minLength": 1,
              "maxLength": 1000
            }
          }
        },
        "SupportResponse": {
          "type": "object",
          "required": [
            "answer",
            "status",
            "delay_reason",
            "rider_location"
          ],
          "properties": {
            "answer": {
              "type": "string"
            },
            "status": {
              "type": "string"
            },
            "delay_reason": {
              "type": "string"
            },
            "rider_location": {
              "type": "object",
              "nullable": true,
              "properties": {
                "lat": {
                  "type": "number"
                },
                "lng": {
                  "type": "number"
                },
                "updated_at": {
                  "type": "number"
                }
              }
            }
          }
        },
        "AssignmentResponse": {
          "type": "object",
          "required": [
            "order_id",
            "order_ids",
            "status"
          ],
          "properties": {
            "order_id": {
              "type": "string"
            },
            "order_ids": {
              "type": "array",
              "maxItems": 2,
              "items": {
                "type": "string"
              }
            },
            "status": {
              "type": "string"
            }
          }
        },
        "LocationResponse": {
          "type": "object",
          "required": [
            "accepted",
            "received_at"
          ],
          "properties": {
            "accepted": {
              "type": "boolean"
            },
            "received_at": {
              "type": "number"
            }
          }
        },
        "PaymentEvent": {
          "type": "object",
          "required": [
            "id",
            "type",
            "data"
          ],
          "properties": {
            "id": {
              "type": "string"
            },
            "type": {
              "type": "string",
              "enum": [
                "payment.succeeded"
              ]
            },
            "data": {
              "type": "object",
              "required": [
                "order_id",
                "amount"
              ],
              "properties": {
                "order_id": {
                  "type": "string"
                },
                "amount": {
                  "type": "integer",
                  "minimum": 0
                }
              }
            }
          }
        },
        "Error": {
          "type": "object",
          "required": [
            "error",
            "message"
          ],
          "properties": {
            "error": {
              "type": "string"
            },
            "message": {
              "type": "string"
            }
          }
        }
      }
    },
    "paths": {
      "/health": {
        "get": {
          "responses": {
            "200": {
              "description": "Ready"
            },
            "503": {
              "description": "Database unavailable",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer"
          ],
          "parameters": [
            {
              "in": "header",
              "name": "Idempotency-Key",
              "required": true,
              "schema": {
                "type": "string",
                "minLength": 1,
                "maxLength": 200
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/OrderCreate"
                }
              }
            }
          },
          "responses": {
            "201": {
              "description": "Created",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "200": {
              "description": "Idempotent replay",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid request",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Key reused with different payload",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/restaurants/{id}/menu": {
        "get": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "authenticated"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Available menu items",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/MenuResponse"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Restaurant not found",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        },
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "restaurant owner"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/MenuItemCreate"
                }
              }
            }
          },
          "responses": {
            "201": {
              "description": "Menu item created"
            },
            "400": {
              "description": "Invalid item",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Not restaurant owner",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Restaurant not found",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders/{id}": {
        "get": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer owner",
            "restaurant owner",
            "assigned rider",
            "admin"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Order",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found or not authorized",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders/{id}/status": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "restaurant owner"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/StatusUpdate"
                }
              }
            }
          },
          "responses": {
            "200": {
              "description": "Updated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid request",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Forbidden",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Illegal transition, payment incomplete, rider missing, or concurrent update",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders/{id}/cancel": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer owner"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Cancelled",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Forbidden",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Cannot cancel at this state",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders/{id}/track": {
        "get": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer owner",
            "restaurant owner",
            "assigned rider",
            "admin"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            },
            {
              "in": "header",
              "name": "Last-Event-ID",
              "required": false,
              "schema": {
                "type": "integer",
                "minimum": 0
              }
            }
          ],
          "responses": {
            "200": {
              "description": "SSE. Each event has an id and JSON data. Send Last-Event-ID to resume.",
              "content": {
                "text/event-stream": {
                  "schema": {
                    "type": "string"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found or not authorized",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/riders/{id}/location": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "rider matching path id"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/LocationUpdate"
                }
              }
            }
          },
          "responses": {
            "200": {
              "description": "Location accepted",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/LocationResponse"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid coordinates",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Wrong rider",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "429": {
              "description": "Rate limited",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/riders/{id}/offers": {
        "get": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "rider matching path id"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Offers",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/OffersResponse"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Wrong rider",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/riders/{id}/offers/{offerId}/accept": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "offered rider matching path id"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            },
            {
              "in": "path",
              "name": "offerId",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Accepted one order or a two-order batch",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/AssignmentResponse"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Wrong rider",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Offer expired, claimed, or capacity reached",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/payments/webhook": {
        "post": {
          "parameters": [
            {
              "in": "header",
              "name": "X-Signature",
              "required": true,
              "description": "t=<unix seconds>,v1=<hex HMAC-SHA256(secret, timestamp + \".\" + raw body)>",
              "schema": {
                "type": "string"
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/PaymentEvent"
                }
              }
            }
          },
          "responses": {
            "200": {
              "description": "Accepted or duplicate event"
            },
            "400": {
              "description": "Invalid event or amount mismatch",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Invalid or stale signature",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Event ID reuse",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/eval/actors": {
        "post": {
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/EvalActorsRequest"
                }
              }
            }
          },
          "responses": {
            "201": {
              "description": "Actor fixture",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/EvalActorsResponse"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid fixture",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Disabled outside evaluation",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/support/ask": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer owner",
            "admin"
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/SupportRequest"
                }
              }
            }
          },
          "responses": {
            "200": {
              "description": "Grounded support answer",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/SupportResponse"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid request",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found or not authorized",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      }
    }
  },
  "finished_at": "2026-12-21T14:00:39.455828+00:00",
  "result": "PASS"
}
```

#### L004 — allowed CORS preflight

```json
{
  "call_id": "L004",
  "scenario": "allowed CORS preflight",
  "actor_role": "none",
  "entities": {},
  "request": {
    "method": "OPTIONS",
    "url": "http://127.0.0.1:39211/api/orders",
    "headers": {
      "Origin": "https://allowed.audit.test"
    },
    "body": "none"
  },
  "expected": 204,
  "assertion": "allowed origin echoed in preflight",
  "started_at": "2026-12-21T14:00:39.455847+00:00",
  "actual_status": 204,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Access-Control-Allow-Origin": "https://allowed.audit.test",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, Idempotency-Key, X-Signature, Last-Event-ID",
    "Vary": "Origin"
  },
  "response_body": "empty body",
  "finished_at": "2026-12-21T14:00:39.456371+00:00",
  "result": "PASS"
}
```

#### L005 — blocked-origin CORS preflight

```json
{
  "call_id": "L005",
  "scenario": "blocked-origin CORS preflight",
  "actor_role": "none",
  "entities": {},
  "request": {
    "method": "OPTIONS",
    "url": "http://127.0.0.1:39211/api/orders",
    "headers": {
      "Origin": "https://blocked.audit.test"
    },
    "body": "none"
  },
  "expected": 204,
  "assertion": "blocked origin is not echoed",
  "started_at": "2026-12-21T14:00:39.456385+00:00",
  "actual_status": 204,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT"
  },
  "response_body": "empty body",
  "finished_at": "2026-12-21T14:00:39.456803+00:00",
  "result": "PASS"
}
```

#### L006 — exact evaluator actor payload and response

```json
{
  "call_id": "L006",
  "scenario": "exact evaluator actor payload and response",
  "actor_role": "anonymous",
  "entities": {},
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/eval/actors",
    "headers": {
      "Content-Type": "application/json"
    },
    "body": "{\"riders\":5,\"restaurants\":2,\"customers\":2,\"near\":{\"lat\":12.9,\"lng\":77.6},\"rider_capacity\":2}"
  },
  "expected": 201,
  "assertion": "response counts and exact role-specific fields match brief",
  "started_at": "2026-12-21T14:00:39.456848+00:00",
  "actual_status": 201,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "2514"
  },
  "response_body": {
    "riders": [
      {
        "id": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "43e996e3-fb93-4c3c-8899-2b6350b1fcb9",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "8e5dd7c5-494c-440f-8e9a-1e452d64fdf9",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "cd7bf803-854d-47fb-b400-f9db52e56822",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "67756975-7e14-4be8-a594-0881e596c4fe",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "a4eda06e-93cf-403d-9251-dbaa02cc007f",
        "token": "<REDACTED>"
      },
      {
        "id": "44470a59-d7de-4049-a282-cc5fc0f89210",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "966ed157-d5b5-4c46-af81-f538e852aa80",
        "token": "<REDACTED>"
      },
      {
        "id": "72ac7efe-fede-4eee-9ce8-97325456caa3",
        "token": "<REDACTED>"
      }
    ]
  },
  "finished_at": "2026-12-21T14:00:39.461492+00:00",
  "result": "PASS"
}
```

#### L007 — evaluator handler default compatibility

```json
{
  "call_id": "L007",
  "scenario": "evaluator handler default compatibility",
  "actor_role": "anonymous",
  "entities": {},
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/eval/actors",
    "headers": {
      "Content-Type": "application/json"
    },
    "body": "{\"riders\":1,\"restaurants\":1,\"customers\":1}"
  },
  "expected": 201,
  "assertion": "omitted near/capacity use handler defaults (DB state checked)",
  "started_at": "2026-12-21T14:00:39.461543+00:00",
  "actual_status": 201,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "861"
  },
  "response_body": {
    "riders": [
      {
        "id": "8ed63874-3a3e-4f8e-bfda-b4a58c3c632e",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "375077c0-5f92-460b-bb91-97e332d06f38",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "55ddd9f9-5d29-4e54-89ea-a5da4d28ea56",
        "token": "<REDACTED>"
      }
    ]
  },
  "finished_at": "2026-12-21T14:00:39.464276+00:00",
  "result": "PASS"
}
```

#### L008 — invalid evaluator count rejected

```json
{
  "call_id": "L008",
  "scenario": "invalid evaluator count rejected",
  "actor_role": "anonymous",
  "entities": {},
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/eval/actors",
    "headers": {
      "Content-Type": "application/json"
    },
    "body": "{\"riders\":301,\"restaurants\":0,\"customers\":0,\"near\":{\"lat\":0,\"lng\":0},\"rider_capacity\":2}"
  },
  "expected": 400,
  "assertion": "invalid evaluator count rejected",
  "started_at": "2026-12-21T14:00:39.465264+00:00",
  "actual_status": 400,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "65"
  },
  "response_body": {
    "error": "invalid_request",
    "message": "Request validation failed"
  },
  "finished_at": "2026-12-21T14:00:39.465932+00:00",
  "result": "PASS"
}
```

#### L009 — restaurant creates menu item

```json
{
  "call_id": "L009",
  "scenario": "restaurant creates menu item",
  "actor_role": "restaurant",
  "entities": {
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/restaurants/a4eda06e-93cf-403d-9251-dbaa02cc007f/menu",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"name\":\"audit test item\",\"unit_price\":425}"
  },
  "expected": 201,
  "assertion": "restaurant creates menu item",
  "started_at": "2026-12-21T14:00:39.465954+00:00",
  "actual_status": 201,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "87"
  },
  "response_body": {
    "id": "5c84ec66-55b7-4ef9-97b8-05de02246a39",
    "name": "audit test item",
    "unit_price": 425
  },
  "finished_at": "2026-12-21T14:00:39.467379+00:00",
  "result": "PASS"
}
```

#### L010 — customer reads restaurant menu

```json
{
  "call_id": "L010",
  "scenario": "customer reads restaurant menu",
  "actor_role": "customer",
  "entities": {
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/restaurants/a4eda06e-93cf-403d-9251-dbaa02cc007f/menu",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "created menu item returned to authorized reader",
  "started_at": "2026-12-21T14:00:39.467393+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "99"
  },
  "response_body": {
    "items": [
      {
        "id": "5c84ec66-55b7-4ef9-97b8-05de02246a39",
        "name": "audit test item",
        "unit_price": 425
      }
    ]
  },
  "finished_at": "2026-12-21T14:00:39.468518+00:00",
  "result": "PASS"
}
```

#### L011 — menu read requires authentication

```json
{
  "call_id": "L011",
  "scenario": "menu read requires authentication",
  "actor_role": "anonymous",
  "entities": {},
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/restaurants/a4eda06e-93cf-403d-9251-dbaa02cc007f/menu",
    "headers": {},
    "body": "none"
  },
  "expected": 401,
  "assertion": "menu read requires authentication",
  "started_at": "2026-12-21T14:00:39.468531+00:00",
  "actual_status": 401,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "60"
  },
  "response_body": {
    "error": "unauthorized",
    "message": "Authentication required"
  },
  "finished_at": "2026-12-21T14:00:39.469072+00:00",
  "result": "PASS"
}
```

#### L012 — customer cannot write restaurant menu

```json
{
  "call_id": "L012",
  "scenario": "customer cannot write restaurant menu",
  "actor_role": "customer",
  "entities": {},
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/restaurants/a4eda06e-93cf-403d-9251-dbaa02cc007f/menu",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"name\":\"audit test item\",\"unit_price\":425}"
  },
  "expected": 403,
  "assertion": "customer cannot write restaurant menu",
  "started_at": "2026-12-21T14:00:39.469095+00:00",
  "actual_status": 403,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "43"
  },
  "response_body": {
    "error": "forbidden",
    "message": "Forbidden"
  },
  "finished_at": "2026-12-21T14:00:39.469650+00:00",
  "result": "PASS"
}
```

#### L013 — invalid menu item rejected

```json
{
  "call_id": "L013",
  "scenario": "invalid menu item rejected",
  "actor_role": "restaurant",
  "entities": {},
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/restaurants/a4eda06e-93cf-403d-9251-dbaa02cc007f/menu",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"name\":\"bad\",\"unit_price\":-1}"
  },
  "expected": 400,
  "assertion": "invalid menu item rejected",
  "started_at": "2026-12-21T14:00:39.469673+00:00",
  "actual_status": 400,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "65"
  },
  "response_body": {
    "error": "invalid_request",
    "message": "Request validation failed"
  },
  "finished_at": "2026-12-21T14:00:39.470212+00:00",
  "result": "PASS"
}
```

#### L014 — OpenAPI documents 404 for missing restaurant menu

```json
{
  "call_id": "L014",
  "scenario": "OpenAPI documents 404 for missing restaurant menu",
  "actor_role": "customer",
  "entities": {
    "restaurant_id": "no-such-restaurant"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/restaurants/no-such-restaurant/menu",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 404,
  "assertion": "OpenAPI documents 404 for missing restaurant menu",
  "started_at": "2026-12-21T14:00:39.470222+00:00",
  "actual_status": 404,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "54"
  },
  "response_body": {
    "error": "not_found",
    "message": "Restaurant not found"
  },
  "finished_at": "2026-12-21T14:00:39.471217+00:00",
  "result": "PASS",
  "observed_contract": "handler actually returns HTTP 200 with an empty items array; OpenAPI 404 does not match"
}
```

#### L015 — missing restaurant menu write

```json
{
  "call_id": "L015",
  "scenario": "missing restaurant menu write",
  "actor_role": "restaurant",
  "entities": {
    "restaurant_id": "no-such-restaurant"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/restaurants/no-such-restaurant/menu",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"name\":\"audit test item\",\"unit_price\":425}"
  },
  "expected": 404,
  "assertion": "missing restaurant menu write",
  "started_at": "2026-12-21T14:00:39.471295+00:00",
  "actual_status": 404,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "54"
  },
  "response_body": {
    "error": "not_found",
    "message": "Restaurant not found"
  },
  "finished_at": "2026-12-21T14:00:39.472379+00:00",
  "result": "PASS"
}
```

#### L016 — order missing authentication

```json
{
  "call_id": "L016",
  "scenario": "order missing authentication",
  "actor_role": "anonymous",
  "entities": {},
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders",
    "headers": {
      "Idempotency-Key": "audit-primary-d2b38edb-21cd-4bc1-a846-24c6e1070f58",
      "Content-Type": "application/json"
    },
    "body": "{\"restaurant_id\":\"a4eda06e-93cf-403d-9251-dbaa02cc007f\",\"total\":1200,\"lat\":12.9,\"lng\":77.6}"
  },
  "expected": 401,
  "assertion": "order missing authentication",
  "started_at": "2026-12-21T14:00:39.472424+00:00",
  "actual_status": 401,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "60"
  },
  "response_body": {
    "error": "unauthorized",
    "message": "Authentication required"
  },
  "finished_at": "2026-12-21T14:00:39.472933+00:00",
  "result": "PASS"
}
```

#### L017 — restaurant cannot create customer order

```json
{
  "call_id": "L017",
  "scenario": "restaurant cannot create customer order",
  "actor_role": "restaurant",
  "entities": {},
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders",
    "headers": {
      "Idempotency-Key": "audit-primary-d2b38edb-21cd-4bc1-a846-24c6e1070f58",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"restaurant_id\":\"a4eda06e-93cf-403d-9251-dbaa02cc007f\",\"total\":1200,\"lat\":12.9,\"lng\":77.6}"
  },
  "expected": 403,
  "assertion": "restaurant cannot create customer order",
  "started_at": "2026-12-21T14:00:39.472952+00:00",
  "actual_status": 403,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "43"
  },
  "response_body": {
    "error": "forbidden",
    "message": "Forbidden"
  },
  "finished_at": "2026-12-21T14:00:39.473444+00:00",
  "result": "PASS"
}
```

#### L018 — invalid order payload

```json
{
  "call_id": "L018",
  "scenario": "invalid order payload",
  "actor_role": "customer",
  "entities": {},
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders",
    "headers": {
      "Idempotency-Key": "audit-primary-d2b38edb-21cd-4bc1-a846-24c6e1070f58-bad",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"restaurant_id\":\"a4eda06e-93cf-403d-9251-dbaa02cc007f\",\"total\":\"bad\",\"lat\":12.9,\"lng\":77.6}"
  },
  "expected": 400,
  "assertion": "invalid order payload",
  "started_at": "2026-12-21T14:00:39.476018+00:00",
  "actual_status": 400,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "65"
  },
  "response_body": {
    "error": "invalid_request",
    "message": "Request validation failed"
  },
  "finished_at": "2026-12-21T14:00:39.476839+00:00",
  "result": "PASS"
}
```

#### L019 — missing idempotency key rejected

```json
{
  "call_id": "L019",
  "scenario": "missing idempotency key rejected",
  "actor_role": "customer",
  "entities": {},
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"restaurant_id\":\"a4eda06e-93cf-403d-9251-dbaa02cc007f\",\"total\":1200,\"lat\":12.9,\"lng\":77.6}"
  },
  "expected": 400,
  "assertion": "missing idempotency key rejected",
  "started_at": "2026-12-21T14:00:39.476860+00:00",
  "actual_status": 400,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "65"
  },
  "response_body": {
    "error": "invalid_request",
    "message": "Request validation failed"
  },
  "finished_at": "2026-12-21T14:00:39.477387+00:00",
  "result": "PASS"
}
```

#### L020 — create order

```json
{
  "call_id": "L020",
  "scenario": "create order",
  "actor_role": "customer",
  "entities": {
    "customer_id": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders",
    "headers": {
      "Idempotency-Key": "audit-primary-d2b38edb-21cd-4bc1-a846-24c6e1070f58",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"restaurant_id\":\"a4eda06e-93cf-403d-9251-dbaa02cc007f\",\"total\":1200,\"lat\":12.9,\"lng\":77.6}"
  },
  "expected": 201,
  "assertion": "create order",
  "started_at": "2026-12-21T14:00:39.477406+00:00",
  "actual_status": 201,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "response_body": {
    "id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "customer": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant": "a4eda06e-93cf-403d-9251-dbaa02cc007f",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861639.478436,
    "items": []
  },
  "finished_at": "2026-12-21T14:00:39.480292+00:00",
  "result": "PASS"
}
```

#### L021 — same idempotency key replay

```json
{
  "call_id": "L021",
  "scenario": "same idempotency key replay",
  "actor_role": "customer",
  "entities": {
    "customer_id": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f",
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders",
    "headers": {
      "Idempotency-Key": "audit-primary-d2b38edb-21cd-4bc1-a846-24c6e1070f58",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"restaurant_id\":\"a4eda06e-93cf-403d-9251-dbaa02cc007f\",\"total\":1200,\"lat\":12.9,\"lng\":77.6}"
  },
  "expected": 200,
  "assertion": "idempotent replay returns same order ID",
  "started_at": "2026-12-21T14:00:39.480329+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "response_body": {
    "id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "customer": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant": "a4eda06e-93cf-403d-9251-dbaa02cc007f",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861639.478436,
    "items": []
  },
  "finished_at": "2026-12-21T14:00:39.483120+00:00",
  "result": "PASS"
}
```

#### L022 — same idempotency key with changed body conflicts

```json
{
  "call_id": "L022",
  "scenario": "same idempotency key with changed body conflicts",
  "actor_role": "customer",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders",
    "headers": {
      "Idempotency-Key": "audit-primary-d2b38edb-21cd-4bc1-a846-24c6e1070f58",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"restaurant_id\":\"a4eda06e-93cf-403d-9251-dbaa02cc007f\",\"total\":1201,\"lat\":12.9,\"lng\":77.6}"
  },
  "expected": 409,
  "assertion": "same idempotency key with changed body conflicts",
  "started_at": "2026-12-21T14:00:39.483290+00:00",
  "actual_status": 409,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "90"
  },
  "response_body": {
    "error": "idempotency_conflict",
    "message": "Key was already used with a different request"
  },
  "finished_at": "2026-12-21T14:00:39.484773+00:00",
  "result": "PASS"
}
```

#### L023 — customer reads own order

```json
{
  "call_id": "L023",
  "scenario": "customer reads own order",
  "actor_role": "customer",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "order response contains required fields and requested ID",
  "started_at": "2026-12-21T14:00:39.484787+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "response_body": {
    "id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "customer": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant": "a4eda06e-93cf-403d-9251-dbaa02cc007f",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861639.478436,
    "items": []
  },
  "finished_at": "2026-12-21T14:00:39.486069+00:00",
  "result": "PASS"
}
```

#### L024 — admin may read order

```json
{
  "call_id": "L024",
  "scenario": "admin may read order",
  "actor_role": "admin",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "admin may read order",
  "started_at": "2026-12-21T14:00:39.486139+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "response_body": {
    "id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "customer": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant": "a4eda06e-93cf-403d-9251-dbaa02cc007f",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861639.478436,
    "items": []
  },
  "finished_at": "2026-12-21T14:00:39.487397+00:00",
  "result": "PASS"
}
```

#### L025 — different customer cannot read order

```json
{
  "call_id": "L025",
  "scenario": "different customer cannot read order",
  "actor_role": "customer",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 404,
  "assertion": "different customer cannot read order",
  "started_at": "2026-12-21T14:00:39.487412+00:00",
  "actual_status": 404,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "response_body": {
    "error": "not_found",
    "message": "Order not found"
  },
  "finished_at": "2026-12-21T14:00:39.488522+00:00",
  "result": "PASS"
}
```

#### L026 — missing order read

```json
{
  "call_id": "L026",
  "scenario": "missing order read",
  "actor_role": "customer",
  "entities": {},
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/orders/no-such-order",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 404,
  "assertion": "missing order read",
  "started_at": "2026-12-21T14:00:39.488533+00:00",
  "actual_status": 404,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "response_body": {
    "error": "not_found",
    "message": "Order not found"
  },
  "finished_at": "2026-12-21T14:00:39.489604+00:00",
  "result": "PASS"
}
```

#### L027 — acceptance blocked before payment

```json
{
  "call_id": "L027",
  "scenario": "acceptance blocked before payment",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"ACCEPTED\"}"
  },
  "expected": 409,
  "assertion": "acceptance blocked before payment",
  "started_at": "2026-12-21T14:00:39.489625+00:00",
  "actual_status": 409,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "85"
  },
  "response_body": {
    "error": "invalid_transition",
    "message": "Illegal transition or payment not complete"
  },
  "finished_at": "2026-12-21T14:00:39.490725+00:00",
  "result": "PASS"
}
```

#### L028 — other restaurant cannot update order

```json
{
  "call_id": "L028",
  "scenario": "other restaurant cannot update order",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "restaurant_id": "44470a59-d7de-4049-a282-cc5fc0f89210"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"ACCEPTED\"}"
  },
  "expected": 404,
  "assertion": "other restaurant cannot update order",
  "started_at": "2026-12-21T14:00:39.490748+00:00",
  "actual_status": 404,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "response_body": {
    "error": "not_found",
    "message": "Order not found"
  },
  "finished_at": "2026-12-21T14:00:39.491779+00:00",
  "result": "PASS"
}
```

#### L029 — customer cannot change restaurant status

```json
{
  "call_id": "L029",
  "scenario": "customer cannot change restaurant status",
  "actor_role": "customer",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"ACCEPTED\"}"
  },
  "expected": 403,
  "assertion": "customer cannot change restaurant status",
  "started_at": "2026-12-21T14:00:39.491802+00:00",
  "actual_status": 403,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "43"
  },
  "response_body": {
    "error": "forbidden",
    "message": "Forbidden"
  },
  "finished_at": "2026-12-21T14:00:39.492436+00:00",
  "result": "PASS"
}
```

#### L030 — unknown order status rejected

```json
{
  "call_id": "L030",
  "scenario": "unknown order status rejected",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"NOT_A_STATUS\"}"
  },
  "expected": 409,
  "assertion": "unknown order status rejected",
  "started_at": "2026-12-21T14:00:39.492459+00:00",
  "actual_status": 409,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "85"
  },
  "response_body": {
    "error": "invalid_transition",
    "message": "Illegal transition or payment not complete"
  },
  "finished_at": "2026-12-21T14:00:39.493606+00:00",
  "result": "PASS"
}
```

#### L031 — missing order status update

```json
{
  "call_id": "L031",
  "scenario": "missing order status update",
  "actor_role": "restaurant",
  "entities": {},
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/no-such-order/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"READY\"}"
  },
  "expected": 404,
  "assertion": "missing order status update",
  "started_at": "2026-12-21T14:00:39.493626+00:00",
  "actual_status": 404,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "response_body": {
    "error": "not_found",
    "message": "Order not found"
  },
  "finished_at": "2026-12-21T14:00:39.494727+00:00",
  "result": "PASS"
}
```

#### L032 — authenticated SSE connection and event capture

```json
{
  "call_id": "L032",
  "scenario": "authenticated SSE connection and event capture",
  "actor_role": "customer",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a/track",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": "HTTP 200 text/event-stream; observe events",
  "assertion": "all requested SSE event predicates observed",
  "started_at": "2026-12-21T14:00:39.494739+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "text/event-stream",
    "Cache-Control": "no-cache, no-store",
    "Connection": "keep-alive"
  },
  "response_body": "id: 1\ndata: {\"type\":\"status\",\"status\":\"PLACED\"}\n\nid: 2\ndata: {\"type\":\"payment\",\"status\":\"PAID\"}\n\nid: 3\ndata: {\"type\":\"status\",\"status\":\"ACCEPTED\"}\n\nid: 4\ndata: {\"type\":\"status\",\"status\":\"READY\"}\n\nid: 5\ndata: {\"type\":\"offer\",\"offer_id\":\"5aff76b7-4bb9-4cd2-bb79-e28c31d2baf9\",\"batch_id\":null}\n\nid: 6\ndata: {\"type\":\"assigned\",\"rider_id\":\"9c99b5f3-1530-4af0-9f8f-f54940482efc\",\"batch_id\":null}\n\nid: 7\ndata: {\"type\":\"location\",\"lat\":12.901,\"lng\":77.601,\"eta_minutes\":1}\n\nid: 8\ndata: {\"type\":\"status\",\"status\":\"PICKED_UP\"}\n\nid: 9\ndata: {\"type\":\"status\",\"status\":\"DELIVERED\"}\n\n: keepalive\n",
  "result": "PASS",
  "events": [
    {
      "received_at": "2026-12-21T14:00:39.496312+00:00",
      "event_id": "1",
      "data": {
        "type": "status",
        "status": "PLACED"
      }
    },
    {
      "received_at": "2026-12-21T14:00:39.501839+00:00",
      "event_id": "2",
      "data": {
        "type": "payment",
        "status": "PAID"
      }
    },
    {
      "received_at": "2026-12-21T14:00:39.506277+00:00",
      "event_id": "3",
      "data": {
        "type": "status",
        "status": "ACCEPTED"
      }
    },
    {
      "received_at": "2026-12-21T14:00:39.510616+00:00",
      "event_id": "4",
      "data": {
        "type": "status",
        "status": "READY"
      }
    },
    {
      "received_at": "2026-12-21T14:00:39.516009+00:00",
      "event_id": "5",
      "data": {
        "type": "offer",
        "offer_id": "5aff76b7-4bb9-4cd2-bb79-e28c31d2baf9",
        "batch_id": null
      }
    },
    {
      "received_at": "2026-12-21T14:00:39.691707+00:00",
      "event_id": "6",
      "data": {
        "type": "assigned",
        "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
        "batch_id": null
      }
    },
    {
      "received_at": "2026-12-21T14:00:39.701055+00:00",
      "event_id": "7",
      "data": {
        "type": "location",
        "lat": 12.901,
        "lng": 77.601,
        "eta_minutes": 1
      }
    },
    {
      "received_at": "2026-12-21T14:00:39.715447+00:00",
      "event_id": "8",
      "data": {
        "type": "status",
        "status": "PICKED_UP"
      }
    },
    {
      "received_at": "2026-12-21T14:00:39.719853+00:00",
      "event_id": "9",
      "data": {
        "type": "status",
        "status": "DELIVERED"
      }
    }
  ],
  "expected_event_assertions": 8,
  "finished_at": "2026-12-21T14:00:40.728675+00:00"
}
```

#### L033 — valid signature with wrong amount rejected

```json
{
  "call_id": "L033",
  "scenario": "valid signature with wrong amount rejected",
  "actor_role": "provider",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/payments/webhook",
    "headers": {
      "X-Signature": "<REDACTED>",
      "Content-Type": "application/json"
    },
    "body": "{\"id\":\"audit-bad-amount\",\"type\":\"payment.succeeded\",\"data\":{\"order_id\":\"b45a79ed-e793-4240-99ff-7d4e58fd807a\",\"amount\":1201}}"
  },
  "expected": 400,
  "assertion": "valid signature with wrong amount rejected",
  "started_at": "2026-12-21T14:00:39.496404+00:00",
  "actual_status": 400,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "76"
  },
  "response_body": {
    "error": "payment_mismatch",
    "message": "Payment amount does not match order"
  },
  "finished_at": "2026-12-21T14:00:39.497608+00:00",
  "result": "PASS"
}
```

#### L034 — forged webhook signature rejected

```json
{
  "call_id": "L034",
  "scenario": "forged webhook signature rejected",
  "actor_role": "provider",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/payments/webhook",
    "headers": {
      "X-Signature": "<REDACTED>",
      "Content-Type": "application/json"
    },
    "body": "{\"id\":\"audit-invalid-signature\",\"type\":\"payment.succeeded\",\"data\":{\"order_id\":\"b45a79ed-e793-4240-99ff-7d4e58fd807a\",\"amount\":1200}}"
  },
  "expected": 401,
  "assertion": "forged webhook signature rejected",
  "started_at": "2026-12-21T14:00:39.497632+00:00",
  "actual_status": 401,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "59"
  },
  "response_body": {
    "error": "invalid_signature",
    "message": "Invalid signature"
  },
  "finished_at": "2026-12-21T14:00:39.498251+00:00",
  "result": "PASS"
}
```

#### L035 — valid exact-raw-body webhook accepted

```json
{
  "call_id": "L035",
  "scenario": "valid exact-raw-body webhook accepted",
  "actor_role": "provider",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/payments/webhook",
    "headers": {
      "X-Signature": "<REDACTED>",
      "Content-Type": "application/json"
    },
    "body": "{\"id\":\"audit-invalid-signature\",\"type\":\"payment.succeeded\",\"data\":{\"order_id\":\"b45a79ed-e793-4240-99ff-7d4e58fd807a\",\"amount\":1200}}"
  },
  "expected": 200,
  "assertion": "valid exact-raw-body webhook accepted",
  "started_at": "2026-12-21T14:00:39.498275+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "response_body": {
    "received": true
  },
  "finished_at": "2026-12-21T14:00:39.500456+00:00",
  "result": "PASS"
}
```

#### L036 — webhook replay ignored

```json
{
  "call_id": "L036",
  "scenario": "webhook replay ignored",
  "actor_role": "provider",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/payments/webhook",
    "headers": {
      "X-Signature": "<REDACTED>",
      "Content-Type": "application/json"
    },
    "body": "{\"id\":\"audit-invalid-signature\",\"type\":\"payment.succeeded\",\"data\":{\"order_id\":\"b45a79ed-e793-4240-99ff-7d4e58fd807a\",\"amount\":1200}}"
  },
  "expected": 200,
  "assertion": "replay marked duplicate without a second effect",
  "started_at": "2026-12-21T14:00:39.500472+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "34"
  },
  "response_body": {
    "received": true,
    "duplicate": true
  },
  "finished_at": "2026-12-21T14:00:39.502899+00:00",
  "result": "PASS"
}
```

#### L037 — status update

```json
{
  "call_id": "L037",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"ACCEPTED\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:00:39.502923+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "response_body": {
    "id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "status": "ACCEPTED",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:00:39.505056+00:00",
  "result": "PASS"
}
```

#### L038 — status update

```json
{
  "call_id": "L038",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"READY\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:00:39.505080+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "response_body": {
    "id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "status": "READY",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:00:39.508699+00:00",
  "result": "PASS"
}
```

#### L039 — poll rider offers

```json
{
  "call_id": "L039",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:39.508715+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:39.511004+00:00",
  "result": "PASS"
}
```

#### L040 — poll rider offers

```json
{
  "call_id": "L040",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "43e996e3-fb93-4c3c-8899-2b6350b1fcb9",
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/43e996e3-fb93-4c3c-8899-2b6350b1fcb9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:39.511021+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:39.512320+00:00",
  "result": "PASS"
}
```

#### L041 — poll rider offers

```json
{
  "call_id": "L041",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "8e5dd7c5-494c-440f-8e9a-1e452d64fdf9",
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/8e5dd7c5-494c-440f-8e9a-1e452d64fdf9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:39.512338+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:39.515841+00:00",
  "result": "PASS"
}
```

#### L042 — poll rider offers

```json
{
  "call_id": "L042",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "cd7bf803-854d-47fb-b400-f9db52e56822",
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/cd7bf803-854d-47fb-b400-f9db52e56822/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:39.515857+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:39.517488+00:00",
  "result": "PASS"
}
```

#### L043 — poll rider offers

```json
{
  "call_id": "L043",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "67756975-7e14-4be8-a594-0881e596c4fe",
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/67756975-7e14-4be8-a594-0881e596c4fe/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:39.517500+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:39.518500+00:00",
  "result": "PASS"
}
```

#### L044 — poll rider offers

```json
{
  "call_id": "L044",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:39.673632+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "114"
  },
  "response_body": {
    "offers": [
      {
        "offer_id": "5aff76b7-4bb9-4cd2-bb79-e28c31d2baf9",
        "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
      }
    ]
  },
  "finished_at": "2026-12-21T14:00:39.676296+00:00",
  "result": "PASS"
}
```

#### L045 — poll rider offers

```json
{
  "call_id": "L045",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "43e996e3-fb93-4c3c-8899-2b6350b1fcb9",
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/43e996e3-fb93-4c3c-8899-2b6350b1fcb9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:39.676323+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:39.678002+00:00",
  "result": "PASS"
}
```

#### L046 — poll rider offers

```json
{
  "call_id": "L046",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "8e5dd7c5-494c-440f-8e9a-1e452d64fdf9",
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/8e5dd7c5-494c-440f-8e9a-1e452d64fdf9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:39.678022+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:39.679793+00:00",
  "result": "PASS"
}
```

#### L047 — poll rider offers

```json
{
  "call_id": "L047",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "cd7bf803-854d-47fb-b400-f9db52e56822",
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/cd7bf803-854d-47fb-b400-f9db52e56822/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:39.679821+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:39.681500+00:00",
  "result": "PASS"
}
```

#### L048 — poll rider offers

```json
{
  "call_id": "L048",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "67756975-7e14-4be8-a594-0881e596c4fe",
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/67756975-7e14-4be8-a594-0881e596c4fe/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:39.681520+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:39.683192+00:00",
  "result": "PASS"
}
```

#### L049 — customer cannot accept rider offer

```json
{
  "call_id": "L049",
  "scenario": "customer cannot accept rider offer",
  "actor_role": "customer",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
    "offer_id": "5aff76b7-4bb9-4cd2-bb79-e28c31d2baf9"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/offers/5aff76b7-4bb9-4cd2-bb79-e28c31d2baf9/accept",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 403,
  "assertion": "customer cannot accept rider offer",
  "started_at": "2026-12-21T14:00:39.683243+00:00",
  "actual_status": 403,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "43"
  },
  "response_body": {
    "error": "forbidden",
    "message": "Forbidden"
  },
  "finished_at": "2026-12-21T14:00:39.684198+00:00",
  "result": "PASS"
}
```

#### L050 — token subject must match rider path ID

```json
{
  "call_id": "L050",
  "scenario": "token subject must match rider path ID",
  "actor_role": "rider",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
    "offer_id": "5aff76b7-4bb9-4cd2-bb79-e28c31d2baf9"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/offers/5aff76b7-4bb9-4cd2-bb79-e28c31d2baf9/accept",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 403,
  "assertion": "token subject must match rider path ID",
  "started_at": "2026-12-21T14:00:39.684230+00:00",
  "actual_status": 403,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "43"
  },
  "response_body": {
    "error": "forbidden",
    "message": "Forbidden"
  },
  "finished_at": "2026-12-21T14:00:39.685042+00:00",
  "result": "PASS"
}
```

#### L051 — offer unavailable to a different rider

```json
{
  "call_id": "L051",
  "scenario": "offer unavailable to a different rider",
  "actor_role": "rider",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "rider_id": "43e996e3-fb93-4c3c-8899-2b6350b1fcb9",
    "offer_id": "5aff76b7-4bb9-4cd2-bb79-e28c31d2baf9"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/riders/43e996e3-fb93-4c3c-8899-2b6350b1fcb9/offers/5aff76b7-4bb9-4cd2-bb79-e28c31d2baf9/accept",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 409,
  "assertion": "offer unavailable to a different rider",
  "started_at": "2026-12-21T14:00:39.685069+00:00",
  "actual_status": 409,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "74"
  },
  "response_body": {
    "error": "offer_unavailable",
    "message": "Offer expired or already claimed"
  },
  "finished_at": "2026-12-21T14:00:39.686540+00:00",
  "result": "PASS"
}
```

#### L052 — eligible rider accepts offer

```json
{
  "call_id": "L052",
  "scenario": "eligible rider accepts offer",
  "actor_role": "rider",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
    "offer_id": "5aff76b7-4bb9-4cd2-bb79-e28c31d2baf9"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/offers/5aff76b7-4bb9-4cd2-bb79-e28c31d2baf9/accept",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 200,
  "assertion": "persisted rider is nearest available fixture rider",
  "started_at": "2026-12-21T14:00:39.686564+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "121"
  },
  "response_body": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "order_ids": [
      "b45a79ed-e793-4240-99ff-7d4e58fd807a"
    ],
    "status": "READY"
  },
  "finished_at": "2026-12-21T14:00:39.690035+00:00",
  "result": "PASS"
}
```

#### L053 — nonexistent offer cannot be accepted

```json
{
  "call_id": "L053",
  "scenario": "nonexistent offer cannot be accepted",
  "actor_role": "rider",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
    "offer_id": "no-such-offer"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/offers/no-such-offer/accept",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 409,
  "assertion": "nonexistent offer cannot be accepted",
  "started_at": "2026-12-21T14:00:39.690072+00:00",
  "actual_status": 409,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "74"
  },
  "response_body": {
    "error": "offer_unavailable",
    "message": "Offer expired or already claimed"
  },
  "finished_at": "2026-12-21T14:00:39.693035+00:00",
  "result": "PASS"
}
```

#### L054 — location requires authentication

```json
{
  "call_id": "L054",
  "scenario": "location requires authentication",
  "actor_role": "anonymous",
  "entities": {
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/location",
    "headers": {
      "Content-Type": "application/json"
    },
    "body": "{\"lat\":12.9,\"lng\":77.6}"
  },
  "expected": 401,
  "assertion": "location requires authentication",
  "started_at": "2026-12-21T14:00:39.693778+00:00",
  "actual_status": 401,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "60"
  },
  "response_body": {
    "error": "unauthorized",
    "message": "Authentication required"
  },
  "finished_at": "2026-12-21T14:00:39.694645+00:00",
  "result": "PASS"
}
```

#### L055 — customer cannot ping rider location

```json
{
  "call_id": "L055",
  "scenario": "customer cannot ping rider location",
  "actor_role": "customer",
  "entities": {
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/location",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"lat\":12.9,\"lng\":77.6}"
  },
  "expected": 403,
  "assertion": "customer cannot ping rider location",
  "started_at": "2026-12-21T14:00:39.694674+00:00",
  "actual_status": 403,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "43"
  },
  "response_body": {
    "error": "forbidden",
    "message": "Forbidden"
  },
  "finished_at": "2026-12-21T14:00:39.695440+00:00",
  "result": "PASS"
}
```

#### L056 — invalid coordinates rejected

```json
{
  "call_id": "L056",
  "scenario": "invalid coordinates rejected",
  "actor_role": "rider",
  "entities": {
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/location",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"lat\":91,\"lng\":77.6}"
  },
  "expected": 400,
  "assertion": "invalid coordinates rejected",
  "started_at": "2026-12-21T14:00:39.695472+00:00",
  "actual_status": 400,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "65"
  },
  "response_body": {
    "error": "invalid_request",
    "message": "Request validation failed"
  },
  "finished_at": "2026-12-21T14:00:39.696189+00:00",
  "result": "PASS"
}
```

#### L057 — eligible rider location ping

```json
{
  "call_id": "L057",
  "scenario": "eligible rider location ping",
  "actor_role": "rider",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/location",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"lat\":12.901,\"lng\":77.601}"
  },
  "expected": 200,
  "assertion": "location response fields verified",
  "started_at": "2026-12-21T14:00:39.696215+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "response_body": {
    "accepted": true,
    "received_at": 1797861639.696668
  },
  "finished_at": "2026-12-21T14:00:39.699015+00:00",
  "result": "PASS"
}
```

#### L058 — rider-specific offers response

```json
{
  "call_id": "L058",
  "scenario": "rider-specific offers response",
  "actor_role": "rider",
  "entities": {
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "offers response uses exact required fields",
  "started_at": "2026-12-21T14:00:39.699035+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:39.701670+00:00",
  "result": "PASS"
}
```

#### L059 — rider-specific offers response

```json
{
  "call_id": "L059",
  "scenario": "rider-specific offers response",
  "actor_role": "rider",
  "entities": {
    "rider_id": "43e996e3-fb93-4c3c-8899-2b6350b1fcb9",
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/43e996e3-fb93-4c3c-8899-2b6350b1fcb9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "offers response uses exact required fields",
  "started_at": "2026-12-21T14:00:39.701691+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:39.702884+00:00",
  "result": "PASS"
}
```

#### L060 — rider-specific offers response

```json
{
  "call_id": "L060",
  "scenario": "rider-specific offers response",
  "actor_role": "rider",
  "entities": {
    "rider_id": "8e5dd7c5-494c-440f-8e9a-1e452d64fdf9",
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/8e5dd7c5-494c-440f-8e9a-1e452d64fdf9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "offers response uses exact required fields",
  "started_at": "2026-12-21T14:00:39.702901+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:39.703992+00:00",
  "result": "PASS"
}
```

#### L061 — rider-specific offers response

```json
{
  "call_id": "L061",
  "scenario": "rider-specific offers response",
  "actor_role": "rider",
  "entities": {
    "rider_id": "cd7bf803-854d-47fb-b400-f9db52e56822",
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/cd7bf803-854d-47fb-b400-f9db52e56822/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "offers response uses exact required fields",
  "started_at": "2026-12-21T14:00:39.704005+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:39.705073+00:00",
  "result": "PASS"
}
```

#### L062 — rider-specific offers response

```json
{
  "call_id": "L062",
  "scenario": "rider-specific offers response",
  "actor_role": "rider",
  "entities": {
    "rider_id": "67756975-7e14-4be8-a594-0881e596c4fe",
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/67756975-7e14-4be8-a594-0881e596c4fe/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "offers response uses exact required fields",
  "started_at": "2026-12-21T14:00:39.705085+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:39.706137+00:00",
  "result": "PASS"
}
```

#### L063 — support requires authentication

```json
{
  "call_id": "L063",
  "scenario": "support requires authentication",
  "actor_role": "anonymous",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/support/ask",
    "headers": {
      "Content-Type": "application/json"
    },
    "body": "{\"order_id\":\"b45a79ed-e793-4240-99ff-7d4e58fd807a\",\"question\":\"Where?\"}"
  },
  "expected": 401,
  "assertion": "support requires authentication",
  "started_at": "2026-12-21T14:00:39.706167+00:00",
  "actual_status": 401,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "60"
  },
  "response_body": {
    "error": "unauthorized",
    "message": "Authentication required"
  },
  "finished_at": "2026-12-21T14:00:39.706728+00:00",
  "result": "PASS"
}
```

#### L064 — support where answer from live order data

```json
{
  "call_id": "L064",
  "scenario": "support where answer from live order data",
  "actor_role": "customer",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/support/ask",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"order_id\":\"b45a79ed-e793-4240-99ff-7d4e58fd807a\",\"question\":\"Where is my order?\"}"
  },
  "expected": 200,
  "assertion": "where answer matches assigned rider location and actual status",
  "started_at": "2026-12-21T14:00:39.706757+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "298"
  },
  "response_body": {
    "answer": "Order b45a79ed-e793-4240-99ff-7d4e58fd807a is READY. A rider is assigned; the order is still in progress. Last reported rider location is 12.90100, 77.60100.",
    "status": "READY",
    "delay_reason": "rider_in_progress",
    "rider_location": {
      "lat": 12.901,
      "lng": 77.601,
      "updated_at": 1797861639.696668
    }
  },
  "finished_at": "2026-12-21T14:00:39.707943+00:00",
  "result": "PASS"
}
```

#### L065 — support delay classification from order/payment state

```json
{
  "call_id": "L065",
  "scenario": "support delay classification from order/payment state",
  "actor_role": "customer",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/support/ask",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"order_id\":\"b45a79ed-e793-4240-99ff-7d4e58fd807a\",\"question\":\"Why is it late?\"}"
  },
  "expected": 200,
  "assertion": "why answer status and ops category match stored order",
  "started_at": "2026-12-21T14:00:39.707969+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "246"
  },
  "response_body": {
    "answer": "Order b45a79ed-e793-4240-99ff-7d4e58fd807a is READY. A rider is assigned; the order is still in progress.",
    "status": "READY",
    "delay_reason": "rider_in_progress",
    "rider_location": {
      "lat": 12.901,
      "lng": 77.601,
      "updated_at": 1797861639.696668
    }
  },
  "finished_at": "2026-12-21T14:00:39.709023+00:00",
  "result": "PASS"
}
```

#### L066 — support cannot expose another customer order

```json
{
  "call_id": "L066",
  "scenario": "support cannot expose another customer order",
  "actor_role": "customer",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/support/ask",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"order_id\":\"b45a79ed-e793-4240-99ff-7d4e58fd807a\",\"question\":\"Why?\"}"
  },
  "expected": 404,
  "assertion": "support cannot expose another customer order",
  "started_at": "2026-12-21T14:00:39.709043+00:00",
  "actual_status": 404,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "response_body": {
    "error": "not_found",
    "message": "Order not found"
  },
  "finished_at": "2026-12-21T14:00:39.710143+00:00",
  "result": "PASS"
}
```

#### L067 — support missing order returns not found

```json
{
  "call_id": "L067",
  "scenario": "support missing order returns not found",
  "actor_role": "customer",
  "entities": {},
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/support/ask",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"order_id\":\"missing\",\"question\":\"Where is it?\"}"
  },
  "expected": 404,
  "assertion": "support missing order returns not found",
  "started_at": "2026-12-21T14:00:39.710163+00:00",
  "actual_status": 404,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "response_body": {
    "error": "not_found",
    "message": "Order not found"
  },
  "finished_at": "2026-12-21T14:00:39.711216+00:00",
  "result": "PASS"
}
```

#### L068 — support invalid request

```json
{
  "call_id": "L068",
  "scenario": "support invalid request",
  "actor_role": "customer",
  "entities": {},
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/support/ask",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"order_id\":\"b45a79ed-e793-4240-99ff-7d4e58fd807a\"}"
  },
  "expected": 400,
  "assertion": "support invalid request",
  "started_at": "2026-12-21T14:00:39.711234+00:00",
  "actual_status": 400,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "65"
  },
  "response_body": {
    "error": "invalid_request",
    "message": "Request validation failed"
  },
  "finished_at": "2026-12-21T14:00:39.711758+00:00",
  "result": "PASS"
}
```

#### L069 — status update

```json
{
  "call_id": "L069",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"PICKED_UP\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:00:39.711774+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "response_body": {
    "id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "status": "PICKED_UP",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:00:39.714107+00:00",
  "result": "PASS"
}
```

#### L070 — status update

```json
{
  "call_id": "L070",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"DELIVERED\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:00:39.714132+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "response_body": {
    "id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "status": "DELIVERED",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:00:39.718187+00:00",
  "result": "PASS"
}
```

#### L071 — final delivered order read

```json
{
  "call_id": "L071",
  "scenario": "final delivered order read",
  "actor_role": "customer",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "delivered status and total persisted",
  "started_at": "2026-12-21T14:00:39.718203+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:39 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "306"
  },
  "response_body": {
    "id": "b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "customer": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant": "a4eda06e-93cf-403d-9251-dbaa02cc007f",
    "status": "DELIVERED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
    "payment": "PAID",
    "created": 1797861639.478436,
    "items": []
  },
  "finished_at": "2026-12-21T14:00:39.720462+00:00",
  "result": "PASS"
}
```

#### L072 — authenticated SSE connection and event capture

```json
{
  "call_id": "L072",
  "scenario": "authenticated SSE connection and event capture",
  "actor_role": "customer",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a/track",
    "headers": {
      "Authorization": "<REDACTED>",
      "Last-Event-ID": "1"
    },
    "body": "none"
  },
  "expected": "HTTP 200 text/event-stream; observe events",
  "assertion": "all requested SSE event predicates observed",
  "started_at": "2026-12-21T14:00:40.728900+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:40 GMT",
    "Content-Type": "text/event-stream",
    "Cache-Control": "no-cache, no-store",
    "Connection": "keep-alive"
  },
  "response_body": "id: 2\ndata: {\"type\":\"payment\",\"status\":\"PAID\"}\n\nid: 3\ndata: {\"type\":\"status\",\"status\":\"ACCEPTED\"}\n\nid: 4\ndata: {\"type\":\"status\",\"status\":\"READY\"}\n\nid: 5\ndata: {\"type\":\"offer\",\"offer_id\":\"5aff76b7-4bb9-4cd2-bb79-e28c31d2baf9\",\"batch_id\":null}\n\nid: 6\ndata: {\"type\":\"assigned\",\"rider_id\":\"9c99b5f3-1530-4af0-9f8f-f54940482efc\",\"batch_id\":null}\n\nid: 7\ndata: {\"type\":\"location\",\"lat\":12.901,\"lng\":77.601,\"eta_minutes\":1}\n\nid: 8\ndata: {\"type\":\"status\",\"status\":\"PICKED_UP\"}\n\nid: 9\ndata: {\"type\":\"status\",\"status\":\"DELIVERED\"}\n\n: keepalive\n",
  "result": "PASS",
  "events": [
    {
      "received_at": "2026-12-21T14:00:40.733234+00:00",
      "event_id": "2",
      "data": {
        "type": "payment",
        "status": "PAID"
      }
    },
    {
      "received_at": "2026-12-21T14:00:40.733267+00:00",
      "event_id": "3",
      "data": {
        "type": "status",
        "status": "ACCEPTED"
      }
    },
    {
      "received_at": "2026-12-21T14:00:40.733282+00:00",
      "event_id": "4",
      "data": {
        "type": "status",
        "status": "READY"
      }
    },
    {
      "received_at": "2026-12-21T14:00:40.733297+00:00",
      "event_id": "5",
      "data": {
        "type": "offer",
        "offer_id": "5aff76b7-4bb9-4cd2-bb79-e28c31d2baf9",
        "batch_id": null
      }
    },
    {
      "received_at": "2026-12-21T14:00:40.733310+00:00",
      "event_id": "6",
      "data": {
        "type": "assigned",
        "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
        "batch_id": null
      }
    },
    {
      "received_at": "2026-12-21T14:00:40.733328+00:00",
      "event_id": "7",
      "data": {
        "type": "location",
        "lat": 12.901,
        "lng": 77.601,
        "eta_minutes": 1
      }
    },
    {
      "received_at": "2026-12-21T14:00:40.733356+00:00",
      "event_id": "8",
      "data": {
        "type": "status",
        "status": "PICKED_UP"
      }
    },
    {
      "received_at": "2026-12-21T14:00:40.733371+00:00",
      "event_id": "9",
      "data": {
        "type": "status",
        "status": "DELIVERED"
      }
    }
  ],
  "expected_event_assertions": 1,
  "finished_at": "2026-12-21T14:00:41.740175+00:00"
}
```

#### L073 — different customer cannot subscribe to SSE

```json
{
  "call_id": "L073",
  "scenario": "different customer cannot subscribe to SSE",
  "actor_role": "customer",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a/track",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 404,
  "assertion": "different customer cannot subscribe to SSE",
  "started_at": "2026-12-21T14:00:41.740247+00:00",
  "actual_status": 404,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "response_body": {
    "error": "not_found",
    "message": "Order not found"
  },
  "finished_at": "2026-12-21T14:00:41.743776+00:00",
  "result": "PASS"
}
```

#### L074 — create order

```json
{
  "call_id": "L074",
  "scenario": "create order",
  "actor_role": "customer",
  "entities": {
    "customer_id": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders",
    "headers": {
      "Idempotency-Key": "audit-cancel-0571347b-a3f4-4934-8d9e-1262f2b97354",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"restaurant_id\":\"a4eda06e-93cf-403d-9251-dbaa02cc007f\",\"total\":1200,\"lat\":12.9,\"lng\":77.6}"
  },
  "expected": 201,
  "assertion": "create order",
  "started_at": "2026-12-21T14:00:41.743895+00:00",
  "actual_status": 201,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "273"
  },
  "response_body": {
    "id": "a923f53f-bca5-4395-91a1-5079685179d8",
    "customer": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant": "a4eda06e-93cf-403d-9251-dbaa02cc007f",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861641.7461061,
    "items": []
  },
  "finished_at": "2026-12-21T14:00:41.749155+00:00",
  "result": "PASS"
}
```

#### L075 — different customer cannot cancel order

```json
{
  "call_id": "L075",
  "scenario": "different customer cannot cancel order",
  "actor_role": "customer",
  "entities": {
    "order_id": "a923f53f-bca5-4395-91a1-5079685179d8"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/a923f53f-bca5-4395-91a1-5079685179d8/cancel",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 404,
  "assertion": "different customer cannot cancel order",
  "started_at": "2026-12-21T14:00:41.749212+00:00",
  "actual_status": 404,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "response_body": {
    "error": "not_found",
    "message": "Order not found"
  },
  "finished_at": "2026-12-21T14:00:41.762223+00:00",
  "result": "PASS"
}
```

#### L076 — customer cancels own PLACED order

```json
{
  "call_id": "L076",
  "scenario": "customer cancels own PLACED order",
  "actor_role": "customer",
  "entities": {
    "order_id": "a923f53f-bca5-4395-91a1-5079685179d8"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/a923f53f-bca5-4395-91a1-5079685179d8/cancel",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 200,
  "assertion": "cancellation response state",
  "started_at": "2026-12-21T14:00:41.762274+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "response_body": {
    "id": "a923f53f-bca5-4395-91a1-5079685179d8",
    "status": "CANCELLED",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:00:41.767960+00:00",
  "result": "PASS"
}
```

#### L077 — verify cancellation persisted

```json
{
  "call_id": "L077",
  "scenario": "verify cancellation persisted",
  "actor_role": "customer",
  "entities": {
    "order_id": "a923f53f-bca5-4395-91a1-5079685179d8"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/orders/a923f53f-bca5-4395-91a1-5079685179d8",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "cancelled order persisted",
  "started_at": "2026-12-21T14:00:41.767990+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "276"
  },
  "response_body": {
    "id": "a923f53f-bca5-4395-91a1-5079685179d8",
    "customer": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant": "a4eda06e-93cf-403d-9251-dbaa02cc007f",
    "status": "CANCELLED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861641.7461061,
    "items": []
  },
  "finished_at": "2026-12-21T14:00:41.788673+00:00",
  "result": "PASS"
}
```

#### L078 — repeat cancellation rejected

```json
{
  "call_id": "L078",
  "scenario": "repeat cancellation rejected",
  "actor_role": "customer",
  "entities": {
    "order_id": "a923f53f-bca5-4395-91a1-5079685179d8"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/a923f53f-bca5-4395-91a1-5079685179d8/cancel",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 409,
  "assertion": "repeat cancellation rejected",
  "started_at": "2026-12-21T14:00:41.788711+00:00",
  "actual_status": 409,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "response_body": {
    "error": "invalid_transition",
    "message": "Order can no longer be cancelled"
  },
  "finished_at": "2026-12-21T14:00:41.791358+00:00",
  "result": "PASS"
}
```

#### L079 — create order

```json
{
  "call_id": "L079",
  "scenario": "create order",
  "actor_role": "customer",
  "entities": {
    "customer_id": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders",
    "headers": {
      "Idempotency-Key": "audit-invalid-222898a9-4681-4f69-a190-545a33242fc2",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"restaurant_id\":\"a4eda06e-93cf-403d-9251-dbaa02cc007f\",\"total\":1200,\"lat\":12.9,\"lng\":77.6}"
  },
  "expected": 201,
  "assertion": "create order",
  "started_at": "2026-12-21T14:00:41.791428+00:00",
  "actual_status": 201,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "273"
  },
  "response_body": {
    "id": "c06bd192-b101-4a32-a47a-6e2f64d7519a",
    "customer": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant": "a4eda06e-93cf-403d-9251-dbaa02cc007f",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861641.7924411,
    "items": []
  },
  "finished_at": "2026-12-21T14:00:41.794064+00:00",
  "result": "PASS"
}
```

#### L080 — illegal skip transition rejected

```json
{
  "call_id": "L080",
  "scenario": "illegal skip transition rejected",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "c06bd192-b101-4a32-a47a-6e2f64d7519a",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/c06bd192-b101-4a32-a47a-6e2f64d7519a/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"READY\"}"
  },
  "expected": 409,
  "assertion": "illegal skip transition rejected",
  "started_at": "2026-12-21T14:00:41.794101+00:00",
  "actual_status": 409,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "85"
  },
  "response_body": {
    "error": "invalid_transition",
    "message": "Illegal transition or payment not complete"
  },
  "finished_at": "2026-12-21T14:00:41.795896+00:00",
  "result": "PASS"
}
```

#### L081 — payment before legal progression

```json
{
  "call_id": "L081",
  "scenario": "payment before legal progression",
  "actor_role": "provider",
  "entities": {
    "order_id": "c06bd192-b101-4a32-a47a-6e2f64d7519a"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/payments/webhook",
    "headers": {
      "X-Signature": "<REDACTED>",
      "Content-Type": "application/json"
    },
    "body": "{\"id\":\"audit-e11caa9f-e9db-4aae-ab8d-bb90814661b5\",\"type\":\"payment.succeeded\",\"data\":{\"order_id\":\"c06bd192-b101-4a32-a47a-6e2f64d7519a\",\"amount\":1200}}"
  },
  "expected": 200,
  "assertion": "payment before legal progression",
  "started_at": "2026-12-21T14:00:41.795981+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "response_body": {
    "received": true
  },
  "finished_at": "2026-12-21T14:00:41.798338+00:00",
  "result": "PASS"
}
```

#### L082 — status update

```json
{
  "call_id": "L082",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "c06bd192-b101-4a32-a47a-6e2f64d7519a",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/c06bd192-b101-4a32-a47a-6e2f64d7519a/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"ACCEPTED\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:00:41.798368+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "response_body": {
    "id": "c06bd192-b101-4a32-a47a-6e2f64d7519a",
    "status": "ACCEPTED",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:00:41.800495+00:00",
  "result": "PASS"
}
```

#### L083 — cannot deliver directly from ACCEPTED

```json
{
  "call_id": "L083",
  "scenario": "cannot deliver directly from ACCEPTED",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "c06bd192-b101-4a32-a47a-6e2f64d7519a",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/c06bd192-b101-4a32-a47a-6e2f64d7519a/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"DELIVERED\"}"
  },
  "expected": 409,
  "assertion": "cannot deliver directly from ACCEPTED",
  "started_at": "2026-12-21T14:00:41.800519+00:00",
  "actual_status": 409,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "85"
  },
  "response_body": {
    "error": "invalid_transition",
    "message": "Illegal transition or payment not complete"
  },
  "finished_at": "2026-12-21T14:00:41.801756+00:00",
  "result": "PASS"
}
```

#### L084 — create order

```json
{
  "call_id": "L084",
  "scenario": "create order",
  "actor_role": "customer",
  "entities": {
    "customer_id": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders",
    "headers": {
      "Idempotency-Key": "audit-parallel-aa0be03d-9d30-45a3-915a-3c4aa1aa80fb",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"restaurant_id\":\"a4eda06e-93cf-403d-9251-dbaa02cc007f\",\"total\":1200,\"lat\":12.9,\"lng\":77.6}"
  },
  "expected": 201,
  "assertion": "create order",
  "started_at": "2026-12-21T14:00:41.801798+00:00",
  "actual_status": 201,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "273"
  },
  "response_body": {
    "id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4",
    "customer": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant": "a4eda06e-93cf-403d-9251-dbaa02cc007f",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861641.8026729,
    "items": []
  },
  "finished_at": "2026-12-21T14:00:41.803889+00:00",
  "result": "PASS"
}
```

#### L085 — valid mock payment

```json
{
  "call_id": "L085",
  "scenario": "valid mock payment",
  "actor_role": "provider",
  "entities": {
    "order_id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/payments/webhook",
    "headers": {
      "X-Signature": "<REDACTED>",
      "Content-Type": "application/json"
    },
    "body": "{\"id\":\"audit-e4218604-8fd1-4bfe-98b4-4159fab93916\",\"type\":\"payment.succeeded\",\"data\":{\"order_id\":\"6ebf2257-b23a-40a6-8189-03b7be5cf7f4\",\"amount\":1200}}"
  },
  "expected": 200,
  "assertion": "valid mock payment",
  "started_at": "2026-12-21T14:00:41.803945+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "response_body": {
    "received": true
  },
  "finished_at": "2026-12-21T14:00:41.807160+00:00",
  "result": "PASS"
}
```

#### L086 — status update

```json
{
  "call_id": "L086",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/6ebf2257-b23a-40a6-8189-03b7be5cf7f4/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"ACCEPTED\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:00:41.807181+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "response_body": {
    "id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4",
    "status": "ACCEPTED",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:00:41.809116+00:00",
  "result": "PASS"
}
```

#### L087 — status update

```json
{
  "call_id": "L087",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/6ebf2257-b23a-40a6-8189-03b7be5cf7f4/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"READY\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:00:41.809134+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "response_body": {
    "id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4",
    "status": "READY",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:00:41.811166+00:00",
  "result": "PASS"
}
```

#### L088 — poll rider offers

```json
{
  "call_id": "L088",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
    "order_id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:41.811179+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:41.812549+00:00",
  "result": "PASS"
}
```

#### L089 — poll rider offers

```json
{
  "call_id": "L089",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "43e996e3-fb93-4c3c-8899-2b6350b1fcb9",
    "order_id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/43e996e3-fb93-4c3c-8899-2b6350b1fcb9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:41.812561+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "114"
  },
  "response_body": {
    "offers": [
      {
        "offer_id": "668b2def-7dd9-4a87-b844-c8a4c65c2f4a",
        "order_id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4"
      }
    ]
  },
  "finished_at": "2026-12-21T14:00:41.813839+00:00",
  "result": "PASS"
}
```

#### L090 — poll rider offers

```json
{
  "call_id": "L090",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "8e5dd7c5-494c-440f-8e9a-1e452d64fdf9",
    "order_id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/8e5dd7c5-494c-440f-8e9a-1e452d64fdf9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:41.813850+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:41.815589+00:00",
  "result": "PASS"
}
```

#### L091 — poll rider offers

```json
{
  "call_id": "L091",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "cd7bf803-854d-47fb-b400-f9db52e56822",
    "order_id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/cd7bf803-854d-47fb-b400-f9db52e56822/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:41.815600+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:41.817007+00:00",
  "result": "PASS"
}
```

#### L092 — poll rider offers

```json
{
  "call_id": "L092",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "67756975-7e14-4be8-a594-0881e596c4fe",
    "order_id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/67756975-7e14-4be8-a594-0881e596c4fe/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:41.817018+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:41.818148+00:00",
  "result": "PASS"
}
```

#### L094 — parallel acceptance race

```json
{
  "call_id": "L094",
  "scenario": "parallel acceptance race",
  "actor_role": "rider",
  "entities": {
    "order_id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4",
    "rider_id": "43e996e3-fb93-4c3c-8899-2b6350b1fcb9",
    "offer_id": "668b2def-7dd9-4a87-b844-c8a4c65c2f4a"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/riders/43e996e3-fb93-4c3c-8899-2b6350b1fcb9/offers/668b2def-7dd9-4a87-b844-c8a4c65c2f4a/accept",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": null,
  "assertion": "parallel acceptance race",
  "started_at": "2026-12-21T14:00:41.829144+00:00",
  "actual_status": 409,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "74"
  },
  "response_body": {
    "error": "offer_unavailable",
    "message": "Offer expired or already claimed"
  },
  "finished_at": "2026-12-21T14:00:41.831973+00:00",
  "result": "PASS"
}
```

#### L093 — parallel acceptance race

```json
{
  "call_id": "L093",
  "scenario": "parallel acceptance race",
  "actor_role": "rider",
  "entities": {
    "order_id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4",
    "rider_id": "43e996e3-fb93-4c3c-8899-2b6350b1fcb9",
    "offer_id": "668b2def-7dd9-4a87-b844-c8a4c65c2f4a"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/riders/43e996e3-fb93-4c3c-8899-2b6350b1fcb9/offers/668b2def-7dd9-4a87-b844-c8a4c65c2f4a/accept",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": null,
  "assertion": "parallel accepts yielded one success and one conflict",
  "started_at": "2026-12-21T14:00:41.828922+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "121"
  },
  "response_body": {
    "order_id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4",
    "order_ids": [
      "6ebf2257-b23a-40a6-8189-03b7be5cf7f4"
    ],
    "status": "READY"
  },
  "finished_at": "2026-12-21T14:00:41.833170+00:00",
  "result": "PASS"
}
```

#### L095 — status update

```json
{
  "call_id": "L095",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/6ebf2257-b23a-40a6-8189-03b7be5cf7f4/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"PICKED_UP\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:00:41.833312+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "response_body": {
    "id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4",
    "status": "PICKED_UP",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:00:41.835378+00:00",
  "result": "PASS"
}
```

#### L096 — status update

```json
{
  "call_id": "L096",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/6ebf2257-b23a-40a6-8189-03b7be5cf7f4/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"DELIVERED\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:00:41.835401+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "response_body": {
    "id": "6ebf2257-b23a-40a6-8189-03b7be5cf7f4",
    "status": "DELIVERED",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:00:41.837503+00:00",
  "result": "PASS"
}
```

#### L097 — create order

```json
{
  "call_id": "L097",
  "scenario": "create order",
  "actor_role": "customer",
  "entities": {
    "customer_id": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders",
    "headers": {
      "Idempotency-Key": "audit-timeout-888e3b50-a0ea-4b8f-9ed7-35d48c5dcb05",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"restaurant_id\":\"a4eda06e-93cf-403d-9251-dbaa02cc007f\",\"total\":1200,\"lat\":12.9,\"lng\":77.6}"
  },
  "expected": 201,
  "assertion": "create order",
  "started_at": "2026-12-21T14:00:41.837547+00:00",
  "actual_status": 201,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "response_body": {
    "id": "bcb88adb-661e-4878-917f-afeaaab7f477",
    "customer": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant": "a4eda06e-93cf-403d-9251-dbaa02cc007f",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861641.838468,
    "items": []
  },
  "finished_at": "2026-12-21T14:00:41.839791+00:00",
  "result": "PASS"
}
```

#### L098 — valid mock payment

```json
{
  "call_id": "L098",
  "scenario": "valid mock payment",
  "actor_role": "provider",
  "entities": {
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/payments/webhook",
    "headers": {
      "X-Signature": "<REDACTED>",
      "Content-Type": "application/json"
    },
    "body": "{\"id\":\"audit-6febefe7-adc9-40b5-a277-615db89288e9\",\"type\":\"payment.succeeded\",\"data\":{\"order_id\":\"bcb88adb-661e-4878-917f-afeaaab7f477\",\"amount\":1200}}"
  },
  "expected": 200,
  "assertion": "valid mock payment",
  "started_at": "2026-12-21T14:00:41.839842+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "response_body": {
    "received": true
  },
  "finished_at": "2026-12-21T14:00:41.842957+00:00",
  "result": "PASS"
}
```

#### L099 — status update

```json
{
  "call_id": "L099",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/bcb88adb-661e-4878-917f-afeaaab7f477/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"ACCEPTED\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:00:41.842977+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "response_body": {
    "id": "bcb88adb-661e-4878-917f-afeaaab7f477",
    "status": "ACCEPTED",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:00:41.845028+00:00",
  "result": "PASS"
}
```

#### L100 — status update

```json
{
  "call_id": "L100",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/bcb88adb-661e-4878-917f-afeaaab7f477/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"READY\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:00:41.845045+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "response_body": {
    "id": "bcb88adb-661e-4878-917f-afeaaab7f477",
    "status": "READY",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:00:41.847059+00:00",
  "result": "PASS"
}
```

#### L101 — poll rider offers

```json
{
  "call_id": "L101",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:41.847071+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:41.848439+00:00",
  "result": "PASS"
}
```

#### L102 — poll rider offers

```json
{
  "call_id": "L102",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "43e996e3-fb93-4c3c-8899-2b6350b1fcb9",
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/43e996e3-fb93-4c3c-8899-2b6350b1fcb9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:41.848451+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "114"
  },
  "response_body": {
    "offers": [
      {
        "offer_id": "f6feddd9-43e3-4108-9e88-36c692a29d1d",
        "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477"
      }
    ]
  },
  "finished_at": "2026-12-21T14:00:41.849578+00:00",
  "result": "PASS"
}
```

#### L103 — poll rider offers

```json
{
  "call_id": "L103",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "8e5dd7c5-494c-440f-8e9a-1e452d64fdf9",
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/8e5dd7c5-494c-440f-8e9a-1e452d64fdf9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:41.849590+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:41.851324+00:00",
  "result": "PASS"
}
```

#### L104 — poll rider offers

```json
{
  "call_id": "L104",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "cd7bf803-854d-47fb-b400-f9db52e56822",
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/cd7bf803-854d-47fb-b400-f9db52e56822/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:41.851335+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:41.852825+00:00",
  "result": "PASS"
}
```

#### L105 — poll rider offers

```json
{
  "call_id": "L105",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "67756975-7e14-4be8-a594-0881e596c4fe",
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/67756975-7e14-4be8-a594-0881e596c4fe/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:00:41.852836+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:00:41 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:00:41.853892+00:00",
  "result": "PASS"
}
```

#### L106 — poll rider offers

```json
{
  "call_id": "L106",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:01:12.858800+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:01:12.865534+00:00",
  "result": "PASS"
}
```

#### L107 — poll rider offers

```json
{
  "call_id": "L107",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "43e996e3-fb93-4c3c-8899-2b6350b1fcb9",
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/43e996e3-fb93-4c3c-8899-2b6350b1fcb9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:01:12.865599+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:01:12.868988+00:00",
  "result": "PASS"
}
```

#### L108 — poll rider offers

```json
{
  "call_id": "L108",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "8e5dd7c5-494c-440f-8e9a-1e452d64fdf9",
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/8e5dd7c5-494c-440f-8e9a-1e452d64fdf9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:01:12.869046+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "114"
  },
  "response_body": {
    "offers": [
      {
        "offer_id": "0c78f3ac-d59a-4862-b0c2-c7e98fc1e926",
        "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477"
      }
    ]
  },
  "finished_at": "2026-12-21T14:01:12.871964+00:00",
  "result": "PASS"
}
```

#### L109 — poll rider offers

```json
{
  "call_id": "L109",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "cd7bf803-854d-47fb-b400-f9db52e56822",
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/cd7bf803-854d-47fb-b400-f9db52e56822/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:01:12.872003+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:01:12.874138+00:00",
  "result": "PASS"
}
```

#### L110 — poll rider offers

```json
{
  "call_id": "L110",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "67756975-7e14-4be8-a594-0881e596c4fe",
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/67756975-7e14-4be8-a594-0881e596c4fe/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:01:12.874201+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:01:12.876128+00:00",
  "result": "PASS"
}
```

#### L111 — timed-out rider late accept rejected after reassignment

```json
{
  "call_id": "L111",
  "scenario": "timed-out rider late accept rejected after reassignment",
  "actor_role": "rider",
  "entities": {
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477",
    "rider_id": "43e996e3-fb93-4c3c-8899-2b6350b1fcb9",
    "offer_id": "f6feddd9-43e3-4108-9e88-36c692a29d1d"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/riders/43e996e3-fb93-4c3c-8899-2b6350b1fcb9/offers/f6feddd9-43e3-4108-9e88-36c692a29d1d/accept",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 409,
  "assertion": "timed-out rider late accept rejected after reassignment",
  "started_at": "2026-12-21T14:01:12.876236+00:00",
  "actual_status": 409,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "74"
  },
  "response_body": {
    "error": "offer_unavailable",
    "message": "Offer expired or already claimed"
  },
  "finished_at": "2026-12-21T14:01:12.878351+00:00",
  "result": "PASS"
}
```

#### L112 — next eligible rider accepts reassigned offer

```json
{
  "call_id": "L112",
  "scenario": "next eligible rider accepts reassigned offer",
  "actor_role": "rider",
  "entities": {
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477",
    "rider_id": "8e5dd7c5-494c-440f-8e9a-1e452d64fdf9",
    "offer_id": "0c78f3ac-d59a-4862-b0c2-c7e98fc1e926"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/riders/8e5dd7c5-494c-440f-8e9a-1e452d64fdf9/offers/0c78f3ac-d59a-4862-b0c2-c7e98fc1e926/accept",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 200,
  "assertion": "next eligible rider accepts reassigned offer",
  "started_at": "2026-12-21T14:01:12.878387+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "121"
  },
  "response_body": {
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477",
    "order_ids": [
      "bcb88adb-661e-4878-917f-afeaaab7f477"
    ],
    "status": "READY"
  },
  "finished_at": "2026-12-21T14:01:12.882398+00:00",
  "result": "PASS"
}
```

#### L113 — status update

```json
{
  "call_id": "L113",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/bcb88adb-661e-4878-917f-afeaaab7f477/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"PICKED_UP\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:01:12.882439+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "response_body": {
    "id": "bcb88adb-661e-4878-917f-afeaaab7f477",
    "status": "PICKED_UP",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:01:12.886965+00:00",
  "result": "PASS"
}
```

#### L114 — status update

```json
{
  "call_id": "L114",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "bcb88adb-661e-4878-917f-afeaaab7f477",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/bcb88adb-661e-4878-917f-afeaaab7f477/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"DELIVERED\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:01:12.887014+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "response_body": {
    "id": "bcb88adb-661e-4878-917f-afeaaab7f477",
    "status": "DELIVERED",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:01:12.890179+00:00",
  "result": "PASS"
}
```

#### L115 — create order

```json
{
  "call_id": "L115",
  "scenario": "create order",
  "actor_role": "customer",
  "entities": {
    "customer_id": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders",
    "headers": {
      "Idempotency-Key": "audit-capacity-5a9a0044-d291-480e-964b-76127541b48f",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"restaurant_id\":\"a4eda06e-93cf-403d-9251-dbaa02cc007f\",\"total\":1200,\"lat\":12.9,\"lng\":77.6}"
  },
  "expected": 201,
  "assertion": "create order",
  "started_at": "2026-12-21T14:01:12.890312+00:00",
  "actual_status": 201,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "response_body": {
    "id": "62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0",
    "customer": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant": "a4eda06e-93cf-403d-9251-dbaa02cc007f",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861672.891853,
    "items": []
  },
  "finished_at": "2026-12-21T14:01:12.894036+00:00",
  "result": "PASS"
}
```

#### L116 — valid mock payment

```json
{
  "call_id": "L116",
  "scenario": "valid mock payment",
  "actor_role": "provider",
  "entities": {
    "order_id": "62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/payments/webhook",
    "headers": {
      "X-Signature": "<REDACTED>",
      "Content-Type": "application/json"
    },
    "body": "{\"id\":\"audit-60ead704-b02e-4f17-bbda-2aa18ae5fc68\",\"type\":\"payment.succeeded\",\"data\":{\"order_id\":\"62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0\",\"amount\":1200}}"
  },
  "expected": 200,
  "assertion": "valid mock payment",
  "started_at": "2026-12-21T14:01:12.894211+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "response_body": {
    "received": true
  },
  "finished_at": "2026-12-21T14:01:12.897047+00:00",
  "result": "PASS"
}
```

#### L117 — status update

```json
{
  "call_id": "L117",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"ACCEPTED\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:01:12.897079+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "response_body": {
    "id": "62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0",
    "status": "ACCEPTED",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:01:12.900895+00:00",
  "result": "PASS"
}
```

#### L118 — status update

```json
{
  "call_id": "L118",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"READY\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:01:12.900941+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "response_body": {
    "id": "62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0",
    "status": "READY",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:01:12.904048+00:00",
  "result": "PASS"
}
```

#### L119 — poll rider offers

```json
{
  "call_id": "L119",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
    "order_id": "62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:01:12.904077+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:01:12.905985+00:00",
  "result": "PASS"
}
```

#### L120 — poll rider offers

```json
{
  "call_id": "L120",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "43e996e3-fb93-4c3c-8899-2b6350b1fcb9",
    "order_id": "62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/43e996e3-fb93-4c3c-8899-2b6350b1fcb9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:01:12.906006+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "114"
  },
  "response_body": {
    "offers": [
      {
        "offer_id": "90ff78bc-513c-4f4f-a138-b72ed0b83b71",
        "order_id": "62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0"
      }
    ]
  },
  "finished_at": "2026-12-21T14:01:12.907478+00:00",
  "result": "PASS"
}
```

#### L121 — poll rider offers

```json
{
  "call_id": "L121",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "8e5dd7c5-494c-440f-8e9a-1e452d64fdf9",
    "order_id": "62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/8e5dd7c5-494c-440f-8e9a-1e452d64fdf9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:01:12.907494+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:01:12.909434+00:00",
  "result": "PASS"
}
```

#### L122 — poll rider offers

```json
{
  "call_id": "L122",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "cd7bf803-854d-47fb-b400-f9db52e56822",
    "order_id": "62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/cd7bf803-854d-47fb-b400-f9db52e56822/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:01:12.909448+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:01:12.911054+00:00",
  "result": "PASS"
}
```

#### L123 — poll rider offers

```json
{
  "call_id": "L123",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "67756975-7e14-4be8-a594-0881e596c4fe",
    "order_id": "62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/67756975-7e14-4be8-a594-0881e596c4fe/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:01:12.911066+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:01:12.912233+00:00",
  "result": "PASS"
}
```

#### L124 — capacity-full rider offer acceptance rejected

```json
{
  "call_id": "L124",
  "scenario": "capacity-full rider offer acceptance rejected",
  "actor_role": "rider",
  "entities": {
    "order_id": "62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0",
    "rider_id": "43e996e3-fb93-4c3c-8899-2b6350b1fcb9",
    "offer_id": "90ff78bc-513c-4f4f-a138-b72ed0b83b71"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/riders/43e996e3-fb93-4c3c-8899-2b6350b1fcb9/offers/90ff78bc-513c-4f4f-a138-b72ed0b83b71/accept",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 409,
  "assertion": "capacity-full rider offer acceptance rejected",
  "started_at": "2026-12-21T14:01:12.913110+00:00",
  "actual_status": 409,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "70"
  },
  "response_body": {
    "error": "assignment_conflict",
    "message": "Order or rider unavailable"
  },
  "finished_at": "2026-12-21T14:01:12.914370+00:00",
  "result": "PASS"
}
```

#### L125 — create order

```json
{
  "call_id": "L125",
  "scenario": "create order",
  "actor_role": "customer",
  "entities": {
    "customer_id": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders",
    "headers": {
      "Idempotency-Key": "audit-offline-3c8e0916-9a53-4134-99b7-8a5ff97a6542",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"restaurant_id\":\"a4eda06e-93cf-403d-9251-dbaa02cc007f\",\"total\":1200,\"lat\":12.9,\"lng\":77.6}"
  },
  "expected": 201,
  "assertion": "create order",
  "started_at": "2026-12-21T14:01:12.915112+00:00",
  "actual_status": 201,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "273"
  },
  "response_body": {
    "id": "f51d7e58-8d88-4012-8a87-186d4a4a8504",
    "customer": "966ed157-d5b5-4c46-af81-f538e852aa80",
    "restaurant": "a4eda06e-93cf-403d-9251-dbaa02cc007f",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861672.9161012,
    "items": []
  },
  "finished_at": "2026-12-21T14:01:12.917344+00:00",
  "result": "PASS"
}
```

#### L126 — valid mock payment

```json
{
  "call_id": "L126",
  "scenario": "valid mock payment",
  "actor_role": "provider",
  "entities": {
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/payments/webhook",
    "headers": {
      "X-Signature": "<REDACTED>",
      "Content-Type": "application/json"
    },
    "body": "{\"id\":\"audit-c19d0e53-d6ff-4ce9-b060-7c306688b7e1\",\"type\":\"payment.succeeded\",\"data\":{\"order_id\":\"f51d7e58-8d88-4012-8a87-186d4a4a8504\",\"amount\":1200}}"
  },
  "expected": 200,
  "assertion": "valid mock payment",
  "started_at": "2026-12-21T14:01:12.918038+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "response_body": {
    "received": true
  },
  "finished_at": "2026-12-21T14:01:12.922159+00:00",
  "result": "PASS"
}
```

#### L127 — status update

```json
{
  "call_id": "L127",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/f51d7e58-8d88-4012-8a87-186d4a4a8504/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"ACCEPTED\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:01:12.922183+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "response_body": {
    "id": "f51d7e58-8d88-4012-8a87-186d4a4a8504",
    "status": "ACCEPTED",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:01:12.927798+00:00",
  "result": "PASS"
}
```

#### L128 — status update

```json
{
  "call_id": "L128",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/f51d7e58-8d88-4012-8a87-186d4a4a8504/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"READY\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:01:12.927833+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:12 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "response_body": {
    "id": "f51d7e58-8d88-4012-8a87-186d4a4a8504",
    "status": "READY",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:01:12.932290+00:00",
  "result": "PASS"
}
```

#### L129 — offline rider has no offers

```json
{
  "call_id": "L129",
  "scenario": "offline rider has no offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "offline rider has no offers",
  "started_at": "2026-12-21T14:01:13.435527+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:01:13.437632+00:00",
  "result": "PASS"
}
```

#### L130 — offline rider has no offers

```json
{
  "call_id": "L130",
  "scenario": "offline rider has no offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "43e996e3-fb93-4c3c-8899-2b6350b1fcb9",
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/43e996e3-fb93-4c3c-8899-2b6350b1fcb9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "offline rider has no offers",
  "started_at": "2026-12-21T14:01:13.437659+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "114"
  },
  "response_body": {
    "offers": [
      {
        "offer_id": "90ff78bc-513c-4f4f-a138-b72ed0b83b71",
        "order_id": "62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0"
      }
    ]
  },
  "finished_at": "2026-12-21T14:01:13.438964+00:00",
  "result": "PASS"
}
```

#### L131 — offline rider has no offers

```json
{
  "call_id": "L131",
  "scenario": "offline rider has no offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "8e5dd7c5-494c-440f-8e9a-1e452d64fdf9",
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/8e5dd7c5-494c-440f-8e9a-1e452d64fdf9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "offline rider has no offers",
  "started_at": "2026-12-21T14:01:13.438982+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:01:13.440329+00:00",
  "result": "PASS"
}
```

#### L132 — offline rider has no offers

```json
{
  "call_id": "L132",
  "scenario": "offline rider has no offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "cd7bf803-854d-47fb-b400-f9db52e56822",
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/cd7bf803-854d-47fb-b400-f9db52e56822/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "offline rider has no offers",
  "started_at": "2026-12-21T14:01:13.440349+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:01:13.441587+00:00",
  "result": "PASS"
}
```

#### L133 — offline rider has no offers

```json
{
  "call_id": "L133",
  "scenario": "offline rider has no offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "67756975-7e14-4be8-a594-0881e596c4fe",
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/67756975-7e14-4be8-a594-0881e596c4fe/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "offline rider has no offers",
  "started_at": "2026-12-21T14:01:13.441601+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:01:13.442837+00:00",
  "result": "PASS"
}
```

#### L134 — fresh ping restores rider eligibility

```json
{
  "call_id": "L134",
  "scenario": "fresh ping restores rider eligibility",
  "actor_role": "rider",
  "entities": {
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504",
    "rider_id": "cd7bf803-854d-47fb-b400-f9db52e56822"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/riders/cd7bf803-854d-47fb-b400-f9db52e56822/location",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"lat\":12.9,\"lng\":77.6}"
  },
  "expected": 200,
  "assertion": "fresh ping restores rider eligibility",
  "started_at": "2026-12-21T14:01:13.442876+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "50"
  },
  "response_body": {
    "accepted": true,
    "received_at": 1797861673.4433322
  },
  "finished_at": "2026-12-21T14:01:13.450115+00:00",
  "result": "PASS"
}
```

#### L135 — poll rider offers

```json
{
  "call_id": "L135",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "9c99b5f3-1530-4af0-9f8f-f54940482efc",
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/9c99b5f3-1530-4af0-9f8f-f54940482efc/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:01:13.450133+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:01:13.451899+00:00",
  "result": "PASS"
}
```

#### L136 — poll rider offers

```json
{
  "call_id": "L136",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "43e996e3-fb93-4c3c-8899-2b6350b1fcb9",
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/43e996e3-fb93-4c3c-8899-2b6350b1fcb9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:01:13.451918+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "114"
  },
  "response_body": {
    "offers": [
      {
        "offer_id": "90ff78bc-513c-4f4f-a138-b72ed0b83b71",
        "order_id": "62c65549-cfd1-4fdf-bc74-9c84e3d0d0d0"
      }
    ]
  },
  "finished_at": "2026-12-21T14:01:13.453636+00:00",
  "result": "PASS"
}
```

#### L137 — poll rider offers

```json
{
  "call_id": "L137",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "8e5dd7c5-494c-440f-8e9a-1e452d64fdf9",
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/8e5dd7c5-494c-440f-8e9a-1e452d64fdf9/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:01:13.453653+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:01:13.455082+00:00",
  "result": "PASS"
}
```

#### L138 — poll rider offers

```json
{
  "call_id": "L138",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "cd7bf803-854d-47fb-b400-f9db52e56822",
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/cd7bf803-854d-47fb-b400-f9db52e56822/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:01:13.455098+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "114"
  },
  "response_body": {
    "offers": [
      {
        "offer_id": "8c49448f-18c4-4a28-9d4d-c4a9d38e02b3",
        "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504"
      }
    ]
  },
  "finished_at": "2026-12-21T14:01:13.456734+00:00",
  "result": "PASS"
}
```

#### L139 — poll rider offers

```json
{
  "call_id": "L139",
  "scenario": "poll rider offers",
  "actor_role": "rider",
  "entities": {
    "rider_id": "67756975-7e14-4be8-a594-0881e596c4fe",
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504"
  },
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/api/riders/67756975-7e14-4be8-a594-0881e596c4fe/offers",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 200,
  "assertion": "poll rider offers",
  "started_at": "2026-12-21T14:01:13.456747+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "response_body": {
    "offers": []
  },
  "finished_at": "2026-12-21T14:01:13.457794+00:00",
  "result": "PASS"
}
```

#### L140 — fresh rider accepts after offline check

```json
{
  "call_id": "L140",
  "scenario": "fresh rider accepts after offline check",
  "actor_role": "rider",
  "entities": {
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504",
    "rider_id": "cd7bf803-854d-47fb-b400-f9db52e56822",
    "offer_id": "8c49448f-18c4-4a28-9d4d-c4a9d38e02b3"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/riders/cd7bf803-854d-47fb-b400-f9db52e56822/offers/8c49448f-18c4-4a28-9d4d-c4a9d38e02b3/accept",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 200,
  "assertion": "fresh rider accepts after offline check",
  "started_at": "2026-12-21T14:01:13.457826+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "121"
  },
  "response_body": {
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504",
    "order_ids": [
      "f51d7e58-8d88-4012-8a87-186d4a4a8504"
    ],
    "status": "READY"
  },
  "finished_at": "2026-12-21T14:01:13.460068+00:00",
  "result": "PASS"
}
```

#### L141 — status update

```json
{
  "call_id": "L141",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/f51d7e58-8d88-4012-8a87-186d4a4a8504/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"PICKED_UP\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:01:13.460095+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "response_body": {
    "id": "f51d7e58-8d88-4012-8a87-186d4a4a8504",
    "status": "PICKED_UP",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:01:13.462373+00:00",
  "result": "PASS"
}
```

#### L142 — status update

```json
{
  "call_id": "L142",
  "scenario": "status update",
  "actor_role": "restaurant",
  "entities": {
    "order_id": "f51d7e58-8d88-4012-8a87-186d4a4a8504",
    "restaurant_id": "a4eda06e-93cf-403d-9251-dbaa02cc007f"
  },
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/api/orders/f51d7e58-8d88-4012-8a87-186d4a4a8504/status",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{\"status\":\"DELIVERED\"}"
  },
  "expected": 200,
  "assertion": "status update",
  "started_at": "2026-12-21T14:01:13.462406+00:00",
  "actual_status": 200,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "response_body": {
    "id": "f51d7e58-8d88-4012-8a87-186d4a4a8504",
    "status": "DELIVERED",
    "total": 1200
  },
  "finished_at": "2026-12-21T14:01:13.464654+00:00",
  "result": "PASS"
}
```

#### L143 — PUT unsupported by registered handler

```json
{
  "call_id": "L143",
  "scenario": "PUT unsupported by registered handler",
  "actor_role": "customer",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "PUT",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 501,
  "assertion": "PUT unsupported by registered handler",
  "started_at": "2026-12-21T14:01:13.464680+00:00",
  "actual_status": 501,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Connection": "close",
    "Content-Type": "text/html;charset=utf-8",
    "Content-Length": "481"
  },
  "response_body": "<!DOCTYPE HTML>\n<html lang=\"en\">\n    <head>\n        <meta charset=\"utf-8\">\n        <style type=\"text/css\">\n            :root {\n                color-scheme: light dark;\n            }\n        </style>\n        <title>Error response</title>\n    </head>\n    <body>\n        <h1>Error response</h1>\n        <p>Error code: 501</p>\n        <p>Message: Unsupported method ('PUT').</p>\n        <p>Error code explanation: 501 - Server does not support this operation.</p>\n    </body>\n</html>\n",
  "finished_at": "2026-12-21T14:01:13.465401+00:00",
  "result": "PASS"
}
```

#### L144 — PATCH unsupported by registered handler

```json
{
  "call_id": "L144",
  "scenario": "PATCH unsupported by registered handler",
  "actor_role": "customer",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "PATCH",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 501,
  "assertion": "PATCH unsupported by registered handler",
  "started_at": "2026-12-21T14:01:13.465421+00:00",
  "actual_status": 501,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Connection": "close",
    "Content-Type": "text/html;charset=utf-8",
    "Content-Length": "483"
  },
  "response_body": "<!DOCTYPE HTML>\n<html lang=\"en\">\n    <head>\n        <meta charset=\"utf-8\">\n        <style type=\"text/css\">\n            :root {\n                color-scheme: light dark;\n            }\n        </style>\n        <title>Error response</title>\n    </head>\n    <body>\n        <h1>Error response</h1>\n        <p>Error code: 501</p>\n        <p>Message: Unsupported method ('PATCH').</p>\n        <p>Error code explanation: 501 - Server does not support this operation.</p>\n    </body>\n</html>\n",
  "finished_at": "2026-12-21T14:01:13.466002+00:00",
  "result": "PASS"
}
```

#### L145 — DELETE unsupported by registered handler

```json
{
  "call_id": "L145",
  "scenario": "DELETE unsupported by registered handler",
  "actor_role": "customer",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "DELETE",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 501,
  "assertion": "DELETE unsupported by registered handler",
  "started_at": "2026-12-21T14:01:13.466026+00:00",
  "actual_status": 501,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Connection": "close",
    "Content-Type": "text/html;charset=utf-8",
    "Content-Length": "484"
  },
  "response_body": "<!DOCTYPE HTML>\n<html lang=\"en\">\n    <head>\n        <meta charset=\"utf-8\">\n        <style type=\"text/css\">\n            :root {\n                color-scheme: light dark;\n            }\n        </style>\n        <title>Error response</title>\n    </head>\n    <body>\n        <h1>Error response</h1>\n        <p>Error code: 501</p>\n        <p>Message: Unsupported method ('DELETE').</p>\n        <p>Error code explanation: 501 - Server does not support this operation.</p>\n    </body>\n</html>\n",
  "finished_at": "2026-12-21T14:01:13.466595+00:00",
  "result": "PASS"
}
```

#### L146 — HEAD unsupported by registered handler

```json
{
  "call_id": "L146",
  "scenario": "HEAD unsupported by registered handler",
  "actor_role": "customer",
  "entities": {
    "order_id": "b45a79ed-e793-4240-99ff-7d4e58fd807a"
  },
  "request": {
    "method": "HEAD",
    "url": "http://127.0.0.1:39211/api/orders/b45a79ed-e793-4240-99ff-7d4e58fd807a",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 501,
  "assertion": "HEAD unsupported by registered handler",
  "started_at": "2026-12-21T14:01:13.466619+00:00",
  "actual_status": 501,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Connection": "close",
    "Content-Type": "text/html;charset=utf-8",
    "Content-Length": "482"
  },
  "response_body": "empty body",
  "finished_at": "2026-12-21T14:01:13.467094+00:00",
  "result": "PASS"
}
```

#### L147 — unknown route not found

```json
{
  "call_id": "L147",
  "scenario": "unknown route not found",
  "actor_role": "customer",
  "entities": {},
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39211/not-a-route",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "expected": 404,
  "assertion": "unknown route not found",
  "started_at": "2026-12-21T14:01:13.467106+00:00",
  "actual_status": 404,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "response_body": {
    "error": "not_found",
    "message": "Route not found"
  },
  "finished_at": "2026-12-21T14:01:13.467598+00:00",
  "result": "PASS"
}
```

#### L148 — unknown POST route not found

```json
{
  "call_id": "L148",
  "scenario": "unknown POST route not found",
  "actor_role": "customer",
  "entities": {},
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39211/not-a-route",
    "headers": {
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>"
    },
    "body": "{}"
  },
  "expected": 404,
  "assertion": "unknown POST route not found",
  "started_at": "2026-12-21T14:01:13.467616+00:00",
  "actual_status": 404,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:13 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "response_body": {
    "error": "not_found",
    "message": "Route not found"
  },
  "finished_at": "2026-12-21T14:01:13.468136+00:00",
  "result": "PASS"
}
```

### Automated suite HTTP calls

#### SUITE-0001 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/health",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.338329+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "15"
  },
  "actual_status": 200,
  "finished_at": "2026-12-21T14:01:49.340814+00:00",
  "result": "CAPTURED",
  "call_id": "SUITE-0001",
  "response_body": "empty body"
}
```

#### SUITE-0002 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 3, \"restaurants\": 1, \"customers\": 2, \"near\": {\"lat\": 12.9, \"lng\": 77.6}, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:01:49.341130+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1686"
  },
  "actual_status": 201,
  "call_id": "SUITE-0002",
  "response_body": {
    "riders": [
      {
        "id": "e73a3d2c-b4a3-4b25-97ec-b892300e934a",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "4c4024e2-d2e0-42a8-9516-006877f27e63",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "e54d5e39-dacf-4a69-bf01-5c28a7d6db66",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "19d4db3f-2545-49d3-b3b0-69c1ff27262b",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "64336c24-0a6d-4ca6-921e-e324bc83b633",
        "token": "<REDACTED>"
      },
      {
        "id": "abc401c6-6ec8-458e-bffa-58d08eb10724",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0003 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 3, \"restaurants\": 1, \"customers\": 2, \"near\": {\"lat\": 12.9, \"lng\": 77.6}, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:01:49.348262+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1686"
  },
  "actual_status": 201,
  "call_id": "SUITE-0003",
  "response_body": {
    "riders": [
      {
        "id": "6cfcfa03-9e75-458a-9f6a-7479370776ab",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "61815b4d-22a2-485e-996d-a6040818bf0d",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "99a3e536-bffb-44c1-b29a-9d8f1748e2f3",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "962c1a40-84b7-4296-a4a4-d3f5c607bdc6",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "1bd8fe7f-1bb2-42e8-9f2d-5a271681a9e4",
        "token": "<REDACTED>"
      },
      {
        "id": "5eb84593-2d0f-447d-9aeb-2a84a75754ee",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0004 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "2",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{}"
  },
  "started_at": "2026-12-21T14:01:49.352811+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "60"
  },
  "actual_status": 401,
  "call_id": "SUITE-0004",
  "response_body": {
    "error": "unauthorized",
    "message": "Authentication required"
  }
}
```

#### SUITE-0005 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "70",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 999, \"restaurants\": 0, \"customers\": 0, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:01:49.353702+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "65"
  },
  "actual_status": 400,
  "call_id": "SUITE-0005",
  "response_body": {
    "error": "invalid_request",
    "message": "Request validation failed"
  }
}
```

#### SUITE-0006 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "key-1797861709354332000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"962c1a40-84b7-4296-a4a4-d3f5c607bdc6\", \"total\": 1200, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:01:49.354388+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "actual_status": 201,
  "call_id": "SUITE-0006",
  "response_body": {
    "id": "aeded887-efd8-4452-bd70-952bd3c6c9ae",
    "customer": "1bd8fe7f-1bb2-42e8-9f2d-5a271681a9e4",
    "restaurant": "962c1a40-84b7-4296-a4a4-d3f5c607bdc6",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861709.355594,
    "items": []
  }
}
```

#### SUITE-0007 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "key-1797861709354332000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"962c1a40-84b7-4296-a4a4-d3f5c607bdc6\", \"total\": 1300, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:01:49.358509+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "90"
  },
  "actual_status": 409,
  "call_id": "SUITE-0007",
  "response_body": {
    "error": "idempotency_conflict",
    "message": "Key was already used with a different request"
  }
}
```

#### SUITE-0008 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/orders/aeded887-efd8-4452-bd70-952bd3c6c9ae",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.360413+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 404,
  "call_id": "SUITE-0008",
  "response_body": {
    "error": "not_found",
    "message": "Order not found"
  }
}
```

#### SUITE-0009 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/6cfcfa03-9e75-458a-9f6a-7479370776ab/location",
    "headers": {
      "Content-Length": "21",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 91, \"lng\": 0}"
  },
  "started_at": "2026-12-21T14:01:49.362309+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "65"
  },
  "actual_status": 400,
  "call_id": "SUITE-0009",
  "response_body": {
    "error": "invalid_request",
    "message": "Request validation failed"
  }
}
```

#### SUITE-0010 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/6cfcfa03-9e75-458a-9f6a-7479370776ab/location",
    "headers": {
      "Content-Length": "20",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 0, \"lng\": 0}"
  },
  "started_at": "2026-12-21T14:01:49.363072+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "43"
  },
  "actual_status": 403,
  "call_id": "SUITE-0010",
  "response_body": {
    "error": "forbidden",
    "message": "Forbidden"
  }
}
```

#### SUITE-0011 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/aeded887-efd8-4452-bd70-952bd3c6c9ae/status",
    "headers": {
      "Content-Length": "19",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"READY\"}"
  },
  "started_at": "2026-12-21T14:01:49.363802+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "85"
  },
  "actual_status": 409,
  "call_id": "SUITE-0011",
  "response_body": {
    "error": "invalid_transition",
    "message": "Illegal transition or payment not complete"
  }
}
```

#### SUITE-0012 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/aeded887-efd8-4452-bd70-952bd3c6c9ae/cancel",
    "headers": {
      "Content-Length": "2",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{}"
  },
  "started_at": "2026-12-21T14:01:49.365260+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "43"
  },
  "actual_status": 403,
  "call_id": "SUITE-0012",
  "response_body": {
    "error": "forbidden",
    "message": "Forbidden"
  }
}
```

#### SUITE-0013 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/support/ask",
    "headers": {
      "Content-Length": "80",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"order_id\": \"aeded887-efd8-4452-bd70-952bd3c6c9ae\", \"question\": \"where is it?\"}"
  },
  "started_at": "2026-12-21T14:01:49.366020+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 404,
  "call_id": "SUITE-0013",
  "response_body": {
    "error": "not_found",
    "message": "Order not found"
  }
}
```

#### SUITE-0014 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/support/ask",
    "headers": {
      "Content-Length": "48",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"order_id\": \"missing\", \"question\": \"why late?\"}"
  },
  "started_at": "2026-12-21T14:01:49.367750+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 404,
  "call_id": "SUITE-0014",
  "response_body": {
    "error": "not_found",
    "message": "Order not found"
  }
}
```

#### SUITE-0015 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/support/ask",
    "headers": {
      "Content-Length": "52",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"order_id\": \"aeded887-efd8-4452-bd70-952bd3c6c9ae\"}"
  },
  "started_at": "2026-12-21T14:01:49.369496+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "65"
  },
  "actual_status": 400,
  "call_id": "SUITE-0015",
  "response_body": {
    "error": "invalid_request",
    "message": "Request validation failed"
  }
}
```

#### SUITE-0016 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/orders/aeded887-efd8-4452-bd70-952bd3c6c9ae",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.370210+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "actual_status": 200,
  "call_id": "SUITE-0016",
  "response_body": {
    "id": "aeded887-efd8-4452-bd70-952bd3c6c9ae",
    "customer": "1bd8fe7f-1bb2-42e8-9f2d-5a271681a9e4",
    "restaurant": "962c1a40-84b7-4296-a4a4-d3f5c607bdc6",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861709.355594,
    "items": []
  }
}
```

#### SUITE-0017 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 0, \"restaurants\": 1, \"customers\": 0, \"near\": {\"lat\": 12.9, \"lng\": 77.6}, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:01:49.371996+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "316"
  },
  "actual_status": 201,
  "call_id": "SUITE-0017",
  "response_body": {
    "riders": [],
    "restaurants": [
      {
        "id": "f6da36ae-189a-4410-ae84-60f502b39010",
        "token": "<REDACTED>"
      }
    ],
    "customers": []
  }
}
```

#### SUITE-0018 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/aeded887-efd8-4452-bd70-952bd3c6c9ae/status",
    "headers": {
      "Content-Length": "22",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"ACCEPTED\"}"
  },
  "started_at": "2026-12-21T14:01:49.374000+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 404,
  "call_id": "SUITE-0018",
  "response_body": {
    "error": "not_found",
    "message": "Order not found"
  }
}
```

#### SUITE-0019 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 3, \"restaurants\": 1, \"customers\": 2, \"near\": {\"lat\": 12.9, \"lng\": 77.6}, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:01:49.377628+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1686"
  },
  "actual_status": 201,
  "call_id": "SUITE-0019",
  "response_body": {
    "riders": [
      {
        "id": "d313b2aa-97ba-4827-831a-72063b0a57cf",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "fb21cd0b-7388-4c29-9379-86ab1f496ee6",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "4c85c14d-6161-4dca-9fb6-06046a215f34",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "477b5eb7-9118-4d64-b4dc-1e5f52e72f39",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "a352ae4a-4662-4f57-b025-858eccdd6d3f",
        "token": "<REDACTED>"
      },
      {
        "id": "7aadc8d8-ac9d-4ebc-9e5e-178fa6bacae0",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0020 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "100",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "key-1797861709381260000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"477b5eb7-9118-4d64-b4dc-1e5f52e72f39\", \"total\": 1200, \"lat\": 12.9, \"lng\": 77.616}"
  },
  "started_at": "2026-12-21T14:01:49.381313+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "275"
  },
  "actual_status": 201,
  "call_id": "SUITE-0020",
  "response_body": {
    "id": "4c45893e-d1c5-4e20-bd01-6b7d8c899f01",
    "customer": "a352ae4a-4662-4f57-b025-858eccdd6d3f",
    "restaurant": "477b5eb7-9118-4d64-b4dc-1e5f52e72f39",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.616,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861709.3824599,
    "items": []
  }
}
```

#### SUITE-0021 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "key-1797861709385015000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"477b5eb7-9118-4d64-b4dc-1e5f52e72f39\", \"total\": 1200, \"lat\": 12.9002, \"lng\": 77.6162}"
  },
  "started_at": "2026-12-21T14:01:49.385072+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "278"
  },
  "actual_status": 201,
  "call_id": "SUITE-0021",
  "response_body": {
    "id": "9361d451-84ca-42a3-b915-63909f365e0d",
    "customer": "a352ae4a-4662-4f57-b025-858eccdd6d3f",
    "restaurant": "477b5eb7-9118-4d64-b4dc-1e5f52e72f39",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9002,
    "lng": 77.6162,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861709.386286,
    "items": []
  }
}
```

#### SUITE-0022 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/payments/webhook",
    "headers": {
      "Content-Length": "142",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "X-Signature": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"id\": \"event-1797861709388857000\", \"type\": \"payment.succeeded\", \"data\": {\"order_id\": \"4c45893e-d1c5-4e20-bd01-6b7d8c899f01\", \"amount\": 1200}}"
  },
  "started_at": "2026-12-21T14:01:49.388932+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "actual_status": 200,
  "call_id": "SUITE-0022",
  "response_body": {
    "received": true
  }
}
```

#### SUITE-0023 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/4c45893e-d1c5-4e20-bd01-6b7d8c899f01/status",
    "headers": {
      "Content-Length": "22",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"ACCEPTED\"}"
  },
  "started_at": "2026-12-21T14:01:49.392730+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "actual_status": 200,
  "call_id": "SUITE-0023",
  "response_body": {
    "id": "4c45893e-d1c5-4e20-bd01-6b7d8c899f01",
    "status": "ACCEPTED",
    "total": 1200
  }
}
```

#### SUITE-0024 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/4c45893e-d1c5-4e20-bd01-6b7d8c899f01/status",
    "headers": {
      "Content-Length": "19",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"READY\"}"
  },
  "started_at": "2026-12-21T14:01:49.396426+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "actual_status": 200,
  "call_id": "SUITE-0024",
  "response_body": {
    "id": "4c45893e-d1c5-4e20-bd01-6b7d8c899f01",
    "status": "READY",
    "total": 1200
  }
}
```

#### SUITE-0025 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/payments/webhook",
    "headers": {
      "Content-Length": "142",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "X-Signature": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"id\": \"event-1797861709402137000\", \"type\": \"payment.succeeded\", \"data\": {\"order_id\": \"9361d451-84ca-42a3-b915-63909f365e0d\", \"amount\": 1200}}"
  },
  "started_at": "2026-12-21T14:01:49.402230+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "actual_status": 200,
  "call_id": "SUITE-0025",
  "response_body": {
    "received": true
  }
}
```

#### SUITE-0026 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/9361d451-84ca-42a3-b915-63909f365e0d/status",
    "headers": {
      "Content-Length": "22",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"ACCEPTED\"}"
  },
  "started_at": "2026-12-21T14:01:49.406437+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "actual_status": 200,
  "call_id": "SUITE-0026",
  "response_body": {
    "id": "9361d451-84ca-42a3-b915-63909f365e0d",
    "status": "ACCEPTED",
    "total": 1200
  }
}
```

#### SUITE-0027 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/9361d451-84ca-42a3-b915-63909f365e0d/status",
    "headers": {
      "Content-Length": "19",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"READY\"}"
  },
  "started_at": "2026-12-21T14:01:49.409224+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "actual_status": 200,
  "call_id": "SUITE-0027",
  "response_body": {
    "id": "9361d451-84ca-42a3-b915-63909f365e0d",
    "status": "READY",
    "total": 1200
  }
}
```

#### SUITE-0028 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.411331+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0028",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0029 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.438228+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0029",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0030 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.465449+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0030",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0031 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.491141+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0031",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0032 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.518264+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0032",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0033 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.542175+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0033",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0034 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.570026+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0034",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0035 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.598243+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0035",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0036 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.627001+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0036",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0037 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.655622+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0037",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0038 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.684285+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0038",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0039 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.715088+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0039",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0040 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.742287+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0040",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0041 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.769515+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0041",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0042 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.799746+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0042",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0043 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.825640+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0043",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0044 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.856686+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0044",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0045 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.886901+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0045",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0046 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.917975+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0046",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0047 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.949327+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0047",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0048 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:49.980114+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:49 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0048",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0049 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.010580+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0049",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0050 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.036972+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0050",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0051 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.067092+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0051",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0052 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.097843+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0052",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0053 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.127388+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0053",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0054 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.156845+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0054",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0055 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.185285+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0055",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0056 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.208820+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0056",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0057 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.235277+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0057",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0058 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.258842+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0058",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0059 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.282924+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0059",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0060 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.308882+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0060",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0061 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.335990+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0061",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0062 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.364705+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0062",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0063 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.393631+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0063",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0064 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.423208+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0064",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0065 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.450425+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0065",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0066 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.475598+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0066",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0067 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.503877+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0067",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0068 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.532994+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0068",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0069 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.559682+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0069",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0070 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.589796+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0070",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0071 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.616333+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0071",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0072 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.646097+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0072",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0073 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.675481+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0073",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0074 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.704983+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0074",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0075 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.735261+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0075",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0076 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.764458+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0076",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0077 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.792923+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0077",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0078 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.823410+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0078",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0079 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.849568+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0079",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0080 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.879656+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0080",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0081 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.905951+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0081",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0082 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.935004+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0082",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0083 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.958939+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0083",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0084 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:50.987442+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:50 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0084",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0085 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.018234+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0085",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0086 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.048164+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0086",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0087 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.075777+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0087",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0088 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.104954+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0088",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0089 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.133683+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0089",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0090 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.158959+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0090",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0091 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.187857+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0091",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0092 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.216328+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0092",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0093 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.242223+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0093",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0094 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.271095+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0094",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0095 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.300496+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0095",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0096 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.325627+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0096",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0097 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.356673+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0097",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0098 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/d313b2aa-97ba-4827-831a-72063b0a57cf/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.387116+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0098",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0099 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.417851+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0099",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0100 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.447563+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0100",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0101 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.476590+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0101",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0102 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.505630+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0102",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0103 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.536354+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0103",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0104 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.565526+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0104",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0105 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.592299+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0105",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0106 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.622508+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0106",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0107 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.653106+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0107",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0108 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.684615+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0108",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0109 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.711678+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0109",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0110 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.740983+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0110",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0111 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.771518+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0111",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0112 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.801395+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0112",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0113 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.831340+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0113",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0114 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.860949+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0114",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0115 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.891898+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0115",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0116 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.924296+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0116",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0117 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.955088+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0117",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0118 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:51.986724+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:51 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0118",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0119 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.018540+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0119",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0120 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.049225+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0120",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0121 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.080191+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0121",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0122 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.108994+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0122",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0123 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.138156+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0123",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0124 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.167363+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0124",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0125 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.196991+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0125",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0126 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.226541+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0126",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0127 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.256337+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0127",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0128 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.288406+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0128",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0129 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.320580+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0129",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0130 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.350605+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0130",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0131 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.375553+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0131",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0132 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.404187+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0132",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0133 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.433963+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0133",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0134 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.462898+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0134",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0135 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.491346+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0135",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0136 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.521682+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0136",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0137 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.552166+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0137",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0138 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.582750+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0138",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0139 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.608934+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0139",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0140 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.637625+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0140",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0141 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.667347+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0141",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0142 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.696478+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0142",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0143 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.725806+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0143",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0144 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.755903+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0144",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0145 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.786404+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0145",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0146 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.817305+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0146",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0147 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.848426+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0147",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0148 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.879923+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0148",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0149 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.907959+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0149",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0150 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.938452+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0150",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0151 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.968266+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0151",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0152 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:52.994763+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:52 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0152",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0153 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.019772+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0153",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0154 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.049751+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0154",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0155 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.080766+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0155",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0156 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.107954+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0156",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0157 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.137732+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0157",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0158 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.170181+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0158",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0159 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.199316+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0159",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0160 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.229570+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0160",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0161 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.259096+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0161",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0162 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.290148+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0162",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0163 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.320178+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0163",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0164 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.349074+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0164",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0165 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.377731+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0165",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0166 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/fb21cd0b-7388-4c29-9379-86ab1f496ee6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.406276+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0166",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0167 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/4c85c14d-6161-4dca-9fb6-06046a215f34/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.435138+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "216"
  },
  "actual_status": 200,
  "call_id": "SUITE-0167",
  "response_body": {
    "offers": [
      {
        "offer_id": "cfab6e41-e6d2-486a-aa11-0795ae6145cd",
        "order_id": "9361d451-84ca-42a3-b915-63909f365e0d"
      },
      {
        "offer_id": "68c5fca3-cff3-43dc-8af7-284462b5e42c",
        "order_id": "4c45893e-d1c5-4e20-bd01-6b7d8c899f01"
      }
    ]
  }
}
```

#### SUITE-0168 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/4c85c14d-6161-4dca-9fb6-06046a215f34/offers/cfab6e41-e6d2-486a-aa11-0795ae6145cd/accept",
    "headers": {
      "Content-Length": "2",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{}"
  },
  "started_at": "2026-12-21T14:01:53.439575+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "160"
  },
  "actual_status": 200,
  "call_id": "SUITE-0168",
  "response_body": {
    "order_id": "4c45893e-d1c5-4e20-bd01-6b7d8c899f01",
    "order_ids": [
      "4c45893e-d1c5-4e20-bd01-6b7d8c899f01",
      "9361d451-84ca-42a3-b915-63909f365e0d"
    ],
    "status": "READY"
  }
}
```

#### SUITE-0169 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/orders/4c45893e-d1c5-4e20-bd01-6b7d8c899f01",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.451721+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "305"
  },
  "actual_status": 200,
  "call_id": "SUITE-0169",
  "response_body": {
    "id": "4c45893e-d1c5-4e20-bd01-6b7d8c899f01",
    "customer": "a352ae4a-4662-4f57-b025-858eccdd6d3f",
    "restaurant": "477b5eb7-9118-4d64-b4dc-1e5f52e72f39",
    "status": "READY",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.616,
    "rider": "4c85c14d-6161-4dca-9fb6-06046a215f34",
    "payment": "PAID",
    "created": 1797861709.3824599,
    "items": []
  }
}
```

#### SUITE-0170 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/orders/9361d451-84ca-42a3-b915-63909f365e0d",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.454867+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "308"
  },
  "actual_status": 200,
  "call_id": "SUITE-0170",
  "response_body": {
    "id": "9361d451-84ca-42a3-b915-63909f365e0d",
    "customer": "a352ae4a-4662-4f57-b025-858eccdd6d3f",
    "restaurant": "477b5eb7-9118-4d64-b4dc-1e5f52e72f39",
    "status": "READY",
    "total": 1200,
    "lat": 12.9002,
    "lng": 77.6162,
    "rider": "4c85c14d-6161-4dca-9fb6-06046a215f34",
    "payment": "PAID",
    "created": 1797861709.386286,
    "items": []
  }
}
```

#### SUITE-0171 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/4c45893e-d1c5-4e20-bd01-6b7d8c899f01/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"PICKED_UP\"}"
  },
  "started_at": "2026-12-21T14:01:53.457426+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0171",
  "response_body": {
    "id": "4c45893e-d1c5-4e20-bd01-6b7d8c899f01",
    "status": "PICKED_UP",
    "total": 1200
  }
}
```

#### SUITE-0172 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/4c45893e-d1c5-4e20-bd01-6b7d8c899f01/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"DELIVERED\"}"
  },
  "started_at": "2026-12-21T14:01:53.462711+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0172",
  "response_body": {
    "id": "4c45893e-d1c5-4e20-bd01-6b7d8c899f01",
    "status": "DELIVERED",
    "total": 1200
  }
}
```

#### SUITE-0173 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/9361d451-84ca-42a3-b915-63909f365e0d/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"PICKED_UP\"}"
  },
  "started_at": "2026-12-21T14:01:53.467794+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0173",
  "response_body": {
    "id": "9361d451-84ca-42a3-b915-63909f365e0d",
    "status": "PICKED_UP",
    "total": 1200
  }
}
```

#### SUITE-0174 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/9361d451-84ca-42a3-b915-63909f365e0d/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"DELIVERED\"}"
  },
  "started_at": "2026-12-21T14:01:53.473037+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0174",
  "response_body": {
    "id": "9361d451-84ca-42a3-b915-63909f365e0d",
    "status": "DELIVERED",
    "total": 1200
  }
}
```

#### SUITE-0175 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 3, \"restaurants\": 1, \"customers\": 2, \"near\": {\"lat\": 12.9, \"lng\": 77.6}, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:01:53.484914+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1686"
  },
  "actual_status": 201,
  "call_id": "SUITE-0175",
  "response_body": {
    "riders": [
      {
        "id": "258f0d87-7941-4011-b4dd-d0b96345775a",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "8222701d-8844-4bc6-8677-10f05360ce0b",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "2228f9dc-6454-4b78-b5d0-2362dea1283b",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "d61cf595-5b6e-4089-85e3-35a9606afd50",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "d50bebdc-2bbe-4047-ada4-ac1efcee8a6f",
        "token": "<REDACTED>"
      },
      {
        "id": "790308c5-fc1e-45b7-b2e2-422796df017b",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0176 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "parallel-1797861713489665000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"d61cf595-5b6e-4089-85e3-35a9606afd50\", \"total\": 1234, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:01:53.490173+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "actual_status": 200,
  "call_id": "SUITE-0176",
  "response_body": {
    "id": "dbd56e43-3727-4180-a2f4-307d77bc7f47",
    "customer": "d50bebdc-2bbe-4047-ada4-ac1efcee8a6f",
    "restaurant": "d61cf595-5b6e-4089-85e3-35a9606afd50",
    "status": "PLACED",
    "total": 1234,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861713.496979,
    "items": []
  }
}
```

#### SUITE-0177 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "parallel-1797861713489665000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"d61cf595-5b6e-4089-85e3-35a9606afd50\", \"total\": 1234, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:01:53.490053+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "actual_status": 201,
  "call_id": "SUITE-0177",
  "response_body": {
    "id": "dbd56e43-3727-4180-a2f4-307d77bc7f47",
    "customer": "d50bebdc-2bbe-4047-ada4-ac1efcee8a6f",
    "restaurant": "d61cf595-5b6e-4089-85e3-35a9606afd50",
    "status": "PLACED",
    "total": 1234,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861713.496979,
    "items": []
  }
}
```

#### SUITE-0178 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "parallel-1797861713489665000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"d61cf595-5b6e-4089-85e3-35a9606afd50\", \"total\": 1234, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:01:53.490784+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "actual_status": 200,
  "call_id": "SUITE-0178",
  "response_body": {
    "id": "dbd56e43-3727-4180-a2f4-307d77bc7f47",
    "customer": "d50bebdc-2bbe-4047-ada4-ac1efcee8a6f",
    "restaurant": "d61cf595-5b6e-4089-85e3-35a9606afd50",
    "status": "PLACED",
    "total": 1234,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861713.496979,
    "items": []
  }
}
```

#### SUITE-0179 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "parallel-1797861713489665000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"d61cf595-5b6e-4089-85e3-35a9606afd50\", \"total\": 1234, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:01:53.489900+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "actual_status": 200,
  "call_id": "SUITE-0179",
  "response_body": {
    "id": "dbd56e43-3727-4180-a2f4-307d77bc7f47",
    "customer": "d50bebdc-2bbe-4047-ada4-ac1efcee8a6f",
    "restaurant": "d61cf595-5b6e-4089-85e3-35a9606afd50",
    "status": "PLACED",
    "total": 1234,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861713.496979,
    "items": []
  }
}
```

#### SUITE-0180 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "parallel-1797861713489665000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"d61cf595-5b6e-4089-85e3-35a9606afd50\", \"total\": 1234, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:01:53.491181+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "actual_status": 200,
  "call_id": "SUITE-0180",
  "response_body": {
    "id": "dbd56e43-3727-4180-a2f4-307d77bc7f47",
    "customer": "d50bebdc-2bbe-4047-ada4-ac1efcee8a6f",
    "restaurant": "d61cf595-5b6e-4089-85e3-35a9606afd50",
    "status": "PLACED",
    "total": 1234,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861713.496979,
    "items": []
  }
}
```

#### SUITE-0181 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "parallel-1797861713489665000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"d61cf595-5b6e-4089-85e3-35a9606afd50\", \"total\": 1234, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:01:53.490516+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "actual_status": 200,
  "call_id": "SUITE-0181",
  "response_body": {
    "id": "dbd56e43-3727-4180-a2f4-307d77bc7f47",
    "customer": "d50bebdc-2bbe-4047-ada4-ac1efcee8a6f",
    "restaurant": "d61cf595-5b6e-4089-85e3-35a9606afd50",
    "status": "PLACED",
    "total": 1234,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861713.496979,
    "items": []
  }
}
```

#### SUITE-0182 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "parallel-1797861713489665000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"d61cf595-5b6e-4089-85e3-35a9606afd50\", \"total\": 1234, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:01:53.491029+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "actual_status": 200,
  "call_id": "SUITE-0182",
  "response_body": {
    "id": "dbd56e43-3727-4180-a2f4-307d77bc7f47",
    "customer": "d50bebdc-2bbe-4047-ada4-ac1efcee8a6f",
    "restaurant": "d61cf595-5b6e-4089-85e3-35a9606afd50",
    "status": "PLACED",
    "total": 1234,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861713.496979,
    "items": []
  }
}
```

#### SUITE-0183 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "parallel-1797861713489665000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"d61cf595-5b6e-4089-85e3-35a9606afd50\", \"total\": 1234, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:01:53.490363+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "actual_status": 200,
  "call_id": "SUITE-0183",
  "response_body": {
    "id": "dbd56e43-3727-4180-a2f4-307d77bc7f47",
    "customer": "d50bebdc-2bbe-4047-ada4-ac1efcee8a6f",
    "restaurant": "d61cf595-5b6e-4089-85e3-35a9606afd50",
    "status": "PLACED",
    "total": 1234,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861713.496979,
    "items": []
  }
}
```

#### SUITE-0184 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 3, \"restaurants\": 1, \"customers\": 2, \"near\": {\"lat\": 12.9, \"lng\": 77.6}, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:01:53.542271+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1686"
  },
  "actual_status": 201,
  "call_id": "SUITE-0184",
  "response_body": {
    "riders": [
      {
        "id": "65faef39-ebd4-4a14-a8f9-d893afbf5a65",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "e84f081d-1320-4686-9bb7-cc98635ac6c0",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "3b118cb4-a3f0-40a2-83b3-3e17f4c7d13d",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "addf253d-eadb-429c-8a43-00849c9857df",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "c768f9a8-bc6d-4260-92e7-8852b3f6a66b",
        "token": "<REDACTED>"
      },
      {
        "id": "46a13760-8f2c-4c8a-8066-d3581e531800",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0185 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "112",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 2, \"restaurants\": 1, \"customers\": 2, \"near\": {\"lat\": 37.7749, \"lng\": -122.4194}, \"rider_capacity\": 3}"
  },
  "started_at": "2026-12-21T14:01:53.546063+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1408"
  },
  "actual_status": 201,
  "call_id": "SUITE-0185",
  "response_body": {
    "riders": [
      {
        "id": "e08625d4-e00a-4bc7-8297-a8f61abab787",
        "token": "<REDACTED>",
        "capacity": 3
      },
      {
        "id": "7a496423-3db7-4456-b542-def626c3f09a",
        "token": "<REDACTED>",
        "capacity": 3
      }
    ],
    "restaurants": [
      {
        "id": "a1d10d6f-e2be-4a24-9f25-5c220adfa8fd",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "5f4c4f7b-1739-4270-be09-3262128e800a",
        "token": "<REDACTED>"
      },
      {
        "id": "d646cf18-cb17-497d-ba9c-e756f9e3165a",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0186 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 3, \"restaurants\": 1, \"customers\": 2, \"near\": {\"lat\": 12.9, \"lng\": 77.6}, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:01:53.551563+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1686"
  },
  "actual_status": 201,
  "call_id": "SUITE-0186",
  "response_body": {
    "riders": [
      {
        "id": "65944212-daf4-4d94-81a2-62c76d5d1c32",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "54a9aa11-071a-452a-a9a6-a9300e83537e",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "87ce9140-01e4-4e81-948d-58f978851dfc",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "0c030e73-3546-42ab-890f-4c7880f75a64",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "1bbeeef7-f347-4a39-9803-24e8ed6efa2f",
        "token": "<REDACTED>"
      },
      {
        "id": "5e0364ac-5a5d-42c8-8560-5bcb2f0526bb",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0187 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "key-1797861713554382000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"0c030e73-3546-42ab-890f-4c7880f75a64\", \"total\": 1200, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:01:53.554441+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "actual_status": 201,
  "call_id": "SUITE-0187",
  "response_body": {
    "id": "0589b6e1-8635-4b42-82d0-9f19db941fef",
    "customer": "1bbeeef7-f347-4a39-9803-24e8ed6efa2f",
    "restaurant": "0c030e73-3546-42ab-890f-4c7880f75a64",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861713.555431,
    "items": []
  }
}
```

#### SUITE-0188 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "key-1797861713554382000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"0c030e73-3546-42ab-890f-4c7880f75a64\", \"total\": 1200, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:01:53.556994+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "actual_status": 200,
  "call_id": "SUITE-0188",
  "response_body": {
    "id": "0589b6e1-8635-4b42-82d0-9f19db941fef",
    "customer": "1bbeeef7-f347-4a39-9803-24e8ed6efa2f",
    "restaurant": "0c030e73-3546-42ab-890f-4c7880f75a64",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861713.555431,
    "items": []
  }
}
```

#### SUITE-0189 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.558368+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0189",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0190 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.584750+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0190",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0191 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.607207+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0191",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0192 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.633919+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0192",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0193 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.660551+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0193",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0194 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.687629+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0194",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0195 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.714861+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0195",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0196 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.742192+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0196",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0197 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.769867+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0197",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0198 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.799049+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0198",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0199 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.828327+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0199",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0200 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.857398+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0200",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0201 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.887272+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0201",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0202 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.917148+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0202",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0203 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.942815+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0203",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0204 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.971496+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:53 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0204",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0205 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:53.997692+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0205",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0206 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.026747+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0206",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0207 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.056707+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0207",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0208 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.083017+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0208",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0209 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.107929+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0209",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0210 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.133446+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0210",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0211 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.160037+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0211",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0212 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.185192+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0212",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0213 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.214059+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0213",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0214 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.242254+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0214",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0215 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.266746+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0215",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0216 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.295270+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0216",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0217 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.323773+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0217",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0218 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.349746+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0218",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0219 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.375614+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0219",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0220 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.404906+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0220",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0221 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.434083+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0221",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0222 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.458952+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0222",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0223 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.488066+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0223",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0224 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.518413+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0224",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0225 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.548369+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0225",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0226 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.578396+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0226",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0227 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.602942+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0227",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0228 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.632269+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0228",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0229 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.662172+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0229",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0230 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.691639+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0230",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0231 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.718552+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0231",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0232 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.748434+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0232",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0233 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.775675+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0233",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0234 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.803028+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0234",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0235 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.832671+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0235",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0236 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.858999+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0236",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0237 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.885578+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0237",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0238 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.913632+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0238",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0239 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.942259+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0239",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0240 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.966286+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0240",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0241 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:54.992363+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:54 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0241",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0242 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.023133+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0242",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0243 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.049768+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0243",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0244 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.079298+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0244",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0245 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.105358+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0245",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0246 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.134316+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0246",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0247 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.162786+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0247",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0248 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.192292+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0248",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0249 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.222018+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0249",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0250 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.251171+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0250",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0251 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.281542+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0251",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0252 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.312072+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0252",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0253 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.341980+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0253",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0254 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.371339+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0254",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0255 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.399934+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0255",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0256 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.429254+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0256",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0257 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.458246+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0257",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0258 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.487523+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0258",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0259 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.517942+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0259",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0260 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.549167+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0260",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0261 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/payments/webhook",
    "headers": {
      "Content-Length": "142",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "X-Signature": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"id\": \"event-1797861715575420000\", \"type\": \"payment.succeeded\", \"data\": {\"order_id\": \"0589b6e1-8635-4b42-82d0-9f19db941fef\", \"amount\": 1200}}"
  },
  "started_at": "2026-12-21T14:01:55.575798+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "actual_status": 200,
  "call_id": "SUITE-0261",
  "response_body": {
    "received": true
  }
}
```

#### SUITE-0262 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/0589b6e1-8635-4b42-82d0-9f19db941fef/status",
    "headers": {
      "Content-Length": "22",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"ACCEPTED\"}"
  },
  "started_at": "2026-12-21T14:01:55.581987+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "actual_status": 200,
  "call_id": "SUITE-0262",
  "response_body": {
    "id": "0589b6e1-8635-4b42-82d0-9f19db941fef",
    "status": "ACCEPTED",
    "total": 1200
  }
}
```

#### SUITE-0263 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/0589b6e1-8635-4b42-82d0-9f19db941fef/status",
    "headers": {
      "Content-Length": "19",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"READY\"}"
  },
  "started_at": "2026-12-21T14:01:55.586352+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "actual_status": 200,
  "call_id": "SUITE-0263",
  "response_body": {
    "id": "0589b6e1-8635-4b42-82d0-9f19db941fef",
    "status": "READY",
    "total": 1200
  }
}
```

#### SUITE-0264 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.590902+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0264",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0265 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.618686+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "114"
  },
  "actual_status": 200,
  "call_id": "SUITE-0265",
  "response_body": {
    "offers": [
      {
        "offer_id": "f928ffde-a661-40dc-9cbf-cdb20b4f5772",
        "order_id": "0589b6e1-8635-4b42-82d0-9f19db941fef"
      }
    ]
  }
}
```

#### SUITE-0266 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.621647+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "43"
  },
  "actual_status": 403,
  "call_id": "SUITE-0266",
  "response_body": {
    "error": "forbidden",
    "message": "Forbidden"
  }
}
```

#### SUITE-0267 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers/f928ffde-a661-40dc-9cbf-cdb20b4f5772/accept",
    "headers": {
      "Content-Length": "2",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{}"
  },
  "started_at": "2026-12-21T14:01:55.622952+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "43"
  },
  "actual_status": 403,
  "call_id": "SUITE-0267",
  "response_body": {
    "error": "forbidden",
    "message": "Forbidden"
  }
}
```

#### SUITE-0268 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers/f928ffde-a661-40dc-9cbf-cdb20b4f5772/accept",
    "headers": {
      "Content-Length": "2",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{}"
  },
  "started_at": "2026-12-21T14:01:55.624157+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "74"
  },
  "actual_status": 409,
  "call_id": "SUITE-0268",
  "response_body": {
    "error": "offer_unavailable",
    "message": "Offer expired or already claimed"
  }
}
```

#### SUITE-0269 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/offers/f928ffde-a661-40dc-9cbf-cdb20b4f5772/accept",
    "headers": {
      "Content-Length": "2",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{}"
  },
  "started_at": "2026-12-21T14:01:55.624353+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "121"
  },
  "actual_status": 200,
  "call_id": "SUITE-0269",
  "response_body": {
    "order_id": "0589b6e1-8635-4b42-82d0-9f19db941fef",
    "order_ids": [
      "0589b6e1-8635-4b42-82d0-9f19db941fef"
    ],
    "status": "READY"
  }
}
```

#### SUITE-0270 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/orders/0589b6e1-8635-4b42-82d0-9f19db941fef",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.629175+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "302"
  },
  "actual_status": 200,
  "call_id": "SUITE-0270",
  "response_body": {
    "id": "0589b6e1-8635-4b42-82d0-9f19db941fef",
    "customer": "1bbeeef7-f347-4a39-9803-24e8ed6efa2f",
    "restaurant": "0c030e73-3546-42ab-890f-4c7880f75a64",
    "status": "READY",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": "65944212-daf4-4d94-81a2-62c76d5d1c32",
    "payment": "PAID",
    "created": 1797861713.555431,
    "items": []
  }
}
```

#### SUITE-0271 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/65944212-daf4-4d94-81a2-62c76d5d1c32/location",
    "headers": {
      "Content-Length": "28",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.91, \"lng\": 77.61}"
  },
  "started_at": "2026-12-21T14:01:55.632029+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0271",
  "response_body": {
    "accepted": true,
    "received_at": 1797861715.632595
  }
}
```

#### SUITE-0272 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/orders/0589b6e1-8635-4b42-82d0-9f19db941fef/track",
    "headers": {
      "Authorization": "<REDACTED>",
      "Last-Event-ID": "24"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.635847+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "text/event-stream",
    "Cache-Control": "no-cache, no-store",
    "Connection": "keep-alive"
  },
  "actual_status": 200,
  "call_id": "SUITE-0272",
  "response_body": "id: 25\n"
}
```

#### SUITE-0273 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:56505/chat/completions",
    "headers": {
      "Content-Length": "703",
      "Host": "127.0.0.1:56505",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"model\": \"fake-support-test-model\", \"messages\": [{\"role\": \"system\", \"content\": \"Answer support questions only from the lookup_order tool. Never guess order status, payment state, delay reason, or rider location. Call the tool for the requested order.\"}, {\"role\": \"user\", \"content\": \"{\\\"order_id\\\": \\\"0589b6e1-8635-4b42-82d0-9f19db941fef\\\", \\\"question\\\": \\\"Where is my order?\\\"}\"}], \"tools\": [{\"type\": \"function\", \"function\": {\"name\": \"lookup_order\", \"description\": \"Read the authenticated customer order and current rider location.\", \"parameters\": {\"type\": \"object\", \"properties\": {\"order_id\": {\"type\": \"string\"}}, \"required\": [\"order_id\"], \"additionalProperties\": false}}}], \"tool_choice\": \"required\"}"
  },
  "started_at": "2026-12-21T14:01:55.657856+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91903,
  "response_headers": {
    "Server": "BaseHTTP Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json",
    "Content-Length": "217"
  },
  "actual_status": 200,
  "finished_at": "2026-12-21T14:01:55.659087+00:00",
  "result": "CAPTURED",
  "call_id": "SUITE-0273",
  "response_body": {
    "choices": [
      {
        "message": {
          "role": "assistant",
          "tool_calls": [
            {
              "id": "fake-call",
              "type": "function",
              "function": {
                "name": "lookup_order",
                "arguments": "{\"order_id\": \"0589b6e1-8635-4b42-82d0-9f19db941fef\"}"
              }
            }
          ]
        }
      }
    ]
  }
}
```

#### SUITE-0274 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:56505/chat/completions",
    "headers": {
      "Content-Length": "846",
      "Host": "127.0.0.1:56505",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"model\": \"fake-support-test-model\", \"messages\": [{\"role\": \"system\", \"content\": \"Answer support questions only from the lookup_order tool. Never guess order status, payment state, delay reason, or rider location. Call the tool for the requested order.\"}, {\"role\": \"user\", \"content\": \"{\\\"order_id\\\": \\\"0589b6e1-8635-4b42-82d0-9f19db941fef\\\", \\\"question\\\": \\\"Where is my order?\\\"}\"}, {\"role\": \"assistant\", \"tool_calls\": [{\"id\": \"fake-call\", \"type\": \"function\", \"function\": {\"name\": \"lookup_order\", \"arguments\": \"{\\\"order_id\\\": \\\"0589b6e1-8635-4b42-82d0-9f19db941fef\\\"}\"}}]}, {\"role\": \"tool\", \"tool_call_id\": \"fake-call\", \"name\": \"lookup_order\", \"content\": \"{\\\"status\\\":\\\"READY\\\",\\\"delay_reason\\\":\\\"rider_in_progress\\\",\\\"rider_location\\\":{\\\"lat\\\":12.91,\\\"lng\\\":77.61,\\\"updated_at\\\":1797861715.632595}}\"}], \"response_format\": {\"type\": \"json_object\"}}"
  },
  "started_at": "2026-12-21T14:01:55.660253+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91903,
  "response_headers": {
    "Server": "BaseHTTP Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json",
    "Content-Length": "191"
  },
  "actual_status": 200,
  "finished_at": "2026-12-21T14:01:55.661069+00:00",
  "result": "CAPTURED",
  "call_id": "SUITE-0274",
  "response_body": {
    "choices": [
      {
        "message": {
          "role": "assistant",
          "content": "{\"answer\": \"Order status is READY. Ops delay category is rider_in_progress. Last reported location is 12.91000, 77.61000.\"}"
        }
      }
    ]
  }
}
```

#### SUITE-0275 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/support/ask",
    "headers": {
      "Content-Length": "86",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"order_id\": \"0589b6e1-8635-4b42-82d0-9f19db941fef\", \"question\": \"Where is my order?\"}"
  },
  "started_at": "2026-12-21T14:01:55.640133+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "248"
  },
  "actual_status": 200,
  "call_id": "SUITE-0275",
  "response_body": {
    "answer": "Order status is READY. Ops delay category is rider_in_progress. Last reported location is 12.91000, 77.61000.",
    "status": "READY",
    "delay_reason": "rider_in_progress",
    "rider_location": {
      "lat": 12.91,
      "lng": 77.61,
      "updated_at": 1797861715.632595
    }
  }
}
```

#### SUITE-0276 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/0589b6e1-8635-4b42-82d0-9f19db941fef/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"PICKED_UP\"}"
  },
  "started_at": "2026-12-21T14:01:55.662014+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0276",
  "response_body": {
    "id": "0589b6e1-8635-4b42-82d0-9f19db941fef",
    "status": "PICKED_UP",
    "total": 1200
  }
}
```

#### SUITE-0277 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/0589b6e1-8635-4b42-82d0-9f19db941fef/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"DELIVERED\"}"
  },
  "started_at": "2026-12-21T14:01:55.664817+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0277",
  "response_body": {
    "id": "0589b6e1-8635-4b42-82d0-9f19db941fef",
    "status": "DELIVERED",
    "total": 1200
  }
}
```

#### SUITE-0278 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 3, \"restaurants\": 1, \"customers\": 2, \"near\": {\"lat\": 12.9, \"lng\": 77.6}, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:01:55.675142+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1686"
  },
  "actual_status": 201,
  "call_id": "SUITE-0278",
  "response_body": {
    "riders": [
      {
        "id": "d8b50603-b38f-417f-9015-0c1acd883e7f",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "b1e41f5c-2b87-45f5-98a2-60117eea1f45",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "dd887452-b4da-4246-b7d8-81214c3b2318",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "0c5513a9-2981-4ef9-aacf-04884edcbec1",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "9210840d-840e-4f68-b413-9229198717bc",
        "token": "<REDACTED>"
      },
      {
        "id": "0e130399-9573-4090-af3d-8ba3a6a617e6",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0279 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 3, \"restaurants\": 1, \"customers\": 2, \"near\": {\"lat\": 12.9, \"lng\": 77.6}, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:01:55.808689+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1686"
  },
  "actual_status": 201,
  "call_id": "SUITE-0279",
  "response_body": {
    "riders": [
      {
        "id": "151ebad5-6786-4bc7-9778-7ceac9337b82",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "b32544f6-c3a7-4ebc-be60-e1b2e9691b6c",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "5d77579a-7480-4805-a0d2-59f2cb1bfa52",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "15ee3169-dc1b-498f-a5e8-784887b65a59",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "025bf4e4-5bef-4f19-bb22-c285904caca9",
        "token": "<REDACTED>"
      },
      {
        "id": "d9141dc9-3fe5-45ab-9a66-b4fa7c301609",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0280 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "key-1797861715811941000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"15ee3169-dc1b-498f-a5e8-784887b65a59\", \"total\": 1200, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:01:55.812004+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "273"
  },
  "actual_status": 201,
  "call_id": "SUITE-0280",
  "response_body": {
    "id": "233601b4-8917-4732-a976-2629c3855900",
    "customer": "025bf4e4-5bef-4f19-bb22-c285904caca9",
    "restaurant": "15ee3169-dc1b-498f-a5e8-784887b65a59",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861715.8129761,
    "items": []
  }
}
```

#### SUITE-0281 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:56505/chat/completions",
    "headers": {
      "Content-Length": "703",
      "Host": "127.0.0.1:56505",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"model\": \"fake-support-test-model\", \"messages\": [{\"role\": \"system\", \"content\": \"Answer support questions only from the lookup_order tool. Never guess order status, payment state, delay reason, or rider location. Call the tool for the requested order.\"}, {\"role\": \"user\", \"content\": \"{\\\"order_id\\\": \\\"233601b4-8917-4732-a976-2629c3855900\\\", \\\"question\\\": \\\"Where is my order?\\\"}\"}], \"tools\": [{\"type\": \"function\", \"function\": {\"name\": \"lookup_order\", \"description\": \"Read the authenticated customer order and current rider location.\", \"parameters\": {\"type\": \"object\", \"properties\": {\"order_id\": {\"type\": \"string\"}}, \"required\": [\"order_id\"], \"additionalProperties\": false}}}], \"tool_choice\": \"required\"}"
  },
  "started_at": "2026-12-21T14:01:55.816633+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91903,
  "response_headers": {
    "Server": "BaseHTTP Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json",
    "Content-Length": "217"
  },
  "actual_status": 200,
  "finished_at": "2026-12-21T14:01:55.817326+00:00",
  "result": "CAPTURED",
  "call_id": "SUITE-0281",
  "response_body": {
    "choices": [
      {
        "message": {
          "role": "assistant",
          "tool_calls": [
            {
              "id": "fake-call",
              "type": "function",
              "function": {
                "name": "lookup_order",
                "arguments": "{\"order_id\": \"233601b4-8917-4732-a976-2629c3855900\"}"
              }
            }
          ]
        }
      }
    ]
  }
}
```

#### SUITE-0282 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:56505/chat/completions",
    "headers": {
      "Content-Length": "787",
      "Host": "127.0.0.1:56505",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"model\": \"fake-support-test-model\", \"messages\": [{\"role\": \"system\", \"content\": \"Answer support questions only from the lookup_order tool. Never guess order status, payment state, delay reason, or rider location. Call the tool for the requested order.\"}, {\"role\": \"user\", \"content\": \"{\\\"order_id\\\": \\\"233601b4-8917-4732-a976-2629c3855900\\\", \\\"question\\\": \\\"Where is my order?\\\"}\"}, {\"role\": \"assistant\", \"tool_calls\": [{\"id\": \"fake-call\", \"type\": \"function\", \"function\": {\"name\": \"lookup_order\", \"arguments\": \"{\\\"order_id\\\": \\\"233601b4-8917-4732-a976-2629c3855900\\\"}\"}}]}, {\"role\": \"tool\", \"tool_call_id\": \"fake-call\", \"name\": \"lookup_order\", \"content\": \"{\\\"status\\\":\\\"PLACED\\\",\\\"delay_reason\\\":\\\"payment_pending\\\",\\\"rider_location\\\":null}\"}], \"response_format\": {\"type\": \"json_object\"}}"
  },
  "started_at": "2026-12-21T14:01:55.818115+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91903,
  "response_headers": {
    "Server": "BaseHTTP Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json",
    "Content-Length": "144"
  },
  "actual_status": 200,
  "finished_at": "2026-12-21T14:01:55.818641+00:00",
  "result": "CAPTURED",
  "call_id": "SUITE-0282",
  "response_body": {
    "choices": [
      {
        "message": {
          "role": "assistant",
          "content": "{\"answer\": \"Order status is PLACED. Ops delay category is payment_pending.\"}"
        }
      }
    ]
  }
}
```

#### SUITE-0283 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/support/ask",
    "headers": {
      "Content-Length": "86",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"order_id\": \"233601b4-8917-4732-a976-2629c3855900\", \"question\": \"Where is my order?\"}"
  },
  "started_at": "2026-12-21T14:01:55.814536+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "148"
  },
  "actual_status": 200,
  "call_id": "SUITE-0283",
  "response_body": {
    "answer": "Order status is PLACED. Ops delay category is payment_pending.",
    "status": "PLACED",
    "delay_reason": "payment_pending",
    "rider_location": null
  }
}
```

#### SUITE-0284 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:56505/chat/completions",
    "headers": {
      "Content-Length": "700",
      "Host": "127.0.0.1:56505",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"model\": \"fake-support-test-model\", \"messages\": [{\"role\": \"system\", \"content\": \"Answer support questions only from the lookup_order tool. Never guess order status, payment state, delay reason, or rider location. Call the tool for the requested order.\"}, {\"role\": \"user\", \"content\": \"{\\\"order_id\\\": \\\"233601b4-8917-4732-a976-2629c3855900\\\", \\\"question\\\": \\\"Why is it late?\\\"}\"}], \"tools\": [{\"type\": \"function\", \"function\": {\"name\": \"lookup_order\", \"description\": \"Read the authenticated customer order and current rider location.\", \"parameters\": {\"type\": \"object\", \"properties\": {\"order_id\": {\"type\": \"string\"}}, \"required\": [\"order_id\"], \"additionalProperties\": false}}}], \"tool_choice\": \"required\"}"
  },
  "started_at": "2026-12-21T14:01:55.820127+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91903,
  "response_headers": {
    "Server": "BaseHTTP Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json",
    "Content-Length": "217"
  },
  "actual_status": 200,
  "finished_at": "2026-12-21T14:01:55.820607+00:00",
  "result": "CAPTURED",
  "call_id": "SUITE-0284",
  "response_body": {
    "choices": [
      {
        "message": {
          "role": "assistant",
          "tool_calls": [
            {
              "id": "fake-call",
              "type": "function",
              "function": {
                "name": "lookup_order",
                "arguments": "{\"order_id\": \"233601b4-8917-4732-a976-2629c3855900\"}"
              }
            }
          ]
        }
      }
    ]
  }
}
```

#### SUITE-0285 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:56505/chat/completions",
    "headers": {
      "Content-Length": "784",
      "Host": "127.0.0.1:56505",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"model\": \"fake-support-test-model\", \"messages\": [{\"role\": \"system\", \"content\": \"Answer support questions only from the lookup_order tool. Never guess order status, payment state, delay reason, or rider location. Call the tool for the requested order.\"}, {\"role\": \"user\", \"content\": \"{\\\"order_id\\\": \\\"233601b4-8917-4732-a976-2629c3855900\\\", \\\"question\\\": \\\"Why is it late?\\\"}\"}, {\"role\": \"assistant\", \"tool_calls\": [{\"id\": \"fake-call\", \"type\": \"function\", \"function\": {\"name\": \"lookup_order\", \"arguments\": \"{\\\"order_id\\\": \\\"233601b4-8917-4732-a976-2629c3855900\\\"}\"}}]}, {\"role\": \"tool\", \"tool_call_id\": \"fake-call\", \"name\": \"lookup_order\", \"content\": \"{\\\"status\\\":\\\"PLACED\\\",\\\"delay_reason\\\":\\\"payment_pending\\\",\\\"rider_location\\\":null}\"}], \"response_format\": {\"type\": \"json_object\"}}"
  },
  "started_at": "2026-12-21T14:01:55.821400+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91903,
  "response_headers": {
    "Server": "BaseHTTP Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json",
    "Content-Length": "144"
  },
  "actual_status": 200,
  "finished_at": "2026-12-21T14:01:55.821939+00:00",
  "result": "CAPTURED",
  "call_id": "SUITE-0285",
  "response_body": {
    "choices": [
      {
        "message": {
          "role": "assistant",
          "content": "{\"answer\": \"Order status is PLACED. Ops delay category is payment_pending.\"}"
        }
      }
    ]
  }
}
```

#### SUITE-0286 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/support/ask",
    "headers": {
      "Content-Length": "83",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"order_id\": \"233601b4-8917-4732-a976-2629c3855900\", \"question\": \"Why is it late?\"}"
  },
  "started_at": "2026-12-21T14:01:55.819165+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "148"
  },
  "actual_status": 200,
  "call_id": "SUITE-0286",
  "response_body": {
    "answer": "Order status is PLACED. Ops delay category is payment_pending.",
    "status": "PLACED",
    "delay_reason": "payment_pending",
    "rider_location": null
  }
}
```

#### SUITE-0287 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/support/ask",
    "headers": {
      "Content-Length": "77",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"order_id\": \"233601b4-8917-4732-a976-2629c3855900\", \"question\": \"Why late?\"}"
  },
  "started_at": "2026-12-21T14:01:55.822446+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 404,
  "call_id": "SUITE-0287",
  "response_body": {
    "error": "not_found",
    "message": "Order not found"
  }
}
```

#### SUITE-0288 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/support/ask",
    "headers": {
      "Content-Length": "48",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"order_id\": \"missing\", \"question\": \"Why late?\"}"
  },
  "started_at": "2026-12-21T14:01:55.823722+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 404,
  "call_id": "SUITE-0288",
  "response_body": {
    "error": "not_found",
    "message": "Order not found"
  }
}
```

#### SUITE-0289 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 3, \"restaurants\": 1, \"customers\": 2, \"near\": {\"lat\": 12.9, \"lng\": 77.6}, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:01:55.826220+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1686"
  },
  "actual_status": 201,
  "call_id": "SUITE-0289",
  "response_body": {
    "riders": [
      {
        "id": "ff453c2c-4a55-4879-8136-ac832f1469a6",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "8ed62f0f-72fb-40d0-b99a-8e3634a121d7",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "60f0f287-5b8d-4dda-a310-5f33d3fdc8fd",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "ec1afe74-115e-4704-a6dc-07b837f67011",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "e9bcfacf-9867-4111-9bc1-f10fcb330675",
        "token": "<REDACTED>"
      },
      {
        "id": "ced0ca11-5e62-4918-a8ba-acb0a09ed806",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0290 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/restaurants/ec1afe74-115e-4704-a6dc-07b837f67011/menu",
    "headers": {
      "Content-Length": "42",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"name\": \"Masala dosa\", \"unit_price\": 425}"
  },
  "started_at": "2026-12-21T14:01:55.829140+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "83"
  },
  "actual_status": 201,
  "call_id": "SUITE-0290",
  "response_body": {
    "id": "d6ab4387-3d55-4b86-98da-c55c04db5d3a",
    "name": "Masala dosa",
    "unit_price": 425
  }
}
```

#### SUITE-0291 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/restaurants/ec1afe74-115e-4704-a6dc-07b837f67011/menu",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.830711+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "95"
  },
  "actual_status": 200,
  "call_id": "SUITE-0291",
  "response_body": {
    "items": [
      {
        "id": "d6ab4387-3d55-4b86-98da-c55c04db5d3a",
        "name": "Masala dosa",
        "unit_price": 425
      }
    ]
  }
}
```

#### SUITE-0292 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/restaurants/no-such-restaurant/menu",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.832056+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "54"
  },
  "actual_status": 404,
  "call_id": "SUITE-0292",
  "response_body": {
    "error": "not_found",
    "message": "Restaurant not found"
  }
}
```

#### SUITE-0293 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "162",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "priced-1797861715833193000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"ec1afe74-115e-4704-a6dc-07b837f67011\", \"items\": [{\"item_id\": \"d6ab4387-3d55-4b86-98da-c55c04db5d3a\", \"quantity\": 2}], \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:01:55.833246+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "372"
  },
  "actual_status": 201,
  "call_id": "SUITE-0293",
  "response_body": {
    "id": "051d53e9-deb2-455e-bbc2-2777c011a35d",
    "customer": "e9bcfacf-9867-4111-9bc1-f10fcb330675",
    "restaurant": "ec1afe74-115e-4704-a6dc-07b837f67011",
    "status": "PLACED",
    "total": 850,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861715.834062,
    "items": [
      {
        "item_id": "d6ab4387-3d55-4b86-98da-c55c04db5d3a",
        "name": "Masala dosa",
        "unit_price": 425,
        "quantity": 2
      }
    ]
  }
}
```

#### SUITE-0294 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "162",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "priced-1797861715833193000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"ec1afe74-115e-4704-a6dc-07b837f67011\", \"items\": [{\"item_id\": \"d6ab4387-3d55-4b86-98da-c55c04db5d3a\", \"quantity\": 2}], \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:01:55.835621+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "372"
  },
  "actual_status": 200,
  "call_id": "SUITE-0294",
  "response_body": {
    "id": "051d53e9-deb2-455e-bbc2-2777c011a35d",
    "customer": "e9bcfacf-9867-4111-9bc1-f10fcb330675",
    "restaurant": "ec1afe74-115e-4704-a6dc-07b837f67011",
    "status": "PLACED",
    "total": 850,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861715.834062,
    "items": [
      {
        "item_id": "d6ab4387-3d55-4b86-98da-c55c04db5d3a",
        "name": "Masala dosa",
        "unit_price": 425,
        "quantity": 2
      }
    ]
  }
}
```

#### SUITE-0295 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/orders/051d53e9-deb2-455e-bbc2-2777c011a35d",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.838377+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "372"
  },
  "actual_status": 200,
  "call_id": "SUITE-0295",
  "response_body": {
    "id": "051d53e9-deb2-455e-bbc2-2777c011a35d",
    "customer": "e9bcfacf-9867-4111-9bc1-f10fcb330675",
    "restaurant": "ec1afe74-115e-4704-a6dc-07b837f67011",
    "status": "PLACED",
    "total": 850,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861715.834062,
    "items": [
      {
        "item_id": "d6ab4387-3d55-4b86-98da-c55c04db5d3a",
        "name": "Masala dosa",
        "unit_price": 425,
        "quantity": 2
      }
    ]
  }
}
```

#### SUITE-0296 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "176",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "priced-1797861715833193000-bad",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"ec1afe74-115e-4704-a6dc-07b837f67011\", \"items\": [{\"item_id\": \"d6ab4387-3d55-4b86-98da-c55c04db5d3a\", \"quantity\": 2}], \"lat\": 12.9, \"lng\": 77.6, \"total\": 849}"
  },
  "started_at": "2026-12-21T14:01:55.839727+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "65"
  },
  "actual_status": 400,
  "call_id": "SUITE-0296",
  "response_body": {
    "error": "invalid_request",
    "message": "Request validation failed"
  }
}
```

#### SUITE-0297 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/restaurants/ec1afe74-115e-4704-a6dc-07b837f67011/menu",
    "headers": {
      "Content-Length": "33",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"name\": \"bad\", \"unit_price\": -1}"
  },
  "started_at": "2026-12-21T14:01:55.840981+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "65"
  },
  "actual_status": 400,
  "call_id": "SUITE-0297",
  "response_body": {
    "error": "invalid_request",
    "message": "Request validation failed"
  }
}
```

#### SUITE-0298 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/openapi.json",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:55.841578+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "15502"
  },
  "actual_status": 200,
  "call_id": "SUITE-0298",
  "response_body": {
    "openapi": "3.0.3",
    "info": {
      "title": "Tomato Live API",
      "version": "1.2.0"
    },
    "components": {
      "securitySchemes": {
        "bearerAuth": {
          "type": "http",
          "scheme": "bearer",
          "bearerFormat": "JWT"
        }
      },
      "schemas": {
        "Order": {
          "type": "object",
          "required": [
            "id",
            "status",
            "total",
            "items"
          ],
          "properties": {
            "id": {
              "type": "string"
            },
            "customer": {
              "type": "string"
            },
            "restaurant": {
              "type": "string"
            },
            "rider": {
              "type": "string",
              "nullable": true
            },
            "status": {
              "type": "string",
              "enum": [
                "PLACED",
                "ACCEPTED",
                "READY",
                "PICKED_UP",
                "DELIVERED",
                "CANCELLED"
              ]
            },
            "total": {
              "type": "integer",
              "minimum": 0
            },
            "payment": {
              "type": "string",
              "enum": [
                "PENDING",
                "PAID"
              ]
            },
            "lat": {
              "type": "number",
              "minimum": -90,
              "maximum": 90
            },
            "lng": {
              "type": "number",
              "minimum": -180,
              "maximum": 180
            },
            "items": {
              "type": "array",
              "items": {
                "$ref": "#/components/schemas/OrderItem"
              }
            }
          }
        },
        "OrderItem": {
          "type": "object",
          "required": [
            "item_id",
            "name",
            "unit_price",
            "quantity"
          ],
          "properties": {
            "item_id": {
              "type": "string"
            },
            "name": {
              "type": "string"
            },
            "unit_price": {
              "type": "integer",
              "minimum": 1
            },
            "quantity": {
              "type": "integer",
              "minimum": 1,
              "maximum": 20
            }
          }
        },
        "MenuItemCreate": {
          "type": "object",
          "required": [
            "name",
            "unit_price"
          ],
          "additionalProperties": false,
          "properties": {
            "name": {
              "type": "string",
              "minLength": 1,
              "maxLength": 120
            },
            "unit_price": {
              "type": "integer",
              "minimum": 1,
              "maximum": 100000000
            }
          }
        },
        "MenuResponse": {
          "type": "object",
          "required": [
            "items"
          ],
          "properties": {
            "items": {
              "type": "array",
              "items": {
                "type": "object",
                "required": [
                  "id",
                  "name",
                  "unit_price"
                ],
                "properties": {
                  "id": {
                    "type": "string"
                  },
                  "name": {
                    "type": "string"
                  },
                  "unit_price": {
                    "type": "integer"
                  }
                }
              }
            }
          }
        },
        "OrderCreate": {
          "type": "object",
          "required": [
            "restaurant_id",
            "lat",
            "lng"
          ],
          "additionalProperties": false,
          "properties": {
            "restaurant_id": {
              "type": "string",
              "minLength": 1
            },
            "items": {
              "type": "array",
              "minItems": 1,
              "maxItems": 30,
              "items": {
                "type": "object",
                "required": [
                  "item_id",
                  "quantity"
                ],
                "properties": {
                  "item_id": {
                    "type": "string"
                  },
                  "quantity": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 20
                  }
                }
              }
            },
            "total": {
              "type": "integer",
              "description": "Optional consistency check; the server computes the total from menu prices. Total-only creation is enabled only on the evaluator fixture deployment."
            },
            "lat": {
              "type": "number",
              "minimum": -90,
              "maximum": 90
            },
            "lng": {
              "type": "number",
              "minimum": -180,
              "maximum": 180
            }
          }
        },
        "StatusUpdate": {
          "type": "object",
          "required": [
            "status"
          ],
          "additionalProperties": false,
          "properties": {
            "status": {
              "type": "string",
              "enum": [
                "ACCEPTED",
                "READY",
                "PICKED_UP",
                "DELIVERED"
              ]
            }
          }
        },
        "LocationUpdate": {
          "type": "object",
          "required": [
            "lat",
            "lng"
          ],
          "additionalProperties": false,
          "properties": {
            "lat": {
              "type": "number",
              "minimum": -90,
              "maximum": 90
            },
            "lng": {
              "type": "number",
              "minimum": -180,
              "maximum": 180
            }
          }
        },
        "EvalActorsRequest": {
          "type": "object",
          "required": [
            "riders",
            "restaurants",
            "customers"
          ],
          "description": "The brief-shaped request supplies near and rider_capacity. For compatibility, the handler defaults near to {lat: 0, lng: 0} and rider_capacity to 2 when omitted.",
          "properties": {
            "riders": {
              "type": "integer",
              "minimum": 0,
              "maximum": 300
            },
            "restaurants": {
              "type": "integer",
              "minimum": 0,
              "maximum": 300
            },
            "customers": {
              "type": "integer",
              "minimum": 0,
              "maximum": 300
            },
            "near": {
              "type": "object",
              "required": [
                "lat",
                "lng"
              ],
              "default": {
                "lat": 0,
                "lng": 0
              },
              "properties": {
                "lat": {
                  "type": "number"
                },
                "lng": {
                  "type": "number"
                }
              }
            },
            "rider_capacity": {
              "type": "integer",
              "minimum": 1,
              "maximum": 20,
              "default": 2
            }
          }
        },
        "Actor": {
          "type": "object",
          "required": [
            "id",
            "token"
          ],
          "properties": {
            "id": {
              "type": "string"
            },
            "token": "<REDACTED>",
            "capacity": {
              "type": "integer"
            }
          }
        },
        "EvalActorsResponse": {
          "type": "object",
          "required": [
            "riders",
            "restaurants",
            "customers"
          ],
          "properties": {
            "riders": {
              "type": "array",
              "items": {
                "$ref": "#/components/schemas/Actor"
              }
            },
            "restaurants": {
              "type": "array",
              "items": {
                "$ref": "#/components/schemas/Actor"
              }
            },
            "customers": {
              "type": "array",
              "items": {
                "$ref": "#/components/schemas/Actor"
              }
            }
          }
        },
        "OffersResponse": {
          "type": "object",
          "required": [
            "offers"
          ],
          "properties": {
            "offers": {
              "type": "array",
              "items": {
                "type": "object",
                "required": [
                  "offer_id",
                  "order_id"
                ],
                "properties": {
                  "offer_id": {
                    "type": "string"
                  },
                  "order_id": {
                    "type": "string"
                  }
                }
              }
            }
          }
        },
        "SupportRequest": {
          "type": "object",
          "required": [
            "order_id",
            "question"
          ],
          "properties": {
            "order_id": {
              "type": "string"
            },
            "question": {
              "type": "string",
              "minLength": 1,
              "maxLength": 1000
            }
          }
        },
        "SupportResponse": {
          "type": "object",
          "required": [
            "answer",
            "status",
            "delay_reason",
            "rider_location"
          ],
          "properties": {
            "answer": {
              "type": "string"
            },
            "status": {
              "type": "string"
            },
            "delay_reason": {
              "type": "string"
            },
            "rider_location": {
              "type": "object",
              "nullable": true,
              "properties": {
                "lat": {
                  "type": "number"
                },
                "lng": {
                  "type": "number"
                },
                "updated_at": {
                  "type": "number"
                }
              }
            }
          }
        },
        "AssignmentResponse": {
          "type": "object",
          "required": [
            "order_id",
            "order_ids",
            "status"
          ],
          "properties": {
            "order_id": {
              "type": "string"
            },
            "order_ids": {
              "type": "array",
              "maxItems": 2,
              "items": {
                "type": "string"
              }
            },
            "status": {
              "type": "string"
            }
          }
        },
        "LocationResponse": {
          "type": "object",
          "required": [
            "accepted",
            "received_at"
          ],
          "properties": {
            "accepted": {
              "type": "boolean"
            },
            "received_at": {
              "type": "number"
            }
          }
        },
        "PaymentEvent": {
          "type": "object",
          "required": [
            "id",
            "type",
            "data"
          ],
          "properties": {
            "id": {
              "type": "string"
            },
            "type": {
              "type": "string",
              "enum": [
                "payment.succeeded"
              ]
            },
            "data": {
              "type": "object",
              "required": [
                "order_id",
                "amount"
              ],
              "properties": {
                "order_id": {
                  "type": "string"
                },
                "amount": {
                  "type": "integer",
                  "minimum": 0
                }
              }
            }
          }
        },
        "Error": {
          "type": "object",
          "required": [
            "error",
            "message"
          ],
          "properties": {
            "error": {
              "type": "string"
            },
            "message": {
              "type": "string"
            }
          }
        }
      }
    },
    "paths": {
      "/health": {
        "get": {
          "responses": {
            "200": {
              "description": "Ready"
            },
            "503": {
              "description": "Database unavailable",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer"
          ],
          "parameters": [
            {
              "in": "header",
              "name": "Idempotency-Key",
              "required": true,
              "schema": {
                "type": "string",
                "minLength": 1,
                "maxLength": 200
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/OrderCreate"
                }
              }
            }
          },
          "responses": {
            "201": {
              "description": "Created",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "200": {
              "description": "Idempotent replay",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid request",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Key reused with different payload",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/restaurants/{id}/menu": {
        "get": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "authenticated"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Available menu items",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/MenuResponse"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Restaurant not found",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        },
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "restaurant owner"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/MenuItemCreate"
                }
              }
            }
          },
          "responses": {
            "201": {
              "description": "Menu item created"
            },
            "400": {
              "description": "Invalid item",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Not restaurant owner",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Restaurant not found",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders/{id}": {
        "get": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer owner",
            "restaurant owner",
            "assigned rider",
            "admin"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Order",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found or not authorized",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders/{id}/status": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "restaurant owner"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/StatusUpdate"
                }
              }
            }
          },
          "responses": {
            "200": {
              "description": "Updated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid request",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Forbidden",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Illegal transition, payment incomplete, rider missing, or concurrent update",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders/{id}/cancel": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer owner"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Cancelled",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Forbidden",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Cannot cancel at this state",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders/{id}/track": {
        "get": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer owner",
            "restaurant owner",
            "assigned rider",
            "admin"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            },
            {
              "in": "header",
              "name": "Last-Event-ID",
              "required": false,
              "schema": {
                "type": "integer",
                "minimum": 0
              }
            }
          ],
          "responses": {
            "200": {
              "description": "SSE. Each event has an id and JSON data. Send Last-Event-ID to resume.",
              "content": {
                "text/event-stream": {
                  "schema": {
                    "type": "string"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found or not authorized",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/riders/{id}/location": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "rider matching path id"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/LocationUpdate"
                }
              }
            }
          },
          "responses": {
            "200": {
              "description": "Location accepted",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/LocationResponse"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid coordinates",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Wrong rider",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "429": {
              "description": "Rate limited",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/riders/{id}/offers": {
        "get": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "rider matching path id"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Offers",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/OffersResponse"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Wrong rider",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/riders/{id}/offers/{offerId}/accept": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "offered rider matching path id"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            },
            {
              "in": "path",
              "name": "offerId",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Accepted one order or a two-order batch",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/AssignmentResponse"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Wrong rider",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Offer expired, claimed, or capacity reached",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/payments/webhook": {
        "post": {
          "parameters": [
            {
              "in": "header",
              "name": "X-Signature",
              "required": true,
              "description": "t=<unix seconds>,v1=<hex HMAC-SHA256(secret, timestamp + \".\" + raw body)>",
              "schema": {
                "type": "string"
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/PaymentEvent"
                }
              }
            }
          },
          "responses": {
            "200": {
              "description": "Accepted or duplicate event"
            },
            "400": {
              "description": "Invalid event or amount mismatch",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Invalid or stale signature",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Event ID reuse",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/eval/actors": {
        "post": {
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/EvalActorsRequest"
                }
              }
            }
          },
          "responses": {
            "201": {
              "description": "Actor fixture",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/EvalActorsResponse"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid fixture",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Disabled outside evaluation",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/support/ask": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer owner",
            "admin"
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/SupportRequest"
                }
              }
            }
          },
          "responses": {
            "200": {
              "description": "Grounded support answer",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/SupportResponse"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid request",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found or not authorized",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
```

#### SUITE-0299 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 3, \"restaurants\": 1, \"customers\": 2, \"near\": {\"lat\": 12.9, \"lng\": 77.6}, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:01:55.855263+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1686"
  },
  "actual_status": 201,
  "call_id": "SUITE-0299",
  "response_body": {
    "riders": [
      {
        "id": "6743f835-c082-4b9a-a337-dc245b85dc65",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "c8faab1c-e965-43ad-9d88-69165e826513",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "5dbc95bd-1c97-4b3e-8d9c-537c3b59f4b0",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "ec79b5a5-2216-4136-9b5e-42df6db8cb05",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "a0ae9f8e-55a0-4e6d-986e-1a4025e30962",
        "token": "<REDACTED>"
      },
      {
        "id": "eae62c3f-2aea-4f2d-bc70-f185683b2930",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0300 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "110",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 3, \"restaurants\": 1, \"customers\": 1, \"near\": {\"lat\": 12.9716, \"lng\": 77.5946}, \"rider_capacity\": 4}"
  },
  "started_at": "2026-12-21T14:01:55.970000+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1417"
  },
  "actual_status": 201,
  "call_id": "SUITE-0300",
  "response_body": {
    "riders": [
      {
        "id": "8ab13a3e-a6f9-4174-ad8f-cf8dd826b3b6",
        "token": "<REDACTED>",
        "capacity": 4
      },
      {
        "id": "0020bf61-3916-4ce1-b8ec-e32af4749884",
        "token": "<REDACTED>",
        "capacity": 4
      },
      {
        "id": "36872969-42b7-42f6-8518-e9d93e68f15d",
        "token": "<REDACTED>",
        "capacity": 4
      }
    ],
    "restaurants": [
      {
        "id": "67859d91-ce08-4eee-bacb-e42ce7176824",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "82f422aa-0232-471c-86f2-142fcde97ed0",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0301 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "f8392010-6534-4c97-a5f5-46887afc23ea",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"67859d91-ce08-4eee-bacb-e42ce7176824\", \"total\": 1200, \"lat\": 12.9716, \"lng\": 77.5946}"
  },
  "started_at": "2026-12-21T14:01:55.979720+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "278"
  },
  "actual_status": 201,
  "call_id": "SUITE-0301",
  "response_body": {
    "id": "0bfde3ca-e340-4842-a2b8-6b432ddf5ab6",
    "customer": "82f422aa-0232-471c-86f2-142fcde97ed0",
    "restaurant": "67859d91-ce08-4eee-bacb-e42ce7176824",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9716,
    "lng": 77.5946,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861715.980999,
    "items": []
  }
}
```

#### SUITE-0302 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/payments/webhook",
    "headers": {
      "Content-Length": "157",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "X-Signature": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"id\": \"sim-bb45ce74-87cb-49c4-bf24-1de7a23a4014\", \"type\": \"payment.succeeded\", \"data\": {\"order_id\": \"0bfde3ca-e340-4842-a2b8-6b432ddf5ab6\", \"amount\": 1200}}"
  },
  "started_at": "2026-12-21T14:01:55.984173+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:55 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "actual_status": 200,
  "call_id": "SUITE-0302",
  "response_body": {
    "received": true
  }
}
```

#### SUITE-0303 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/0bfde3ca-e340-4842-a2b8-6b432ddf5ab6/status",
    "headers": {
      "Content-Length": "22",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"ACCEPTED\"}"
  },
  "started_at": "2026-12-21T14:01:55.988258+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "actual_status": 200,
  "call_id": "SUITE-0303",
  "response_body": {
    "id": "0bfde3ca-e340-4842-a2b8-6b432ddf5ab6",
    "status": "ACCEPTED",
    "total": 1200
  }
}
```

#### SUITE-0304 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/0bfde3ca-e340-4842-a2b8-6b432ddf5ab6/status",
    "headers": {
      "Content-Length": "19",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"READY\"}"
  },
  "started_at": "2026-12-21T14:01:56.008586+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "actual_status": 200,
  "call_id": "SUITE-0304",
  "response_body": {
    "id": "0bfde3ca-e340-4842-a2b8-6b432ddf5ab6",
    "status": "READY",
    "total": 1200
  }
}
```

#### SUITE-0305 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "f3cda107-c261-427a-8b82-b1008544249d",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"67859d91-ce08-4eee-bacb-e42ce7176824\", \"total\": 1200, \"lat\": 12.9726, \"lng\": 77.5946}"
  },
  "started_at": "2026-12-21T14:01:56.014390+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "279"
  },
  "actual_status": 201,
  "call_id": "SUITE-0305",
  "response_body": {
    "id": "b31463a6-e43a-4e94-96b6-57c8a6c3289b",
    "customer": "82f422aa-0232-471c-86f2-142fcde97ed0",
    "restaurant": "67859d91-ce08-4eee-bacb-e42ce7176824",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9726,
    "lng": 77.5946,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861716.0172532,
    "items": []
  }
}
```

#### SUITE-0306 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/payments/webhook",
    "headers": {
      "Content-Length": "157",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "X-Signature": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"id\": \"sim-24513665-b66e-4cdf-b508-32f297f68b79\", \"type\": \"payment.succeeded\", \"data\": {\"order_id\": \"b31463a6-e43a-4e94-96b6-57c8a6c3289b\", \"amount\": 1200}}"
  },
  "started_at": "2026-12-21T14:01:56.018724+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "actual_status": 200,
  "call_id": "SUITE-0306",
  "response_body": {
    "received": true
  }
}
```

#### SUITE-0307 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/b31463a6-e43a-4e94-96b6-57c8a6c3289b/status",
    "headers": {
      "Content-Length": "22",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"ACCEPTED\"}"
  },
  "started_at": "2026-12-21T14:01:56.026293+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "actual_status": 200,
  "call_id": "SUITE-0307",
  "response_body": {
    "id": "b31463a6-e43a-4e94-96b6-57c8a6c3289b",
    "status": "ACCEPTED",
    "total": 1200
  }
}
```

#### SUITE-0308 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/b31463a6-e43a-4e94-96b6-57c8a6c3289b/status",
    "headers": {
      "Content-Length": "19",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"READY\"}"
  },
  "started_at": "2026-12-21T14:01:56.030261+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "actual_status": 200,
  "call_id": "SUITE-0308",
  "response_body": {
    "id": "b31463a6-e43a-4e94-96b6-57c8a6c3289b",
    "status": "READY",
    "total": 1200
  }
}
```

#### SUITE-0309 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "115",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "18c38917-3745-46f7-877c-0b14d717ec46",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"67859d91-ce08-4eee-bacb-e42ce7176824\", \"total\": 1200, \"lat\": 12.973600000000001, \"lng\": 77.5946}"
  },
  "started_at": "2026-12-21T14:01:56.034016+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "289"
  },
  "actual_status": 201,
  "call_id": "SUITE-0309",
  "response_body": {
    "id": "52579bbd-60ec-4aab-9d08-3b49e16861fe",
    "customer": "82f422aa-0232-471c-86f2-142fcde97ed0",
    "restaurant": "67859d91-ce08-4eee-bacb-e42ce7176824",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.973600000000001,
    "lng": 77.5946,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861716.036722,
    "items": []
  }
}
```

#### SUITE-0310 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/payments/webhook",
    "headers": {
      "Content-Length": "157",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "X-Signature": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"id\": \"sim-3e8a08f2-15d0-43a5-9b2e-c8b6870f363e\", \"type\": \"payment.succeeded\", \"data\": {\"order_id\": \"52579bbd-60ec-4aab-9d08-3b49e16861fe\", \"amount\": 1200}}"
  },
  "started_at": "2026-12-21T14:01:56.038483+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "actual_status": 200,
  "call_id": "SUITE-0310",
  "response_body": {
    "received": true
  }
}
```

#### SUITE-0311 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/52579bbd-60ec-4aab-9d08-3b49e16861fe/status",
    "headers": {
      "Content-Length": "22",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"ACCEPTED\"}"
  },
  "started_at": "2026-12-21T14:01:56.040649+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "actual_status": 200,
  "call_id": "SUITE-0311",
  "response_body": {
    "id": "52579bbd-60ec-4aab-9d08-3b49e16861fe",
    "status": "ACCEPTED",
    "total": 1200
  }
}
```

#### SUITE-0312 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/52579bbd-60ec-4aab-9d08-3b49e16861fe/status",
    "headers": {
      "Content-Length": "19",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"READY\"}"
  },
  "started_at": "2026-12-21T14:01:56.043271+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "actual_status": 200,
  "call_id": "SUITE-0312",
  "response_body": {
    "id": "52579bbd-60ec-4aab-9d08-3b49e16861fe",
    "status": "READY",
    "total": 1200
  }
}
```

#### SUITE-0313 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "1c1f14de-d3eb-4e3d-b604-d9ba86a36283",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"67859d91-ce08-4eee-bacb-e42ce7176824\", \"total\": 1200, \"lat\": 12.9746, \"lng\": 77.5946}"
  },
  "started_at": "2026-12-21T14:01:56.045963+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "279"
  },
  "actual_status": 201,
  "call_id": "SUITE-0313",
  "response_body": {
    "id": "e3607182-dcce-4469-bd56-43b5e703f194",
    "customer": "82f422aa-0232-471c-86f2-142fcde97ed0",
    "restaurant": "67859d91-ce08-4eee-bacb-e42ce7176824",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9746,
    "lng": 77.5946,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861716.0471501,
    "items": []
  }
}
```

#### SUITE-0314 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/payments/webhook",
    "headers": {
      "Content-Length": "157",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "X-Signature": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"id\": \"sim-22fe0478-bb8f-4898-b470-c1ac6575bf30\", \"type\": \"payment.succeeded\", \"data\": {\"order_id\": \"e3607182-dcce-4469-bd56-43b5e703f194\", \"amount\": 1200}}"
  },
  "started_at": "2026-12-21T14:01:56.048601+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "actual_status": 200,
  "call_id": "SUITE-0314",
  "response_body": {
    "received": true
  }
}
```

#### SUITE-0315 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/e3607182-dcce-4469-bd56-43b5e703f194/status",
    "headers": {
      "Content-Length": "22",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"ACCEPTED\"}"
  },
  "started_at": "2026-12-21T14:01:56.055888+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "actual_status": 200,
  "call_id": "SUITE-0315",
  "response_body": {
    "id": "e3607182-dcce-4469-bd56-43b5e703f194",
    "status": "ACCEPTED",
    "total": 1200
  }
}
```

#### SUITE-0316 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/e3607182-dcce-4469-bd56-43b5e703f194/status",
    "headers": {
      "Content-Length": "19",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"READY\"}"
  },
  "started_at": "2026-12-21T14:01:56.059711+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "actual_status": 200,
  "call_id": "SUITE-0316",
  "response_body": {
    "id": "e3607182-dcce-4469-bd56-43b5e703f194",
    "status": "READY",
    "total": 1200
  }
}
```

#### SUITE-0317 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "c3f816cd-27dc-4066-b86f-9402fed2cead",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"67859d91-ce08-4eee-bacb-e42ce7176824\", \"total\": 1200, \"lat\": 12.9756, \"lng\": 77.5946}"
  },
  "started_at": "2026-12-21T14:01:56.063841+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "278"
  },
  "actual_status": 201,
  "call_id": "SUITE-0317",
  "response_body": {
    "id": "a9f403c8-2b03-4ab8-81de-df4020ac4e1f",
    "customer": "82f422aa-0232-471c-86f2-142fcde97ed0",
    "restaurant": "67859d91-ce08-4eee-bacb-e42ce7176824",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9756,
    "lng": 77.5946,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861716.066692,
    "items": []
  }
}
```

#### SUITE-0318 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/payments/webhook",
    "headers": {
      "Content-Length": "157",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "X-Signature": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"id\": \"sim-422bc617-b413-4996-b2f8-326b8ddd93a7\", \"type\": \"payment.succeeded\", \"data\": {\"order_id\": \"a9f403c8-2b03-4ab8-81de-df4020ac4e1f\", \"amount\": 1200}}"
  },
  "started_at": "2026-12-21T14:01:56.068148+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "actual_status": 200,
  "call_id": "SUITE-0318",
  "response_body": {
    "received": true
  }
}
```

#### SUITE-0319 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/a9f403c8-2b03-4ab8-81de-df4020ac4e1f/status",
    "headers": {
      "Content-Length": "22",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"ACCEPTED\"}"
  },
  "started_at": "2026-12-21T14:01:56.070737+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "actual_status": 200,
  "call_id": "SUITE-0319",
  "response_body": {
    "id": "a9f403c8-2b03-4ab8-81de-df4020ac4e1f",
    "status": "ACCEPTED",
    "total": 1200
  }
}
```

#### SUITE-0320 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/a9f403c8-2b03-4ab8-81de-df4020ac4e1f/status",
    "headers": {
      "Content-Length": "19",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"READY\"}"
  },
  "started_at": "2026-12-21T14:01:56.073327+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "actual_status": 200,
  "call_id": "SUITE-0320",
  "response_body": {
    "id": "a9f403c8-2b03-4ab8-81de-df4020ac4e1f",
    "status": "READY",
    "total": 1200
  }
}
```

#### SUITE-0321 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/0020bf61-3916-4ce1-b8ec-e32af4749884/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:56.081191+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0321",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0322 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/8ab13a3e-a6f9-4174-ad8f-cf8dd826b3b6/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:56.081007+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "114"
  },
  "actual_status": 200,
  "call_id": "SUITE-0322",
  "response_body": {
    "offers": [
      {
        "offer_id": "6662d223-4ae3-43df-a4b4-cc0fa736ad7d",
        "order_id": "0bfde3ca-e340-4842-a2b8-6b432ddf5ab6"
      }
    ]
  }
}
```

#### SUITE-0323 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/36872969-42b7-42f6-8518-e9d93e68f15d/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:01:56.081386+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "420"
  },
  "actual_status": 200,
  "call_id": "SUITE-0323",
  "response_body": {
    "offers": [
      {
        "offer_id": "baa476c2-56a1-4fa7-b03a-ee1b7b1f2fef",
        "order_id": "b31463a6-e43a-4e94-96b6-57c8a6c3289b"
      },
      {
        "offer_id": "2c1e19f3-cdf8-437c-a5ba-545e686cb670",
        "order_id": "52579bbd-60ec-4aab-9d08-3b49e16861fe"
      },
      {
        "offer_id": "e43bd1e8-9ac0-40d7-825a-95b04d0cb3c0",
        "order_id": "e3607182-dcce-4469-bd56-43b5e703f194"
      },
      {
        "offer_id": "8f5184e7-3255-4770-8d79-8c3b4d053240",
        "order_id": "a9f403c8-2b03-4ab8-81de-df4020ac4e1f"
      }
    ]
  }
}
```

#### SUITE-0324 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/8ab13a3e-a6f9-4174-ad8f-cf8dd826b3b6/offers/6662d223-4ae3-43df-a4b4-cc0fa736ad7d/accept",
    "headers": {
      "Content-Length": "2",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{}"
  },
  "started_at": "2026-12-21T14:01:56.085486+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "121"
  },
  "actual_status": 200,
  "call_id": "SUITE-0324",
  "response_body": {
    "order_id": "0bfde3ca-e340-4842-a2b8-6b432ddf5ab6",
    "order_ids": [
      "0bfde3ca-e340-4842-a2b8-6b432ddf5ab6"
    ],
    "status": "READY"
  }
}
```

#### SUITE-0325 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/0bfde3ca-e340-4842-a2b8-6b432ddf5ab6/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"PICKED_UP\"}"
  },
  "started_at": "2026-12-21T14:01:56.088981+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0325",
  "response_body": {
    "id": "0bfde3ca-e340-4842-a2b8-6b432ddf5ab6",
    "status": "PICKED_UP",
    "total": 1200
  }
}
```

#### SUITE-0326 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/0bfde3ca-e340-4842-a2b8-6b432ddf5ab6/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"DELIVERED\"}"
  },
  "started_at": "2026-12-21T14:01:56.093858+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0326",
  "response_body": {
    "id": "0bfde3ca-e340-4842-a2b8-6b432ddf5ab6",
    "status": "DELIVERED",
    "total": 1200
  }
}
```

#### SUITE-0327 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/36872969-42b7-42f6-8518-e9d93e68f15d/offers/baa476c2-56a1-4fa7-b03a-ee1b7b1f2fef/accept",
    "headers": {
      "Content-Length": "2",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{}"
  },
  "started_at": "2026-12-21T14:01:56.098549+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "121"
  },
  "actual_status": 200,
  "call_id": "SUITE-0327",
  "response_body": {
    "order_id": "b31463a6-e43a-4e94-96b6-57c8a6c3289b",
    "order_ids": [
      "b31463a6-e43a-4e94-96b6-57c8a6c3289b"
    ],
    "status": "READY"
  }
}
```

#### SUITE-0328 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/b31463a6-e43a-4e94-96b6-57c8a6c3289b/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"PICKED_UP\"}"
  },
  "started_at": "2026-12-21T14:01:56.102271+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0328",
  "response_body": {
    "id": "b31463a6-e43a-4e94-96b6-57c8a6c3289b",
    "status": "PICKED_UP",
    "total": 1200
  }
}
```

#### SUITE-0329 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/b31463a6-e43a-4e94-96b6-57c8a6c3289b/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"DELIVERED\"}"
  },
  "started_at": "2026-12-21T14:01:56.105787+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0329",
  "response_body": {
    "id": "b31463a6-e43a-4e94-96b6-57c8a6c3289b",
    "status": "DELIVERED",
    "total": 1200
  }
}
```

#### SUITE-0330 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/36872969-42b7-42f6-8518-e9d93e68f15d/offers/2c1e19f3-cdf8-437c-a5ba-545e686cb670/accept",
    "headers": {
      "Content-Length": "2",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{}"
  },
  "started_at": "2026-12-21T14:01:56.109312+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "121"
  },
  "actual_status": 200,
  "call_id": "SUITE-0330",
  "response_body": {
    "order_id": "52579bbd-60ec-4aab-9d08-3b49e16861fe",
    "order_ids": [
      "52579bbd-60ec-4aab-9d08-3b49e16861fe"
    ],
    "status": "READY"
  }
}
```

#### SUITE-0331 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/52579bbd-60ec-4aab-9d08-3b49e16861fe/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"PICKED_UP\"}"
  },
  "started_at": "2026-12-21T14:01:56.114106+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0331",
  "response_body": {
    "id": "52579bbd-60ec-4aab-9d08-3b49e16861fe",
    "status": "PICKED_UP",
    "total": 1200
  }
}
```

#### SUITE-0332 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/52579bbd-60ec-4aab-9d08-3b49e16861fe/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"DELIVERED\"}"
  },
  "started_at": "2026-12-21T14:01:56.117632+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0332",
  "response_body": {
    "id": "52579bbd-60ec-4aab-9d08-3b49e16861fe",
    "status": "DELIVERED",
    "total": 1200
  }
}
```

#### SUITE-0333 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/36872969-42b7-42f6-8518-e9d93e68f15d/offers/e43bd1e8-9ac0-40d7-825a-95b04d0cb3c0/accept",
    "headers": {
      "Content-Length": "2",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{}"
  },
  "started_at": "2026-12-21T14:01:56.122245+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "121"
  },
  "actual_status": 200,
  "call_id": "SUITE-0333",
  "response_body": {
    "order_id": "e3607182-dcce-4469-bd56-43b5e703f194",
    "order_ids": [
      "e3607182-dcce-4469-bd56-43b5e703f194"
    ],
    "status": "READY"
  }
}
```

#### SUITE-0334 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/e3607182-dcce-4469-bd56-43b5e703f194/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"PICKED_UP\"}"
  },
  "started_at": "2026-12-21T14:01:56.126228+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0334",
  "response_body": {
    "id": "e3607182-dcce-4469-bd56-43b5e703f194",
    "status": "PICKED_UP",
    "total": 1200
  }
}
```

#### SUITE-0335 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/e3607182-dcce-4469-bd56-43b5e703f194/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"DELIVERED\"}"
  },
  "started_at": "2026-12-21T14:01:56.129764+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0335",
  "response_body": {
    "id": "e3607182-dcce-4469-bd56-43b5e703f194",
    "status": "DELIVERED",
    "total": 1200
  }
}
```

#### SUITE-0336 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/36872969-42b7-42f6-8518-e9d93e68f15d/offers/8f5184e7-3255-4770-8d79-8c3b4d053240/accept",
    "headers": {
      "Content-Length": "2",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{}"
  },
  "started_at": "2026-12-21T14:01:56.133302+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "121"
  },
  "actual_status": 200,
  "call_id": "SUITE-0336",
  "response_body": {
    "order_id": "a9f403c8-2b03-4ab8-81de-df4020ac4e1f",
    "order_ids": [
      "a9f403c8-2b03-4ab8-81de-df4020ac4e1f"
    ],
    "status": "READY"
  }
}
```

#### SUITE-0337 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/a9f403c8-2b03-4ab8-81de-df4020ac4e1f/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"PICKED_UP\"}"
  },
  "started_at": "2026-12-21T14:01:56.137039+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0337",
  "response_body": {
    "id": "a9f403c8-2b03-4ab8-81de-df4020ac4e1f",
    "status": "PICKED_UP",
    "total": 1200
  }
}
```

#### SUITE-0338 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/a9f403c8-2b03-4ab8-81de-df4020ac4e1f/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"DELIVERED\"}"
  },
  "started_at": "2026-12-21T14:01:56.140457+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:01:56 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0338",
  "response_body": {
    "id": "a9f403c8-2b03-4ab8-81de-df4020ac4e1f",
    "status": "DELIVERED",
    "total": 1200
  }
}
```

#### SUITE-0339 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/0020bf61-3916-4ce1-b8ec-e32af4749884/location",
    "headers": {
      "Content-Length": "33",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.97191, \"lng\": 77.5946}"
  },
  "started_at": "2026-12-21T14:02:00.985795+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:00 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0339",
  "response_body": {
    "accepted": true,
    "received_at": 1797861720.987574
  }
}
```

#### SUITE-0340 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/8ab13a3e-a6f9-4174-ad8f-cf8dd826b3b6/location",
    "headers": {
      "Content-Length": "33",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.97161, \"lng\": 77.5946}"
  },
  "started_at": "2026-12-21T14:02:00.985297+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:00 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0340",
  "response_body": {
    "accepted": true,
    "received_at": 1797861720.987273
  }
}
```

#### SUITE-0341 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/36872969-42b7-42f6-8518-e9d93e68f15d/location",
    "headers": {
      "Content-Length": "33",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.97221, \"lng\": 77.5946}"
  },
  "started_at": "2026-12-21T14:02:00.986117+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 92012,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:00 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "48"
  },
  "actual_status": 200,
  "call_id": "SUITE-0341",
  "response_body": {
    "accepted": true,
    "received_at": 1797861720.98818
  }
}
```

#### SUITE-0342 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 3, \"restaurants\": 1, \"customers\": 2, \"near\": {\"lat\": 12.9, \"lng\": 77.6}, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:02:06.017993+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1686"
  },
  "actual_status": 201,
  "call_id": "SUITE-0342",
  "response_body": {
    "riders": [
      {
        "id": "2d53fcb7-a2ae-4e4e-b1ef-5176d6dab1b7",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "535d0f2d-5256-4e37-a1cf-95ac4e5a0712",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "e6a9f875-c497-400d-b758-e73e8c701827",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "91ee34cb-8099-495a-a4a2-ea58227f61ac",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "63591c9d-719f-4269-9fcb-8c0467729edb",
        "token": "<REDACTED>"
      },
      {
        "id": "3c40c801-8acb-4a68-9559-0d0f00eed0c1",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0343 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "key-1797861726029022000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"91ee34cb-8099-495a-a4a2-ea58227f61ac\", \"total\": 1200, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:06.029160+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "actual_status": 201,
  "call_id": "SUITE-0343",
  "response_body": {
    "id": "7d358eda-7b73-46f3-abad-b19305d1ec6c",
    "customer": "63591c9d-719f-4269-9fcb-8c0467729edb",
    "restaurant": "91ee34cb-8099-495a-a4a2-ea58227f61ac",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861726.030996,
    "items": []
  }
}
```

#### SUITE-0344 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:56505/chat/completions",
    "headers": {
      "Content-Length": "700",
      "Host": "127.0.0.1:56505",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"model\": \"fake-support-test-model\", \"messages\": [{\"role\": \"system\", \"content\": \"Answer support questions only from the lookup_order tool. Never guess order status, payment state, delay reason, or rider location. Call the tool for the requested order.\"}, {\"role\": \"user\", \"content\": \"{\\\"order_id\\\": \\\"7d358eda-7b73-46f3-abad-b19305d1ec6c\\\", \\\"question\\\": \\\"Why is it late?\\\"}\"}], \"tools\": [{\"type\": \"function\", \"function\": {\"name\": \"lookup_order\", \"description\": \"Read the authenticated customer order and current rider location.\", \"parameters\": {\"type\": \"object\", \"properties\": {\"order_id\": {\"type\": \"string\"}}, \"required\": [\"order_id\"], \"additionalProperties\": false}}}], \"tool_choice\": \"required\"}"
  },
  "started_at": "2026-12-21T14:02:06.036100+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91903,
  "response_headers": {
    "Server": "BaseHTTP Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json",
    "Content-Length": "217"
  },
  "actual_status": 200,
  "finished_at": "2026-12-21T14:02:06.037483+00:00",
  "result": "CAPTURED",
  "call_id": "SUITE-0344",
  "response_body": {
    "choices": [
      {
        "message": {
          "role": "assistant",
          "tool_calls": [
            {
              "id": "fake-call",
              "type": "function",
              "function": {
                "name": "lookup_order",
                "arguments": "{\"order_id\": \"7d358eda-7b73-46f3-abad-b19305d1ec6c\"}"
              }
            }
          ]
        }
      }
    ]
  }
}
```

#### SUITE-0345 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:56505/chat/completions",
    "headers": {
      "Content-Length": "784",
      "Host": "127.0.0.1:56505",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"model\": \"fake-support-test-model\", \"messages\": [{\"role\": \"system\", \"content\": \"Answer support questions only from the lookup_order tool. Never guess order status, payment state, delay reason, or rider location. Call the tool for the requested order.\"}, {\"role\": \"user\", \"content\": \"{\\\"order_id\\\": \\\"7d358eda-7b73-46f3-abad-b19305d1ec6c\\\", \\\"question\\\": \\\"Why is it late?\\\"}\"}, {\"role\": \"assistant\", \"tool_calls\": [{\"id\": \"fake-call\", \"type\": \"function\", \"function\": {\"name\": \"lookup_order\", \"arguments\": \"{\\\"order_id\\\": \\\"7d358eda-7b73-46f3-abad-b19305d1ec6c\\\"}\"}}]}, {\"role\": \"tool\", \"tool_call_id\": \"fake-call\", \"name\": \"lookup_order\", \"content\": \"{\\\"status\\\":\\\"PLACED\\\",\\\"delay_reason\\\":\\\"payment_pending\\\",\\\"rider_location\\\":null}\"}], \"response_format\": {\"type\": \"json_object\"}}"
  },
  "started_at": "2026-12-21T14:02:06.039051+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91903,
  "response_headers": {
    "Server": "BaseHTTP Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json",
    "Content-Length": "144"
  },
  "actual_status": 200,
  "finished_at": "2026-12-21T14:02:06.039809+00:00",
  "result": "CAPTURED",
  "call_id": "SUITE-0345",
  "response_body": {
    "choices": [
      {
        "message": {
          "role": "assistant",
          "content": "{\"answer\": \"Order status is PLACED. Ops delay category is payment_pending.\"}"
        }
      }
    ]
  }
}
```

#### SUITE-0346 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/support/ask",
    "headers": {
      "Content-Length": "83",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"order_id\": \"7d358eda-7b73-46f3-abad-b19305d1ec6c\", \"question\": \"Why is it late?\"}"
  },
  "started_at": "2026-12-21T14:02:06.034137+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "148"
  },
  "actual_status": 200,
  "call_id": "SUITE-0346",
  "response_body": {
    "answer": "Order status is PLACED. Ops delay category is payment_pending.",
    "status": "PLACED",
    "delay_reason": "payment_pending",
    "rider_location": null
  }
}
```

#### SUITE-0347 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/7d358eda-7b73-46f3-abad-b19305d1ec6c/cancel",
    "headers": {
      "Content-Length": "2",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{}"
  },
  "started_at": "2026-12-21T14:02:06.040550+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0347",
  "response_body": {
    "id": "7d358eda-7b73-46f3-abad-b19305d1ec6c",
    "status": "CANCELLED",
    "total": 1200
  }
}
```

#### SUITE-0348 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/docs",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.045080+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "15502"
  },
  "actual_status": 200,
  "call_id": "SUITE-0348",
  "response_body": {
    "openapi": "3.0.3",
    "info": {
      "title": "Tomato Live API",
      "version": "1.2.0"
    },
    "components": {
      "securitySchemes": {
        "bearerAuth": {
          "type": "http",
          "scheme": "bearer",
          "bearerFormat": "JWT"
        }
      },
      "schemas": {
        "Order": {
          "type": "object",
          "required": [
            "id",
            "status",
            "total",
            "items"
          ],
          "properties": {
            "id": {
              "type": "string"
            },
            "customer": {
              "type": "string"
            },
            "restaurant": {
              "type": "string"
            },
            "rider": {
              "type": "string",
              "nullable": true
            },
            "status": {
              "type": "string",
              "enum": [
                "PLACED",
                "ACCEPTED",
                "READY",
                "PICKED_UP",
                "DELIVERED",
                "CANCELLED"
              ]
            },
            "total": {
              "type": "integer",
              "minimum": 0
            },
            "payment": {
              "type": "string",
              "enum": [
                "PENDING",
                "PAID"
              ]
            },
            "lat": {
              "type": "number",
              "minimum": -90,
              "maximum": 90
            },
            "lng": {
              "type": "number",
              "minimum": -180,
              "maximum": 180
            },
            "items": {
              "type": "array",
              "items": {
                "$ref": "#/components/schemas/OrderItem"
              }
            }
          }
        },
        "OrderItem": {
          "type": "object",
          "required": [
            "item_id",
            "name",
            "unit_price",
            "quantity"
          ],
          "properties": {
            "item_id": {
              "type": "string"
            },
            "name": {
              "type": "string"
            },
            "unit_price": {
              "type": "integer",
              "minimum": 1
            },
            "quantity": {
              "type": "integer",
              "minimum": 1,
              "maximum": 20
            }
          }
        },
        "MenuItemCreate": {
          "type": "object",
          "required": [
            "name",
            "unit_price"
          ],
          "additionalProperties": false,
          "properties": {
            "name": {
              "type": "string",
              "minLength": 1,
              "maxLength": 120
            },
            "unit_price": {
              "type": "integer",
              "minimum": 1,
              "maximum": 100000000
            }
          }
        },
        "MenuResponse": {
          "type": "object",
          "required": [
            "items"
          ],
          "properties": {
            "items": {
              "type": "array",
              "items": {
                "type": "object",
                "required": [
                  "id",
                  "name",
                  "unit_price"
                ],
                "properties": {
                  "id": {
                    "type": "string"
                  },
                  "name": {
                    "type": "string"
                  },
                  "unit_price": {
                    "type": "integer"
                  }
                }
              }
            }
          }
        },
        "OrderCreate": {
          "type": "object",
          "required": [
            "restaurant_id",
            "lat",
            "lng"
          ],
          "additionalProperties": false,
          "properties": {
            "restaurant_id": {
              "type": "string",
              "minLength": 1
            },
            "items": {
              "type": "array",
              "minItems": 1,
              "maxItems": 30,
              "items": {
                "type": "object",
                "required": [
                  "item_id",
                  "quantity"
                ],
                "properties": {
                  "item_id": {
                    "type": "string"
                  },
                  "quantity": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 20
                  }
                }
              }
            },
            "total": {
              "type": "integer",
              "description": "Optional consistency check; the server computes the total from menu prices. Total-only creation is enabled only on the evaluator fixture deployment."
            },
            "lat": {
              "type": "number",
              "minimum": -90,
              "maximum": 90
            },
            "lng": {
              "type": "number",
              "minimum": -180,
              "maximum": 180
            }
          }
        },
        "StatusUpdate": {
          "type": "object",
          "required": [
            "status"
          ],
          "additionalProperties": false,
          "properties": {
            "status": {
              "type": "string",
              "enum": [
                "ACCEPTED",
                "READY",
                "PICKED_UP",
                "DELIVERED"
              ]
            }
          }
        },
        "LocationUpdate": {
          "type": "object",
          "required": [
            "lat",
            "lng"
          ],
          "additionalProperties": false,
          "properties": {
            "lat": {
              "type": "number",
              "minimum": -90,
              "maximum": 90
            },
            "lng": {
              "type": "number",
              "minimum": -180,
              "maximum": 180
            }
          }
        },
        "EvalActorsRequest": {
          "type": "object",
          "required": [
            "riders",
            "restaurants",
            "customers"
          ],
          "description": "The brief-shaped request supplies near and rider_capacity. For compatibility, the handler defaults near to {lat: 0, lng: 0} and rider_capacity to 2 when omitted.",
          "properties": {
            "riders": {
              "type": "integer",
              "minimum": 0,
              "maximum": 300
            },
            "restaurants": {
              "type": "integer",
              "minimum": 0,
              "maximum": 300
            },
            "customers": {
              "type": "integer",
              "minimum": 0,
              "maximum": 300
            },
            "near": {
              "type": "object",
              "required": [
                "lat",
                "lng"
              ],
              "default": {
                "lat": 0,
                "lng": 0
              },
              "properties": {
                "lat": {
                  "type": "number"
                },
                "lng": {
                  "type": "number"
                }
              }
            },
            "rider_capacity": {
              "type": "integer",
              "minimum": 1,
              "maximum": 20,
              "default": 2
            }
          }
        },
        "Actor": {
          "type": "object",
          "required": [
            "id",
            "token"
          ],
          "properties": {
            "id": {
              "type": "string"
            },
            "token": "<REDACTED>",
            "capacity": {
              "type": "integer"
            }
          }
        },
        "EvalActorsResponse": {
          "type": "object",
          "required": [
            "riders",
            "restaurants",
            "customers"
          ],
          "properties": {
            "riders": {
              "type": "array",
              "items": {
                "$ref": "#/components/schemas/Actor"
              }
            },
            "restaurants": {
              "type": "array",
              "items": {
                "$ref": "#/components/schemas/Actor"
              }
            },
            "customers": {
              "type": "array",
              "items": {
                "$ref": "#/components/schemas/Actor"
              }
            }
          }
        },
        "OffersResponse": {
          "type": "object",
          "required": [
            "offers"
          ],
          "properties": {
            "offers": {
              "type": "array",
              "items": {
                "type": "object",
                "required": [
                  "offer_id",
                  "order_id"
                ],
                "properties": {
                  "offer_id": {
                    "type": "string"
                  },
                  "order_id": {
                    "type": "string"
                  }
                }
              }
            }
          }
        },
        "SupportRequest": {
          "type": "object",
          "required": [
            "order_id",
            "question"
          ],
          "properties": {
            "order_id": {
              "type": "string"
            },
            "question": {
              "type": "string",
              "minLength": 1,
              "maxLength": 1000
            }
          }
        },
        "SupportResponse": {
          "type": "object",
          "required": [
            "answer",
            "status",
            "delay_reason",
            "rider_location"
          ],
          "properties": {
            "answer": {
              "type": "string"
            },
            "status": {
              "type": "string"
            },
            "delay_reason": {
              "type": "string"
            },
            "rider_location": {
              "type": "object",
              "nullable": true,
              "properties": {
                "lat": {
                  "type": "number"
                },
                "lng": {
                  "type": "number"
                },
                "updated_at": {
                  "type": "number"
                }
              }
            }
          }
        },
        "AssignmentResponse": {
          "type": "object",
          "required": [
            "order_id",
            "order_ids",
            "status"
          ],
          "properties": {
            "order_id": {
              "type": "string"
            },
            "order_ids": {
              "type": "array",
              "maxItems": 2,
              "items": {
                "type": "string"
              }
            },
            "status": {
              "type": "string"
            }
          }
        },
        "LocationResponse": {
          "type": "object",
          "required": [
            "accepted",
            "received_at"
          ],
          "properties": {
            "accepted": {
              "type": "boolean"
            },
            "received_at": {
              "type": "number"
            }
          }
        },
        "PaymentEvent": {
          "type": "object",
          "required": [
            "id",
            "type",
            "data"
          ],
          "properties": {
            "id": {
              "type": "string"
            },
            "type": {
              "type": "string",
              "enum": [
                "payment.succeeded"
              ]
            },
            "data": {
              "type": "object",
              "required": [
                "order_id",
                "amount"
              ],
              "properties": {
                "order_id": {
                  "type": "string"
                },
                "amount": {
                  "type": "integer",
                  "minimum": 0
                }
              }
            }
          }
        },
        "Error": {
          "type": "object",
          "required": [
            "error",
            "message"
          ],
          "properties": {
            "error": {
              "type": "string"
            },
            "message": {
              "type": "string"
            }
          }
        }
      }
    },
    "paths": {
      "/health": {
        "get": {
          "responses": {
            "200": {
              "description": "Ready"
            },
            "503": {
              "description": "Database unavailable",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer"
          ],
          "parameters": [
            {
              "in": "header",
              "name": "Idempotency-Key",
              "required": true,
              "schema": {
                "type": "string",
                "minLength": 1,
                "maxLength": 200
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/OrderCreate"
                }
              }
            }
          },
          "responses": {
            "201": {
              "description": "Created",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "200": {
              "description": "Idempotent replay",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid request",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Key reused with different payload",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/restaurants/{id}/menu": {
        "get": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "authenticated"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Available menu items",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/MenuResponse"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Restaurant not found",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        },
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "restaurant owner"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/MenuItemCreate"
                }
              }
            }
          },
          "responses": {
            "201": {
              "description": "Menu item created"
            },
            "400": {
              "description": "Invalid item",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Not restaurant owner",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Restaurant not found",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders/{id}": {
        "get": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer owner",
            "restaurant owner",
            "assigned rider",
            "admin"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Order",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found or not authorized",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders/{id}/status": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "restaurant owner"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/StatusUpdate"
                }
              }
            }
          },
          "responses": {
            "200": {
              "description": "Updated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid request",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Forbidden",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Illegal transition, payment incomplete, rider missing, or concurrent update",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders/{id}/cancel": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer owner"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Cancelled",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Order"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Forbidden",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Cannot cancel at this state",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/orders/{id}/track": {
        "get": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer owner",
            "restaurant owner",
            "assigned rider",
            "admin"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            },
            {
              "in": "header",
              "name": "Last-Event-ID",
              "required": false,
              "schema": {
                "type": "integer",
                "minimum": 0
              }
            }
          ],
          "responses": {
            "200": {
              "description": "SSE. Each event has an id and JSON data. Send Last-Event-ID to resume.",
              "content": {
                "text/event-stream": {
                  "schema": {
                    "type": "string"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found or not authorized",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/riders/{id}/location": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "rider matching path id"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/LocationUpdate"
                }
              }
            }
          },
          "responses": {
            "200": {
              "description": "Location accepted",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/LocationResponse"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid coordinates",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Wrong rider",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "429": {
              "description": "Rate limited",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/riders/{id}/offers": {
        "get": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "rider matching path id"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Offers",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/OffersResponse"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Wrong rider",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/riders/{id}/offers/{offerId}/accept": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "offered rider matching path id"
          ],
          "parameters": [
            {
              "in": "path",
              "name": "id",
              "required": true,
              "schema": {
                "type": "string"
              }
            },
            {
              "in": "path",
              "name": "offerId",
              "required": true,
              "schema": {
                "type": "string"
              }
            }
          ],
          "responses": {
            "200": {
              "description": "Accepted one order or a two-order batch",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/AssignmentResponse"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "403": {
              "description": "Wrong rider",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Offer expired, claimed, or capacity reached",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/payments/webhook": {
        "post": {
          "parameters": [
            {
              "in": "header",
              "name": "X-Signature",
              "required": true,
              "description": "t=<unix seconds>,v1=<hex HMAC-SHA256(secret, timestamp + \".\" + raw body)>",
              "schema": {
                "type": "string"
              }
            }
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/PaymentEvent"
                }
              }
            }
          },
          "responses": {
            "200": {
              "description": "Accepted or duplicate event"
            },
            "400": {
              "description": "Invalid event or amount mismatch",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Invalid or stale signature",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "409": {
              "description": "Event ID reuse",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/eval/actors": {
        "post": {
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/EvalActorsRequest"
                }
              }
            }
          },
          "responses": {
            "201": {
              "description": "Actor fixture",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/EvalActorsResponse"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid fixture",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Disabled outside evaluation",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      },
      "/api/support/ask": {
        "post": {
          "security": [
            {
              "bearerAuth": []
            }
          ],
          "x-allowed-roles": [
            "customer owner",
            "admin"
          ],
          "requestBody": {
            "required": true,
            "content": {
              "application/json": {
                "schema": {
                  "$ref": "#/components/schemas/SupportRequest"
                }
              }
            }
          },
          "responses": {
            "200": {
              "description": "Grounded support answer",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/SupportResponse"
                  }
                }
              }
            },
            "400": {
              "description": "Invalid request",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "401": {
              "description": "Unauthenticated",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            },
            "404": {
              "description": "Not found or not authorized",
              "content": {
                "application/json": {
                  "schema": {
                    "$ref": "#/components/schemas/Error"
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
```

#### SUITE-0349 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/orders/7d358eda-7b73-46f3-abad-b19305d1ec6c/track",
    "headers": {
      "Authorization": "<REDACTED>"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.047607+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "text/event-stream",
    "Cache-Control": "no-cache, no-store",
    "Connection": "keep-alive"
  },
  "actual_status": 200,
  "call_id": "SUITE-0349",
  "response_body": "id: 70\n"
}
```

#### SUITE-0350 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/orders/7d358eda-7b73-46f3-abad-b19305d1ec6c/track",
    "headers": {
      "Authorization": "<REDACTED>",
      "Last-Event-ID": "70"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.050627+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "text/event-stream",
    "Cache-Control": "no-cache, no-store",
    "Connection": "keep-alive"
  },
  "actual_status": 200,
  "call_id": "SUITE-0350",
  "response_body": "id: 71\n"
}
```

#### SUITE-0351 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/orders/7d358eda-7b73-46f3-abad-b19305d1ec6c/track",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Last-Event-Id": "oops",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.053556+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "72"
  },
  "actual_status": 400,
  "call_id": "SUITE-0351",
  "response_body": {
    "error": "invalid_request",
    "message": "Last-Event-ID must be an integer"
  }
}
```

#### SUITE-0352 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/orders/7d358eda-7b73-46f3-abad-b19305d1ec6c/track",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.054573+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 404,
  "call_id": "SUITE-0352",
  "response_body": {
    "error": "not_found",
    "message": "Order not found"
  }
}
```

#### SUITE-0353 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 3, \"restaurants\": 1, \"customers\": 2, \"near\": {\"lat\": 12.9, \"lng\": 77.6}, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:02:06.059037+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1686"
  },
  "actual_status": 201,
  "call_id": "SUITE-0353",
  "response_body": {
    "riders": [
      {
        "id": "f6b6c654-cf36-40d8-9c01-fe68e8a98451",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "b301b179-5016-4da6-86a5-dd7b835d780e",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "8e271430-481f-4ba7-a31c-5a18d56e0aa7",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "7286c372-12c9-40b8-9082-0035e53fa5c7",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "e8dd36cb-d5cd-466e-9220-a40fbf583db9",
        "token": "<REDACTED>"
      },
      {
        "id": "b34cd3eb-e5ed-499e-8d71-ab1ba7bf9baf",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0354 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "key-1797861726063289000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"7286c372-12c9-40b8-9082-0035e53fa5c7\", \"total\": 1200, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:06.063360+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "actual_status": 201,
  "call_id": "SUITE-0354",
  "response_body": {
    "id": "86938d9a-8b5c-4e55-9cfd-cf8c9119a40b",
    "customer": "e8dd36cb-d5cd-466e-9220-a40fbf583db9",
    "restaurant": "7286c372-12c9-40b8-9082-0035e53fa5c7",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861726.064773,
    "items": []
  }
}
```

#### SUITE-0355 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/payments/webhook",
    "headers": {
      "Content-Length": "142",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "X-Signature": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"id\": \"event-1797861726070012000\", \"type\": \"payment.succeeded\", \"data\": {\"order_id\": \"86938d9a-8b5c-4e55-9cfd-cf8c9119a40b\", \"amount\": 1200}}"
  },
  "started_at": "2026-12-21T14:02:06.070242+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "actual_status": 200,
  "call_id": "SUITE-0355",
  "response_body": {
    "received": true
  }
}
```

#### SUITE-0356 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/86938d9a-8b5c-4e55-9cfd-cf8c9119a40b/status",
    "headers": {
      "Content-Length": "22",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"ACCEPTED\"}"
  },
  "started_at": "2026-12-21T14:02:06.077754+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "actual_status": 200,
  "call_id": "SUITE-0356",
  "response_body": {
    "id": "86938d9a-8b5c-4e55-9cfd-cf8c9119a40b",
    "status": "ACCEPTED",
    "total": 1200
  }
}
```

#### SUITE-0357 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/86938d9a-8b5c-4e55-9cfd-cf8c9119a40b/status",
    "headers": {
      "Content-Length": "19",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"READY\"}"
  },
  "started_at": "2026-12-21T14:02:06.081649+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "actual_status": 200,
  "call_id": "SUITE-0357",
  "response_body": {
    "id": "86938d9a-8b5c-4e55-9cfd-cf8c9119a40b",
    "status": "READY",
    "total": 1200
  }
}
```

#### SUITE-0358 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/f6b6c654-cf36-40d8-9c01-fe68e8a98451/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.085375+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0358",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0359 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/f6b6c654-cf36-40d8-9c01-fe68e8a98451/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.112726+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0359",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0360 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/f6b6c654-cf36-40d8-9c01-fe68e8a98451/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.139400+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0360",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0361 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/f6b6c654-cf36-40d8-9c01-fe68e8a98451/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.166667+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0361",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0362 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/f6b6c654-cf36-40d8-9c01-fe68e8a98451/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.193721+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0362",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0363 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/f6b6c654-cf36-40d8-9c01-fe68e8a98451/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.216241+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0363",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0364 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/f6b6c654-cf36-40d8-9c01-fe68e8a98451/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.243913+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0364",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0365 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/f6b6c654-cf36-40d8-9c01-fe68e8a98451/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.272097+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0365",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0366 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/f6b6c654-cf36-40d8-9c01-fe68e8a98451/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.301150+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0366",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0367 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/f6b6c654-cf36-40d8-9c01-fe68e8a98451/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.330698+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0367",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0368 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/b301b179-5016-4da6-86a5-dd7b835d780e/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.357347+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0368",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0369 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/b301b179-5016-4da6-86a5-dd7b835d780e/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.381690+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0369",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0370 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/b301b179-5016-4da6-86a5-dd7b835d780e/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.407959+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0370",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0371 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/b301b179-5016-4da6-86a5-dd7b835d780e/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.435257+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0371",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0372 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/b301b179-5016-4da6-86a5-dd7b835d780e/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.462969+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0372",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0373 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/b301b179-5016-4da6-86a5-dd7b835d780e/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.493593+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0373",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0374 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/b301b179-5016-4da6-86a5-dd7b835d780e/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.524675+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0374",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0375 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/b301b179-5016-4da6-86a5-dd7b835d780e/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.555535+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0375",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0376 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/b301b179-5016-4da6-86a5-dd7b835d780e/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.586316+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0376",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0377 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/8e271430-481f-4ba7-a31c-5a18d56e0aa7/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.615783+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0377",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0378 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/8e271430-481f-4ba7-a31c-5a18d56e0aa7/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.646207+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0378",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0379 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/8e271430-481f-4ba7-a31c-5a18d56e0aa7/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.676638+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0379",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0380 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/8e271430-481f-4ba7-a31c-5a18d56e0aa7/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.703783+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0380",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0381 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/8e271430-481f-4ba7-a31c-5a18d56e0aa7/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.732247+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0381",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0382 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/8e271430-481f-4ba7-a31c-5a18d56e0aa7/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.759335+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0382",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0383 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/8e271430-481f-4ba7-a31c-5a18d56e0aa7/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.786779+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0383",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0384 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/8e271430-481f-4ba7-a31c-5a18d56e0aa7/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.815667+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0384",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0385 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/8e271430-481f-4ba7-a31c-5a18d56e0aa7/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.842082+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0385",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0386 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f6b6c654-cf36-40d8-9c01-fe68e8a98451/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:06.870690+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0386",
  "response_body": {
    "accepted": true,
    "received_at": 1797861726.872013
  }
}
```

#### SUITE-0387 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/f6b6c654-cf36-40d8-9c01-fe68e8a98451/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.878409+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0387",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0388 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/f6b6c654-cf36-40d8-9c01-fe68e8a98451/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.907083+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "114"
  },
  "actual_status": 200,
  "call_id": "SUITE-0388",
  "response_body": {
    "offers": [
      {
        "offer_id": "ba5d41c8-fc38-4664-be77-e31c6fa2a92a",
        "order_id": "86938d9a-8b5c-4e55-9cfd-cf8c9119a40b"
      }
    ]
  }
}
```

#### SUITE-0389 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f6b6c654-cf36-40d8-9c01-fe68e8a98451/offers/ba5d41c8-fc38-4664-be77-e31c6fa2a92a/accept",
    "headers": {
      "Content-Length": "2",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{}"
  },
  "started_at": "2026-12-21T14:02:06.910795+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "121"
  },
  "actual_status": 200,
  "call_id": "SUITE-0389",
  "response_body": {
    "order_id": "86938d9a-8b5c-4e55-9cfd-cf8c9119a40b",
    "order_ids": [
      "86938d9a-8b5c-4e55-9cfd-cf8c9119a40b"
    ],
    "status": "READY"
  }
}
```

#### SUITE-0390 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/86938d9a-8b5c-4e55-9cfd-cf8c9119a40b/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"PICKED_UP\"}"
  },
  "started_at": "2026-12-21T14:02:06.932096+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0390",
  "response_body": {
    "id": "86938d9a-8b5c-4e55-9cfd-cf8c9119a40b",
    "status": "PICKED_UP",
    "total": 1200
  }
}
```

#### SUITE-0391 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/86938d9a-8b5c-4e55-9cfd-cf8c9119a40b/status",
    "headers": {
      "Content-Length": "23",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"DELIVERED\"}"
  },
  "started_at": "2026-12-21T14:02:06.952339+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "79"
  },
  "actual_status": 200,
  "call_id": "SUITE-0391",
  "response_body": {
    "id": "86938d9a-8b5c-4e55-9cfd-cf8c9119a40b",
    "status": "DELIVERED",
    "total": 1200
  }
}
```

#### SUITE-0392 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/health",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Origin": "http://localhost:8081",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:06.962920+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Access-Control-Allow-Origin": "http://localhost:8081",
    "Vary": "Origin",
    "Content-Length": "15"
  },
  "actual_status": 200,
  "finished_at": "2026-12-21T14:02:06.965921+00:00",
  "result": "CAPTURED",
  "call_id": "SUITE-0392",
  "response_body": "empty body"
}
```

#### SUITE-0393 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 3, \"restaurants\": 1, \"customers\": 2, \"near\": {\"lat\": 12.9, \"lng\": 77.6}, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:02:06.969818+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1686"
  },
  "actual_status": 201,
  "call_id": "SUITE-0393",
  "response_body": {
    "riders": [
      {
        "id": "b1664a4e-aa46-429b-b44f-5fceacb359d4",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "46a9eba5-127f-4ef3-80d8-fa3cee3d4174",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "dcd94d2e-6f6e-45ca-936a-1d10bae43c06",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "0a986f0e-8c37-4307-bee2-51e02455598a",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "918818d9-e6be-4b04-b57b-8039d0bb5d67",
        "token": "<REDACTED>"
      },
      {
        "id": "af805b67-54f2-4a20-9458-5c8c9b4e0ba9",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0394 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "key-1797861726974267000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"0a986f0e-8c37-4307-bee2-51e02455598a\", \"total\": 1200, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:06.974355+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "271"
  },
  "actual_status": 201,
  "call_id": "SUITE-0394",
  "response_body": {
    "id": "be508dcd-c774-41c6-83a6-676b7d19af65",
    "customer": "918818d9-e6be-4b04-b57b-8039d0bb5d67",
    "restaurant": "0a986f0e-8c37-4307-bee2-51e02455598a",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861726.97697,
    "items": []
  }
}
```

#### SUITE-0395 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/b1664a4e-aa46-429b-b44f-5fceacb359d4/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:06.980965+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0395",
  "response_body": {
    "accepted": true,
    "received_at": 1797861726.981746
  }
}
```

#### SUITE-0396 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/46a9eba5-127f-4ef3-80d8-fa3cee3d4174/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:06.994916+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:06 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0396",
  "response_body": {
    "accepted": true,
    "received_at": 1797861726.996305
  }
}
```

#### SUITE-0397 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/dcd94d2e-6f6e-45ca-936a-1d10bae43c06/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.001557+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0397",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.003126
  }
}
```

#### SUITE-0398 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/payments/webhook",
    "headers": {
      "Content-Length": "142",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "X-Signature": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"id\": \"event-1797861727007056000\", \"type\": \"payment.succeeded\", \"data\": {\"order_id\": \"be508dcd-c774-41c6-83a6-676b7d19af65\", \"amount\": 1200}}"
  },
  "started_at": "2026-12-21T14:02:07.007473+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "actual_status": 200,
  "call_id": "SUITE-0398",
  "response_body": {
    "received": true
  }
}
```

#### SUITE-0399 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/be508dcd-c774-41c6-83a6-676b7d19af65/status",
    "headers": {
      "Content-Length": "22",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"ACCEPTED\"}"
  },
  "started_at": "2026-12-21T14:02:07.013506+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "actual_status": 200,
  "call_id": "SUITE-0399",
  "response_body": {
    "id": "be508dcd-c774-41c6-83a6-676b7d19af65",
    "status": "ACCEPTED",
    "total": 1200
  }
}
```

#### SUITE-0400 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/be508dcd-c774-41c6-83a6-676b7d19af65/status",
    "headers": {
      "Content-Length": "19",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"READY\"}"
  },
  "started_at": "2026-12-21T14:02:07.024533+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "actual_status": 200,
  "call_id": "SUITE-0400",
  "response_body": {
    "id": "be508dcd-c774-41c6-83a6-676b7d19af65",
    "status": "READY",
    "total": 1200
  }
}
```

#### SUITE-0401 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/b1664a4e-aa46-429b-b44f-5fceacb359d4/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:07.030784+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0401",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0402 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/b1664a4e-aa46-429b-b44f-5fceacb359d4/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:07.057964+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "114"
  },
  "actual_status": 200,
  "call_id": "SUITE-0402",
  "response_body": {
    "offers": [
      {
        "offer_id": "8489e1e5-e61d-4aed-b3db-f6a0d710077f",
        "order_id": "be508dcd-c774-41c6-83a6-676b7d19af65"
      }
    ]
  }
}
```

#### SUITE-0403 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/b1664a4e-aa46-429b-b44f-5fceacb359d4/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:07.072050+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "114"
  },
  "actual_status": 200,
  "call_id": "SUITE-0403",
  "response_body": {
    "offers": [
      {
        "offer_id": "8489e1e5-e61d-4aed-b3db-f6a0d710077f",
        "order_id": "be508dcd-c774-41c6-83a6-676b7d19af65"
      }
    ]
  }
}
```

#### SUITE-0404 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/46a9eba5-127f-4ef3-80d8-fa3cee3d4174/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:07.078787+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0404",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0405 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/46a9eba5-127f-4ef3-80d8-fa3cee3d4174/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:07.103275+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0405",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0406 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/46a9eba5-127f-4ef3-80d8-fa3cee3d4174/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:07.130930+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0406",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0407 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/46a9eba5-127f-4ef3-80d8-fa3cee3d4174/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:07.159937+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0407",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0408 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/46a9eba5-127f-4ef3-80d8-fa3cee3d4174/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:07.185302+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0408",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0409 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/46a9eba5-127f-4ef3-80d8-fa3cee3d4174/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:07.208956+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0409",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0410 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/46a9eba5-127f-4ef3-80d8-fa3cee3d4174/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:07.237417+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0410",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0411 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/46a9eba5-127f-4ef3-80d8-fa3cee3d4174/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:07.264764+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "114"
  },
  "actual_status": 200,
  "call_id": "SUITE-0411",
  "response_body": {
    "offers": [
      {
        "offer_id": "9bd76b09-a26e-48ca-b3b5-a4412f72fed3",
        "order_id": "be508dcd-c774-41c6-83a6-676b7d19af65"
      }
    ]
  }
}
```

#### SUITE-0412 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/46a9eba5-127f-4ef3-80d8-fa3cee3d4174/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:07.267009+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "114"
  },
  "actual_status": 200,
  "call_id": "SUITE-0412",
  "response_body": {
    "offers": [
      {
        "offer_id": "9bd76b09-a26e-48ca-b3b5-a4412f72fed3",
        "order_id": "be508dcd-c774-41c6-83a6-676b7d19af65"
      }
    ]
  }
}
```

#### SUITE-0413 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/46a9eba5-127f-4ef3-80d8-fa3cee3d4174/offers/9bd76b09-a26e-48ca-b3b5-a4412f72fed3/accept",
    "headers": {
      "Content-Length": "2",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{}"
  },
  "started_at": "2026-12-21T14:02:07.269373+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "121"
  },
  "actual_status": 200,
  "call_id": "SUITE-0413",
  "response_body": {
    "order_id": "be508dcd-c774-41c6-83a6-676b7d19af65",
    "order_ids": [
      "be508dcd-c774-41c6-83a6-676b7d19af65"
    ],
    "status": "READY"
  }
}
```

#### SUITE-0414 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/b1664a4e-aa46-429b-b44f-5fceacb359d4/offers/8489e1e5-e61d-4aed-b3db-f6a0d710077f/accept",
    "headers": {
      "Content-Length": "2",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{}"
  },
  "started_at": "2026-12-21T14:02:07.273164+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "74"
  },
  "actual_status": 409,
  "call_id": "SUITE-0414",
  "response_body": {
    "error": "offer_unavailable",
    "message": "Offer expired or already claimed"
  }
}
```

#### SUITE-0415 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "key-1797861727278949000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"0a986f0e-8c37-4307-bee2-51e02455598a\", \"total\": 1200, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.279064+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "actual_status": 201,
  "call_id": "SUITE-0415",
  "response_body": {
    "id": "e0c0dc2d-8317-4a20-9737-c7492b5f7f13",
    "customer": "918818d9-e6be-4b04-b57b-8039d0bb5d67",
    "restaurant": "0a986f0e-8c37-4307-bee2-51e02455598a",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861727.280425,
    "items": []
  }
}
```

#### SUITE-0416 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/payments/webhook",
    "headers": {
      "Content-Length": "142",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "X-Signature": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"id\": \"event-1797861727282604000\", \"type\": \"payment.succeeded\", \"data\": {\"order_id\": \"e0c0dc2d-8317-4a20-9737-c7492b5f7f13\", \"amount\": 1200}}"
  },
  "started_at": "2026-12-21T14:02:07.282791+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "actual_status": 200,
  "call_id": "SUITE-0416",
  "response_body": {
    "received": true
  }
}
```

#### SUITE-0417 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/e0c0dc2d-8317-4a20-9737-c7492b5f7f13/status",
    "headers": {
      "Content-Length": "22",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"ACCEPTED\"}"
  },
  "started_at": "2026-12-21T14:02:07.286155+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "78"
  },
  "actual_status": 200,
  "call_id": "SUITE-0417",
  "response_body": {
    "id": "e0c0dc2d-8317-4a20-9737-c7492b5f7f13",
    "status": "ACCEPTED",
    "total": 1200
  }
}
```

#### SUITE-0418 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders/e0c0dc2d-8317-4a20-9737-c7492b5f7f13/status",
    "headers": {
      "Content-Length": "19",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"status\": \"READY\"}"
  },
  "started_at": "2026-12-21T14:02:07.291975+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "75"
  },
  "actual_status": 200,
  "call_id": "SUITE-0418",
  "response_body": {
    "id": "e0c0dc2d-8317-4a20-9737-c7492b5f7f13",
    "status": "READY",
    "total": 1200
  }
}
```

#### SUITE-0419 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/b1664a4e-aa46-429b-b44f-5fceacb359d4/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:07.297261+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "13"
  },
  "actual_status": 200,
  "call_id": "SUITE-0419",
  "response_body": {
    "offers": []
  }
}
```

#### SUITE-0420 — automated test suite HTTP request

```json
{
  "request": {
    "method": "GET",
    "url": "http://127.0.0.1:39127/api/riders/b1664a4e-aa46-429b-b44f-5fceacb359d4/offers",
    "headers": {
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "none"
  },
  "started_at": "2026-12-21T14:02:07.324530+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "114"
  },
  "actual_status": 200,
  "call_id": "SUITE-0420",
  "response_body": {
    "offers": [
      {
        "offer_id": "1569a29c-0cc5-4761-aec1-8baec8a2ef9e",
        "order_id": "e0c0dc2d-8317-4a20-9737-c7492b5f7f13"
      }
    ]
  }
}
```

#### SUITE-0421 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 3, \"restaurants\": 1, \"customers\": 2, \"near\": {\"lat\": 12.9, \"lng\": 77.6}, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:02:07.328495+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1686"
  },
  "actual_status": 201,
  "call_id": "SUITE-0421",
  "response_body": {
    "riders": [
      {
        "id": "5f8eb1a6-c03b-4df6-a289-53b072cf2de7",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "e170d5d5-40d6-456c-a39e-5e126c641b3f",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "f8131364-f1b8-4bf7-a035-88f5513cb4e2",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "fea3e531-2388-42f1-941b-3e990020e34b",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "22617019-b40b-4544-b58b-edfc18fd3b5e",
        "token": "<REDACTED>"
      },
      {
        "id": "8c09c81c-042c-4b95-a635-7bf066b248d0",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0422 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/orders",
    "headers": {
      "Content-Length": "98",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Idempotency-Key": "key-1797861727332289000",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"restaurant_id\": \"fea3e531-2388-42f1-941b-3e990020e34b\", \"total\": 1200, \"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.332363+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "272"
  },
  "actual_status": 201,
  "call_id": "SUITE-0422",
  "response_body": {
    "id": "03a4296b-e960-4fab-b780-20cdc736bdbd",
    "customer": "22617019-b40b-4544-b58b-edfc18fd3b5e",
    "restaurant": "fea3e531-2388-42f1-941b-3e990020e34b",
    "status": "PLACED",
    "total": 1200,
    "lat": 12.9,
    "lng": 77.6,
    "rider": null,
    "payment": "PENDING",
    "created": 1797861727.333596,
    "items": []
  }
}
```

#### SUITE-0423 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/payments/webhook",
    "headers": {
      "Content-Length": "142",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "X-Signature": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"id\": \"event-1797861727335782000\", \"type\": \"payment.succeeded\", \"data\": {\"order_id\": \"03a4296b-e960-4fab-b780-20cdc736bdbd\", \"amount\": 1201}}"
  },
  "started_at": "2026-12-21T14:02:07.335896+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "76"
  },
  "actual_status": 400,
  "call_id": "SUITE-0423",
  "response_body": {
    "error": "payment_mismatch",
    "message": "Payment amount does not match order"
  }
}
```

#### SUITE-0424 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/payments/webhook",
    "headers": {
      "Content-Length": "126",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "X-Signature": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"id\": \"evt-audit\", \"type\": \"payment.succeeded\", \"data\": {\"order_id\": \"03a4296b-e960-4fab-b780-20cdc736bdbd\", \"amount\": 1200}}"
  },
  "started_at": "2026-12-21T14:02:07.338135+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "59"
  },
  "actual_status": 401,
  "call_id": "SUITE-0424",
  "response_body": {
    "error": "invalid_signature",
    "message": "Invalid signature"
  }
}
```

#### SUITE-0425 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/payments/webhook",
    "headers": {
      "Content-Length": "126",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "X-Signature": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"id\": \"evt-audit\", \"type\": \"payment.succeeded\", \"data\": {\"order_id\": \"03a4296b-e960-4fab-b780-20cdc736bdbd\", \"amount\": 1200}}"
  },
  "started_at": "2026-12-21T14:02:07.339660+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "17"
  },
  "actual_status": 200,
  "call_id": "SUITE-0425",
  "response_body": {
    "received": true
  }
}
```

#### SUITE-0426 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/payments/webhook",
    "headers": {
      "Content-Length": "126",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "X-Signature": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"id\": \"evt-audit\", \"type\": \"payment.succeeded\", \"data\": {\"order_id\": \"03a4296b-e960-4fab-b780-20cdc736bdbd\", \"amount\": 1200}}"
  },
  "started_at": "2026-12-21T14:02:07.345836+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "34"
  },
  "actual_status": 200,
  "call_id": "SUITE-0426",
  "response_body": {
    "received": true,
    "duplicate": true
  }
}
```

#### SUITE-0427 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/payments/webhook",
    "headers": {
      "Content-Length": "134",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "X-Signature": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"id\": \"evt-audit\", \"type\": \"payment.succeeded\", \"data\": {\"order_id\": \"03a4296b-e960-4fab-b780-20cdc736bdbd\", \"amount\": 1200, \"x\": 1}}"
  },
  "started_at": "2026-12-21T14:02:07.349105+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "58"
  },
  "actual_status": 409,
  "call_id": "SUITE-0427",
  "response_body": {
    "error": "event_conflict",
    "message": "Event ID was reused"
  }
}
```

#### SUITE-0428 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/eval/actors",
    "headers": {
      "Content-Length": "104",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Connection": "close"
    },
    "body": "{\"riders\": 3, \"restaurants\": 1, \"customers\": 2, \"near\": {\"lat\": 12.9, \"lng\": 77.6}, \"rider_capacity\": 2}"
  },
  "started_at": "2026-12-21T14:02:07.353803+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "1686"
  },
  "actual_status": 201,
  "call_id": "SUITE-0428",
  "response_body": {
    "riders": [
      {
        "id": "f9ad077a-8a77-4895-8add-493b73fb10e5",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "5e13e8b1-65fe-4ab1-b6ff-b9cf14295a21",
        "token": "<REDACTED>",
        "capacity": 2
      },
      {
        "id": "875805d6-2040-4bf5-83a6-78802e1b4d2d",
        "token": "<REDACTED>",
        "capacity": 2
      }
    ],
    "restaurants": [
      {
        "id": "fccdc32c-9396-47bd-a855-c5434d07a0cb",
        "token": "<REDACTED>"
      }
    ],
    "customers": [
      {
        "id": "7976b18e-9c7a-460e-9fac-38a4f91eaf81",
        "token": "<REDACTED>"
      },
      {
        "id": "32d4e515-3515-4c59-abb7-a445bbe98909",
        "token": "<REDACTED>"
      }
    ]
  }
}
```

#### SUITE-0429 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.358267+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "50"
  },
  "actual_status": 200,
  "call_id": "SUITE-0429",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.3588622
  }
}
```

#### SUITE-0430 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.360865+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0430",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.361598
  }
}
```

#### SUITE-0431 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.363483+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0431",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.364367
  }
}
```

#### SUITE-0432 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.366212+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0432",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.367262
  }
}
```

#### SUITE-0433 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.370410+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "50"
  },
  "actual_status": 200,
  "call_id": "SUITE-0433",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.3710668
  }
}
```

#### SUITE-0434 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.374565+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "50"
  },
  "actual_status": 200,
  "call_id": "SUITE-0434",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.3751528
  }
}
```

#### SUITE-0435 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.377785+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0435",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.379189
  }
}
```

#### SUITE-0436 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.382465+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0436",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.383063
  }
}
```

#### SUITE-0437 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.384948+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0437",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.385823
  }
}
```

#### SUITE-0438 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.388117+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "50"
  },
  "actual_status": 200,
  "call_id": "SUITE-0438",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.3893251
  }
}
```

#### SUITE-0439 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.391418+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0439",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.392011
  }
}
```

#### SUITE-0440 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.394472+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0440",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.395039
  }
}
```

#### SUITE-0441 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.397141+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0441",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.397706
  }
}
```

#### SUITE-0442 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.399654+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0442",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.400578
  }
}
```

#### SUITE-0443 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.402791+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0443",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.403435
  }
}
```

#### SUITE-0444 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.405768+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "48"
  },
  "actual_status": 200,
  "call_id": "SUITE-0444",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.40638
  }
}
```

#### SUITE-0445 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.408314+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0445",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.409343
  }
}
```

#### SUITE-0446 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.413025+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0446",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.414144
  }
}
```

#### SUITE-0447 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.426495+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0447",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.431115
  }
}
```

#### SUITE-0448 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.447235+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0448",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.448906
  }
}
```

#### SUITE-0449 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.458009+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0449",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.460161
  }
}
```

#### SUITE-0450 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.471270+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "48"
  },
  "actual_status": 200,
  "call_id": "SUITE-0450",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.47255
  }
}
```

#### SUITE-0451 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.479123+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0451",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.481139
  }
}
```

#### SUITE-0452 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.485984+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0452",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.487653
  }
}
```

#### SUITE-0453 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.493130+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0453",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.495549
  }
}
```

#### SUITE-0454 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.498270+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0454",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.499135
  }
}
```

#### SUITE-0455 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.502617+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0455",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.503816
  }
}
```

#### SUITE-0456 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.508390+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0456",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.510396
  }
}
```

#### SUITE-0457 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.515477+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0457",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.516618
  }
}
```

#### SUITE-0458 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.519633+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0458",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.520523
  }
}
```

#### SUITE-0459 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.524603+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0459",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.525727
  }
}
```

#### SUITE-0460 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.529148+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0460",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.529994
  }
}
```

#### SUITE-0461 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.533071+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0461",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.533976
  }
}
```

#### SUITE-0462 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.537459+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "50"
  },
  "actual_status": 200,
  "call_id": "SUITE-0462",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.5384378
  }
}
```

#### SUITE-0463 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.541861+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "50"
  },
  "actual_status": 200,
  "call_id": "SUITE-0463",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.5428329
  }
}
```

#### SUITE-0464 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.546317+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0464",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.547529
  }
}
```

#### SUITE-0465 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.551084+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0465",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.552418
  }
}
```

#### SUITE-0466 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.556307+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0466",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.557207
  }
}
```

#### SUITE-0467 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.559980+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0467",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.561274
  }
}
```

#### SUITE-0468 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.564588+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0468",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.565575
  }
}
```

#### SUITE-0469 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.570669+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0469",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.572454
  }
}
```

#### SUITE-0470 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.578155+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0470",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.579297
  }
}
```

#### SUITE-0471 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.586723+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0471",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.588195
  }
}
```

#### SUITE-0472 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.592939+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "48"
  },
  "actual_status": 200,
  "call_id": "SUITE-0472",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.59445
  }
}
```

#### SUITE-0473 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.598686+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "50"
  },
  "actual_status": 200,
  "call_id": "SUITE-0473",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.6004322
  }
}
```

#### SUITE-0474 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.608608+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "50"
  },
  "actual_status": 200,
  "call_id": "SUITE-0474",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.6117141
  }
}
```

#### SUITE-0475 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.618903+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0475",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.620335
  }
}
```

#### SUITE-0476 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.626632+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0476",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.628083
  }
}
```

#### SUITE-0477 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.636362+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0477",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.638031
  }
}
```

#### SUITE-0478 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.643188+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "50"
  },
  "actual_status": 200,
  "call_id": "SUITE-0478",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.6483252
  }
}
```

#### SUITE-0479 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.654321+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0479",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.656497
  }
}
```

#### SUITE-0480 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.663899+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0480",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.665401
  }
}
```

#### SUITE-0481 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.678155+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0481",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.683711
  }
}
```

#### SUITE-0482 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.696678+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0482",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.697993
  }
}
```

#### SUITE-0483 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.702559+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0483",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.703747
  }
}
```

#### SUITE-0484 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.709761+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0484",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.711406
  }
}
```

#### SUITE-0485 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.718271+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0485",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.720026
  }
}
```

#### SUITE-0486 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.724758+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0486",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.726316
  }
}
```

#### SUITE-0487 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.733430+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "50"
  },
  "actual_status": 200,
  "call_id": "SUITE-0487",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.7384372
  }
}
```

#### SUITE-0488 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.745729+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Length": "49"
  },
  "actual_status": 200,
  "call_id": "SUITE-0488",
  "response_body": {
    "accepted": true,
    "received_at": 1797861727.747061
  }
}
```

#### SUITE-0489 — automated test suite HTTP request

```json
{
  "request": {
    "method": "POST",
    "url": "http://127.0.0.1:39127/api/riders/f9ad077a-8a77-4895-8add-493b73fb10e5/location",
    "headers": {
      "Content-Length": "26",
      "Host": "127.0.0.1:39127",
      "User-Agent": "Python-urllib/3.15",
      "Content-Type": "application/json",
      "Authorization": "<REDACTED>",
      "Connection": "close"
    },
    "body": "{\"lat\": 12.9, \"lng\": 77.6}"
  },
  "started_at": "2026-12-21T14:02:07.750500+00:00",
  "actor_role": "suite-generated",
  "scenario": "automated test suite HTTP request",
  "process_id": 91901,
  "response_headers": {
    "Server": "TomatoLive/1.1 Python/3.15.2",
    "Date": "Mon, 21 Dec 2026 14:02:07 GMT",
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Retry-After": "59",
    "Content-Length": "68"
  },
  "actual_status": 429,
  "call_id": "SUITE-0489",
  "response_body": {
    "error": "rate_limited",
    "message": "Too many requests; retry later."
  }
}
```

## Artifacts and remaining findings

- Full manual live call log: [`API_VERIFICATION_CALLS.jsonl`](API_VERIFICATION_CALLS.jsonl).
- Captured automated-suite HTTP call log: [`API_VERIFICATION_SUITE_CALLS.jsonl`](API_VERIFICATION_SUITE_CALLS.jsonl).
- The formerly failing assertion **L014** now passes: unknown restaurant menu returns the documented 404 JSON error. The existing restaurant menu request also passed with 200.
- Unverified endpoints: **none among the 17 implemented method/path operations**. Four unregistered method probes were called and returned 501 as expected.
- High-volume simulator runs (200 orders / 100 riders and 300 orders / 100 riders) were not performed in this live verification; therefore those workload metrics are not asserted here.
- Follow-up fix after the original audit: the menu handler now checks that the restaurant actor exists before querying its menu, and the regression test asserts the documented 404 JSON response. No production data or deployment target was touched. The application edits are limited to `server.py` and `test_api.py`; the report and JSONL logs are verification artifacts.
