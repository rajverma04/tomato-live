"""Exercise the public API with concurrent customers and moving riders."""

import argparse
import asyncio
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import hmac
import http.client
import json
import os
import threading
import time
from urllib.parse import urlsplit
import uuid


class Client:
    """Reuse connections within a worker, discarding them after transport failures."""

    def __init__(self, url):
        self.url = urlsplit(url)
        self.local = threading.local()
        self.errors = Counter()
        self.samples = []
        self.lock = threading.Lock()

    def request(self, stage, method, path, body=None, token=None, headers=None):
        conn = getattr(self.local, "conn", None)
        if conn is None:
            transport = (http.client.HTTPSConnection if self.url.scheme == "https"
                         else http.client.HTTPConnection)
            conn = self.local.conn = transport(self.url.hostname, self.url.port, timeout=6)
        headers = {"Content-Type": "application/json", **(headers or {})}
        if token:
            headers["Authorization"] = "Bearer " + token
        details = {}
        try:
            conn.request(method, self.url.path.rstrip("/") + path,
                         json.dumps(body).encode() if body is not None else None, headers)
            response = conn.getresponse()
            raw = response.read()
            code = response.status
            if code >= 400:
                details = {k: response.getheader(k) for k in
                           ("Content-Type", "Server", "Rndr-Id", "CF-Ray", "X-Render-Origin-Server")}
                details["bytes"] = len(raw)
            if code < 400:
                return code, json.loads(raw)
            error = f"HTTP {code}"
        except (OSError, http.client.HTTPException, ValueError) as exc:
            error = type(exc).__name__
            code = 0
            conn.close()
            self.local.conn = None
        with self.lock:
            category = f"{stage}: {error}"
            self.errors[category] += 1
            if self.errors[category] <= 2 and code != 409:
                self.samples.append(dict(stage=stage, error=error,
                                         utc=datetime.now(timezone.utc).isoformat(), **details))
        return code, {}


