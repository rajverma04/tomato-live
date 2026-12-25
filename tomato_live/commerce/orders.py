from __future__ import annotations

import json
import time
import uuid

from tomato_live.core.config import EVAL_ENABLED
from tomato_live.core.signals import EVENTS
from tomato_live.storage.database import database
from tomato_live.delivery.geo import valid_coords
from tomato_live.storage.events import emit
from tomato_live.api.openapi import OPENAPI


def order_json(conn: sqlite3.Connection, row) -> dict:
    result = dict(row)
    result["items"] = [
        dict(item)
        for item in conn.execute(
            "SELECT menu_item_id AS item_id,name,unit_price,quantity FROM order_items WHERE order_id=? ORDER BY id",
            (row["id"],),
        ).fetchall()
    ]
    return result


def create_order(request, data: dict) -> None:
    if (
        data.keys()
        - OPENAPI["components"]["schemas"]["OrderCreate"]["properties"].keys()
    ):
        raise ValueError("Unknown request field")
    actor = request.auth(("customer",))
    key = request.headers.get("Idempotency-Key", "")
    if not key or len(key) > 200:
        raise ValueError("Idempotency-Key required (max 200 chars)")
    restaurant, total, lat, lng = (
        data.get("restaurant_id"),
        data.get("total"),
        data.get("lat"),
        data.get("lng"),
    )
    items = data.get("items")
    if (
        not isinstance(restaurant, str)
        or not restaurant
        or not valid_coords(lat, lng)
    ):
        raise ValueError("Invalid order fields")
    if items is not None:
        if (
            not isinstance(items, list)
            or not 1 <= len(items) <= 30
            or any(
                not isinstance(item, dict)
                or set(item) != {"item_id", "quantity"}
                or not isinstance(item["item_id"], str)
                or type(item["quantity"]) is not int
                or not 1 <= item["quantity"] <= 20
                for item in items
            )
        ):
            raise ValueError("Invalid order items")
        if len({item["item_id"] for item in items}) != len(items):
            raise ValueError("Duplicate menu items")
    elif (
        not EVAL_ENABLED or type(total) is not int or not 0 <= total <= 100_000_000
    ):
        raise ValueError("Priced orders require menu items")
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"))
    order_id = str(uuid.uuid4())
    with database() as conn:
        conn.execute("BEGIN IMMEDIATE")
        old = conn.execute(
            "SELECT body,order_id FROM idem WHERE actor=? AND key=?",
            (actor["sub"], key),
        ).fetchone()
        if old:
            if old["body"] != canonical:
                conn.execute("ROLLBACK")
                return request.reply(
                    409,
                    {
                        "error": "idempotency_conflict",
                        "message": "Key was already used with a different request",
                    },
                )
            order = conn.execute(
                "SELECT * FROM orders WHERE id=?", (old["order_id"],)
            ).fetchone()
            output = order_json(conn, order)
            conn.execute("COMMIT")
            return request.reply(200, output)
        if not conn.execute(
            "SELECT 1 FROM actors WHERE id=? AND role='restaurant'", (restaurant,)
        ).fetchone():
            conn.execute("ROLLBACK")
            raise ValueError("Unknown restaurant")
        priced = []
        if items is not None:
            ids = [item["item_id"] for item in items]
            rows = conn.execute(
                f"SELECT id,name,unit_price FROM menu_items WHERE restaurant=? AND available=1 AND id IN ({','.join('?' for _ in ids)})",
                [restaurant, *ids],
            ).fetchall()
            by_id = {row["id"]: row for row in rows}
            if len(by_id) != len(items):
                conn.execute("ROLLBACK")
                raise ValueError("Menu item unavailable for this restaurant")
            priced = [
                {
                    "item_id": by_id[item["item_id"]]["id"],
                    "name": by_id[item["item_id"]]["name"],
                    "unit_price": by_id[item["item_id"]]["unit_price"],
                    "quantity": item["quantity"],
                }
                for item in items
            ]
            calculated = sum(
                item["unit_price"] * item["quantity"] for item in priced
            )
            if calculated > 100_000_000 or (
                "total" in data and (type(total) is not int or total != calculated)
            ):
                conn.execute("ROLLBACK")
                raise ValueError("Submitted total does not match server pricing")
            total = calculated
        conn.execute(
            "INSERT INTO orders(id,customer,restaurant,status,total,lat,lng,payment,created) VALUES(?,?,?,'PLACED',?,?,?,'PENDING',?)",
            (order_id, actor["sub"], restaurant, total, lat, lng, time.time()),
        )
        for item in priced:
            conn.execute(
                "INSERT INTO order_items(id,order_id,menu_item_id,name,unit_price,quantity) VALUES(?,?,?,?,?,?)",
                (
                    str(uuid.uuid4()),
                    order_id,
                    item["item_id"],
                    item["name"],
                    item["unit_price"],
                    item["quantity"],
                ),
            )
        conn.execute(
            "INSERT INTO idem VALUES(?,?,?,?)",
            (actor["sub"], key, canonical, order_id),
        )
        order = conn.execute(
            "SELECT * FROM orders WHERE id=?", (order_id,)
        ).fetchone()
        output = order_json(conn, order)
        emit(conn, order_id, {"type": "status", "status": "PLACED"})
        conn.execute("COMMIT")
        EVENTS.set()
    return request.reply(201, output)


