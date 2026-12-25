"""Exercise dispatch with a full-duration moving-rider workload."""

import argparse, concurrent.futures, hashlib, hmac, json, os, threading, time, urllib.error, urllib.request, uuid


def request(base, path, method="GET", body=None, token=None, headers=None):
    h = {"Content-Type": "application/json", **(headers or {})}
    if token:
        h["Authorization"] = "Bearer " + token
    req = urllib.request.Request(
        base + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers=h,
    )
    for attempt in range(3):
        try:
            r = urllib.request.urlopen(req, timeout=20)
        except urllib.error.HTTPError as e:
            r = e
        except (OSError, TimeoutError):
            if method == "GET" and attempt < 2:
                time.sleep(0.25 * (attempt + 1))
                continue
            raise
        return r.status, json.loads(r.read())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:3000")
    ap.add_argument("--orders", type=int, default=300)
    ap.add_argument("--riders", type=int, default=100)
    ap.add_argument("--duration", type=int, default=120)
    ap.add_argument(
        "--webhook-secret", default=os.getenv("WEBHOOK_SECRET", "whsec_aiopen_r2_test")
    )
    args = ap.parse_args()
    base = args.url.rstrip("/")
    center = {"lat": 12.9716, "lng": 77.5946}
    code, actors = request(
        base,
        "/api/eval/actors",
        "POST",
        {
            "riders": args.riders,
            "restaurants": 1,
            "customers": 1,
            "near": center,
            "rider_capacity": 4,
        },
    )
    if code != 201:
        raise SystemExit(f"actor setup failed: HTTP {code}")
    riders = actors["riders"]
    restaurant = actors["restaurants"][0]
    customer = actors["customers"][0]
    capacities = {r["id"]: r["capacity"] for r in riders}
    active = {r["id"]: 0 for r in riders}
    max_active = {r["id"]: 0 for r in riders}
    stop = threading.Event()
    counter_lock = threading.Lock()
    ping = {"attempts": 0, "successes": 0, "failures": 0, "rounds": 0}
    errors = []
    started = time.monotonic()
    deadline = started + args.duration

    def movement():
        step = 0
        next_ping = started + 5
        while not stop.wait(max(0, next_ping - time.monotonic())):
            if time.monotonic() >= deadline:
                break
            step += 1
            next_ping += 5

            def send(pair):
                index, rider = pair
                try:
                    status, _ = request(
                        base,
                        f"/api/riders/{rider['id']}/location",
                        "POST",
                        {
                            "lat": center["lat"]
                            + (index % 15) * 0.0003
                            + step * 0.00001,
                            "lng": center["lng"] + (index // 15) * 0.0003,
                        },
                        rider["token"],
                    )
                    return status
                except Exception as error:
                    return type(error).__name__

            with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool:
                results = list(pool.map(send, enumerate(riders)))
            with counter_lock:
                ping["rounds"] += 1
                ping["attempts"] += len(results)
                for result in results:
                    if result == 200:
                        ping["successes"] += 1
                    else:
                        ping["failures"] += 1
                        errors.append(str(result))

    mover = threading.Thread(target=movement, daemon=True)
    mover.start()
    orders = []
    assignment_done_at = None
    duplicate_assignments = 0
    capacity_violations = 0
    submitted_at = None
    try:
        for i in range(args.orders):
            if time.monotonic() >= deadline:
                break
            payload = {
                "restaurant_id": restaurant["id"],
                "total": 1200,
                "lat": center["lat"] + (i % 12) * 0.001,
                "lng": center["lng"] + (i // 12 % 12) * 0.001,
            }
            code, order = request(
                base,
                "/api/orders",
                "POST",
                payload,
                customer["token"],
                {"Idempotency-Key": str(uuid.uuid4())},
            )
            if code != 201:
                raise RuntimeError(f"create order failed: HTTP {code}")
            event = {
                "id": "sim-" + str(uuid.uuid4()),
                "type": "payment.succeeded",
                "data": {"order_id": order["id"], "amount": order["total"]},
            }
            raw = json.dumps(event).encode()
            ts = str(int(time.time()))
            sig = hmac.new(
                args.webhook_secret.encode(), ts.encode() + b"." + raw, hashlib.sha256
            ).hexdigest()
            if (
                request(
                    base,
                    "/api/payments/webhook",
                    "POST",
                    event,
                    headers={"X-Signature": f"t={ts},v1={sig}"},
                )[0]
                != 200
            ):
                raise RuntimeError("payment webhook failed")
            for status in ("ACCEPTED", "READY"):
                if (
                    request(
                        base,
                        f"/api/orders/{order['id']}/status",
                        "POST",
                        {"status": status},
                        restaurant["token"],
                    )[0]
                    != 200
                ):
                    raise RuntimeError("restaurant status update failed")
            orders.append(order["id"])
        submitted_at = time.monotonic()
        assigned = set()
        while len(assigned) < len(orders) and time.monotonic() < deadline:
            with concurrent.futures.ThreadPoolExecutor(max_workers=30) as pool:
                batches = list(
                    pool.map(
                        lambda r: request(
                            base, f"/api/riders/{r['id']}/offers", token=r["token"]
                        )[1].get("offers", []),
                        riders,
                    )
                )
            for rider, offers in zip(riders, batches):
                for offer in offers:
                    if offer["order_id"] in assigned:
                        continue
                    status, assignment = request(
                        base,
                        f"/api/riders/{rider['id']}/offers/{offer['offer_id']}/accept",
                        "POST",
                        {},
                        rider["token"],
                    )
                    if status == 200:
                        order_ids = assignment.get("order_ids", [offer["order_id"]])
                        overlap = set(order_ids) & assigned
                        duplicate_assignments += len(overlap)
                        if overlap:
                            raise RuntimeError("duplicate assignment detected")
                        new_load = active[rider["id"]] + len(order_ids)
                        max_active[rider["id"]] = max(max_active[rider["id"]], new_load)
                        if new_load > capacities[rider["id"]]:
                            capacity_violations += new_load - capacities[rider["id"]]
                        active[rider["id"]] = new_load
                        assigned.update(order_ids)
                        for order_id in order_ids:
                            for next_status in ("PICKED_UP", "DELIVERED"):
                                status_code, status_body = request(
                                    base,
                                    f"/api/orders/{order_id}/status",
                                    "POST",
                                    {"status": next_status},
                                    restaurant["token"],
                                )
                                if status_code != 200:
                                    verify_code, current = request(
                                        base,
                                        f"/api/orders/{order_id}",
                                        token=customer["token"],
                                    )
                                    if (
                                        verify_code != 200
                                        or current.get("status") != next_status
                                    ):
                                        raise RuntimeError(
                                            f'delivery progression failed: HTTP {status_code}, {status_body.get("error","unknown")}, current={current.get("status","unavailable")}'
                                        )
                            active[rider["id"]] -= 1
            if len(assigned) < len(orders):
                time.sleep(0.2)
        assignment_done_at = time.monotonic()
        # Keep moving riders active for the complete requested measurement window.
        stop.wait(max(0, deadline - time.monotonic()))
    finally:
        stop.set()
        mover.join(timeout=12)
    finished = time.monotonic()
    result = {
        "orders_requested": args.orders,
        "orders_submitted": len(orders),
        "riders": args.riders,
        "assigned": len(assigned),
        "unassigned": len(orders) - len(assigned),
        "duplicate_assignments": duplicate_assignments,
        "capacity_violations": capacity_violations,
        "maximum_simulated_rider_load": max(max_active.values(), default=0),
        "ping_rounds": ping["rounds"],
        "ping_attempts": ping["attempts"],
        "valid_ping_failures": ping["failures"],
        "elapsed_seconds": round(finished - started, 2),
        "submission_seconds": round((submitted_at or finished) - started, 2),
        "assignment_seconds": round(assignment_done_at - (submitted_at or started), 2),
        "assignment_complete_seconds": (
            round(assignment_done_at - started, 2)
            if len(assigned) == len(orders)
            else None
        ),
        "ping_error_sample": errors[:5],
    }
    print(json.dumps(result))
    if (
        len(orders) != args.orders
        or len(assigned) != len(orders)
        or duplicate_assignments
        or capacity_violations
        or ping["failures"]
    ):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
