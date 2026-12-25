from __future__ import annotations
from tomato_live.storage.models import (
    Actor,
    ActorRowID,
    DispatchMetric,
    Job,
    Location,
    LocationIndex,
    Offer,
    Order,
    TrackingEvent,
    db,
)
from peewee import EXCLUDED, Value, fn

import math
import time
import uuid

from tomato_live.core.config import (
    BATCHING_ENABLED,
    BATCH_DISTANCE_KM,
    MAX_DISPATCH_RADIUS_KM,
    RADIUS_KM,
    SURGE_BACKLOG_THRESHOLD,
    SURGE_ENABLED,
    TRACKING_RETENTION_DAYS,
)
from tomato_live.core.signals import EVENTS, STOP
from tomato_live.delivery.geo import distance_km
from tomato_live.storage.events import emit


def enqueue(order_id: str, delay: float = 0) -> None:
    with db.connection_context():
        Job.insert(order_id=order_id, available=time.time() + delay).on_conflict(
            conflict_target=[Job.order_id],
            update={Job.available: fn.MIN(Job.available, EXCLUDED.available)},
        ).execute()
    EVENTS.set()


def dispatch(order_id: str) -> None:
    now = time.time()
    with db.connection_context():
        db.begin("IMMEDIATE")
        order = Order.select().where(Order.id == order_id).dicts().first()
        if not order or order["status"] != "READY" or order["rider"]:
            db.commit()
            return
        active = (
            Offer.select(Offer.id)
            .where(
                Offer.order_id == order_id,
                Offer.state == "PENDING",
                Offer.expires > now,
            )
            .dicts()
            .first()
        )
        if active:
            db.commit()
            return
        backlog = (
            Order.select().where(Order.status == "READY", Order.rider.is_null()).count()
        )
        dispatch_radius = RADIUS_KM
        if SURGE_ENABLED and backlog >= SURGE_BACKLOG_THRESHOLD:
            dispatch_radius = min(
                MAX_DISPATCH_RADIUS_KM,
                RADIUS_KM + (backlog - SURGE_BACKLOG_THRESHOLD + 1),
            )
        lat_delta = dispatch_radius / 110.574
        lng_delta = min(
            180.0,
            dispatch_radius
            / max(1.0, 111.320 * abs(math.cos(math.radians(order["lat"])))),
        )
        rows = list(
            Actor.select(
                Actor.id, Actor.capacity, Actor.active, Location.lat, Location.lng
            )
            .join(Location, on=(Actor.id == Location.rider))
            .join(LocationIndex, on=(LocationIndex.rowid == ActorRowID))
            .where(
                Actor.role == "rider",
                Location.seen > now - 60,
                Actor.active < Actor.capacity,
                LocationIndex.max_lat >= order["lat"] - lat_delta,
                LocationIndex.min_lat <= order["lat"] + lat_delta,
                LocationIndex.max_lng >= order["lng"] - lng_delta,
                LocationIndex.min_lng <= order["lng"] + lng_delta,
            )
            .dicts()
        )
        previous = {
            r["rider"]: r["last_expiry"]
            for r in Offer.select(
                Offer.rider, fn.MAX(Offer.expires).alias("last_expiry")
            )
            .where(Offer.order_id == order_id)
            .group_by(Offer.rider)
            .dicts()
        }
        eligible = [
            (distance_km(order["lat"], order["lng"], r["lat"], r["lng"]), r)
            for r in rows
            if previous.get(r["id"], 0) <= now - 30
        ]
        eligible = [pair for pair in eligible if pair[0] <= dispatch_radius]
        if eligible:
            _, rider = min(
                eligible, key=lambda pair: (pair[1]["id"] in previous, pair[0])
            )
            selected = [order]
            free = rider["capacity"] - rider["active"]
            if BATCHING_ENABLED and free >= 2:
                candidates = list(
                    Order.select()
                    .where(
                        Order.status == "READY",
                        Order.rider.is_null(),
                        Order.restaurant == order["restaurant"],
                        Order.id != order_id,
                    )
                    .order_by(Order.created, Order.id)
                    .dicts()
                )
                for candidate in candidates:
                    offered = (
                        Offer.select(Offer.id)
                        .where(Offer.order_id == candidate["id"])
                        .dicts()
                        .first()
                    )
                    if (
                        not offered
                        and distance_km(
                            order["lat"],
                            order["lng"],
                            candidate["lat"],
                            candidate["lng"],
                        )
                        <= BATCH_DISTANCE_KM
                        and distance_km(
                            rider["lat"],
                            rider["lng"],
                            candidate["lat"],
                            candidate["lng"],
                        )
                        <= dispatch_radius
                    ):
                        selected.append(candidate)
                        break
            batch_id = str(uuid.uuid4()) if len(selected) == 2 else None
            offer_ids = []
            for selected_order in selected:
                offer_id = str(uuid.uuid4())
                offer_ids.append(offer_id)
                Offer.insert(
                    id=offer_id,
                    order_id=selected_order["id"],
                    rider=rider["id"],
                    state="PENDING",
                    expires=now + 30,
                    created=now,
                    batch_id=batch_id,
                ).execute()
                DispatchMetric.insert(
                    order_id=selected_order["id"], offered_at=now
                ).execute()
            for selected_order, offer_id in zip(selected, offer_ids):
                emit(
                    selected_order["id"],
                    {"type": "offer", "offer_id": offer_id, "batch_id": batch_id},
                )
            db.commit()
            EVENTS.set()
            return
        # Keep the order READY; new location pings will trigger another search.
        db.commit()


