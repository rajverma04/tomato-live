from __future__ import annotations

import math
import time

from tomato_live.core.config import MAX_DISPATCH_RADIUS_KM, RADIUS_KM, SURGE_ENABLED
from tomato_live.core.signals import EVENTS
from tomato_live.storage.database import database
from tomato_live.delivery.geo import distance_km, valid_coords
from tomato_live.storage.events import emit
from tomato_live.api.openapi import OPENAPI


def location(request, actor: dict, rider: str, data: dict) -> None:
    if (
        data.keys()
        - OPENAPI["components"]["schemas"]["LocationUpdate"]["properties"].keys()
    ):
        raise ValueError("Unknown request field")
    if actor["role"] != "rider" or actor["sub"] != rider:
        return request.reply(403, {"error": "forbidden", "message": "Forbidden"})
    lat, lng = data.get("lat"), data.get("lng")
    if not valid_coords(lat, lng):
        raise ValueError("Invalid coordinates")
    now = time.time()
    with database() as conn:
        conn.execute("BEGIN IMMEDIATE")
        previous = conn.execute(
            "SELECT seen FROM locations WHERE rider=?", (rider,)
        ).fetchone()
        if previous is None or previous["seen"] <= now - 60:
            # Expedite existing jobs near a returning rider without creating jobs per ping.
            radius = MAX_DISPATCH_RADIUS_KM if SURGE_ENABLED else RADIUS_KM
            lat_delta = radius / 110.574
            lng_delta = radius / max(
                1.0, 111.320 * abs(math.cos(math.radians(lat)))
            )
            conn.execute(
                """UPDATE jobs SET available=? WHERE available>? AND order_id IN
                (SELECT id FROM orders WHERE status='READY' AND rider IS NULL
                 AND lat BETWEEN ? AND ? AND lng BETWEEN ? AND ?)""",
                (
                    now,
                    now,
                    lat - lat_delta,
                    lat + lat_delta,
                    lng - lng_delta,
                    lng + lng_delta,
                ),
            )
        conn.execute(
            "INSERT INTO locations VALUES(?,?,?,?) ON CONFLICT(rider) DO UPDATE SET lat=excluded.lat,lng=excluded.lng,seen=excluded.seen",
            (rider, lat, lng, now),
        )
        row = conn.execute(
            "SELECT rowid FROM actors WHERE id=?", (rider,)
        ).fetchone()
        conn.execute(
            "INSERT OR REPLACE INTO location_index VALUES(?,?,?,?,?)",
            (row["rowid"], lat, lat, lng, lng),
        )
        orders = conn.execute(
            "SELECT id,lat,lng FROM orders WHERE rider=? AND status IN ('READY','PICKED_UP')",
            (rider,),
        ).fetchall()
        for order in orders:
            eta = max(
                1,
                math.ceil(
                    distance_km(lat, lng, order["lat"], order["lng"]) / 25 * 60
                ),
            )
            emit(
                conn,
                order["id"],
                {"type": "location", "lat": lat, "lng": lng, "eta_minutes": eta},
            )
        conn.execute("COMMIT")
    # The worker already schedules retries for waiting orders.
    if orders:
        EVENTS.set()
    return request.reply(200, {"accepted": True, "received_at": now})


def accept(request, actor: dict, rider: str, offer_id: str) -> None:
    if actor["role"] != "rider" or actor["sub"] != rider:
        return request.reply(403, {"error": "forbidden", "message": "Forbidden"})
    with database() as conn:
        conn.execute("BEGIN IMMEDIATE")
        offer = conn.execute(
            "SELECT * FROM offers WHERE id=? AND rider=? AND state='PENDING' AND expires>?",
            (offer_id, rider, time.time()),
        ).fetchone()
        if not offer:
            conn.execute("ROLLBACK")
            return request.reply(
                409,
                {
                    "error": "offer_unavailable",
                    "message": "Offer expired or already claimed",
                },
            )
        batch = (
            conn.execute(
                "SELECT * FROM offers WHERE batch_id=? AND state='PENDING' AND expires>? ORDER BY created,id",
                (offer["batch_id"], time.time()),
            ).fetchall()
            if offer["batch_id"]
            else [offer]
        )
        orders = [
            conn.execute(
                "SELECT * FROM orders WHERE id=?", (item["order_id"],)
            ).fetchone()
            for item in batch
        ]
        capacity = conn.execute(
            "SELECT capacity,active FROM actors WHERE id=?", (rider,)
        ).fetchone()
        if (
            not orders
            or any(
                not item or item["status"] != "READY" or item["rider"]
                for item in orders
            )
            or not capacity
            or capacity["active"] + len(orders) > capacity["capacity"]
        ):
            conn.execute("ROLLBACK")
            return request.reply(
                409,
                {
                    "error": "assignment_conflict",
                    "message": "Order or rider unavailable",
                },
            )
        conn.execute(
            "UPDATE offers SET state='ACCEPTED' WHERE id=? AND state='PENDING'",
            (offer_id,),
        )
        if offer["batch_id"]:
            conn.execute(
                "UPDATE offers SET state='ACCEPTED' WHERE batch_id=? AND id<>? AND state='PENDING'",
                (offer["batch_id"], offer_id),
            )
        for item in orders:
            if (
                conn.execute(
                    "UPDATE orders SET rider=? WHERE id=? AND rider IS NULL AND status='READY'",
                    (rider, item["id"]),
                ).rowcount
                != 1
            ):
                conn.execute("ROLLBACK")
                return request.reply(
                    409,
                    {
                        "error": "assignment_conflict",
                        "message": "Order changed concurrently",
                    },
                )
            conn.execute(
                "UPDATE dispatch_metrics SET accepted_at=? WHERE order_id=? AND accepted_at IS NULL",
                (time.time(), item["id"]),
            )
        conn.execute(
            "UPDATE actors SET active=active+? WHERE id=?", (len(orders), rider)
        )
        for item in orders:
            emit(
                conn,
                item["id"],
                {
                    "type": "assigned",
                    "rider_id": rider,
                    "batch_id": offer["batch_id"],
                },
            )
        conn.execute("COMMIT")
        EVENTS.set()
    return request.reply(
        200,
        {
            "order_id": orders[0]["id"],
            "order_ids": [item["id"] for item in orders],
            "status": orders[0]["status"],
        },
    )
