from __future__ import annotations
from tomato_live.storage.models import Actor, MenuItem, Offer, Order, db

from collections import defaultdict
from collections import deque
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse
import json
import threading
import time

from tomato_live.core.config import ALLOWED_ORIGINS
from tomato_live.delivery.tracking import stream_order
from tomato_live.core.auth import read_token
from tomato_live.commerce.orders import cancel, create_order, order_json, set_status
from tomato_live.storage.write_queue import writer
from tomato_live.api.fixtures import eval_actors
from tomato_live.commerce.menu import menu
from tomato_live.delivery.riders import accept, location
from tomato_live.commerce.payments import webhook
from tomato_live.assistance.support import support
from tomato_live.api.openapi import OPENAPI

RATE_LOCK = threading.Lock()
RATE_BUCKETS: dict[tuple[str, str], deque] = defaultdict(deque)


class API(BaseHTTPRequestHandler):
    server_version = "TomatoLive/1.1"

    def log_message(
        self, *_args
    ):  # Avoid IP, headers, tokens, locations, or bodies in logs.
        return

    def rate_limit(self, path: str) -> bool:
        name = (
            "location"
            if path.endswith("/location")
            else "support" if path == "/api/support/ask" else "general"
        )
        now = time.monotonic()
        buckets = []
        if name == "location":
            parts = urlparse(path).path.strip("/").split("/")
            claims = (
                read_token(self.headers.get("Authorization", "")[7:])
                if self.headers.get("Authorization", "").startswith("Bearer ")
                else None
            )
            # Riders sharing a NAT get independent limits. Invalid or mismatched
            # credentials remain constrained by the source-IP fallback bucket.
            if (
                claims
                and claims.get("role") == "rider"
                and len(parts) == 4
                and claims.get("sub") == parts[2]
            ):
                buckets.append((("rider:" + claims["sub"], "location"), 60, 60))
            else:
                buckets.append(((self.client_address[0], "location"), 60, 60))
            # Keep a high aggregate ceiling for shared-IP abuse without blocking
            # a normal 100-rider fleet pinging once every five seconds.
            buckets.append(((self.client_address[0], "location_global"), 6000, 60))
        else:
            limit, period = {"support": (30, 60), "general": (6000, 60)}[name]
            buckets.append(((self.client_address[0], name), limit, period))
        with RATE_LOCK:
            for key, limit, period in buckets:
                bucket = RATE_BUCKETS[key]
                while bucket and bucket[0] <= now - period:
                    bucket.popleft()
                if len(bucket) >= limit:
                    retry = max(1, int(period - (now - bucket[0])))
                    self.reply(
                        429,
                        {
                            "error": "rate_limited",
                            "message": "Too many requests; retry later.",
                        },
                        {"Retry-After": str(retry)},
                    )
                    return False
            for key, _, _ in buckets:
                RATE_BUCKETS[key].append(now)
        return True

    def reply(self, status: int, obj: dict, extra_headers: dict | None = None) -> None:
        body = json.dumps(obj, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        origin = self.headers.get("Origin")
        if origin and origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        try:
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # The proxy or client disconnected. Sending another response would fail too.
            self.close_connection = True

    def read_body(self) -> tuple[bytes, dict]:
        size = int(self.headers.get("Content-Length", "0"))
        if size > 32768:
            raise ValueError("Invalid request size")
        if size == 0:
            return b"", {}
        if self.headers.get_content_type() != "application/json":
            raise ValueError("Content-Type must be application/json")
        raw = self.rfile.read(size)
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError("JSON object required")
        return raw, value

    def auth(self, roles: tuple[str, ...] = ()) -> dict:
        header = self.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            raise PermissionError("Authentication required")
        claims = read_token(header[7:])
        if not claims:
            raise PermissionError("Authentication required")
        if roles and claims.get("role") not in roles:
            raise PermissionError("Forbidden")
        return claims

    def error(self, error: Exception) -> None:
        if isinstance(error, PermissionError):
            status = 401 if str(error) == "Authentication required" else 403
            self.reply(
                status,
                {
                    "error": "unauthorized" if status == 401 else "forbidden",
                    "message": str(error),
                },
            )
        elif isinstance(error, (ValueError, KeyError, TypeError, json.JSONDecodeError)):
            self.reply(
                400,
                {"error": "invalid_request", "message": "Request validation failed"},
            )
        else:
            self.reply(500, {"error": "internal", "message": "Request failed"})

    def do_GET(self):
        path = urlparse(self.path).path
        parts = path.strip("/").split("/")
        if not self.rate_limit(path):
            return
        if path == "/health":
            try:
                with db.connection_context():
                    Actor.select(Actor.id).limit(1).scalar()
                return self.reply(200, {"status": "ok"})
            except Exception:
                return self.reply(503, {"status": "unavailable"})
        if path in ("/docs", "/openapi.json"):
            return self.reply(200, OPENAPI)
        try:
            actor = self.auth()
            if (
                len(parts) == 4
                and parts[:2] == ["api", "orders"]
                and parts[3] == "track"
            ):
                return stream_order(self, actor, parts[2])
            if len(parts) == 3 and parts[:2] == ["api", "orders"]:
                with db.connection_context():
                    order = Order.select().where(Order.id == parts[2]).dicts().first()
                    if self.can_view(actor, order):
                        order = order_json(order)
                if not self.can_view(actor, order):
                    return self.reply(
                        404, {"error": "not_found", "message": "Order not found"}
                    )
                return self.reply(200, dict(order))
            if (
                len(parts) == 4
                and parts[:2] == ["api", "riders"]
                and parts[3] == "offers"
            ):
                if actor["role"] != "rider" or actor["sub"] != parts[2]:
                    return self.reply(
                        403, {"error": "forbidden", "message": "Forbidden"}
                    )
                with db.connection_context():
                    rows = list(
                        Offer.select(Offer.id.alias("offer_id"), Offer.order_id)
                        .where(
                            Offer.rider == actor["sub"],
                            Offer.state == "PENDING",
                            Offer.expires > time.time(),
                        )
                        .order_by(Offer.created)
                        .dicts()
                    )
                return self.reply(200, {"offers": [dict(row) for row in rows]})
            if (
                len(parts) == 4
                and parts[:2] == ["api", "restaurants"]
                and parts[3] == "menu"
            ):
                with db.connection_context():
                    restaurant = (
                        Actor.select(Actor.id)
                        .where(Actor.id == parts[2], Actor.role == "restaurant")
                        .dicts()
                        .first()
                    )
                    if not restaurant:
                        return self.reply(
                            404,
                            {"error": "not_found", "message": "Restaurant not found"},
                        )
                    rows = list(
                        MenuItem.select(MenuItem.id, MenuItem.name, MenuItem.unit_price)
                        .where(MenuItem.restaurant == parts[2], MenuItem.available == 1)
                        .order_by(MenuItem.name, MenuItem.id)
                        .dicts()
                    )
                return self.reply(200, {"items": [dict(row) for row in rows]})
            return self.reply(404, {"error": "not_found", "message": "Route not found"})
        except Exception as error:
            self.error(error)

    @staticmethod
    def can_view(actor: dict, order) -> bool:
        return bool(
            order
            and (
                actor["role"] == "admin"
                or actor["sub"]
                in (order["customer"], order["restaurant"], order["rider"])
            )
        )

    def do_POST(self):
        path = urlparse(self.path).path
        parts = path.strip("/").split("/")
        if not self.rate_limit(path):
            return
        try:
            raw, data = self.read_body()
            if path == "/api/eval/actors":
                return eval_actors(self, data)
            if path == "/api/payments/webhook":
                return writer.submit(webhook, self, raw, data)
            if path == "/api/orders":
                return writer.submit(create_order, self, data)
            actor = self.auth()
            if path == "/api/support/ask":
                return support(self, actor, data)
            if (
                len(parts) == 4
                and parts[:2] == ["api", "restaurants"]
                and parts[3] == "menu"
            ):
                return menu(self, actor, parts[2], data)
            if (
                len(parts) == 4
                and parts[:2] == ["api", "riders"]
                and parts[3] == "location"
            ):
                return writer.submit(location, self, actor, parts[2], data)
            if (
                len(parts) == 4
                and parts[:2] == ["api", "orders"]
                and parts[3] == "status"
            ):
                return writer.submit(set_status, self, actor, parts[2], data)
            if (
                len(parts) == 4
                and parts[:2] == ["api", "orders"]
                and parts[3] == "cancel"
            ):
                return writer.submit(cancel, self, actor, parts[2])
            if (
                len(parts) == 6
                and parts[:2] == ["api", "riders"]
                and parts[3] == "offers"
                and parts[5] == "accept"
            ):
                return writer.submit(accept, self, actor, parts[2], parts[4])
            return self.reply(404, {"error": "not_found", "message": "Route not found"})
        except Exception as error:
            self.error(error)

    def send_error(self, code, message=None, explain=None):
        if code == 501:
            return self.reply(
                501,
                {"error": "unsupported_method", "message": "Unsupported HTTP method"},
            )
        return super().send_error(code, message, explain)

    def do_OPTIONS(self):
        origin = self.headers.get("Origin", "")
        self.send_response(204)
        if origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header(
                "Access-Control-Allow-Headers",
                "Authorization, Content-Type, Idempotency-Key, X-Signature, Last-Event-ID",
            )
            self.send_header("Vary", "Origin")
        self.end_headers()
