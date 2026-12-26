from __future__ import annotations
from tomato_live.storage.models import (
    Actor,
    DispatchMetric,
    Job,
    Offer,
    Order,
    db,
)

from tomato_live.storage import fleet_queries

import math
import time

from tomato_live.core.config import MAX_DISPATCH_RADIUS_KM, RADIUS_KM, SURGE_ENABLED
from tomato_live.core.signals import EVENTS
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
    with db.atomic("IMMEDIATE"):
        presence = fleet_queries.rider_presence.execute(rider=rider).fetchone()
        if presence is None:
            return request.reply(404, {"error": "not_found", "message": "Rider not found"})
        rowid, previous = presence
        if previous is None or previous <= now - 60:
            # Expedite existing jobs near a returning rider without creating jobs per ping.
            radius = MAX_DISPATCH_RADIUS_KM if SURGE_ENABLED else RADIUS_KM
            lat_delta = radius / 110.574
            lng_delta = radius / max(1.0, 111.320 * abs(math.cos(math.radians(lat))))
            Job.update(available=now).where(
                Job.available > now,
                Job.order_id.in_(
                    Order.select(Order.id).where(
                        Order.status == "READY",
                        Order.rider.is_null(),
                        Order.lat.between(lat - lat_delta, lat + lat_delta),
                        Order.lng.between(lng - lng_delta, lng + lng_delta),
                    )
                ),
            ).execute()
        fleet_queries.save_location.execute(rider=rider, lat=lat, lng=lng, now=now)
        fleet_queries.save_point.execute(rowid=rowid, lat=lat, lng=lng)
        orders = fleet_queries.tracked_orders.execute(rider=rider).fetchall()
        for order_id, destination_lat, destination_lng in orders:
            eta = max(
                1,
                math.ceil(distance_km(lat, lng, destination_lat, destination_lng) / 25 * 60),
            )
            emit(
                order_id,
                {"type": "location", "lat": lat, "lng": lng, "eta_minutes": eta},
            )
    # The worker already schedules retries for waiting orders.
    if orders:
        EVENTS.set()
    return request.reply(200, {"accepted": True, "received_at": now})


def accept(request, actor: dict, rider: str, offer_id: str) -> None:
    if actor["role"] != "rider" or actor["sub"] != rider:
        return request.reply(403, {"error": "forbidden", "message": "Forbidden"})
    with db.atomic("IMMEDIATE") as transaction:
        offer = (
            Offer.select()
            .where(
                Offer.id == offer_id,
                Offer.rider == rider,
                Offer.state == "PENDING",
                Offer.expires > time.time(),
            )
            .dicts()
            .first()
        )
        if not offer:
            transaction.rollback()
            return request.reply(
                409,
                {
                    "error": "offer_unavailable",
                    "message": "Offer expired or already claimed",
                },
            )
        batch = (
            list(
                Offer.select()
                .where(
                    Offer.batch_id == offer["batch_id"],
                    Offer.state == "PENDING",
                    Offer.expires > time.time(),
                )
                .order_by(Offer.created, Offer.id)
                .dicts()
            )
            if offer["batch_id"]
            else [offer]
        )
        orders = [
            Order.select().where(Order.id == item["order_id"]).dicts().first()
            for item in batch
        ]
        capacity = (
            Actor.select(Actor.capacity, Actor.active)
            .where(Actor.id == rider)
            .dicts()
            .first()
        )
        if (
            not orders
            or any(
                not item or item["status"] != "READY" or item["rider"]
                for item in orders
            )
            or not capacity
            or capacity["active"] + len(orders) > capacity["capacity"]
        ):
            transaction.rollback()
            return request.reply(
                409,
                {
                    "error": "assignment_conflict",
                    "message": "Order or rider unavailable",
                },
            )
        Offer.update(state="ACCEPTED").where(
            Offer.id == offer_id, Offer.state == "PENDING"
        ).execute()
        if offer["batch_id"]:
            Offer.update(state="ACCEPTED").where(
                Offer.batch_id == offer["batch_id"],
                Offer.id != offer_id,
                Offer.state == "PENDING",
            ).execute()
        for item in orders:
            if (
                Order.update(rider=rider)
                .where(
                    Order.id == item["id"],
                    Order.rider.is_null(),
                    Order.status == "READY",
                )
                .execute()
                != 1
            ):
                transaction.rollback()
                return request.reply(
                    409,
                    {
                        "error": "assignment_conflict",
                        "message": "Order changed concurrently",
                    },
                )
            DispatchMetric.update(accepted_at=time.time()).where(
                DispatchMetric.order_id == item["id"],
                DispatchMetric.accepted_at.is_null(),
            ).execute()
        Actor.update(active=Actor.active + len(orders)).where(
            Actor.id == rider
        ).execute()
        for item in orders:
            emit(
                item["id"],
                {
                    "type": "assigned",
                    "rider_id": rider,
                    "batch_id": offer["batch_id"],
                },
            )
        EVENTS.set()
    return request.reply(
        200,
        {
            "order_id": orders[0]["id"],
            "order_ids": [item["id"] for item in orders],
            "status": orders[0]["status"],
        },
    )
