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
    take_write_sample,
)
from peewee import Value, fn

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


def dispatch(order_id: str, now: float) -> bool:
    """Return True when this queued job can be removed inside the caller's transaction."""
    order = Order.select().where(Order.id == order_id).dicts().first()
    if not order or order["status"] != "READY" or order["rider"]:
        return True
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
        return True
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
    reserved = dict(
        Offer.select(Offer.rider, fn.COUNT(Offer.id))
        .where(Offer.state == "PENDING", Offer.expires > now)
        .group_by(Offer.rider).tuples()
    )
    eligible = [
        (distance_km(order["lat"], order["lng"], r["lat"], r["lng"]), r)
        for r in rows
        if previous.get(r["id"], 0) <= now - 30
        and r["active"] + reserved.get(r["id"], 0) < r["capacity"]
    ]
    eligible = [pair for pair in eligible if pair[0] <= dispatch_radius]
    if eligible:
        _, rider = min(
            eligible, key=lambda pair: (pair[1]["id"] in previous, pair[0])
        )
        selected = [order]
        free = rider["capacity"] - rider["active"] - reserved.get(rider["id"], 0)
        if BATCHING_ENABLED and free >= 2:
            candidates = list(
                Order.select()
                .where(
                    Order.status == "READY",
                    Order.rider.is_null(),
                    Order.restaurant == order["restaurant"],
                    Order.id != order_id,
                    ~fn.EXISTS(Offer.select(Offer.id).where(Offer.order_id == Order.id)),
                )
                .order_by(Order.created, Order.id)
                .dicts()
            )
            for candidate in candidates:
                if (
                    distance_km(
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
        return True
    # Keep the order READY; new location pings will trigger another search.
    return False


def maintain(now, recover, prune):
    with db.atomic("IMMEDIATE"):
        expired = Offer.select(Offer.order_id, Value(now)).where(
            Offer.state == "PENDING", Offer.expires <= now)
        Job.insert_from(expired, [Job.order_id, Job.available]).on_conflict(
            conflict_target=[Job.order_id], update={Job.available: now}).execute()
        Offer.update(state="EXPIRED").where(
            Offer.state == "PENDING", Offer.expires <= now).execute()
        stale = Actor.select(ActorRowID).join(Location, on=(Actor.id == Location.rider)).where(
            Location.seen <= now - 60)
        LocationIndex.delete().where(LocationIndex.rowid.in_(stale)).execute()
        Location.delete().where(Location.seen <= now - 60).execute()
        if prune:
            TrackingEvent.delete().where(
                TrackingEvent.created < now - TRACKING_RETENTION_DAYS * 86400).execute()
        if recover:
            Job.insert_from(Order.select(Order.id, Value(now)).where(
                Order.status == "READY", Order.rider.is_null(),
                ~fn.EXISTS(Offer.select(Offer.id).where(
                    Offer.order_id == Order.id, Offer.state == "PENDING", Offer.expires > now)),
                ~fn.EXISTS(Job.select(Job.id).where(Job.order_id == Order.id))),
                [Job.order_id, Job.available]).on_conflict_ignore().execute()


def worker() -> None:
    maintenance_at = recovery_at = prune_at = 0
    report_at = time.monotonic() + 15
    processed = 0
    max_lag = 0
    with db.connection_context():
        while not STOP.is_set():
            now = time.time()
            try:
                if now >= maintenance_at:
                    maintain(now, now >= recovery_at, now >= prune_at)
                    maintenance_at = now + 1
                    if now >= recovery_at:
                        recovery_at = now + 60
                    if now >= prune_at:
                        prune_at = now + 3600
                if time.monotonic() >= report_at:
                    writes, wait_ms = take_write_sample()
                    print(f"dispatch jobs={processed} max_due_lag_ms={round(max_lag*1000)} "
                          f"writes={writes} max_write_wait_ms={wait_ms}", flush=True)
                    processed = max_lag = 0
                    report_at = time.monotonic() + 15
                due = Job.select().where(Job.available <= now, Job.lease_until <= now)
                jobs = list(due.order_by(Job.available, Job.id).limit(12).dicts())
                if not jobs:
                    EVENTS.wait(.2)
                    EVENTS.clear()
                    continue
                # Give the worker a bounded slice of the writer lock. Acquiring
                # it for each order lets a full batch of HTTP writes cut in
                # between every two offers.
                with db.atomic("IMMEDIATE"):
                    slice_end = time.monotonic() + .10
                    for job in jobs:
                        current = time.time()
                        if not Job.select().where(Job.id == job["id"], Job.available <= current,
                                                  Job.lease_until <= current).exists():
                            continue
                        if dispatch(job["order_id"], current):
                            Job.delete().where(Job.id == job["id"]).execute()
                        else:
                            Job.update(available=current + 5).where(Job.id == job["id"]).execute()
                        max_lag = max(max_lag, current - job["available"])
                        processed += 1
                        if time.monotonic() >= slice_end:
                            break
            except Exception as exc:
                print(f"dispatch worker error={type(exc).__name__}", flush=True)
                STOP.wait(.5)
