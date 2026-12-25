import hashlib, hmac, http.client, json, os, sqlite3, subprocess, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from contextlib import closing, contextmanager


@contextmanager
def test_database(path):
    with closing(sqlite3.connect(path)) as connection, connection:
        yield connection


class FakeSupportProvider(BaseHTTPRequestHandler):
    calls = []
    calls_lock = threading.Lock()

    def log_message(self, *_args):
        return

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with self.calls_lock:
            self.calls.append(payload)
        messages = payload["messages"]
        tool_message = next((m for m in messages if m["role"] == "tool"), None)
        if tool_message is None:
            user = json.loads(messages[-1]["content"])
            result = {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "tool_calls": [
                                {
                                    "id": "fake-call",
                                    "type": "function",
                                    "function": {
                                        "name": "lookup_order",
                                        "arguments": json.dumps(
                                            {"order_id": user["order_id"]}
                                        ),
                                    },
                                }
                            ],
                        }
                    }
                ]
            }
        else:
            facts = json.loads(tool_message["content"])
            user = json.loads(messages[1]["content"])
            answer = f"Order status is {facts['status']}. Ops delay category is {facts['delay_reason']}."
            if "where" in user["question"].lower() and facts["rider_location"]:
                point = facts["rider_location"]
                answer += f" Last reported location is {point['lat']:.5f}, {point['lng']:.5f}."
            result = {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": json.dumps({"answer": answer}),
                        }
                    }
                ]
            }
        raw = json.dumps(result).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dbpath = cls.tmp.name + "/test.db"
        cls.port = 39127
        cls.provider = ThreadingHTTPServer(("127.0.0.1", 0), FakeSupportProvider)
        cls.provider_thread = threading.Thread(
            target=cls.provider.serve_forever, daemon=True
        )
        cls.provider_thread.start()
        env = os.environ | {
            "DATABASE_PATH": cls.dbpath,
            "PORT": str(cls.port),
            "JWT_SECRET": "test-jwt-secret-with-at-least-32-characters",
            "WEBHOOK_SECRET": "whsec_aiopen_r2_test",
            "EVAL_ACTORS_ENABLED": "true",
            "DISPATCH_RADIUS_KM": "1",
            "MAX_DISPATCH_RADIUS_KM": "5",
            "SURGE_BACKLOG_THRESHOLD": "2",
            "SURGE_ASSIGNMENT_ENABLED": "true",
            "BATCHING_ENABLED": "true",
            "BATCH_DISTANCE_KM": "1",
            "BATCH_WINDOW_MS": "500",
            "SUPPORT_AI_URL": f"http://127.0.0.1:{cls.provider.server_port}/chat/completions",
            "SUPPORT_AI_MODEL": "fake-support-test-model",
            "SUPPORT_AI_API_KEY": "dummy-test-only",
        }
        cls.proc = subprocess.Popen(
            [sys.executable, "server.py"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        cls.base = f"http://127.0.0.1:{cls.port}"
        for _ in range(100):
            try:
                with urllib.request.urlopen(
                    cls.base + "/health", timeout=0.2
                ) as health:
                    if health.status == 200:
                        break
            except Exception:
                time.sleep(0.05)
        else:
            raise RuntimeError("API did not start")
        cls.actors = cls.call_static(
            "/api/eval/actors",
            "POST",
            {
                "riders": 3,
                "restaurants": 1,
                "customers": 2,
                "near": {"lat": 12.9, "lng": 77.6},
                "rider_capacity": 2,
            },
        )[1]
        cls.customer = cls.actors["customers"][0]
        cls.other = cls.actors["customers"][1]
        cls.restaurant = cls.actors["restaurants"][0]
        assert set(cls.actors) == {"riders", "restaurants", "customers"}
        assert set(cls.customer) == {"id", "token"} and set(cls.restaurant) == {
            "id",
            "token",
        }
        assert set(cls.actors["riders"][0]) == {"id", "token", "capacity"}

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=5)
        cls.provider.shutdown()
        cls.provider.server_close()
        cls.provider_thread.join(timeout=2)
        cls.tmp.cleanup()

    def setUp(self):
        c = sqlite3.connect(self.dbpath)
        try:
            c.executescript(
                "BEGIN IMMEDIATE; DELETE FROM tracking_events; DELETE FROM offers; DELETE FROM jobs; DELETE FROM dispatch_metrics; DELETE FROM payments; DELETE FROM order_items; DELETE FROM idem; DELETE FROM orders; DELETE FROM locations; DELETE FROM location_index; DELETE FROM menu_items; DELETE FROM actors; COMMIT;"
            )
        finally:
            c.close()
        self.actors = self.call(
            "/api/eval/actors",
            "POST",
            {
                "riders": 3,
                "restaurants": 1,
                "customers": 2,
                "near": {"lat": 12.9, "lng": 77.6},
                "rider_capacity": 2,
            },
        )[1]
        self.customer = self.actors["customers"][0]
        self.other = self.actors["customers"][1]
        self.restaurant = self.actors["restaurants"][0]

    @classmethod
    def call_static(cls, path, method="GET", data=None, token=None, headers=None):
        h = {"Content-Type": "application/json", **(headers or {})}
        if token:
            h["Authorization"] = "Bearer " + token
        req = urllib.request.Request(
            cls.base + path,
            method=method,
            data=json.dumps(data).encode() if data is not None else None,
            headers=h,
        )
        try:
            r = urllib.request.urlopen(req, timeout=5)
        except urllib.error.HTTPError as e:
            r = e
        status = r.status
        result = json.loads(r.read())
        r.close()
        return status, result

    def call(self, *args, **kwargs):
        return self.call_static(*args, **kwargs)

    def token(self, actor, role):
        import base64

        encode = lambda value: base64.urlsafe_b64encode(value).decode().rstrip("=")
        head = encode(b'{"alg":"HS256","typ":"JWT"}')
        body = encode(
            json.dumps(
                {
                    "sub": actor,
                    "role": role,
                    "iat": int(time.time()),
                    "exp": int(time.time()) + 3600,
                },
                separators=(",", ":"),
            ).encode()
        )
        content = head + "." + body
        return (
            content
            + "."
            + encode(
                hmac.new(
                    b"test-jwt-secret-with-at-least-32-characters",
                    content.encode(),
                    hashlib.sha256,
                ).digest()
            )
        )

    def order(self, customer=None, key=None, lat=12.9, lng=77.6):
        customer = customer or self.customer
        key = key or "key-" + str(time.time_ns())
        status, data = self.call(
            "/api/orders",
            "POST",
            {
                "restaurant_id": self.restaurant["id"],
                "total": 1200,
                "lat": lat,
                "lng": lng,
            },
            customer["token"],
            {"Idempotency-Key": key},
        )
        self.assertEqual(status, 201)
        return data, key

    def pay(self, order, event=None, amount=1200):
        event = event or "event-" + str(time.time_ns())
        payload = {
            "id": event,
            "type": "payment.succeeded",
            "data": {"order_id": order["id"], "amount": amount},
        }
        raw = json.dumps(payload).encode()
        ts = str(int(time.time()))
        sig = hmac.new(
            b"whsec_aiopen_r2_test", ts.encode() + b"." + raw, hashlib.sha256
        ).hexdigest()
        return self.call(
            "/api/payments/webhook",
            "POST",
            payload,
            headers={"X-Signature": f"t={ts},v1={sig}"},
        )

    def ready(self, order):
        self.assertEqual(self.pay(order)[0], 200)
        for status in ("ACCEPTED", "READY"):
            self.assertEqual(
                self.call(
                    "/api/orders/" + order["id"] + "/status",
                    "POST",
                    {"status": status},
                    self.restaurant["token"],
                )[0],
                200,
            )

    def offers(self, rider, wait=2):
        end = time.time() + wait
        while time.time() < end:
            code, data = self.call(
                f"/api/riders/{rider['id']}/offers", token=rider["token"]
            )
            if data.get("offers"):
                return data["offers"]
            time.sleep(0.02)
        return []

    def test_full_order_payment_dispatch_and_rider_state(self):
        order, key = self.order()
        self.assertEqual(
            self.call(
                "/api/orders",
                "POST",
                {
                    "restaurant_id": self.restaurant["id"],
                    "total": 1200,
                    "lat": 12.9,
                    "lng": 77.6,
                },
                self.customer["token"],
                {"Idempotency-Key": key},
            )[1]["id"],
            order["id"],
        )
        rider = self.actors["riders"][0]
        offers_before = self.offers(rider)
        self.assertFalse(offers_before)
        self.ready(order)
        offers = self.offers(rider)
        self.assertTrue(offers)
        offer = offers[0]["offer_id"]
        results = []
        self.assertEqual(
            self.call(
                f"/api/riders/{rider['id']}/offers", token=self.customer["token"]
            )[0],
            403,
        )
        other_rider = self.actors["riders"][1]
        self.assertEqual(
            self.call(
                f"/api/riders/{rider['id']}/offers/{offer}/accept",
                "POST",
                {},
                other_rider["token"],
            )[0],
            403,
        )

        def accept():
            results.append(
                self.call(
                    f"/api/riders/{rider['id']}/offers/{offer}/accept",
                    "POST",
                    {},
                    rider["token"],
                )[0]
            )

        ts = [threading.Thread(target=accept) for _ in range(2)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(sorted(results), [200, 409])
        self.assertEqual(
            self.call("/api/orders/" + order["id"], token=self.customer["token"])[1][
                "rider"
            ],
            rider["id"],
        )
        with test_database(self.dbpath) as c:
            last_id = c.execute(
                "select max(id) from tracking_events where order_id=?", (order["id"],)
            ).fetchone()[0]
        self.assertEqual(
            self.call(
                f"/api/riders/{rider['id']}/location",
                "POST",
                {"lat": 12.91, "lng": 77.61},
                rider["token"],
            )[0],
            200,
        )
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        conn.request(
            "GET",
            f"/api/orders/{order['id']}/track",
            headers={
                "Authorization": "Bearer " + self.customer["token"],
                "Last-Event-ID": str(last_id),
            },
        )
        stream = conn.getresponse()
        event_id = int(stream.readline().decode().split(": ", 1)[1])
        event = json.loads(stream.readline().decode().removeprefix("data: "))
        stream.close()
        conn.close()
        self.assertGreater(event_id, last_id)
        self.assertEqual(event["type"], "location")
        self.assertGreater(event["eta_minutes"], 0)
        support = self.call(
            "/api/support/ask",
            "POST",
            {"order_id": order["id"], "question": "Where is my order?"},
            self.customer["token"],
        )[1]
        self.assertEqual(support["rider_location"]["lat"], 12.91)
        self.assertIn("12.91000", support["answer"])
        self.assertEqual(
            self.call(
                "/api/orders/" + order["id"] + "/status",
                "POST",
                {"status": "PICKED_UP"},
                self.restaurant["token"],
            )[0],
            200,
        )
        self.assertEqual(
            self.call(
                "/api/orders/" + order["id"] + "/status",
                "POST",
                {"status": "DELIVERED"},
                self.restaurant["token"],
            )[0],
            200,
        )

    def test_timeout_moves_to_next_rider_and_capacity_is_enforced(self):
        order, _ = self.order()
        for r in self.actors["riders"]:
            self.call(
                f"/api/riders/{r['id']}/location",
                "POST",
                {"lat": 12.9, "lng": 77.6},
                r["token"],
            )
        self.ready(order)
        first = next((r for r in self.actors["riders"] if self.offers(r, 0.4)), None)
        self.assertIsNotNone(first)
        expired_offer = self.offers(first)[0]
        with test_database(self.dbpath) as c:
            c.execute(
                "update offers set expires=? where order_id=?",
                (time.time() - 1, order["id"]),
            )
        second = next(
            (
                r
                for r in self.actors["riders"]
                if r["id"] != first["id"] and self.offers(r, 2)
            ),
            None,
        )
        self.assertIsNotNone(second)
        accepted = self.call(
            f"/api/riders/{second['id']}/offers/{self.offers(second)[0]['offer_id']}/accept",
            "POST",
            {},
            second["token"],
        )
        self.assertEqual(accepted[0], 200)
        self.assertEqual(
            self.call(
                f"/api/riders/{first['id']}/offers/{expired_offer['offer_id']}/accept",
                "POST",
                {},
                first["token"],
            )[0],
            409,
        )
        # Capacity-full rider is skipped for the next order.
        with test_database(self.dbpath) as c:
            c.execute(
                "update actors set capacity=1,active=1 where id=?", (second["id"],)
            )
        other_order, _ = self.order()
        self.ready(other_order)
        next_rider = next(
            (
                r
                for r in self.actors["riders"]
                if r["id"] != second["id"] and self.offers(r, 2)
            ),
            None,
        )
        self.assertIsNotNone(next_rider)

    def test_bonus_batch_and_surge_dispatch(self):
        # Riders start around 12.9/77.6. At 1.8 km they are outside the base radius.
        first, _ = self.order(lat=12.9, lng=77.616)
        second, _ = self.order(lat=12.9002, lng=77.6162)
        self.ready(first)
        self.ready(second)
        offered = None
        for rider in self.actors["riders"]:
            offers = self.offers(rider, 2)
            if len(offers) >= 2:
                offered = (rider, offers)
                break
        self.assertIsNotNone(
            offered, "surge radius should include riders and batch the nearby orders"
        )
        rider, offers = offered
        self.assertEqual({x["order_id"] for x in offers}, {first["id"], second["id"]})
        code, assignment = self.call(
            f"/api/riders/{rider['id']}/offers/{offers[0]['offer_id']}/accept",
            "POST",
            {},
            rider["token"],
        )
        self.assertEqual(code, 200)
        self.assertEqual(set(assignment["order_ids"]), {first["id"], second["id"]})
        self.assertEqual(
            self.call("/api/orders/" + first["id"], token=self.customer["token"])[1][
                "rider"
            ],
            rider["id"],
        )
        self.assertEqual(
            self.call("/api/orders/" + second["id"], token=self.customer["token"])[1][
                "rider"
            ],
            rider["id"],
        )
        for order in (first, second):
            for status in ("PICKED_UP", "DELIVERED"):
                self.assertEqual(
                    self.call(
                        "/api/orders/" + order["id"] + "/status",
                        "POST",
                        {"status": status},
                        self.restaurant["token"],
                    )[0],
                    200,
                )

    def test_auth_validation_and_idempotency_conflict(self):
        self.assertEqual(self.call("/api/orders", "POST", {})[0], 401)
        self.assertEqual(
            self.call(
                "/api/eval/actors",
                "POST",
                {"riders": 999, "restaurants": 0, "customers": 0, "rider_capacity": 2},
            )[0],
            400,
        )
        order, key = self.order()
        other = {
            "restaurant_id": self.restaurant["id"],
            "total": 1300,
            "lat": 12.9,
            "lng": 77.6,
        }
        self.assertEqual(
            self.call(
                "/api/orders",
                "POST",
                other,
                self.customer["token"],
                {"Idempotency-Key": key},
            )[0],
            409,
        )
        self.assertEqual(
            self.call("/api/orders/" + order["id"], token=self.other["token"])[0], 404
        )
        rider = self.actors["riders"][0]
        self.assertEqual(
            self.call(
                f"/api/riders/{rider['id']}/location",
                "POST",
                {"lat": 91, "lng": 0},
                rider["token"],
            )[0],
            400,
        )
        self.assertEqual(
            self.call(
                f"/api/riders/{rider['id']}/location",
                "POST",
                {"lat": 0, "lng": 0},
                self.customer["token"],
            )[0],
            403,
        )
        self.assertEqual(
            self.call(
                "/api/orders/" + order["id"] + "/status",
                "POST",
                {"status": "READY"},
                self.restaurant["token"],
            )[0],
            409,
        )
        self.assertEqual(
            self.call(
                "/api/orders/" + order["id"] + "/cancel",
                "POST",
                {},
                self.restaurant["token"],
            )[0],
            403,
        )
        self.assertEqual(
            self.call(
                "/api/support/ask",
                "POST",
                {"order_id": order["id"], "question": "where is it?"},
                self.other["token"],
            )[0],
            404,
        )
        self.assertEqual(
            self.call(
                "/api/support/ask",
                "POST",
                {"order_id": "missing", "question": "why late?"},
                self.customer["token"],
            )[0],
            404,
        )
        self.assertEqual(
            self.call(
                "/api/support/ask",
                "POST",
                {"order_id": order["id"]},
                self.customer["token"],
            )[0],
            400,
        )
        self.assertEqual(
            self.call(
                "/api/orders/" + order["id"], token=self.token("admin-audit", "admin")
            )[0],
            200,
        )
        other_restaurant = self.call(
            "/api/eval/actors",
            "POST",
            {
                "riders": 0,
                "restaurants": 1,
                "customers": 0,
                "near": {"lat": 12.9, "lng": 77.6},
                "rider_capacity": 2,
            },
        )[1]["restaurants"][0]
        self.assertEqual(
            self.call(
                "/api/orders/" + order["id"] + "/status",
                "POST",
                {"status": "ACCEPTED"},
                other_restaurant["token"],
            )[0],
            404,
        )

    def test_webhook_bad_amount_signature_replay_and_event_id_conflict(self):
        order, _ = self.order()
        self.assertEqual(self.pay(order, amount=1201)[0], 400)
        payload = {
            "id": "evt-audit",
            "type": "payment.succeeded",
            "data": {"order_id": order["id"], "amount": 1200},
        }
        raw = json.dumps(payload).encode()
        ts = str(int(time.time()))
        sig = hmac.new(
            b"whsec_aiopen_r2_test", ts.encode() + b"." + raw, hashlib.sha256
        ).hexdigest()
        self.assertEqual(
            self.call(
                "/api/payments/webhook",
                "POST",
                payload,
                headers={"X-Signature": f't={ts},v1={"0"*64}'},
            )[0],
            401,
        )
        h = {"X-Signature": f"t={ts},v1={sig}"}
        self.assertEqual(
            self.call("/api/payments/webhook", "POST", payload, headers=h)[0], 200
        )
        self.assertEqual(
            self.call("/api/payments/webhook", "POST", payload, headers=h)[1].get(
                "duplicate"
            ),
            True,
        )
        changed = {
            "id": "evt-audit",
            "type": "payment.succeeded",
            "data": {"order_id": order["id"], "amount": 1200, "x": 1},
        }
        r = json.dumps(changed).encode()
        s = hmac.new(
            b"whsec_aiopen_r2_test", ts.encode() + b"." + r, hashlib.sha256
        ).hexdigest()
        self.assertEqual(
            self.call(
                "/api/payments/webhook",
                "POST",
                changed,
                headers={"X-Signature": f"t={ts},v1={s}"},
            )[0],
            409,
        )

    def test_sse_docs_support_and_cancellation(self):
        order, _ = self.order()
        self.assertEqual(
            self.call(
                "/api/support/ask",
                "POST",
                {"order_id": order["id"], "question": "Why is it late?"},
                self.customer["token"],
            )[1]["delay_reason"],
            "payment_pending",
        )
        self.assertEqual(
            self.call(
                "/api/orders/" + order["id"] + "/cancel",
                "POST",
                {},
                self.customer["token"],
            )[1]["status"],
            "CANCELLED",
        )
        spec = self.call("/docs")[1]
        self.assertEqual(spec["openapi"], "3.0.3")
        paths = spec["paths"]
        self.assertEqual(
            set(paths),
            {
                "/health",
                "/api/orders",
                "/api/restaurants/{id}/menu",
                "/api/orders/{id}",
                "/api/orders/{id}/status",
                "/api/orders/{id}/cancel",
                "/api/orders/{id}/track",
                "/api/riders/{id}/location",
                "/api/riders/{id}/offers",
                "/api/riders/{id}/offers/{offerId}/accept",
                "/api/payments/webhook",
                "/api/eval/actors",
                "/api/support/ask",
            },
        )
        self.assertEqual(paths["/api/orders"]["post"]["x-allowed-roles"], ["customer"])
        self.assertIn("OrderCreate", spec["components"]["schemas"])
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        conn.request(
            "GET",
            f"/api/orders/{order['id']}/track",
            headers={"Authorization": "Bearer " + self.customer["token"]},
        )
        response = conn.getresponse()
        self.assertEqual(response.status, 200)
        self.assertIn("text/event-stream", response.getheader("Content-Type"))
        first_id = int(response.readline().decode().split(": ", 1)[1])
        response.readline()
        response.close()
        conn.close()
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        conn.request(
            "GET",
            f"/api/orders/{order['id']}/track",
            headers={
                "Authorization": "Bearer " + self.customer["token"],
                "Last-Event-ID": str(first_id),
            },
        )
        response = conn.getresponse()
        self.assertEqual(response.status, 200)
        second_id = int(response.readline().decode().split(": ", 1)[1])
        data = json.loads(response.readline().decode().removeprefix("data: "))
        self.assertGreater(second_id, first_id)
        self.assertEqual(data["status"], "CANCELLED")
        response.close()
        conn.close()
        self.assertEqual(
            self.call(
                f"/api/orders/{order['id']}/track",
                headers={
                    "Authorization": "Bearer " + self.customer["token"],
                    "Last-Event-ID": "oops",
                },
            )[0],
            400,
        )
        self.assertEqual(
            self.call(
                f"/api/orders/{order['id']}/track",
                headers={"Authorization": "Bearer " + self.other["token"]},
            )[0],
            404,
        )

    def test_concurrent_idempotent_order_submissions(self):
        key = "parallel-" + str(time.time_ns())
        payload = {
            "restaurant_id": self.restaurant["id"],
            "total": 1234,
            "lat": 12.9,
            "lng": 77.6,
        }
        results = []

        def submit():
            results.append(
                self.call(
                    "/api/orders",
                    "POST",
                    payload,
                    self.customer["token"],
                    {"Idempotency-Key": key},
                )
            )

        workers = [threading.Thread(target=submit) for _ in range(8)]
        [worker.start() for worker in workers]
        [worker.join() for worker in workers]
        self.assertEqual(sorted(result[0] for result in results), [200] * 7 + [201])
        self.assertEqual(len({result[1]["id"] for result in results}), 1)

    def test_legacy_database_migration_preserves_rows(self):
        path = self.tmp.name + "/legacy.db"
        with test_database(path) as c:
            c.executescript(
                "CREATE TABLE actors(id TEXT PRIMARY KEY,role TEXT,token TEXT,capacity INTEGER,active INTEGER); CREATE TABLE orders(id TEXT PRIMARY KEY,customer TEXT,restaurant TEXT,status TEXT,total INTEGER,lat REAL,lng REAL,rider TEXT,payment TEXT,created REAL); CREATE TABLE idem(actor TEXT,key TEXT,body TEXT,order_id TEXT,PRIMARY KEY(actor,key)); CREATE TABLE locations(rider TEXT PRIMARY KEY,lat REAL,lng REAL,seen REAL); CREATE TABLE offers(id TEXT PRIMARY KEY,order_id TEXT,rider TEXT,state TEXT,expires REAL); CREATE TABLE payments(event TEXT PRIMARY KEY,order_id TEXT,amount INTEGER); INSERT INTO actors VALUES('c','customer','legacy-token',0,0),('r','restaurant','legacy-token',0,0),('old-rider','rider','legacy-token',2,0); INSERT INTO orders VALUES('old-order','c','r','UNASSIGNED',500,0,0,NULL,'PENDING',1); INSERT INTO locations VALUES('old-rider',0.1,0.2,9999999999);"
            )
        env = os.environ | {
            "DATABASE_PATH": path,
            "JWT_SECRET": "migration-test-secret-with-at-least-32-characters",
            "WEBHOOK_SECRET": "whsec_aiopen_r2_test",
        }
        result = subprocess.run(
            [sys.executable, "-c", "import server; server.migrate()"],
            cwd=os.getcwd(),
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        with test_database(path) as c:
            self.assertEqual(
                c.execute("select status from orders where id='old-order'").fetchone()[
                    0
                ],
                "READY",
            )
            self.assertIn(
                "created", {row[1] for row in c.execute("pragma table_info(offers)")}
            )
            self.assertEqual(
                c.execute("select count(*) from schema_migrations").fetchone()[0], 5
            )
            self.assertIn(
                "menu_items",
                {
                    row[0]
                    for row in c.execute(
                        "select name from sqlite_master where type='table'"
                    )
                },
            )
            self.assertIn(
                "batch_id", {row[1] for row in c.execute("pragma table_info(offers)")}
            )
            self.assertEqual(
                c.execute("select count(*) from location_index").fetchone()[0], 1
            )
            c.execute(
                "insert into actors(id,role,capacity,active) values('legacy-c','customer',0,0)"
            )
            c.execute(
                "insert into actors(id,role,capacity,active) values('legacy-r','restaurant',0,0)"
            )
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute(
                    "insert into orders(id,customer,restaurant,status,total,lat,lng,payment,created) values('bad-order','legacy-c','legacy-r','NOT_A_STATUS',1,0,0,'PENDING',2)"
                )

    def test_server_priced_menu_order_and_contract_docs(self):
        code, item = self.call(
            f"/api/restaurants/{self.restaurant['id']}/menu",
            "POST",
            {"name": "Masala dosa", "unit_price": 425},
            self.restaurant["token"],
        )
        self.assertEqual(code, 201)
        code, menu = self.call(
            f"/api/restaurants/{self.restaurant['id']}/menu",
            token=self.customer["token"],
        )
        self.assertEqual(code, 200)
        self.assertIn(item, menu["items"])
        code, missing = self.call(
            "/api/restaurants/no-such-restaurant/menu", token=self.customer["token"]
        )
        self.assertEqual(code, 404)
        self.assertEqual(
            missing, {"error": "not_found", "message": "Restaurant not found"}
        )
        body = {
            "restaurant_id": self.restaurant["id"],
            "items": [{"item_id": item["id"], "quantity": 2}],
            "lat": 12.9,
            "lng": 77.6,
        }
        key = "priced-" + str(time.time_ns())
        code, order = self.call(
            "/api/orders",
            "POST",
            body,
            self.customer["token"],
            {"Idempotency-Key": key},
        )
        self.assertEqual(code, 201)
        self.assertEqual(order["total"], 850)
        self.assertEqual(order["items"][0]["quantity"], 2)
        self.assertEqual(
            self.call(
                "/api/orders",
                "POST",
                body,
                self.customer["token"],
                {"Idempotency-Key": key},
            )[1],
            order,
        )
        self.assertEqual(
            self.call("/api/orders/" + order["id"], token=self.customer["token"])[1][
                "items"
            ],
            order["items"],
        )
        mismatch = body | {"total": 849}
        self.assertEqual(
            self.call(
                "/api/orders",
                "POST",
                mismatch,
                self.customer["token"],
                {"Idempotency-Key": key + "-bad"},
            )[0],
            400,
        )
        self.assertEqual(
            self.call(
                f"/api/restaurants/{self.restaurant['id']}/menu",
                "POST",
                {"name": "bad", "unit_price": -1},
                self.restaurant["token"],
            )[0],
            400,
        )
        spec = self.call("/openapi.json")[1]
        self.assertIn("/api/restaurants/{id}/menu", spec["paths"])
        self.assertIn("items", spec["components"]["schemas"]["Order"]["properties"])
        actors_schema = spec["components"]["schemas"]["EvalActorsRequest"]
        self.assertEqual(
            actors_schema["required"], ["riders", "restaurants", "customers"]
        )
        self.assertEqual(
            actors_schema["properties"]["near"]["default"], {"lat": 0, "lng": 0}
        )
        self.assertEqual(actors_schema["properties"]["rider_capacity"]["default"], 2)

    def test_eval_actor_exact_brief_payload_and_initial_location(self):
        near = {"lat": 37.7749, "lng": -122.4194}
        code, actors = self.call(
            "/api/eval/actors",
            "POST",
            {
                "riders": 2,
                "restaurants": 1,
                "customers": 2,
                "near": near,
                "rider_capacity": 3,
            },
        )
        self.assertEqual(code, 201)
        self.assertEqual(
            [len(actors[k]) for k in ("riders", "restaurants", "customers")], [2, 1, 2]
        )
        self.assertTrue(
            all(
                set(x) == {"id", "token", "capacity"} and x["capacity"] == 3
                for x in actors["riders"]
            )
        )
        self.assertTrue(
            all(
                set(x) == {"id", "token"}
                for k in ("restaurants", "customers")
                for x in actors[k]
            )
        )
        with test_database(self.dbpath) as c:
            point = c.execute(
                "select lat,lng from locations where rider=?",
                (actors["riders"][0]["id"],),
            ).fetchone()
        self.assertAlmostEqual(point[0], near["lat"])
        self.assertAlmostEqual(point[1], near["lng"])

    def test_model_support_uses_authorized_lookup_tool(self):
        order, _ = self.order()
        before = len(FakeSupportProvider.calls)
        where = self.call(
            "/api/support/ask",
            "POST",
            {"order_id": order["id"], "question": "Where is my order?"},
            self.customer["token"],
        )
        why = self.call(
            "/api/support/ask",
            "POST",
            {"order_id": order["id"], "question": "Why is it late?"},
            self.customer["token"],
        )
        self.assertEqual(where[0], 200)
        self.assertEqual(where[1]["status"], "PLACED")
        self.assertEqual(why[0], 200)
        self.assertEqual(why[1]["delay_reason"], "payment_pending")
        calls = FakeSupportProvider.calls[before:]
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0]["tool_choice"], "required")

        count = len(FakeSupportProvider.calls)
        self.assertEqual(
            self.call(
                "/api/support/ask",
                "POST",
                {"order_id": order["id"], "question": "Why late?"},
                self.other["token"],
            )[0],
            404,
        )
        self.assertEqual(
            self.call(
                "/api/support/ask",
                "POST",
                {"order_id": "missing", "question": "Why late?"},
                self.customer["token"],
            )[0],
            404,
        )
        self.assertEqual(len(FakeSupportProvider.calls), count)

    def test_cancelled_support_and_strict_location(self):
        order, _ = self.order()
        self.assertEqual(
            self.call(
                "/api/orders/" + order["id"] + "/cancel",
                "POST",
                {},
                self.customer["token"],
            )[0],
            200,
        )
        code, answer = self.call(
            "/api/support/ask",
            "POST",
            {"order_id": order["id"], "question": "Why is it late?"},
            self.customer["token"],
        )
        self.assertEqual(
            (code, answer["status"], answer["delay_reason"]),
            (200, "CANCELLED", "cancelled"),
        )
        rider = self.actors["riders"][0]
        self.assertEqual(
            self.call(
                "/api/riders/" + rider["id"] + "/location",
                "POST",
                {"lat": 0, "lng": 0, "extra": True},
                rider["token"],
            )[0],
            400,
        )
        self.assertEqual(
            self.call("/api/orders", "DELETE")[1]["error"], "unsupported_method"
        )

    def test_only_rider_can_retry_after_cooldown(self):
        rider = self.actors["riders"][0]
        with test_database(self.dbpath) as db:
            db.execute("UPDATE locations SET seen=0 WHERE rider<>?", (rider["id"],))
        order, _ = self.order()
        self.ready(order)
        first = self.offers(rider)[0]
        with test_database(self.dbpath) as db:
            db.execute(
                "UPDATE offers SET expires=? WHERE id=?",
                (time.time() - 31, first["offer_id"]),
            )
        second = self.offers(rider, 8)[0]
        self.assertNotEqual(first["offer_id"], second["offer_id"])
        path = "/api/riders/" + rider["id"] + "/offers/"
        self.assertEqual(
            self.call(path + first["offer_id"] + "/accept", "POST", {}, rider["token"])[
                0
            ],
            409,
        )
        self.assertEqual(
            self.call(
                path + second["offer_id"] + "/accept", "POST", {}, rider["token"]
            )[0],
            200,
        )

    def test_event_write_failure_rolls_back_status(self):
        order, _ = self.order()
        with test_database(self.dbpath) as db:
            db.execute(
                "CREATE TRIGGER fail_test_event BEFORE INSERT ON tracking_events BEGIN SELECT RAISE(ABORT,'test event failure'); END"
            )
        try:
            path = "/api/orders/" + order["id"]
            self.assertEqual(
                self.call(path + "/cancel", "POST", {}, self.customer["token"])[0], 500
            )
            self.assertEqual(
                self.call(path, token=self.customer["token"])[1]["status"], "PLACED"
            )
        finally:
            with test_database(self.dbpath) as db:
                db.execute("DROP TRIGGER fail_test_event")

    def test_simulator_smoke(self):
        result = subprocess.run(
            [
                sys.executable,
                "tools/simulator.py",
                "--url",
                self.base,
                "--orders",
                "5",
                "--riders",
                "3",
                "--duration",
                "10",
            ],
            cwd=os.getcwd(),
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["unassigned"], 0)

    def test_stale_rider_presence_and_cors(self):
        order, _ = self.order()
        with test_database(self.dbpath) as c:
            c.execute("update locations set seen=?", (time.time() - 61,))
        self.ready(order)
        for rider in self.actors["riders"]:
            self.assertFalse(self.offers(rider, 0.25))
        rider = self.actors["riders"][0]
        self.assertEqual(
            self.call(
                f"/api/riders/{rider['id']}/location",
                "POST",
                {"lat": 12.9, "lng": 77.6},
                rider["token"],
            )[0],
            200,
        )
        offer = self.offers(rider, 2)[0]
        self.assertEqual(
            self.call(
                f"/api/riders/{rider['id']}/offers/{offer['offer_id']}/accept",
                "POST",
                {},
                rider["token"],
            )[0],
            200,
        )
        for status in ("PICKED_UP", "DELIVERED"):
            self.assertEqual(
                self.call(
                    f"/api/orders/{order['id']}/status",
                    "POST",
                    {"status": status},
                    self.restaurant["token"],
                )[0],
                200,
            )
        req = urllib.request.Request(
            self.base + "/health", headers={"Origin": "http://localhost:8081"}
        )
        response = urllib.request.urlopen(req)
        self.assertEqual(
            response.headers.get("Access-Control-Allow-Origin"), "http://localhost:8081"
        )
        response.close()

    def test_z_location_rate_limit(self):
        rider = self.actors["riders"][0]
        statuses = []
        for _ in range(70):
            statuses.append(
                self.call(
                    f"/api/riders/{rider['id']}/location",
                    "POST",
                    {"lat": 12.9, "lng": 77.6},
                    rider["token"],
                )[0]
            )
            if statuses[-1] == 429:
                break
        self.assertIn(429, statuses)


if __name__ == "__main__":
    unittest.main()