def set_status(request, actor: dict, order_id: str, data: dict) -> None:
    if (
        data.keys()
        - OPENAPI["components"]["schemas"]["StatusUpdate"]["properties"].keys()
    ):
        raise ValueError("Unknown request field")
    if actor["role"] != "restaurant":
        return request.reply(403, {"error": "forbidden", "message": "Forbidden"})
    target = data.get("status")
    allowed = {
        "PLACED": "ACCEPTED",
        "ACCEPTED": "READY",
        "READY": "PICKED_UP",
        "PICKED_UP": "DELIVERED",
    }
    with database() as conn:
        conn.execute("BEGIN IMMEDIATE")
        order = conn.execute(
            "SELECT * FROM orders WHERE id=? AND restaurant=?",
            (order_id, actor["sub"]),
        ).fetchone()
        if not order:
            conn.execute("ROLLBACK")
            return request.reply(
                404, {"error": "not_found", "message": "Order not found"}
            )
        if order["payment"] != "PAID" or allowed.get(order["status"]) != target:
            conn.execute("ROLLBACK")
            return request.reply(
                409,
                {
                    "error": "invalid_transition",
                    "message": "Illegal transition or payment not complete",
                },
            )
        if target == "PICKED_UP" and not order["rider"]:
            conn.execute("ROLLBACK")
            return request.reply(
                409,
                {
                    "error": "rider_required",
                    "message": "A rider must accept before pickup",
                },
            )
        updated = conn.execute(
            "UPDATE orders SET status=? WHERE id=? AND status=?",
            (target, order_id, order["status"]),
        ).rowcount
        if updated != 1:
            conn.execute("ROLLBACK")
            return request.reply(
                409,
                {
                    "error": "state_conflict",
                    "message": "Order changed concurrently",
                },
            )
        if target == "DELIVERED" and order["rider"]:
            conn.execute(
                "UPDATE actors SET active=MAX(0,active-1) WHERE id=?",
                (order["rider"],),
            )
        if target == "READY":
            conn.execute(
                "INSERT INTO jobs(order_id,available) VALUES(?,?) ON CONFLICT(order_id) DO UPDATE SET available=MIN(jobs.available,excluded.available)",
                (order_id, time.time()),
            )
        emit(conn, order_id, {"type": "status", "status": target})
        conn.execute("COMMIT")
        EVENTS.set()
    return request.reply(
        200, {"id": order_id, "status": target, "total": order["total"]}
    )

def cancel(request, actor: dict, order_id: str) -> None:
    if actor["role"] != "customer":
        return request.reply(403, {"error": "forbidden", "message": "Forbidden"})
    with database() as conn:
        conn.execute("BEGIN IMMEDIATE")
        order = conn.execute(
            "SELECT * FROM orders WHERE id=? AND customer=?",
            (order_id, actor["sub"]),
        ).fetchone()
        if not order:
            conn.execute("ROLLBACK")
            return request.reply(
                404, {"error": "not_found", "message": "Order not found"}
            )
        if order["status"] not in ("PLACED", "ACCEPTED"):
            conn.execute("ROLLBACK")
            return request.reply(
                409,
                {
                    "error": "invalid_transition",
                    "message": "Order can no longer be cancelled",
                },
            )
        conn.execute(
            "UPDATE orders SET status='CANCELLED' WHERE id=? AND status=?",
            (order_id, order["status"]),
        )
        emit(conn, order_id, {"type": "status", "status": "CANCELLED"})
        conn.execute("COMMIT")
        EVENTS.set()
    return request.reply(
        200, {"id": order_id, "status": "CANCELLED", "total": order["total"]}
    )
