from __future__ import annotations
from tomato_live.storage.models import (
    Actor,
    Idempotency,
    Job,
    MenuItem,
    Order,
    OrderItem,
    db,
)
from peewee import EXCLUDED, fn

import json
import time
import uuid

from tomato_live.core.config import EVAL_ENABLED
from tomato_live.core.signals import EVENTS
from tomato_live.delivery.geo import valid_coords
from tomato_live.storage.events import emit
from tomato_live.api.openapi import OPENAPI


def order_json(row) -> dict:
    result = dict(row)
    result["items"] = [
        dict(item)
        for item in list(
            OrderItem.select(
                OrderItem.menu_item_id.alias("item_id"),
                OrderItem.name,
                OrderItem.unit_price,
                OrderItem.quantity,
            )
            .where(OrderItem.order_id == row["id"])
            .order_by(OrderItem.id)
            .dicts()
        )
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
    if not isinstance(restaurant, str) or not restaurant or not valid_coords(lat, lng):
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
    elif not EVAL_ENABLED or type(total) is not int or not 0 <= total <= 100_000_000:
        raise ValueError("Priced orders require menu items")
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"))
    order_id = str(uuid.uuid4())
    with db.connection_context():
        db.begin("IMMEDIATE")
        old = (
            Idempotency.select(Idempotency.body, Idempotency.order_id)
            .where(Idempotency.actor == actor["sub"], Idempotency.key == key)
            .dicts()
            .first()
        )
        if old:
            if old["body"] != canonical:
                db.rollback()
                return request.reply(
                    409,
                    {
                        "error": "idempotency_conflict",
                        "message": "Key was already used with a different request",
                    },
                )
            order = Order.select().where(Order.id == old["order_id"]).dicts().first()
            output = order_json(order)
            db.commit()
            return request.reply(200, output)
        if (
            not Actor.select(Actor.id)
            .where(Actor.id == restaurant, Actor.role == "restaurant")
            .dicts()
            .first()
        ):
            db.rollback()
            raise ValueError("Unknown restaurant")
        priced = []
        if items is not None:
            ids = [item["item_id"] for item in items]
            rows = list(
                MenuItem.select(MenuItem.id, MenuItem.name, MenuItem.unit_price)
                .where(
                    MenuItem.restaurant == restaurant,
                    MenuItem.available == 1,
                    MenuItem.id.in_(ids),
                )
                .dicts()
            )
            by_id = {row["id"]: row for row in rows}
            if len(by_id) != len(items):
                db.rollback()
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
            calculated = sum(item["unit_price"] * item["quantity"] for item in priced)
            if calculated > 100_000_000 or (
                "total" in data and (type(total) is not int or total != calculated)
            ):
                db.rollback()
                raise ValueError("Submitted total does not match server pricing")
            total = calculated
        Order.insert(
            id=order_id,
            customer=actor["sub"],
            restaurant=restaurant,
            status="PLACED",
            total=total,
            lat=lat,
            lng=lng,
            payment="PENDING",
            created=time.time(),
        ).execute()
        for item in priced:
            OrderItem.insert(
                id=str(uuid.uuid4()),
                order_id=order_id,
                menu_item_id=item["item_id"],
                name=item["name"],
                unit_price=item["unit_price"],
                quantity=item["quantity"],
            ).execute()
        Idempotency.insert(
            actor=actor["sub"], key=key, body=canonical, order_id=order_id
        ).execute()
        order = Order.select().where(Order.id == order_id).dicts().first()
        output = order_json(order)
        emit(order_id, {"type": "status", "status": "PLACED"})
        db.commit()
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
    with db.connection_context():
        db.begin("IMMEDIATE")
        order = (
            Order.select()
            .where(Order.id == order_id, Order.restaurant == actor["sub"])
            .dicts()
            .first()
        )
        if not order:
            db.rollback()
            return request.reply(
                404, {"error": "not_found", "message": "Order not found"}
            )
        if order["payment"] != "PAID" or allowed.get(order["status"]) != target:
            db.rollback()
            return request.reply(
                409,
                {
                    "error": "invalid_transition",
                    "message": "Illegal transition or payment not complete",
                },
            )
        if target == "PICKED_UP" and not order["rider"]:
            db.rollback()
            return request.reply(
                409,
                {
                    "error": "rider_required",
                    "message": "A rider must accept before pickup",
                },
            )
        updated = (
            Order.update(status=target)
            .where(Order.id == order_id, Order.status == order["status"])
            .execute()
        )
        if updated != 1:
            db.rollback()
            return request.reply(
                409,
                {
                    "error": "state_conflict",
                    "message": "Order changed concurrently",
                },
            )
        if target == "DELIVERED" and order["rider"]:
            Actor.update(active=fn.MAX(0, Actor.active - 1)).where(
                Actor.id == order["rider"]
            ).execute()
        if target == "READY":
            Job.insert(order_id=order_id, available=time.time()).on_conflict(
                conflict_target=[Job.order_id],
                update={Job.available: fn.MIN(Job.available, EXCLUDED.available)},
            ).execute()
        emit(order_id, {"type": "status", "status": target})
        db.commit()
        EVENTS.set()
    return request.reply(
        200, {"id": order_id, "status": target, "total": order["total"]}
    )


def cancel(request, actor: dict, order_id: str) -> None:
    if actor["role"] != "customer":
        return request.reply(403, {"error": "forbidden", "message": "Forbidden"})
    with db.connection_context():
        db.begin("IMMEDIATE")
        order = (
            Order.select()
            .where(Order.id == order_id, Order.customer == actor["sub"])
            .dicts()
            .first()
        )
        if not order:
            db.rollback()
            return request.reply(
                404, {"error": "not_found", "message": "Order not found"}
            )
        if order["status"] not in ("PLACED", "ACCEPTED"):
            db.rollback()
            return request.reply(
                409,
                {
                    "error": "invalid_transition",
                    "message": "Order can no longer be cancelled",
                },
            )
        Order.update(status="CANCELLED").where(
            Order.id == order_id, Order.status == order["status"]
        ).execute()
        emit(order_id, {"type": "status", "status": "CANCELLED"})
        db.commit()
        EVENTS.set()
    return request.reply(
        200, {"id": order_id, "status": "CANCELLED", "total": order["total"]}
    )