async def simulate(args):
    api = Client(args.url)
    center = {"lat": args.lat, "lng": args.lng}
    code, actors = api.request("fixtures", "POST", "/api/eval/actors", {
        "near": center, "riders": args.riders, "customers": 1,
        "restaurants": 1, "rider_capacity": 4,
    })
    if code != 201:
        raise SystemExit(f"Fixture creation failed: {api.samples}")
    restaurant = actors["restaurants"][0]
    customer = actors["customers"][0]
    riders = actors["riders"]
    created, assigned, delivered = set(), set(), set()
    peak = duplicates = violations = ping_attempts = ping_failures = missed = 0
    ready = set()
    clock = time.monotonic
    started = clock()
    end = started + args.duration
    complete = None
    timings = {}
    loop = asyncio.get_running_loop()

    async def call(pool, *params):
        queued = clock()
        def send():
            admitted = clock()
            if admitted >= end:
                return (0, {}), admitted
            return api.request(*params), admitted
        result, admitted = await loop.run_in_executor(pool, send)
        waits, trips = timings.setdefault(params[0], ([], []))
        waits.append(admitted - queued)
        trips.append(clock() - admitted)
        return result if clock() <= end else (0, {})

    async def place(i):
        payload = dict(restaurant_id=restaurant["id"], total=1200,
                       lat=center["lat"] + (i % 12) * .001,
                       lng=center["lng"] + (i // 12 % 12) * .001)
        status, order = await call(producers, "create", "POST", "/api/orders", payload,
                                   customer["token"], {"Idempotency-Key": str(uuid.uuid4())})
        if status != 201:
            return
        oid = order["id"]
        created.add(oid)
        event = {"id": str(uuid.uuid4()), "type": "payment.succeeded",
                 "data": {"order_id": oid, "amount": order["total"]}}
        stamp = str(int(time.time()))
        sig = hmac.new(args.webhook_secret.encode(), stamp.encode() + b"." +
                       json.dumps(event).encode(), hashlib.sha256).hexdigest()
        status, _ = await call(producers, "payment", "POST", "/api/payments/webhook",
                               event, None, {"X-Signature": f"t={stamp},v1={sig}"})
        if status != 200:
            return
        for state in ("ACCEPTED", "READY"):
            status, _ = await call(producers, state, "POST", f"/api/orders/{oid}/status",
                                   {"status": state}, restaurant["token"])
            if status != 200:
                return
        ready.add(oid)

    async def produce():
        for i in pending:
            if clock() >= end:
                break
            await place(i)

    async def move(i, rider):
        nonlocal ping_attempts, ping_failures, missed
        # Stagger the fleet across each five-second period. Each rider has its own clock.
        for tick in range((args.duration - 1) // 5):
            due = started + 5 * (tick + 1) + 4 * i / len(riders)
            await asyncio.sleep(max(0, due - clock()))
            if clock() >= min(end, due + 5):
                missed += 1
                continue
            ping_attempts += 1
            where = dict(lat=center["lat"] + i % 15 * .0003 + (tick + 1) * .00001,
                         lng=center["lng"] + i // 15 * .0003)
            code, _ = await call(locations, "location", "POST",
                                 f"/api/riders/{rider['id']}/location", where, rider["token"])
            ping_failures += code != 200

    async def ride(i, rider):
        nonlocal complete, duplicates, violations, peak
        path = f"/api/riders/{rider['id']}/offers"
        load = 0
        poll_interval = min(4, args.duration / 12)
        await asyncio.sleep(poll_interval * i / len(riders))
        while clock() < end and len(delivered) < args.orders:
            if not ready:
                await asyncio.sleep(.2)
                continue
            code, offers = await call(pollers, "offers", "GET", path, None, rider["token"])
            for offer in offers.get("offers", []):
                if offer["order_id"] not in created or offer["order_id"] in assigned:
                    continue
                code, result = await call(dispatchers, "accept", "POST",
                                          f"{path}/{offer['offer_id']}/accept", {}, rider["token"])
                if code != 200:
                    continue
                ids = result.get("order_ids", [offer["order_id"]])
                if any(oid not in created for oid in ids):
                    raise RuntimeError("Foreign order in batch. Use an isolated test region.")
                duplicates += len(set(ids) & assigned)
                assigned.update(ids)
                if len(assigned) == args.orders and complete is None:
                    complete = clock() - started
                load += len(ids)
                peak = max(peak, load)
                violations += max(0, load - rider["capacity"])
                for oid in ids:
                    for state in ("PICKED_UP", "DELIVERED"):
                        code, _ = await call(dispatchers, state, "POST", f"/api/orders/{oid}/status",
                                             {"status": state}, restaurant["token"])
                        if code != 200:
                            break
                    else:
                        delivered.add(oid)
                        load -= 1
            await asyncio.sleep(.35 if offers.get("offers") else poll_interval)
    pending = iter(range(args.orders))
    with (ThreadPoolExecutor(12) as producers, ThreadPoolExecutor(20) as dispatchers,
          ThreadPoolExecutor(12) as pollers,
          ThreadPoolExecutor(32) as locations):
        await asyncio.gather(*(produce() for _ in range(min(12, args.orders))),
                             *(move(i, r) for i, r in enumerate(riders)),
                             *(ride(i, r) for i, r in enumerate(riders)))
        await asyncio.sleep(max(0, end - clock()))
    result = dict(orders_requested=args.orders, orders_submitted=len(created), ready=len(ready),
                  assigned=len(assigned), delivered=len(delivered), unassigned=len(created - assigned),
                  riders=args.riders, elapsed_seconds=round(clock()-started, 2),
                  assignment_complete_seconds=round(complete, 2) if complete is not None else None,
                  duplicate_assignments=duplicates, capacity_violations=violations,
                  maximum_simulated_rider_load=peak, ping_attempts=ping_attempts,
                  valid_ping_failures=ping_failures, missed_ping_slots=missed,
                  errors=dict(api.errors), error_samples=api.samples)
    def percentile95(samples):
        return round(1000 * sorted(samples)[int(.95 * (len(samples) - 1))], 1)
    result["stage_p95_ms"] = {
        stage: {"client_queue": percentile95(waits), "request": percentile95(trips)}
        for stage, (waits, trips) in timings.items()
    }
    print(json.dumps(result))
    return (len(delivered) == args.orders and not any((duplicates, violations, missed, ping_failures)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:3000")
    parser.add_argument("--orders", type=int, default=300)
    parser.add_argument("--riders", type=int, default=100)
    parser.add_argument("--duration", type=int, default=120)
    parser.add_argument("--lat", type=float, default=12.9716)
    parser.add_argument("--lng", type=float, default=77.5946)
    parser.add_argument("--webhook-secret", default=os.getenv("WEBHOOK_SECRET", "whsec_aiopen_r2_test"))
    args = parser.parse_args()
    if min(args.orders, args.riders, args.duration) < 1:
        parser.error("orders, riders and duration must be positive")
    raise SystemExit(0 if asyncio.run(simulate(args)) else 2)
