from __future__ import annotations

import math
import time
import uuid

from tomato_live.core.config import BATCHING_ENABLED, BATCH_DISTANCE_KM, MAX_DISPATCH_RADIUS_KM, RADIUS_KM, SURGE_BACKLOG_THRESHOLD, SURGE_ENABLED, TRACKING_RETENTION_DAYS
from tomato_live.core.signals import EVENTS, STOP
from tomato_live.storage.database import database
from tomato_live.delivery.geo import distance_km
from tomato_live.storage.events import emit


def enqueue(order_id: str, delay: float = 0) -> None:
    with database() as conn:
        conn.execute(
            "INSERT INTO jobs(order_id,available) VALUES(?,?) ON CONFLICT(order_id) DO UPDATE SET available=MIN(jobs.available,excluded.available)",
            (order_id, time.time() + delay),
        )
    EVENTS.set()


def dispatch(order_id: str) -> None:
    now = time.time()
    with database() as conn:
        conn.execute("BEGIN IMMEDIATE")
        order = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if not order or order["status"] != "READY" or order["rider"]:
            conn.execute("COMMIT")
            return
        active = conn.execute(
            "SELECT 1 FROM offers WHERE order_id=? AND state='PENDING' AND expires>? LIMIT 1",
            (order_id, now),
        ).fetchone()
        if active:
            conn.execute("COMMIT")
            return
        backlog = conn.execute(
            "SELECT COUNT(*) FROM orders WHERE status='READY' AND rider IS NULL"
        ).fetchone()[0]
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
        rows = conn.execute(
            """SELECT a.id,l.lat,l.lng FROM actors a JOIN locations l ON a.id=l.rider JOIN location_index ix ON ix.rowid=a.rowid
          WHERE a.role='rider' AND l.seen>? AND a.active<a.capacity
          AND ix.max_lat>=? AND ix.min_lat<=? AND ix.max_lng>=? AND ix.min_lng<=?""",
            (
                now - 60,
                order["lat"] - lat_delta,
                order["lat"] + lat_delta,
                order["lng"] - lng_delta,
                order["lng"] + lng_delta,
            ),
        ).fetchall()
        previous = {
            r["rider"]: r["last_expiry"]
            for r in conn.execute(
                "SELECT rider, MAX(expires) AS last_expiry FROM offers WHERE order_id=? GROUP BY rider",
                (order_id,),
            )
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
            free = (
                rider["capacity"] - rider["active"]
                if "capacity" in rider.keys()
                else conn.execute(
                    "SELECT capacity-active FROM actors WHERE id=?", (rider["id"],)
                ).fetchone()[0]
            )
            if BATCHING_ENABLED and free >= 2:
                candidates = conn.execute(
                    "SELECT * FROM orders WHERE status='READY' AND rider IS NULL AND restaurant=? AND id<>? ORDER BY created,id",
                    (order["restaurant"], order_id),
                ).fetchall()
                for candidate in candidates:
                    offered = conn.execute(
                        "SELECT 1 FROM offers WHERE order_id=? LIMIT 1",
                        (candidate["id"],),
                    ).fetchone()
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
                conn.execute(
                    "INSERT INTO offers(id,order_id,rider,state,expires,created,batch_id) VALUES(?,?,?,'PENDING',?,?,?)",
                    (
                        offer_id,
                        selected_order["id"],
                        rider["id"],
                        now + 30,
                        now,
                        batch_id,
                    ),
                )
                conn.execute(
                    "INSERT INTO dispatch_metrics(order_id,offered_at) VALUES(?,?)",
                    (selected_order["id"], now),
                )
            for selected_order, offer_id in zip(selected, offer_ids):
                emit(
                    conn,
                    selected_order["id"],
                    {"type": "offer", "offer_id": offer_id, "batch_id": batch_id},
                )
            conn.execute("COMMIT")
            EVENTS.set()
            return
        # Keep the order READY; new location pings will trigger another search.
        conn.execute("COMMIT")


def worker() -> None:
    last_cleanup = 0.0
    while not STOP.is_set():
        try:
            now = time.time()
            with database() as conn:
                conn.execute("BEGIN IMMEDIATE")
                expired = conn.execute(
                    "SELECT DISTINCT order_id FROM offers WHERE state='PENDING' AND expires<=?",
                    (now,),
                ).fetchall()
                conn.execute(
                    "UPDATE offers SET state='EXPIRED' WHERE state='PENDING' AND expires<=?",
                    (now,),
                )
                stale = conn.execute(
                    "SELECT a.rowid FROM locations l JOIN actors a ON a.id=l.rider WHERE l.seen<=?",
                    (now - 60,),
                ).fetchall()
                conn.execute("DELETE FROM locations WHERE seen<=?", (now - 60,))
                for row in stale:
                    conn.execute(
                        "DELETE FROM location_index WHERE rowid=?", (row["rowid"],)
                    )
                if now - last_cleanup > 3600:
                    conn.execute(
                        "DELETE FROM tracking_events WHERE created<?",
                        (now - TRACKING_RETENTION_DAYS * 86400,),
                    )
                    last_cleanup = now
                conn.execute(
                    """INSERT OR IGNORE INTO jobs(order_id,available) SELECT o.id,?
                  FROM orders o WHERE o.status='READY' AND o.rider IS NULL
                  AND NOT EXISTS(SELECT 1 FROM offers f WHERE f.order_id=o.id AND f.state='PENDING' AND f.expires>?)
                  AND NOT EXISTS(SELECT 1 FROM jobs j WHERE j.order_id=o.id)""",
                    (now + 5, now),
                )
                job = conn.execute(
                    "SELECT id,order_id FROM jobs WHERE available<=? AND lease_until<=? ORDER BY id LIMIT 1",
                    (now, now),
                ).fetchone()
                if job:
                    conn.execute(
                        "UPDATE jobs SET lease_until=? WHERE id=?",
                        (now + 20, job["id"]),
                    )
                conn.execute("COMMIT")
            for row in expired:
                enqueue(row["order_id"])
            if job:
                try:
                    dispatch(job["order_id"])
                    with database() as conn:
                        conn.execute("DELETE FROM jobs WHERE id=?", (job["id"],))
                except Exception:
                    with database() as conn:
                        conn.execute(
                            "UPDATE jobs SET available=?,lease_until=0 WHERE id=?",
                            (time.time() + 1, job["id"]),
                        )
            else:
                EVENTS.wait(0.2)
                EVENTS.clear()
        except Exception:
            EVENTS.wait(0.5)
            EVENTS.clear()
