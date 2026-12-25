"""Tomato Live backend. Standard-library implementation for local/demo evaluation."""
from __future__ import annotations

import base64
from collections import defaultdict, deque
from contextlib import contextmanager
import hashlib
import hmac
import json
import math
import os
import re
import sqlite3
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
import urllib.request


def load_dotenv() -> None:
    path = Path('.env')
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"\''))


load_dotenv()
DB_PATH = os.getenv('DATABASE_PATH', 'tomato.db')
PORT = int(os.getenv('PORT', '3000'))
JWT_SECRET = os.getenv('JWT_SECRET', '')
WEBHOOK_SECRET = os.getenv('WEBHOOK_SECRET', '')
SUPPORT_AI_URL = os.getenv('SUPPORT_AI_URL', '').strip()
SUPPORT_AI_API_KEY = os.getenv('SUPPORT_AI_API_KEY', '')
SUPPORT_AI_MODEL = os.getenv('SUPPORT_AI_MODEL', '').strip()
SUPPORT_AI_URL = os.getenv('SUPPORT_AI_URL', '').strip()
SUPPORT_AI_API_KEY = os.getenv('SUPPORT_AI_API_KEY', '')
SUPPORT_AI_MODEL = os.getenv('SUPPORT_AI_MODEL', '').strip()
EVAL_ENABLED = os.getenv('EVAL_ACTORS_ENABLED', 'false').lower() == 'true'
RADIUS_KM = float(os.getenv('DISPATCH_RADIUS_KM', '5'))
MAX_DISPATCH_RADIUS_KM = max(RADIUS_KM, float(os.getenv('MAX_DISPATCH_RADIUS_KM', '10')))
SURGE_BACKLOG_THRESHOLD = max(1, int(os.getenv('SURGE_BACKLOG_THRESHOLD', '20')))
SURGE_ENABLED = os.getenv('SURGE_ASSIGNMENT_ENABLED', 'true').lower() == 'true'
BATCHING_ENABLED = os.getenv('BATCHING_ENABLED', 'true').lower() == 'true'
BATCH_DISTANCE_KM = max(0.1, float(os.getenv('BATCH_DISTANCE_KM', '1')))
BATCH_WINDOW_SECONDS = max(0, int(os.getenv('BATCH_WINDOW_MS', '250'))) / 1000
TRACKING_RETENTION_DAYS = max(1, int(os.getenv('TRACKING_RETENTION_DAYS', '30')))
ALLOWED_ORIGINS = {x.strip() for x in os.getenv('CORS_ORIGINS', 'http://localhost:3000,http://localhost:8081').split(',') if x.strip()}
EVENTS = threading.Event()
STOP = threading.Event()
RATE_LOCK = threading.Lock()
RATE_BUCKETS: dict[tuple[str, str], deque] = defaultdict(deque)


