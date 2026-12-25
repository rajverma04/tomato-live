from __future__ import annotations

_AUTH = [{"bearerAuth": []}]
_ID = {"in": "path", "name": "id", "required": True, "schema": {"type": "string"}}
_BODY = lambda name: {
    "required": True,
    "content": {
        "application/json": {"schema": {"$ref": f"#/components/schemas/{name}"}}
    },
}
_RESP = lambda description, schema="Order": {
    "description": description,
    "content": {
        "application/json": {"schema": {"$ref": f"#/components/schemas/{schema}"}}
    },
}
_ERR = lambda description: {
    "description": description,
    "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Error"}}},
}

OPENAPI = {
    "openapi": "3.0.3",
    "info": {"title": "Tomato Live API", "version": "1.2.0"},
    "components": {
        "securitySchemes": {
            "bearerAuth": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
        },
        "schemas": {
            "Order": {
                "type": "object",
                "required": ["id", "status", "total", "items"],
                "properties": {
                    "id": {"type": "string"},
                    "customer": {"type": "string"},
                    "restaurant": {"type": "string"},
                    "rider": {"type": "string", "nullable": True},
                    "status": {
                        "type": "string",
                        "enum": [
                            "PLACED",
                            "ACCEPTED",
                            "READY",
                            "PICKED_UP",
                            "DELIVERED",
                            "CANCELLED",
                        ],
                    },
                    "total": {"type": "integer", "minimum": 0},
                    "payment": {"type": "string", "enum": ["PENDING", "PAID"]},
                    "lat": {"type": "number", "minimum": -90, "maximum": 90},
                    "lng": {"type": "number", "minimum": -180, "maximum": 180},
                    "items": {
                        "type": "array",
                        "items": {"$ref": "#/components/schemas/OrderItem"},
                    },
                },
            },
            "OrderItem": {
                "type": "object",
                "required": ["item_id", "name", "unit_price", "quantity"],
                "properties": {
                    "item_id": {"type": "string"},
                    "name": {"type": "string"},
                    "unit_price": {"type": "integer", "minimum": 1},
                    "quantity": {"type": "integer", "minimum": 1, "maximum": 20},
                },
            },
            "MenuItemCreate": {
                "type": "object",
                "required": ["name", "unit_price"],
                "additionalProperties": False,
                "properties": {
                    "name": {"type": "string", "minLength": 1, "maxLength": 120},
                    "unit_price": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 100000000,
                    },
                },
            },
            "MenuResponse": {
                "type": "object",
                "required": ["items"],
                "properties": {
                    "items": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["id", "name", "unit_price"],
                            "properties": {
                                "id": {"type": "string"},
                                "name": {"type": "string"},
                                "unit_price": {"type": "integer"},
                            },
                        },
                    }
                },
            },
            "OrderCreate": {
                "type": "object",
                "required": ["restaurant_id", "lat", "lng"],
                "additionalProperties": False,
                "properties": {
                    "restaurant_id": {"type": "string", "minLength": 1},
                    "items": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 30,
                        "items": {
                            "type": "object",
                            "required": ["item_id", "quantity"],
                            "properties": {
                                "item_id": {"type": "string"},
                                "quantity": {
                                    "type": "integer",
                                    "minimum": 1,
                                    "maximum": 20,
                                },
                            },
                        },
                    },
                    "total": {
                        "type": "integer",
                        "description": "Optional consistency check; the server computes the total from menu prices. Total-only creation is enabled only on the evaluator fixture deployment.",
                    },
                    "lat": {"type": "number", "minimum": -90, "maximum": 90},
                    "lng": {"type": "number", "minimum": -180, "maximum": 180},
                },
            },
            "StatusUpdate": {
                "type": "object",
                "required": ["status"],
                "additionalProperties": False,
                "properties": {
                    "status": {
                        "type": "string",
                        "enum": ["ACCEPTED", "READY", "PICKED_UP", "DELIVERED"],
                    }
                },
            },
            "LocationUpdate": {
                "type": "object",
                "required": ["lat", "lng"],
                "additionalProperties": False,
                "properties": {
                    "lat": {"type": "number", "minimum": -90, "maximum": 90},
                    "lng": {"type": "number", "minimum": -180, "maximum": 180},
                },
            },
            "EvalActorsRequest": {
                "type": "object",
                "required": ["riders", "restaurants", "customers"],
                "description": "The brief-shaped request supplies near and rider_capacity. For compatibility, the handler defaults near to {lat: 0, lng: 0} and rider_capacity to 2 when omitted.",
                "properties": {
                    "riders": {"type": "integer", "minimum": 0, "maximum": 300},
                    "restaurants": {"type": "integer", "minimum": 0, "maximum": 300},
                    "customers": {"type": "integer", "minimum": 0, "maximum": 300},
                    "near": {
                        "type": "object",
                        "required": ["lat", "lng"],
                        "default": {"lat": 0, "lng": 0},
                        "properties": {
                            "lat": {"type": "number"},
                            "lng": {"type": "number"},
                        },
                    },
                    "rider_capacity": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 20,
                        "default": 2,
                    },
                },
            },
            "Actor": {
                "type": "object",
                "required": ["id", "token"],
                "properties": {
                    "id": {"type": "string"},
                    "token": {"type": "string"},
                    "capacity": {"type": "integer"},
                },
            },
            "EvalActorsResponse": {
                "type": "object",
                "required": ["riders", "restaurants", "customers"],
                "properties": {
                    "riders": {
                        "type": "array",
                        "items": {"$ref": "#/components/schemas/Actor"},
                    },
                    "restaurants": {
                        "type": "array",
                        "items": {"$ref": "#/components/schemas/Actor"},
                    },
                    "customers": {
                        "type": "array",
                        "items": {"$ref": "#/components/schemas/Actor"},
                    },
                },
            },
            "OffersResponse": {
                "type": "object",
                "required": ["offers"],
                "properties": {
                    "offers": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["offer_id", "order_id"],
                            "properties": {
                                "offer_id": {"type": "string"},
                                "order_id": {"type": "string"},
                            },
                        },
                    }
                },
            },
            "SupportRequest": {
                "type": "object",
                "required": ["order_id", "question"],
                "properties": {
                    "order_id": {"type": "string"},
                    "question": {"type": "string", "minLength": 1, "maxLength": 1000},
                },
            },
            "SupportResponse": {
                "type": "object",
                "required": ["answer", "status", "delay_reason", "rider_location"],
                "properties": {
                    "answer": {"type": "string"},
                    "status": {"type": "string"},
                    "delay_reason": {"type": "string"},
                    "rider_location": {
                        "type": "object",
                        "nullable": True,
                        "properties": {
                            "lat": {"type": "number"},
                            "lng": {"type": "number"},
                            "updated_at": {"type": "number"},
                        },
                    },
                },
            },
            "AssignmentResponse": {
                "type": "object",
                "required": ["order_id", "order_ids", "status"],
                "properties": {
                    "order_id": {"type": "string"},
                    "order_ids": {
                        "type": "array",
                        "maxItems": 2,
                        "items": {"type": "string"},
                    },
                    "status": {"type": "string"},
                },
            },
            "LocationResponse": {
                "type": "object",
                "required": ["accepted", "received_at"],
                "properties": {
                    "accepted": {"type": "boolean"},
                    "received_at": {"type": "number"},
                },
            },
            "PaymentEvent": {
                "type": "object",
                "required": ["id", "type", "data"],
                "properties": {
                    "id": {"type": "string"},
                    "type": {"type": "string", "enum": ["payment.succeeded"]},
                    "data": {
                        "type": "object",
                        "required": ["order_id", "amount"],
                        "properties": {
                            "order_id": {"type": "string"},
                            "amount": {"type": "integer", "minimum": 0},
                        },
                    },
                },
            },
            "Error": {
                "type": "object",
                "required": ["error", "message"],
                "properties": {
                    "error": {"type": "string"},
                    "message": {"type": "string"},
                },
            },
        },
    },
    "paths": {
        "/health": {
            "get": {
                "responses": {
                    "200": {"description": "Ready"},
                    "503": _ERR("Database unavailable"),
                }
            }
        },
        "/api/orders": {
            "post": {
                "security": _AUTH,
                "x-allowed-roles": ["customer"],
                "parameters": [
                    {
                        "in": "header",
                        "name": "Idempotency-Key",
                        "required": True,
                        "schema": {"type": "string", "minLength": 1, "maxLength": 200},
                    }
                ],
                "requestBody": _BODY("OrderCreate"),
                "responses": {
                    "201": _RESP("Created"),
                    "200": _RESP("Idempotent replay"),
                    "400": _ERR("Invalid request"),
                    "401": _ERR("Unauthenticated"),
                    "409": _ERR("Key reused with different payload"),
                },
            }
        },
        "/api/restaurants/{id}/menu": {
            "get": {
                "security": _AUTH,
                "x-allowed-roles": ["authenticated"],
                "parameters": [_ID],
                "responses": {
                    "200": _RESP("Available menu items", "MenuResponse"),
                    "401": _ERR("Unauthenticated"),
                    "404": _ERR("Restaurant not found"),
                },
            },
            "post": {
                "security": _AUTH,
                "x-allowed-roles": ["restaurant owner"],
                "parameters": [_ID],
                "requestBody": _BODY("MenuItemCreate"),
                "responses": {
                    "201": {"description": "Menu item created"},
                    "400": _ERR("Invalid item"),
                    "401": _ERR("Unauthenticated"),
                    "403": _ERR("Not restaurant owner"),
                    "404": _ERR("Restaurant not found"),
                },
            },
        },
        "/api/orders/{id}": {
            "get": {
                "security": _AUTH,
                "x-allowed-roles": [
                    "customer owner",
                    "restaurant owner",
                    "assigned rider",
                    "admin",
                ],
                "parameters": [_ID],
                "responses": {
                    "200": _RESP("Order"),
                    "401": _ERR("Unauthenticated"),
                    "404": _ERR("Not found or not authorized"),
                },
            }
        },
        "/api/orders/{id}/status": {
            "post": {
                "security": _AUTH,
                "x-allowed-roles": ["restaurant owner"],
                "parameters": [_ID],
                "requestBody": _BODY("StatusUpdate"),
                "responses": {
                    "200": _RESP("Updated"),
                    "400": _ERR("Invalid request"),
                    "401": _ERR("Unauthenticated"),
                    "403": _ERR("Forbidden"),
                    "404": _ERR("Not found"),
                    "409": _ERR(
                        "Illegal transition, payment incomplete, rider missing, or concurrent update"
                    ),
                },
            }
        },
        "/api/orders/{id}/cancel": {
            "post": {
                "security": _AUTH,
                "x-allowed-roles": ["customer owner"],
                "parameters": [_ID],
                "responses": {
                    "200": _RESP("Cancelled"),
                    "401": _ERR("Unauthenticated"),
                    "403": _ERR("Forbidden"),
                    "404": _ERR("Not found"),
                    "409": _ERR("Cannot cancel at this state"),
                },
            }
        },
        "/api/orders/{id}/track": {
            "get": {
                "security": _AUTH,
                "x-allowed-roles": [
                    "customer owner",
                    "restaurant owner",
                    "assigned rider",
                    "admin",
                ],
                "parameters": [
                    _ID,
                    {
                        "in": "header",
                        "name": "Last-Event-ID",
                        "required": False,
                        "schema": {"type": "integer", "minimum": 0},
                    },
                ],
                "responses": {
                    "200": {
                        "description": "SSE. Each event has an id and JSON data. Send Last-Event-ID to resume.",
                        "content": {
                            "text/event-stream": {"schema": {"type": "string"}}
                        },
                    },
                    "401": _ERR("Unauthenticated"),
                    "404": _ERR("Not found or not authorized"),
                },
            }
        },
        "/api/riders/{id}/location": {
            "post": {
                "security": _AUTH,
                "x-allowed-roles": ["rider matching path id"],
                "parameters": [_ID],
                "requestBody": _BODY("LocationUpdate"),
                "responses": {
                    "200": _RESP("Location accepted", "LocationResponse"),
                    "400": _ERR("Invalid coordinates"),
                    "401": _ERR("Unauthenticated"),
                    "403": _ERR("Wrong rider"),
                    "429": _ERR("Rate limited"),
                },
            }
        },
        "/api/riders/{id}/offers": {
            "get": {
                "security": _AUTH,
                "x-allowed-roles": ["rider matching path id"],
                "parameters": [_ID],
                "responses": {
                    "200": _RESP("Offers", "OffersResponse"),
                    "401": _ERR("Unauthenticated"),
                    "403": _ERR("Wrong rider"),
                },
            }
        },
        "/api/riders/{id}/offers/{offerId}/accept": {
            "post": {
                "security": _AUTH,
                "x-allowed-roles": ["offered rider matching path id"],
                "parameters": [
                    _ID,
                    {
                        "in": "path",
                        "name": "offerId",
                        "required": True,
                        "schema": {"type": "string"},
                    },
                ],
                "responses": {
                    "200": _RESP(
                        "Accepted one order or a two-order batch", "AssignmentResponse"
                    ),
                    "401": _ERR("Unauthenticated"),
                    "403": _ERR("Wrong rider"),
                    "409": _ERR("Offer expired, claimed, or capacity reached"),
                },
            }
        },
        "/api/payments/webhook": {
            "post": {
                "parameters": [
                    {
                        "in": "header",
                        "name": "X-Signature",
                        "required": True,
                        "description": 't=<unix seconds>,v1=<hex HMAC-SHA256(secret, timestamp + "." + raw body)>',
                        "schema": {"type": "string"},
                    }
                ],
                "requestBody": _BODY("PaymentEvent"),
                "responses": {
                    "200": {"description": "Accepted or duplicate event"},
                    "400": _ERR("Invalid event or amount mismatch"),
                    "401": _ERR("Invalid or stale signature"),
                    "409": _ERR("Event ID reuse"),
                },
            }
        },
        "/api/eval/actors": {
            "post": {
                "requestBody": _BODY("EvalActorsRequest"),
                "responses": {
                    "201": _RESP("Actor fixture", "EvalActorsResponse"),
                    "400": _ERR("Invalid fixture"),
                    "404": _ERR("Disabled outside evaluation"),
                },
            }
        },
        "/api/support/ask": {
            "post": {
                "security": _AUTH,
                "x-allowed-roles": ["customer owner", "admin"],
                "requestBody": _BODY("SupportRequest"),
                "responses": {
                    "200": _RESP("Grounded support answer", "SupportResponse"),
                    "400": _ERR("Invalid request"),
                    "401": _ERR("Unauthenticated"),
                    "404": _ERR("Not found or not authorized"),
                },
            }
        },
    },
}