def worker() -> None:
    last_cleanup = 0.0
    while not STOP.is_set():
        try:
            now = time.time()
            with db.connection_context():
                db.begin("IMMEDIATE")
                expired = list(
                    Offer.select(Offer.order_id)
                    .where(Offer.state == "PENDING", Offer.expires <= now)
                    .distinct()
                    .dicts()
                )
                Offer.update(state="EXPIRED").where(
                    Offer.state == "PENDING", Offer.expires <= now
                ).execute()
                stale = list(
                    Actor.select(ActorRowID.alias("rowid"))
                    .join(Location, on=(Actor.id == Location.rider))
                    .where(Location.seen <= now - 60)
                    .dicts()
                )
                Location.delete().where(Location.seen <= now - 60).execute()
                for row in stale:
                    LocationIndex.delete().where(
                        LocationIndex.rowid == row["rowid"]
                    ).execute()
                if now - last_cleanup > 3600:
                    TrackingEvent.delete().where(
                        TrackingEvent.created < now - TRACKING_RETENTION_DAYS * 86400
                    ).execute()
                    last_cleanup = now
                Job.insert_from(
                    Order.select(Order.id, Value(now + 5)).where(
                        Order.status == "READY",
                        Order.rider.is_null(),
                        ~fn.EXISTS(
                            Offer.select(Offer.id).where(
                                Offer.order_id == Order.id,
                                Offer.state == "PENDING",
                                Offer.expires > now,
                            )
                        ),
                        ~fn.EXISTS(Job.select(Job.id).where(Job.order_id == Order.id)),
                    ),
                    [Job.order_id, Job.available],
                ).on_conflict_ignore().execute()
                job = (
                    Job.select(Job.id, Job.order_id)
                    .where(Job.available <= now, Job.lease_until <= now)
                    .order_by(Job.id)
                    .dicts()
                    .first()
                )
                if job:
                    Job.update(lease_until=now + 20).where(
                        Job.id == job["id"]
                    ).execute()
                db.commit()
            for row in expired:
                enqueue(row["order_id"])
            if job:
                try:
                    dispatch(job["order_id"])
                    with db.connection_context():
                        Job.delete().where(Job.id == job["id"]).execute()
                except Exception:
                    with db.connection_context():
                        Job.update(available=time.time() + 1, lease_until=0).where(
                            Job.id == job["id"]
                        ).execute()
            else:
                EVENTS.wait(0.2)
                EVENTS.clear()
        except Exception:
            EVENTS.wait(0.5)
            EVENTS.clear()