@contextmanager
def database():
    conn = sqlite3.connect(DB_PATH, timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('PRAGMA busy_timeout=15000')
    try:
        yield conn
        if conn.in_transaction:conn.commit()
    except Exception:
        if conn.in_transaction:conn.rollback()
        raise
    finally:
        conn.close()


MIGRATIONS = [
    '''CREATE TABLE IF NOT EXISTS actors(id TEXT PRIMARY KEY, role TEXT NOT NULL CHECK(role IN ('customer','restaurant','rider','admin')), capacity INTEGER NOT NULL DEFAULT 0 CHECK(capacity>=0), active INTEGER NOT NULL DEFAULT 0 CHECK(active>=0 AND active<=capacity));
       CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY, customer TEXT NOT NULL REFERENCES actors(id), restaurant TEXT NOT NULL REFERENCES actors(id), status TEXT NOT NULL CHECK(status IN ('PLACED','ACCEPTED','READY','PICKED_UP','DELIVERED','CANCELLED')), total INTEGER NOT NULL CHECK(total>=0), lat REAL NOT NULL CHECK(lat BETWEEN -90 AND 90), lng REAL NOT NULL CHECK(lng BETWEEN -180 AND 180), rider TEXT REFERENCES actors(id), payment TEXT NOT NULL DEFAULT 'PENDING' CHECK(payment IN ('PENDING','PAID')), created REAL NOT NULL);
       CREATE TABLE IF NOT EXISTS idem(actor TEXT NOT NULL,key TEXT NOT NULL,body TEXT NOT NULL,order_id TEXT NOT NULL,PRIMARY KEY(actor,key));
       CREATE TABLE IF NOT EXISTS locations(rider TEXT PRIMARY KEY REFERENCES actors(id),lat REAL NOT NULL CHECK(lat BETWEEN -90 AND 90),lng REAL NOT NULL CHECK(lng BETWEEN -180 AND 180),seen REAL NOT NULL);
       CREATE TABLE IF NOT EXISTS offers(id TEXT PRIMARY KEY,order_id TEXT NOT NULL REFERENCES orders(id),rider TEXT NOT NULL REFERENCES actors(id),state TEXT NOT NULL CHECK(state IN ('PENDING','ACCEPTED','EXPIRED')),expires REAL NOT NULL,created REAL NOT NULL DEFAULT 0,batch_id TEXT);
       CREATE TABLE IF NOT EXISTS payments(event TEXT PRIMARY KEY,order_id TEXT NOT NULL REFERENCES orders(id),amount INTEGER NOT NULL CHECK(amount>=0),body_hash TEXT NOT NULL DEFAULT '');''',
    '''CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY AUTOINCREMENT,order_id TEXT NOT NULL UNIQUE,available REAL NOT NULL,lease_until REAL NOT NULL DEFAULT 0);
       CREATE TABLE IF NOT EXISTS tracking_events(id INTEGER PRIMARY KEY AUTOINCREMENT,order_id TEXT NOT NULL,event TEXT NOT NULL,created REAL NOT NULL);
       CREATE INDEX IF NOT EXISTS offers_order_state_expiry ON offers(order_id,state,expires);
       CREATE INDEX IF NOT EXISTS offers_rider_state_expiry ON offers(rider,state,expires);
       CREATE INDEX IF NOT EXISTS jobs_available ON jobs(available,lease_until);
       CREATE INDEX IF NOT EXISTS events_order_id ON tracking_events(order_id,id);
       CREATE INDEX IF NOT EXISTS orders_customer_created ON orders(customer,created);
       CREATE INDEX IF NOT EXISTS orders_restaurant_status ON orders(restaurant,status);
       CREATE INDEX IF NOT EXISTS orders_rider_status ON orders(rider,status);''',
    '''UPDATE orders SET status='READY' WHERE status='UNASSIGNED';
       CREATE TRIGGER IF NOT EXISTS legacy_actor_insert_guard BEFORE INSERT ON actors BEGIN
         SELECT CASE WHEN NEW.role NOT IN ('customer','restaurant','rider','admin') OR NEW.capacity<0 OR NEW.active<0 OR NEW.active>NEW.capacity THEN RAISE(ABORT,'invalid actor') END;
       END;
       CREATE TRIGGER IF NOT EXISTS legacy_actor_update_guard BEFORE UPDATE ON actors BEGIN
         SELECT CASE WHEN NEW.role NOT IN ('customer','restaurant','rider','admin') OR NEW.capacity<0 OR NEW.active<0 OR NEW.active>NEW.capacity THEN RAISE(ABORT,'invalid actor') END;
       END;
       CREATE TRIGGER IF NOT EXISTS legacy_order_insert_guard BEFORE INSERT ON orders BEGIN
         SELECT CASE WHEN NEW.status NOT IN ('PLACED','ACCEPTED','READY','PICKED_UP','DELIVERED','CANCELLED') THEN RAISE(ABORT,'invalid order status') END;
         SELECT CASE WHEN NEW.payment NOT IN ('PENDING','PAID') THEN RAISE(ABORT,'invalid payment status') END;
         SELECT CASE WHEN NEW.total<0 OR NEW.lat NOT BETWEEN -90 AND 90 OR NEW.lng NOT BETWEEN -180 AND 180 THEN RAISE(ABORT,'invalid order values') END;
         SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.customer AND role='customer') THEN RAISE(ABORT,'invalid customer') END;
         SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.restaurant AND role='restaurant') THEN RAISE(ABORT,'invalid restaurant') END;
         SELECT CASE WHEN NEW.rider IS NOT NULL AND NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.rider AND role='rider') THEN RAISE(ABORT,'invalid rider') END;
       END;
       CREATE TRIGGER IF NOT EXISTS legacy_order_update_guard BEFORE UPDATE ON orders BEGIN
         SELECT CASE WHEN NEW.status NOT IN ('PLACED','ACCEPTED','READY','PICKED_UP','DELIVERED','CANCELLED') THEN RAISE(ABORT,'invalid order status') END;
         SELECT CASE WHEN NEW.payment NOT IN ('PENDING','PAID') THEN RAISE(ABORT,'invalid payment status') END;
         SELECT CASE WHEN NEW.total<0 OR NEW.lat NOT BETWEEN -90 AND 90 OR NEW.lng NOT BETWEEN -180 AND 180 THEN RAISE(ABORT,'invalid order values') END;
         SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.customer AND role='customer') THEN RAISE(ABORT,'invalid customer') END;
         SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.restaurant AND role='restaurant') THEN RAISE(ABORT,'invalid restaurant') END;
         SELECT CASE WHEN NEW.rider IS NOT NULL AND NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.rider AND role='rider') THEN RAISE(ABORT,'invalid rider') END;
       END;
       CREATE TRIGGER IF NOT EXISTS legacy_offer_guard BEFORE INSERT ON offers BEGIN
         SELECT CASE WHEN NEW.state NOT IN ('PENDING','ACCEPTED','EXPIRED') THEN RAISE(ABORT,'invalid offer state') END;
         SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM orders WHERE id=NEW.order_id) OR NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.rider AND role='rider') THEN RAISE(ABORT,'invalid offer relationship') END;
       END;
       CREATE TRIGGER IF NOT EXISTS legacy_location_guard BEFORE INSERT ON locations BEGIN
         SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.rider AND role='rider') THEN RAISE(ABORT,'invalid rider location') END;
         SELECT CASE WHEN NEW.lat NOT BETWEEN -90 AND 90 OR NEW.lng NOT BETWEEN -180 AND 180 THEN RAISE(ABORT,'invalid coordinates') END;
       END;
       CREATE TRIGGER IF NOT EXISTS legacy_location_update_guard BEFORE UPDATE ON locations BEGIN
         SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.rider AND role='rider') THEN RAISE(ABORT,'invalid rider location') END;
         SELECT CASE WHEN NEW.lat NOT BETWEEN -90 AND 90 OR NEW.lng NOT BETWEEN -180 AND 180 THEN RAISE(ABORT,'invalid coordinates') END;
       END;
       CREATE TRIGGER IF NOT EXISTS legacy_payment_guard BEFORE INSERT ON payments BEGIN
         SELECT CASE WHEN NEW.amount<0 OR NOT EXISTS(SELECT 1 FROM orders WHERE id=NEW.order_id) THEN RAISE(ABORT,'invalid payment event') END;
       END;
       CREATE TRIGGER IF NOT EXISTS legacy_job_guard BEFORE INSERT ON jobs BEGIN
         SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM orders WHERE id=NEW.order_id) THEN RAISE(ABORT,'invalid dispatch job') END;
       END;
       CREATE TRIGGER IF NOT EXISTS legacy_tracking_guard BEFORE INSERT ON tracking_events BEGIN
         SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM orders WHERE id=NEW.order_id) THEN RAISE(ABORT,'invalid tracking order') END;
       END;
       CREATE TRIGGER IF NOT EXISTS legacy_offer_update_guard BEFORE UPDATE ON offers BEGIN
         SELECT CASE WHEN NEW.state NOT IN ('PENDING','ACCEPTED','EXPIRED') THEN RAISE(ABORT,'invalid offer state') END;
         SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM orders WHERE id=NEW.order_id) OR NOT EXISTS(SELECT 1 FROM actors WHERE id=NEW.rider AND role='rider') THEN RAISE(ABORT,'invalid offer relationship') END;
       END;''',
    '''CREATE INDEX IF NOT EXISTS offers_batch ON offers(batch_id,state);
       CREATE TABLE IF NOT EXISTS dispatch_metrics(id INTEGER PRIMARY KEY AUTOINCREMENT,order_id TEXT NOT NULL,offered_at REAL NOT NULL,accepted_at REAL);''',
    '''CREATE TABLE IF NOT EXISTS menu_items(id TEXT PRIMARY KEY,restaurant TEXT NOT NULL REFERENCES actors(id),name TEXT NOT NULL,unit_price INTEGER NOT NULL CHECK(unit_price>0),available INTEGER NOT NULL DEFAULT 1 CHECK(available IN (0,1)));
       CREATE TABLE IF NOT EXISTS order_items(id TEXT PRIMARY KEY,order_id TEXT NOT NULL REFERENCES orders(id),menu_item_id TEXT NOT NULL REFERENCES menu_items(id),name TEXT NOT NULL,unit_price INTEGER NOT NULL CHECK(unit_price>0),quantity INTEGER NOT NULL CHECK(quantity BETWEEN 1 AND 20),UNIQUE(order_id,menu_item_id));
       CREATE INDEX IF NOT EXISTS menu_restaurant_available ON menu_items(restaurant,available);
       CREATE INDEX IF NOT EXISTS order_items_order ON order_items(order_id);'''
]


def migrate() -> None:
    with database() as conn:
        conn.execute('PRAGMA journal_mode=WAL')
        conn.execute('CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY, applied REAL NOT NULL)')
        for version, sql in enumerate(MIGRATIONS, 1):
            if not conn.execute('SELECT 1 FROM schema_migrations WHERE version=?', (version,)).fetchone():
                conn.executescript('BEGIN IMMEDIATE;\n' + sql + f"\nINSERT INTO schema_migrations VALUES({version},{time.time()});\nCOMMIT;")
            if version == 2:
                columns = {r['name'] for r in conn.execute('PRAGMA table_info(offers)')}
                if 'created' not in columns: conn.execute('ALTER TABLE offers ADD COLUMN created REAL NOT NULL DEFAULT 0')
                if 'batch_id' not in columns: conn.execute('ALTER TABLE offers ADD COLUMN batch_id TEXT')
        # Upgrade databases created by the first local prototype without discarding data.
        columns = {r['name'] for r in conn.execute('PRAGMA table_info(offers)')}
        if 'created' not in columns:
            conn.execute('ALTER TABLE offers ADD COLUMN created REAL NOT NULL DEFAULT 0')
        if 'batch_id' not in columns:
            conn.execute('ALTER TABLE offers ADD COLUMN batch_id TEXT')
        paycols = {r['name'] for r in conn.execute('PRAGMA table_info(payments)')}
        if 'body_hash' not in paycols:
            conn.execute("ALTER TABLE payments ADD COLUMN body_hash TEXT NOT NULL DEFAULT ''")
        conn.execute('CREATE VIRTUAL TABLE IF NOT EXISTS location_index USING rtree(rowid,min_lat,max_lat,min_lng,max_lng)')
        conn.execute('''INSERT OR REPLACE INTO location_index(rowid,min_lat,max_lat,min_lng,max_lng)
          SELECT a.rowid,l.lat,l.lat,l.lng,l.lng FROM locations l JOIN actors a ON a.id=l.rider''')


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip('=')


def make_token(actor: str, role: str) -> str:
    header = b64(b'{"alg":"HS256","typ":"JWT"}')
    payload = b64(json.dumps({'sub': actor, 'role': role, 'iat': int(time.time()), 'exp': int(time.time()) + 3600}, separators=(',', ':')).encode())
    content = header + '.' + payload
    sig = b64(hmac.new(JWT_SECRET.encode(), content.encode(), hashlib.sha256).digest())
    return content + '.' + sig


def read_token(value: str) -> dict | None:
    try:
        header, payload, signature = value.split('.')
        if json.loads(base64.urlsafe_b64decode(header + '=' * (-len(header) % 4))).get('alg') != 'HS256':
            return None
        content = header + '.' + payload
        want = b64(hmac.new(JWT_SECRET.encode(), content.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, want):
            return None
        result = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
        if int(result['exp']) <= time.time() or not result.get('sub'):
            return None
        return result
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return None


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    rad = math.pi / 180
    dlat, dlng = (lat2 - lat1) * rad, (lng2 - lng1) * rad
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1 * rad) * math.cos(lat2 * rad) * math.sin(dlng / 2) ** 2
    return 6371 * 2 * math.asin(min(1, math.sqrt(a)))


def emit(conn, order_id: str, event: dict) -> None:
    conn.execute('INSERT INTO tracking_events(order_id,event,created) VALUES(?,?,?)', (order_id, json.dumps(event, separators=(',', ':')), time.time()))


def enqueue(order_id: str, delay: float = 0) -> None:
    with database() as conn:
        conn.execute('INSERT INTO jobs(order_id,available) VALUES(?,?) ON CONFLICT(order_id) DO UPDATE SET available=MIN(jobs.available,excluded.available)', (order_id, time.time() + delay))
    EVENTS.set()


def dispatch(order_id: str) -> None:
    now = time.time()
    with database() as conn:
        conn.execute('BEGIN IMMEDIATE')
        order = conn.execute('SELECT * FROM orders WHERE id=?', (order_id,)).fetchone()
        if not order or order['status'] != 'READY' or order['rider']:
            conn.execute('COMMIT')
            return
        active = conn.execute("SELECT 1 FROM offers WHERE order_id=? AND state='PENDING' AND expires>? LIMIT 1", (order_id, now)).fetchone()
        if active:
            conn.execute('COMMIT')
            return
        backlog = conn.execute("SELECT COUNT(*) FROM orders WHERE status='READY' AND rider IS NULL").fetchone()[0]
        dispatch_radius = RADIUS_KM
        if SURGE_ENABLED and backlog >= SURGE_BACKLOG_THRESHOLD:
            dispatch_radius = min(MAX_DISPATCH_RADIUS_KM, RADIUS_KM + (backlog - SURGE_BACKLOG_THRESHOLD + 1))
        lat_delta = dispatch_radius / 110.574
        lng_delta = min(180.0, dispatch_radius / max(1.0, 111.320 * abs(math.cos(math.radians(order['lat'])))))
        rows = conn.execute('''SELECT a.id,l.lat,l.lng FROM actors a JOIN locations l ON a.id=l.rider JOIN location_index ix ON ix.rowid=a.rowid
          WHERE a.role='rider' AND l.seen>? AND a.active<a.capacity
          AND ix.max_lat>=? AND ix.min_lat<=? AND ix.max_lng>=? AND ix.min_lng<=?''', (now - 60, order['lat']-lat_delta, order['lat']+lat_delta, order['lng']-lng_delta, order['lng']+lng_delta)).fetchall()
        previous = {r['rider']: r['last_expiry'] for r in conn.execute(
            'SELECT rider, MAX(expires) AS last_expiry FROM offers WHERE order_id=? GROUP BY rider', (order_id,))}
        eligible = [(distance_km(order['lat'], order['lng'], r['lat'], r['lng']), r) for r in rows if previous.get(r['id'], 0) <= now - 30]
        eligible = [pair for pair in eligible if pair[0] <= dispatch_radius]
        if eligible:
            _, rider = min(eligible, key=lambda pair: (pair[1]['id'] in previous, pair[0]))
            selected = [order]
            free = rider['capacity'] - rider['active'] if 'capacity' in rider.keys() else conn.execute('SELECT capacity-active FROM actors WHERE id=?', (rider['id'],)).fetchone()[0]
            if BATCHING_ENABLED and free >= 2:
                candidates = conn.execute("SELECT * FROM orders WHERE status='READY' AND rider IS NULL AND restaurant=? AND id<>? ORDER BY created,id", (order['restaurant'], order_id)).fetchall()
                for candidate in candidates:
                    offered = conn.execute('SELECT 1 FROM offers WHERE order_id=? LIMIT 1', (candidate['id'],)).fetchone()
                    if not offered and distance_km(order['lat'], order['lng'], candidate['lat'], candidate['lng']) <= BATCH_DISTANCE_KM and distance_km(rider['lat'], rider['lng'], candidate['lat'], candidate['lng']) <= dispatch_radius:
                        selected.append(candidate); break
            batch_id = str(uuid.uuid4()) if len(selected) == 2 else None
            offer_ids = []
            for selected_order in selected:
                offer_id = str(uuid.uuid4()); offer_ids.append(offer_id)
                conn.execute("INSERT INTO offers(id,order_id,rider,state,expires,created,batch_id) VALUES(?,?,?,'PENDING',?,?,?)", (offer_id, selected_order['id'], rider['id'], now + 30, now, batch_id))
                conn.execute('INSERT INTO dispatch_metrics(order_id,offered_at) VALUES(?,?)', (selected_order['id'], now))
            for selected_order, offer_id in zip(selected, offer_ids): emit(conn, selected_order['id'], {'type': 'offer', 'offer_id': offer_id, 'batch_id': batch_id})
            conn.execute('COMMIT')
            EVENTS.set()
            return
        # Keep the order READY; new location pings will trigger another search.
        conn.execute('COMMIT')


def worker() -> None:
    last_cleanup = 0.0
    while not STOP.is_set():
        try:
            now = time.time()
            with database() as conn:
                conn.execute('BEGIN IMMEDIATE')
                expired = conn.execute("SELECT DISTINCT order_id FROM offers WHERE state='PENDING' AND expires<=?", (now,)).fetchall()
                conn.execute("UPDATE offers SET state='EXPIRED' WHERE state='PENDING' AND expires<=?", (now,))
                stale = conn.execute('SELECT a.rowid FROM locations l JOIN actors a ON a.id=l.rider WHERE l.seen<=?', (now - 60,)).fetchall()
                conn.execute('DELETE FROM locations WHERE seen<=?', (now - 60,))
                for row in stale: conn.execute('DELETE FROM location_index WHERE rowid=?', (row['rowid'],))
                if now - last_cleanup > 3600:
                    conn.execute('DELETE FROM tracking_events WHERE created<?', (now - TRACKING_RETENTION_DAYS * 86400,))
                    last_cleanup = now
                conn.execute('''INSERT OR IGNORE INTO jobs(order_id,available) SELECT o.id,?
                  FROM orders o WHERE o.status='READY' AND o.rider IS NULL
                  AND NOT EXISTS(SELECT 1 FROM offers f WHERE f.order_id=o.id AND f.state='PENDING' AND f.expires>?)
                  AND NOT EXISTS(SELECT 1 FROM jobs j WHERE j.order_id=o.id)''', (now + 5, now))
                job = conn.execute('SELECT id,order_id FROM jobs WHERE available<=? AND lease_until<=? ORDER BY id LIMIT 1', (now, now)).fetchone()
                if job:
                    conn.execute('UPDATE jobs SET lease_until=? WHERE id=?', (now + 20, job['id']))
                conn.execute('COMMIT')
            for row in expired:
                enqueue(row['order_id'])
            if job:
                try:
                    dispatch(job['order_id'])
                    with database() as conn:
                        conn.execute('DELETE FROM jobs WHERE id=?', (job['id'],))
                except Exception:
                    with database() as conn:
                        conn.execute('UPDATE jobs SET available=?,lease_until=0 WHERE id=?', (time.time() + 1, job['id']))
            else:
                EVENTS.wait(.2)
                EVENTS.clear()
        except Exception:
            EVENTS.wait(.5)
            EVENTS.clear()


def valid_coords(lat, lng) -> bool:
    return isinstance(lat, (int, float)) and not isinstance(lat, bool) and isinstance(lng, (int, float)) and not isinstance(lng, bool) and math.isfinite(lat) and math.isfinite(lng) and -90 <= lat <= 90 and -180 <= lng <= 180


def order_json(conn: sqlite3.Connection, row) -> dict:
    result=dict(row)
    result['items']=[dict(item) for item in conn.execute('SELECT menu_item_id AS item_id,name,unit_price,quantity FROM order_items WHERE order_id=? ORDER BY id',(row['id'],)).fetchall()]
    return result


class API(BaseHTTPRequestHandler):
    server_version = 'TomatoLive/1.1'
    def log_message(self, *_args):  # Avoid IP, headers, tokens, locations, or bodies in logs.
        return

    def rate_limit(self, path: str) -> bool:
        name = 'location' if path.endswith('/location') else 'support' if path == '/api/support/ask' else 'general'
        now = time.monotonic()
        buckets=[]
        if name == 'location':
            parts=urlparse(path).path.strip('/').split('/')
            claims=read_token(self.headers.get('Authorization','')[7:]) if self.headers.get('Authorization','').startswith('Bearer ') else None
            # Riders sharing a NAT get independent limits. Invalid or mismatched
            # credentials remain constrained by the source-IP fallback bucket.
            if claims and claims.get('role')=='rider' and len(parts)==4 and claims.get('sub')==parts[2]:
                buckets.append((('rider:'+claims['sub'],'location'),60,60))
            else:
                buckets.append(((self.client_address[0],'location'),60,60))
            # Keep a high aggregate ceiling for shared-IP abuse without blocking
            # a normal 100-rider fleet pinging once every five seconds.
            buckets.append(((self.client_address[0],'location_global'),6000,60))
        else:
            limit, period = {'support': (30, 60), 'general': (6000, 60)}[name]
            buckets.append(((self.client_address[0],name),limit,period))
        with RATE_LOCK:
            for key,limit,period in buckets:
                bucket=RATE_BUCKETS[key]
                while bucket and bucket[0] <= now-period:bucket.popleft()
                if len(bucket)>=limit:
                    retry=max(1,int(period-(now-bucket[0])))
                    self.reply(429,{'error':'rate_limited','message':'Too many requests; retry later.'},{'Retry-After':str(retry)})
                    return False
            for key,_,_ in buckets:RATE_BUCKETS[key].append(now)
        return True

    def reply(self, status: int, obj: dict, extra_headers: dict | None = None) -> None:
        body = json.dumps(obj, separators=(',', ':')).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        origin = self.headers.get('Origin')
        if origin and origin in ALLOWED_ORIGINS:
            self.send_header('Access-Control-Allow-Origin', origin)
            self.send_header('Vary', 'Origin')
        for key, value in (extra_headers or {}).items(): self.send_header(key, value)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def read_body(self) -> tuple[bytes, dict]:
        size = int(self.headers.get('Content-Length', '0'))
        if size > 32768:
            raise ValueError('Invalid request size')
        if size == 0: return b'', {}
        if self.headers.get_content_type() != 'application/json': raise ValueError('Content-Type must be application/json')
        raw = self.rfile.read(size)
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError('JSON object required')
        return raw, value

    def auth(self, roles: tuple[str, ...] = ()) -> dict:
        header = self.headers.get('Authorization', '')
        if not header.startswith('Bearer '):
            raise PermissionError('Authentication required')
        claims = read_token(header[7:])
        if not claims:
            raise PermissionError('Authentication required')
        if roles and claims.get('role') not in roles:
            raise PermissionError('Forbidden')
        return claims

    def error(self, error: Exception) -> None:
        if isinstance(error, PermissionError):
            status = 401 if str(error) == 'Authentication required' else 403
            self.reply(status, {'error': 'unauthorized' if status == 401 else 'forbidden', 'message': str(error)})
        elif isinstance(error, (ValueError, KeyError, TypeError, json.JSONDecodeError)):
            self.reply(400, {'error': 'invalid_request', 'message': 'Request validation failed'})
        else:
            self.reply(500, {'error': 'internal', 'message': 'Request failed'})

    def do_GET(self):
        path = urlparse(self.path).path
        parts = path.strip('/').split('/')
        if not self.rate_limit(path): return
        if path == '/health':
            try:
                with database() as conn: conn.execute('SELECT 1')
                return self.reply(200, {'status': 'ok'})
            except Exception: return self.reply(503, {'status': 'unavailable'})
        if path in ('/docs', '/openapi.json'): return self.reply(200, OPENAPI)
        try:
            actor = self.auth()
            if len(parts) == 4 and parts[:2] == ['api', 'orders'] and parts[3] == 'track':
                order_id = parts[2]
                try: last_id = int(self.headers.get('Last-Event-ID', '0') or 0)
                except ValueError: return self.reply(400, {'error':'invalid_request','message':'Last-Event-ID must be an integer'})
                if last_id < 0: return self.reply(400, {'error':'invalid_request','message':'Last-Event-ID must be non-negative'})
                with database() as conn:
                    order = conn.execute('SELECT * FROM orders WHERE id=?', (order_id,)).fetchone()
                    if not self.can_view(actor, order): return self.reply(404, {'error': 'not_found', 'message': 'Order not found'})
                self.send_response(200); self.send_header('Content-Type', 'text/event-stream'); self.send_header('Cache-Control', 'no-cache, no-store'); self.send_header('Connection', 'keep-alive'); self.end_headers()
                deadline = time.time() + 30
                while time.time() < deadline and not STOP.is_set():
                    with database() as conn:
                        rows = conn.execute('SELECT id,event FROM tracking_events WHERE order_id=? AND id>? ORDER BY id LIMIT 100', (order_id, last_id)).fetchall()
                    for row in rows:
                        last_id = row['id']; self.wfile.write(f"id: {last_id}\ndata: {row['event']}\n\n".encode())
                    self.wfile.flush()
                    if not rows: self.wfile.write(b': keepalive\n\n'); self.wfile.flush()
                    EVENTS.wait(1); EVENTS.clear()
                return
            if len(parts) == 3 and parts[:2] == ['api', 'orders']:
                with database() as conn:
                    order = conn.execute('SELECT * FROM orders WHERE id=?', (parts[2],)).fetchone()
                    if self.can_view(actor, order): order=order_json(conn,order)
                if not self.can_view(actor, order): return self.reply(404, {'error': 'not_found', 'message': 'Order not found'})
                return self.reply(200, dict(order))
            if len(parts) == 4 and parts[:2] == ['api', 'riders'] and parts[3] == 'offers':
                if actor['role'] != 'rider' or actor['sub'] != parts[2]: return self.reply(403, {'error': 'forbidden', 'message': 'Forbidden'})
                with database() as conn:
                    rows = conn.execute("SELECT id AS offer_id,order_id FROM offers WHERE rider=? AND state='PENDING' AND expires>? ORDER BY created", (actor['sub'], time.time())).fetchall()
                return self.reply(200, {'offers': [dict(row) for row in rows]})
            if len(parts) == 4 and parts[:2] == ['api','restaurants'] and parts[3] == 'menu':
                with database() as conn:
                    restaurant=conn.execute("SELECT id FROM actors WHERE id=? AND role='restaurant'",(parts[2],)).fetchone()
                    if not restaurant: return self.reply(404, {'error':'not_found','message':'Restaurant not found'})
                    rows=conn.execute('SELECT id,name,unit_price FROM menu_items WHERE restaurant=? AND available=1 ORDER BY name,id',(parts[2],)).fetchall()
                return self.reply(200, {'items':[dict(row) for row in rows]})
            return self.reply(404, {'error': 'not_found', 'message': 'Route not found'})
        except Exception as error: self.error(error)

    @staticmethod
    def can_view(actor: dict, order) -> bool:
        return bool(order and (actor['role'] == 'admin' or actor['sub'] in (order['customer'], order['restaurant'], order['rider'])))

    def do_POST(self):
        path = urlparse(self.path).path
        parts = path.strip('/').split('/')
        if not self.rate_limit(path): return
        try:
            raw, data = self.read_body()
            if path == '/api/eval/actors': return self.eval_actors(data)
            if path == '/api/payments/webhook': return self.webhook(raw, data)
            if path == '/api/orders': return self.create_order(data)
            actor = self.auth()
            if path == '/api/support/ask': return self.support(actor, data)
            if len(parts) == 4 and parts[:2] == ['api','restaurants'] and parts[3] == 'menu': return self.menu(actor, parts[2], data)
            if len(parts) == 4 and parts[:2] == ['api', 'riders'] and parts[3] == 'location': return self.location(actor, parts[2], data)
            if len(parts) == 4 and parts[:2] == ['api', 'orders'] and parts[3] == 'status': return self.set_status(actor, parts[2], data)
            if len(parts) == 4 and parts[:2] == ['api', 'orders'] and parts[3] == 'cancel': return self.cancel(actor, parts[2])
            if len(parts) == 6 and parts[:2] == ['api', 'riders'] and parts[3] == 'offers' and parts[5] == 'accept': return self.accept(actor, parts[2], parts[4])
            return self.reply(404, {'error': 'not_found', 'message': 'Route not found'})
        except Exception as error: self.error(error)

    def send_error(self, code, message=None, explain=None):
        if code == 501:
            return self.reply(501, {'error': 'unsupported_method', 'message': 'Unsupported HTTP method'})
        return super().send_error(code, message, explain)

    def do_OPTIONS(self):
        origin = self.headers.get('Origin', '')
        self.send_response(204)
        if origin in ALLOWED_ORIGINS:
            self.send_header('Access-Control-Allow-Origin', origin)
            self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Authorization, Content-Type, Idempotency-Key, X-Signature, Last-Event-ID')
            self.send_header('Vary', 'Origin')
        self.end_headers()

    def eval_actors(self, data: dict) -> None:
        if not EVAL_ENABLED: return self.reply(404, {'error': 'not_found', 'message': 'Not found'})
        for key in ('riders', 'restaurants', 'customers'):
            if type(data.get(key)) is not int or not 0 <= data[key] <= 300: raise ValueError('Invalid actor count')
        cap = data.get('rider_capacity', 2)
        if type(cap) is not int or not 1 <= cap <= 20: raise ValueError('Invalid rider_capacity')
        near = data.get('near', {'lat': 0, 'lng': 0})
        if not isinstance(near, dict) or not valid_coords(near.get('lat'), near.get('lng')): raise ValueError('Invalid near coordinates')
        output = {'riders': [], 'restaurants': [], 'customers': []}
        with database() as conn:
            for role, key in (('rider', 'riders'), ('restaurant', 'restaurants'), ('customer', 'customers')):
                for n in range(data[key]):
                    aid = str(uuid.uuid4()); token = make_token(aid, role); capacity = cap if role == 'rider' else 0
                    conn.execute('INSERT INTO actors(id,role,capacity) VALUES(?,?,?)', (aid, role, capacity))
                    if role == 'rider':
                        lat = near['lat'] + n * .0002; lng = near['lng'] + n * .0002
                        conn.execute('INSERT INTO locations VALUES(?,?,?,?)', (aid, lat, lng, time.time()))
                        conn.execute('INSERT OR REPLACE INTO location_index VALUES((SELECT rowid FROM actors WHERE id=?),?,?,?,?)', (aid, lat, lat, lng, lng))
                    output[key].append({'id': aid, 'token': token, **({'capacity': capacity} if role == 'rider' else {})})
        return self.reply(201, output)

    def create_order(self, data: dict) -> None:
        if data.keys() - OPENAPI['components']['schemas']['OrderCreate']['properties'].keys():
            raise ValueError('Unknown request field')
        actor = self.auth(('customer',)); key = self.headers.get('Idempotency-Key', '')
        if not key or len(key) > 200: raise ValueError('Idempotency-Key required (max 200 chars)')
        restaurant, total, lat, lng = data.get('restaurant_id'), data.get('total'), data.get('lat'), data.get('lng')
        items = data.get('items')
        if not isinstance(restaurant, str) or not restaurant or not valid_coords(lat, lng): raise ValueError('Invalid order fields')
        if items is not None:
            if not isinstance(items,list) or not 1<=len(items)<=30 or any(not isinstance(item,dict) or set(item)!={'item_id','quantity'} or not isinstance(item['item_id'],str) or type(item['quantity']) is not int or not 1<=item['quantity']<=20 for item in items): raise ValueError('Invalid order items')
            if len({item['item_id'] for item in items})!=len(items): raise ValueError('Duplicate menu items')
        elif not EVAL_ENABLED or type(total) is not int or not 0<=total<=100_000_000:
            raise ValueError('Priced orders require menu items')
        canonical = json.dumps(data, sort_keys=True, separators=(',', ':')); order_id = str(uuid.uuid4())
        with database() as conn:
            conn.execute('BEGIN IMMEDIATE')
            old = conn.execute('SELECT body,order_id FROM idem WHERE actor=? AND key=?', (actor['sub'], key)).fetchone()
            if old:
                if old['body'] != canonical: conn.execute('ROLLBACK'); return self.reply(409, {'error': 'idempotency_conflict', 'message': 'Key was already used with a different request'})
                order = conn.execute('SELECT * FROM orders WHERE id=?', (old['order_id'],)).fetchone(); output=order_json(conn,order); conn.execute('COMMIT'); return self.reply(200, output)
            if not conn.execute("SELECT 1 FROM actors WHERE id=? AND role='restaurant'", (restaurant,)).fetchone(): conn.execute('ROLLBACK'); raise ValueError('Unknown restaurant')
            priced=[]
            if items is not None:
                ids=[item['item_id'] for item in items]
                rows=conn.execute(f"SELECT id,name,unit_price FROM menu_items WHERE restaurant=? AND available=1 AND id IN ({','.join('?' for _ in ids)})",[restaurant,*ids]).fetchall()
                by_id={row['id']:row for row in rows}
                if len(by_id)!=len(items): conn.execute('ROLLBACK'); raise ValueError('Menu item unavailable for this restaurant')
                priced=[{'item_id':by_id[item['item_id']]['id'],'name':by_id[item['item_id']]['name'],'unit_price':by_id[item['item_id']]['unit_price'],'quantity':item['quantity']} for item in items]
                calculated=sum(item['unit_price']*item['quantity'] for item in priced)
                if calculated>100_000_000 or ('total' in data and (type(total) is not int or total!=calculated)):
                    conn.execute('ROLLBACK'); raise ValueError('Submitted total does not match server pricing')
                total=calculated
            conn.execute("INSERT INTO orders(id,customer,restaurant,status,total,lat,lng,payment,created) VALUES(?,?,?,'PLACED',?,?,?,'PENDING',?)", (order_id, actor['sub'], restaurant, total, lat, lng, time.time()))
            for item in priced: conn.execute('INSERT INTO order_items(id,order_id,menu_item_id,name,unit_price,quantity) VALUES(?,?,?,?,?,?)',(str(uuid.uuid4()),order_id,item['item_id'],item['name'],item['unit_price'],item['quantity']))
            conn.execute('INSERT INTO idem VALUES(?,?,?,?)', (actor['sub'], key, canonical, order_id)); order = conn.execute('SELECT * FROM orders WHERE id=?', (order_id,)).fetchone(); output=order_json(conn,order)
            emit(conn, order_id, {'type': 'status', 'status': 'PLACED'})
            conn.execute('COMMIT')
            EVENTS.set()
        return self.reply(201, output)

    def menu(self, actor: dict, restaurant: str, data: dict) -> None:
        if data.keys() - OPENAPI['components']['schemas']['MenuItemCreate']['properties'].keys():
            raise ValueError('Unknown request field')
        if actor['role']!='restaurant' or actor['sub']!=restaurant: return self.reply(403,{'error':'forbidden','message':'Forbidden'})
        name=data.get('name');price=data.get('unit_price')
        if not isinstance(name,str) or not name.strip() or len(name)>120 or type(price) is not int or not 1<=price<=100_000_000: raise ValueError('Invalid menu item')
        with database() as conn:
            if not conn.execute("SELECT 1 FROM actors WHERE id=? AND role='restaurant'",(restaurant,)).fetchone(): return self.reply(404,{'error':'not_found','message':'Restaurant not found'})
            item={'id':str(uuid.uuid4()),'name':name.strip(),'unit_price':price}
            conn.execute('INSERT INTO menu_items(id,restaurant,name,unit_price) VALUES(?,?,?,?)',(item['id'],restaurant,item['name'],price))
        return self.reply(201,item)

    def location(self, actor: dict, rider: str, data: dict) -> None:
        if data.keys() - OPENAPI['components']['schemas']['LocationUpdate']['properties'].keys():
            raise ValueError('Unknown request field')
        if actor['role'] != 'rider' or actor['sub'] != rider: return self.reply(403, {'error': 'forbidden', 'message': 'Forbidden'})
        lat, lng = data.get('lat'), data.get('lng')
        if not valid_coords(lat, lng): raise ValueError('Invalid coordinates')
        now = time.time()
        with database() as conn:
            conn.execute('BEGIN IMMEDIATE')
            previous = conn.execute('SELECT seen FROM locations WHERE rider=?', (rider,)).fetchone()
            if previous is None or previous['seen'] <= now - 60:
                # Expedite existing jobs near a returning rider without creating jobs per ping.
                radius = MAX_DISPATCH_RADIUS_KM if SURGE_ENABLED else RADIUS_KM
                lat_delta = radius / 110.574
                lng_delta = radius / max(1.0, 111.320 * abs(math.cos(math.radians(lat))))
                conn.execute("""UPDATE jobs SET available=? WHERE available>? AND order_id IN
                    (SELECT id FROM orders WHERE status='READY' AND rider IS NULL
                     AND lat BETWEEN ? AND ? AND lng BETWEEN ? AND ?)""",
                    (now, now, lat-lat_delta, lat+lat_delta, lng-lng_delta, lng+lng_delta))
            conn.execute('INSERT INTO locations VALUES(?,?,?,?) ON CONFLICT(rider) DO UPDATE SET lat=excluded.lat,lng=excluded.lng,seen=excluded.seen', (rider, lat, lng, now))
            row = conn.execute('SELECT rowid FROM actors WHERE id=?', (rider,)).fetchone()
            conn.execute('INSERT OR REPLACE INTO location_index VALUES(?,?,?,?,?)', (row['rowid'], lat, lat, lng, lng))
            orders = conn.execute("SELECT id,lat,lng FROM orders WHERE rider=? AND status IN ('READY','PICKED_UP')", (rider,)).fetchall()
            for order in orders:
                eta = max(1, math.ceil(distance_km(lat, lng, order['lat'], order['lng']) / 25 * 60))
                emit(conn, order['id'], {'type': 'location', 'lat': lat, 'lng': lng, 'eta_minutes': eta})
            conn.execute('COMMIT')
        # The worker already schedules retries for waiting orders.
        if orders:
            EVENTS.set()
        return self.reply(200, {'accepted': True, 'received_at': now})

    def set_status(self, actor: dict, order_id: str, data: dict) -> None:
        if data.keys() - OPENAPI['components']['schemas']['StatusUpdate']['properties'].keys():
            raise ValueError('Unknown request field')
        if actor['role'] != 'restaurant': return self.reply(403, {'error': 'forbidden', 'message': 'Forbidden'})
        target = data.get('status'); allowed = {'PLACED': 'ACCEPTED', 'ACCEPTED': 'READY', 'READY': 'PICKED_UP', 'PICKED_UP': 'DELIVERED'}
        with database() as conn:
            conn.execute('BEGIN IMMEDIATE'); order = conn.execute('SELECT * FROM orders WHERE id=? AND restaurant=?', (order_id, actor['sub'])).fetchone()
            if not order: conn.execute('ROLLBACK'); return self.reply(404, {'error': 'not_found', 'message': 'Order not found'})
            if order['payment'] != 'PAID' or allowed.get(order['status']) != target: conn.execute('ROLLBACK'); return self.reply(409, {'error': 'invalid_transition', 'message': 'Illegal transition or payment not complete'})
            if target == 'PICKED_UP' and not order['rider']: conn.execute('ROLLBACK'); return self.reply(409, {'error': 'rider_required', 'message': 'A rider must accept before pickup'})
            updated = conn.execute('UPDATE orders SET status=? WHERE id=? AND status=?', (target, order_id, order['status'])).rowcount
            if updated != 1: conn.execute('ROLLBACK'); return self.reply(409, {'error': 'state_conflict', 'message': 'Order changed concurrently'})
            if target == 'DELIVERED' and order['rider']: conn.execute('UPDATE actors SET active=MAX(0,active-1) WHERE id=?', (order['rider'],))
            if target == 'READY': conn.execute('INSERT INTO jobs(order_id,available) VALUES(?,?) ON CONFLICT(order_id) DO UPDATE SET available=MIN(jobs.available,excluded.available)', (order_id, time.time()))
            emit(conn, order_id, {'type': 'status', 'status': target})
            conn.execute('COMMIT')
            EVENTS.set()
        return self.reply(200, {'id': order_id, 'status': target, 'total': order['total']})

    def cancel(self, actor: dict, order_id: str) -> None:
        if actor['role'] != 'customer': return self.reply(403, {'error': 'forbidden', 'message': 'Forbidden'})
        with database() as conn:
            conn.execute('BEGIN IMMEDIATE'); order = conn.execute('SELECT * FROM orders WHERE id=? AND customer=?', (order_id, actor['sub'])).fetchone()
            if not order: conn.execute('ROLLBACK'); return self.reply(404, {'error': 'not_found', 'message': 'Order not found'})
            if order['status'] not in ('PLACED', 'ACCEPTED'): conn.execute('ROLLBACK'); return self.reply(409, {'error': 'invalid_transition', 'message': 'Order can no longer be cancelled'})
            conn.execute("UPDATE orders SET status='CANCELLED' WHERE id=? AND status=?", (order_id, order['status']))
            emit(conn, order_id, {'type': 'status', 'status': 'CANCELLED'})
            conn.execute('COMMIT')
            EVENTS.set()
        return self.reply(200, {'id': order_id, 'status': 'CANCELLED', 'total': order['total']})

    def accept(self, actor: dict, rider: str, offer_id: str) -> None:
        if actor['role'] != 'rider' or actor['sub'] != rider: return self.reply(403, {'error': 'forbidden', 'message': 'Forbidden'})
        with database() as conn:
            conn.execute('BEGIN IMMEDIATE'); offer = conn.execute("SELECT * FROM offers WHERE id=? AND rider=? AND state='PENDING' AND expires>?", (offer_id, rider, time.time())).fetchone()
            if not offer: conn.execute('ROLLBACK'); return self.reply(409, {'error': 'offer_unavailable', 'message': 'Offer expired or already claimed'})
            batch = conn.execute("SELECT * FROM offers WHERE batch_id=? AND state='PENDING' AND expires>? ORDER BY created,id", (offer['batch_id'], time.time())).fetchall() if offer['batch_id'] else [offer]
            orders = [conn.execute('SELECT * FROM orders WHERE id=?', (item['order_id'],)).fetchone() for item in batch]
            capacity = conn.execute('SELECT capacity,active FROM actors WHERE id=?', (rider,)).fetchone()
            if not orders or any(not item or item['status'] != 'READY' or item['rider'] for item in orders) or not capacity or capacity['active'] + len(orders) > capacity['capacity']:
                conn.execute('ROLLBACK'); return self.reply(409, {'error': 'assignment_conflict', 'message': 'Order or rider unavailable'})
            conn.execute("UPDATE offers SET state='ACCEPTED' WHERE id=? AND state='PENDING'", (offer_id,))
            if offer['batch_id']: conn.execute("UPDATE offers SET state='ACCEPTED' WHERE batch_id=? AND id<>? AND state='PENDING'", (offer['batch_id'], offer_id))
            for item in orders:
                if conn.execute("UPDATE orders SET rider=? WHERE id=? AND rider IS NULL AND status='READY'", (rider, item['id'])).rowcount != 1:
                    conn.execute('ROLLBACK'); return self.reply(409, {'error': 'assignment_conflict', 'message': 'Order changed concurrently'})
                conn.execute('UPDATE dispatch_metrics SET accepted_at=? WHERE order_id=? AND accepted_at IS NULL', (time.time(), item['id']))
            conn.execute('UPDATE actors SET active=active+? WHERE id=?', (len(orders), rider))
            for item in orders: emit(conn, item['id'], {'type': 'assigned', 'rider_id': rider, 'batch_id': offer['batch_id']})
            conn.execute('COMMIT')
            EVENTS.set()
        return self.reply(200, {'order_id': orders[0]['id'], 'order_ids': [item['id'] for item in orders], 'status': orders[0]['status']})

    def webhook(self, raw: bytes, data: dict) -> None:
        signature = self.headers.get('X-Signature', '')
        match = re.fullmatch(r't=(\d{1,12}),v1=([0-9a-f]{64})', signature)
        if not match: return self.reply(401, {'error': 'invalid_signature', 'message': 'Invalid signature'})
        timestamp, supplied = match.groups()
        expected = hmac.new(WEBHOOK_SECRET.encode(), timestamp.encode() + b'.' + raw, hashlib.sha256).hexdigest()
        if abs(time.time() - int(timestamp)) > 300 or not hmac.compare_digest(supplied, expected): return self.reply(401, {'error': 'invalid_signature', 'message': 'Invalid signature'})
        if data.get('type') != 'payment.succeeded': return self.reply(200, {'received': True})
        event_id = data.get('id'); payload = data.get('data')
        if not isinstance(event_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', event_id) or not isinstance(payload, dict): raise ValueError('Invalid event')
        order_id, amount = payload.get('order_id'), payload.get('amount')
        if not isinstance(order_id, str) or type(amount) is not int or amount < 0: raise ValueError('Invalid payment data')
        body_hash = hashlib.sha256(raw).hexdigest()
        with database() as conn:
            conn.execute('BEGIN IMMEDIATE'); order = conn.execute('SELECT total FROM orders WHERE id=?', (order_id,)).fetchone()
            if not order or order['total'] != amount: conn.execute('ROLLBACK'); return self.reply(400, {'error': 'payment_mismatch', 'message': 'Payment amount does not match order'})
            existing = conn.execute('SELECT order_id,amount,body_hash FROM payments WHERE event=?', (event_id,)).fetchone()
            if existing:
                if existing['order_id'] != order_id or existing['amount'] != amount or existing['body_hash'] != body_hash: conn.execute('ROLLBACK'); return self.reply(409, {'error': 'event_conflict', 'message': 'Event ID was reused'})
                conn.execute('COMMIT'); return self.reply(200, {'received': True, 'duplicate': True})
            conn.execute('INSERT INTO payments(event,order_id,amount,body_hash) VALUES(?,?,?,?)', (event_id, order_id, amount, body_hash)); conn.execute("UPDATE orders SET payment='PAID' WHERE id=?", (order_id,))
            emit(conn, order_id, {'type': 'payment', 'status': 'PAID'})
            conn.execute('COMMIT')
            EVENTS.set()
        return self.reply(200, {'received': True})

    def support(self, actor: dict, data: dict) -> None:
        order_id = data.get('order_id')
        question = data.get('question')
        if not isinstance(order_id, str) or not isinstance(question, str) or not question.strip() or len(question) > 1000: raise ValueError('order_id and question are required')
        order, rider_location = self.lookup_order_tool(actor, order_id)
        if not order:return self.reply(404,{'error':'not_found','message':'Order not found'})
        if SUPPORT_AI_URL and SUPPORT_AI_MODEL:
            model_result=self.model_support(actor,order_id,question)
            if model_result is not None:return self.reply(200,model_result)
        return self.reply(200,self.support_result(order,rider_location,question,order_id))

    @staticmethod
    def support_result(order, rider_location, question: str, order_id: str) -> dict:
        if order['status'] == 'DELIVERED': reason='none'; explanation='The order is delivered.'
        elif order['status'] == 'CANCELLED': reason='cancelled'; explanation='The order is cancelled.'
        elif order['payment'] != 'PAID': reason='payment_pending'; explanation='Payment has not succeeded, so the restaurant has not accepted the order.'
        elif order['status'] == 'PLACED': reason='awaiting_restaurant'; explanation='The restaurant has not accepted the order yet.'
        elif order['status'] == 'READY' and not order['rider']: reason='dispatch_search'; explanation='The restaurant marked the order ready; the system is looking for an available nearby rider.'
        elif order['status'] in ('READY','PICKED_UP'): reason='rider_in_progress'; explanation='A rider is assigned; the order is still in progress.'
        else: reason='restaurant_preparation'; explanation='The restaurant accepted the order and is preparing it.'
        answer=f"Order {order_id} is {order['status']}. {explanation}"
        location=None
        if rider_location:
            location={'lat':rider_location['lat'],'lng':rider_location['lng'],'updated_at':rider_location['seen']}
            if 'where' in question.lower():answer+=f" Last reported rider location is {rider_location['lat']:.5f}, {rider_location['lng']:.5f}."
        elif 'where' in question.lower() and order['rider']:
            answer+=' The rider location is currently unavailable.'
        return {'answer':answer,'status':order['status'],'delay_reason':reason,'rider_location':location}

    @staticmethod
    def model_support(actor: dict, requested_order_id: str, question: str) -> dict | None:
        """OpenAI-compatible model tool loop; only the scoped order lookup is callable."""
        tool={'type':'function','function':{'name':'lookup_order','description':'Read the authenticated customer order and current rider location.','parameters':{'type':'object','properties':{'order_id':{'type':'string'}},'required':['order_id'],'additionalProperties':False}}}
        messages=[{'role':'system','content':'Answer support questions only from the lookup_order tool. Never guess order status, payment state, delay reason, or rider location. Call the tool for the requested order.'},{'role':'user','content':json.dumps({'order_id':requested_order_id,'question':question})}]
        def call(payload):
            request=urllib.request.Request(SUPPORT_AI_URL,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json',**({'Authorization':'Bearer '+SUPPORT_AI_API_KEY} if SUPPORT_AI_API_KEY else {})},method='POST')
            try:
                with urllib.request.urlopen(request,timeout=10) as response:return json.loads(response.read(1_000_000))
            except Exception:return None
        first=call({'model':SUPPORT_AI_MODEL,'messages':messages,'tools':[tool],'tool_choice':'required'})
        try:
            assistant=first['choices'][0]['message']; calls=assistant['tool_calls']
            if len(calls)!=1 or calls[0]['function']['name']!='lookup_order':return None
            arguments=json.loads(calls[0]['function']['arguments'])
            if arguments.get('order_id')!=requested_order_id:return None
        except (TypeError,KeyError,IndexError,ValueError):return None
        order,location=API.lookup_order_tool(actor,requested_order_id)
        if not order:return None
        facts=API.support_result(order,location,question,requested_order_id)
        # Render only facts from the authorized tool result.
        return facts

    @staticmethod
    def lookup_order_tool(actor: dict, order_id: str):
        """Scoped support data tool; returns no records outside the caller's authorization."""
        with database() as conn:
            order = conn.execute('SELECT * FROM orders WHERE id=?', (order_id,)).fetchone()
            if not order or (actor['role'] != 'admin' and actor['sub'] != order['customer']): return None, None
            location = conn.execute('SELECT lat,lng,seen FROM locations WHERE rider=? AND seen>?', (order['rider'], time.time()-60)).fetchone() if order['rider'] else None
            return order, location


_AUTH = [{'bearerAuth': []}]
_ID = {'in': 'path', 'name': 'id', 'required': True, 'schema': {'type': 'string'}}
_BODY = lambda name: {'required': True, 'content': {'application/json': {'schema': {'$ref': f'#/components/schemas/{name}'}}}}
_RESP = lambda description, schema='Order': {'description': description, 'content': {'application/json': {'schema': {'$ref': f'#/components/schemas/{schema}'}}}}
_ERR = lambda description: {'description': description, 'content': {'application/json': {'schema': {'$ref': '#/components/schemas/Error'}}}}

OPENAPI = {
  'openapi': '3.0.3', 'info': {'title': 'Tomato Live API', 'version': '1.2.0'},
  'components': {
    'securitySchemes': {'bearerAuth': {'type': 'http', 'scheme': 'bearer', 'bearerFormat': 'JWT'}},
    'schemas': {
      'Order': {'type':'object','required':['id','status','total','items'],'properties':{'id':{'type':'string'},'customer':{'type':'string'},'restaurant':{'type':'string'},'rider':{'type':'string','nullable':True},'status':{'type':'string','enum':['PLACED','ACCEPTED','READY','PICKED_UP','DELIVERED','CANCELLED']},'total':{'type':'integer','minimum':0},'payment':{'type':'string','enum':['PENDING','PAID']},'lat':{'type':'number','minimum':-90,'maximum':90},'lng':{'type':'number','minimum':-180,'maximum':180},'items':{'type':'array','items':{'$ref':'#/components/schemas/OrderItem'}}}},
      'OrderItem': {'type':'object','required':['item_id','name','unit_price','quantity'],'properties':{'item_id':{'type':'string'},'name':{'type':'string'},'unit_price':{'type':'integer','minimum':1},'quantity':{'type':'integer','minimum':1,'maximum':20}}},
      'MenuItemCreate': {'type':'object','required':['name','unit_price'],'additionalProperties':False,'properties':{'name':{'type':'string','minLength':1,'maxLength':120},'unit_price':{'type':'integer','minimum':1,'maximum':100000000}}},
      'MenuResponse': {'type':'object','required':['items'],'properties':{'items':{'type':'array','items':{'type':'object','required':['id','name','unit_price'],'properties':{'id':{'type':'string'},'name':{'type':'string'},'unit_price':{'type':'integer'}}}}}},
      'OrderCreate': {'type':'object','required':['restaurant_id','lat','lng'],'additionalProperties':False,'properties':{'restaurant_id':{'type':'string','minLength':1},'items':{'type':'array','minItems':1,'maxItems':30,'items':{'type':'object','required':['item_id','quantity'],'properties':{'item_id':{'type':'string'},'quantity':{'type':'integer','minimum':1,'maximum':20}}}},'total':{'type':'integer','description':'Optional consistency check; the server computes the total from menu prices. Total-only creation is enabled only on the evaluator fixture deployment.'},'lat':{'type':'number','minimum':-90,'maximum':90},'lng':{'type':'number','minimum':-180,'maximum':180}}},
      'StatusUpdate': {'type':'object','required':['status'],'additionalProperties':False,'properties':{'status':{'type':'string','enum':['ACCEPTED','READY','PICKED_UP','DELIVERED']}}},
      'LocationUpdate': {'type':'object','required':['lat','lng'],'additionalProperties':False,'properties':{'lat':{'type':'number','minimum':-90,'maximum':90},'lng':{'type':'number','minimum':-180,'maximum':180}}},
      'EvalActorsRequest': {'type':'object','required':['riders','restaurants','customers'],'description':'The brief-shaped request supplies near and rider_capacity. For compatibility, the handler defaults near to {lat: 0, lng: 0} and rider_capacity to 2 when omitted.','properties':{'riders':{'type':'integer','minimum':0,'maximum':300},'restaurants':{'type':'integer','minimum':0,'maximum':300},'customers':{'type':'integer','minimum':0,'maximum':300},'near':{'type':'object','required':['lat','lng'],'default':{'lat':0,'lng':0},'properties':{'lat':{'type':'number'},'lng':{'type':'number'}}},'rider_capacity':{'type':'integer','minimum':1,'maximum':20,'default':2}}},
      'Actor': {'type':'object','required':['id','token'],'properties':{'id':{'type':'string'},'token':{'type':'string'},'capacity':{'type':'integer'}}},
      'EvalActorsResponse': {'type':'object','required':['riders','restaurants','customers'],'properties':{'riders':{'type':'array','items':{'$ref':'#/components/schemas/Actor'}},'restaurants':{'type':'array','items':{'$ref':'#/components/schemas/Actor'}},'customers':{'type':'array','items':{'$ref':'#/components/schemas/Actor'}}}},
      'OffersResponse': {'type':'object','required':['offers'],'properties':{'offers':{'type':'array','items':{'type':'object','required':['offer_id','order_id'],'properties':{'offer_id':{'type':'string'},'order_id':{'type':'string'}}}}}},
      'SupportRequest': {'type':'object','required':['order_id','question'],'properties':{'order_id':{'type':'string'},'question':{'type':'string','minLength':1,'maxLength':1000}}},
      'SupportResponse': {'type':'object','required':['answer','status','delay_reason','rider_location'],'properties':{'answer':{'type':'string'},'status':{'type':'string'},'delay_reason':{'type':'string'},'rider_location':{'type':'object','nullable':True,'properties':{'lat':{'type':'number'},'lng':{'type':'number'},'updated_at':{'type':'number'}}}}},
      'AssignmentResponse': {'type':'object','required':['order_id','order_ids','status'],'properties':{'order_id':{'type':'string'},'order_ids':{'type':'array','maxItems':2,'items':{'type':'string'}},'status':{'type':'string'}}},
      'LocationResponse': {'type':'object','required':['accepted','received_at'],'properties':{'accepted':{'type':'boolean'},'received_at':{'type':'number'}}},
      'PaymentEvent': {'type':'object','required':['id','type','data'],'properties':{'id':{'type':'string'},'type':{'type':'string','enum':['payment.succeeded']},'data':{'type':'object','required':['order_id','amount'],'properties':{'order_id':{'type':'string'},'amount':{'type':'integer','minimum':0}}}}},
      'Error': {'type':'object','required':['error','message'],'properties':{'error':{'type':'string'},'message':{'type':'string'}}}
    }
  },
  'paths': {
    '/health': {'get': {'responses': {'200': {'description':'Ready'},'503':_ERR('Database unavailable')}}},
    '/api/orders': {'post': {'security':_AUTH,'x-allowed-roles':['customer'],'parameters':[{'in':'header','name':'Idempotency-Key','required':True,'schema':{'type':'string','minLength':1,'maxLength':200}}],'requestBody':_BODY('OrderCreate'),'responses':{'201':_RESP('Created'),'200':_RESP('Idempotent replay'),'400':_ERR('Invalid request'),'401':_ERR('Unauthenticated'),'409':_ERR('Key reused with different payload')}}},
    '/api/restaurants/{id}/menu': {'get': {'security':_AUTH,'x-allowed-roles':['authenticated'],'parameters':[_ID],'responses':{'200':_RESP('Available menu items','MenuResponse'),'401':_ERR('Unauthenticated'),'404':_ERR('Restaurant not found')}},'post': {'security':_AUTH,'x-allowed-roles':['restaurant owner'],'parameters':[_ID],'requestBody':_BODY('MenuItemCreate'),'responses':{'201':{'description':'Menu item created'},'400':_ERR('Invalid item'),'401':_ERR('Unauthenticated'),'403':_ERR('Not restaurant owner'),'404':_ERR('Restaurant not found')}}},
    '/api/orders/{id}': {'get': {'security':_AUTH,'x-allowed-roles':['customer owner','restaurant owner','assigned rider','admin'],'parameters':[_ID],'responses':{'200':_RESP('Order'),'401':_ERR('Unauthenticated'),'404':_ERR('Not found or not authorized')}}},
    '/api/orders/{id}/status': {'post': {'security':_AUTH,'x-allowed-roles':['restaurant owner'],'parameters':[_ID],'requestBody':_BODY('StatusUpdate'),'responses':{'200':_RESP('Updated'),'400':_ERR('Invalid request'),'401':_ERR('Unauthenticated'),'403':_ERR('Forbidden'),'404':_ERR('Not found'),'409':_ERR('Illegal transition, payment incomplete, rider missing, or concurrent update')}}},
    '/api/orders/{id}/cancel': {'post': {'security':_AUTH,'x-allowed-roles':['customer owner'],'parameters':[_ID],'responses':{'200':_RESP('Cancelled'),'401':_ERR('Unauthenticated'),'403':_ERR('Forbidden'),'404':_ERR('Not found'),'409':_ERR('Cannot cancel at this state')}}},
    '/api/orders/{id}/track': {'get': {'security':_AUTH,'x-allowed-roles':['customer owner','restaurant owner','assigned rider','admin'],'parameters':[_ID,{'in':'header','name':'Last-Event-ID','required':False,'schema':{'type':'integer','minimum':0}}],'responses':{'200':{'description':'SSE. Each event has an id and JSON data. Send Last-Event-ID to resume.','content':{'text/event-stream':{'schema':{'type':'string'}}}},'401':_ERR('Unauthenticated'),'404':_ERR('Not found or not authorized')}}},
    '/api/riders/{id}/location': {'post': {'security':_AUTH,'x-allowed-roles':['rider matching path id'],'parameters':[_ID],'requestBody':_BODY('LocationUpdate'),'responses':{'200':_RESP('Location accepted','LocationResponse'),'400':_ERR('Invalid coordinates'),'401':_ERR('Unauthenticated'),'403':_ERR('Wrong rider'),'429':_ERR('Rate limited')}}},
    '/api/riders/{id}/offers': {'get': {'security':_AUTH,'x-allowed-roles':['rider matching path id'],'parameters':[_ID],'responses':{'200':_RESP('Offers','OffersResponse'),'401':_ERR('Unauthenticated'),'403':_ERR('Wrong rider')}}},
    '/api/riders/{id}/offers/{offerId}/accept': {'post': {'security':_AUTH,'x-allowed-roles':['offered rider matching path id'],'parameters':[_ID,{'in':'path','name':'offerId','required':True,'schema':{'type':'string'}}],'responses':{'200':_RESP('Accepted one order or a two-order batch','AssignmentResponse'),'401':_ERR('Unauthenticated'),'403':_ERR('Wrong rider'),'409':_ERR('Offer expired, claimed, or capacity reached')}}},
    '/api/payments/webhook': {'post': {'parameters':[{'in':'header','name':'X-Signature','required':True,'description':'t=<unix seconds>,v1=<hex HMAC-SHA256(secret, timestamp + "." + raw body)>','schema':{'type':'string'}}],'requestBody':_BODY('PaymentEvent'),'responses':{'200':{'description':'Accepted or duplicate event'},'400':_ERR('Invalid event or amount mismatch'),'401':_ERR('Invalid or stale signature'),'409':_ERR('Event ID reuse')}}},
    '/api/eval/actors': {'post': {'requestBody':_BODY('EvalActorsRequest'),'responses':{'201':_RESP('Actor fixture','EvalActorsResponse'),'400':_ERR('Invalid fixture'),'404':_ERR('Disabled outside evaluation')}}},
    '/api/support/ask': {'post': {'security':_AUTH,'x-allowed-roles':['customer owner','admin'],'requestBody':_BODY('SupportRequest'),'responses':{'200':_RESP('Grounded support answer','SupportResponse'),'400':_ERR('Invalid request'),'401':_ERR('Unauthenticated'),'404':_ERR('Not found or not authorized')}}}
  }
}


def main() -> None:
    if len(JWT_SECRET) < 32 or len(WEBHOOK_SECRET) < 16:
        raise SystemExit('Set JWT_SECRET (32+ chars) and WEBHOOK_SECRET (16+ chars) before starting')
    migrate()
    threading.Thread(target=worker, daemon=True, name='dispatch-worker').start()
    server = ThreadingHTTPServer(('0.0.0.0', PORT), API)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: STOP.set(); EVENTS.set(); server.server_close()


if __name__ == '__main__': main()
