from __future__ import annotations

from contextlib import contextmanager
import sqlite3
import time

from tomato_live.core.config import DB_PATH


@contextmanager
def database():
    conn = sqlite3.connect(DB_PATH, timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=15000")
    try:
        yield conn
        if conn.in_transaction:
            conn.commit()
    except Exception:
        if conn.in_transaction:
            conn.rollback()
        raise
    finally:
        conn.close()


MIGRATIONS = [
    """CREATE TABLE IF NOT EXISTS actors(id TEXT PRIMARY KEY, role TEXT NOT NULL CHECK(role IN ('customer','restaurant','rider','admin')), capacity INTEGER NOT NULL DEFAULT 0 CHECK(capacity>=0), active INTEGER NOT NULL DEFAULT 0 CHECK(active>=0 AND active<=capacity));
       CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY, customer TEXT NOT NULL REFERENCES actors(id), restaurant TEXT NOT NULL REFERENCES actors(id), status TEXT NOT NULL CHECK(status IN ('PLACED','ACCEPTED','READY','PICKED_UP','DELIVERED','CANCELLED')), total INTEGER NOT NULL CHECK(total>=0), lat REAL NOT NULL CHECK(lat BETWEEN -90 AND 90), lng REAL NOT NULL CHECK(lng BETWEEN -180 AND 180), rider TEXT REFERENCES actors(id), payment TEXT NOT NULL DEFAULT 'PENDING' CHECK(payment IN ('PENDING','PAID')), created REAL NOT NULL);
       CREATE TABLE IF NOT EXISTS idem(actor TEXT NOT NULL,key TEXT NOT NULL,body TEXT NOT NULL,order_id TEXT NOT NULL,PRIMARY KEY(actor,key));
       CREATE TABLE IF NOT EXISTS locations(rider TEXT PRIMARY KEY REFERENCES actors(id),lat REAL NOT NULL CHECK(lat BETWEEN -90 AND 90),lng REAL NOT NULL CHECK(lng BETWEEN -180 AND 180),seen REAL NOT NULL);
       CREATE TABLE IF NOT EXISTS offers(id TEXT PRIMARY KEY,order_id TEXT NOT NULL REFERENCES orders(id),rider TEXT NOT NULL REFERENCES actors(id),state TEXT NOT NULL CHECK(state IN ('PENDING','ACCEPTED','EXPIRED')),expires REAL NOT NULL,created REAL NOT NULL DEFAULT 0,batch_id TEXT);
       CREATE TABLE IF NOT EXISTS payments(event TEXT PRIMARY KEY,order_id TEXT NOT NULL REFERENCES orders(id),amount INTEGER NOT NULL CHECK(amount>=0),body_hash TEXT NOT NULL DEFAULT '');""",
    """CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY AUTOINCREMENT,order_id TEXT NOT NULL UNIQUE,available REAL NOT NULL,lease_until REAL NOT NULL DEFAULT 0);
       CREATE TABLE IF NOT EXISTS tracking_events(id INTEGER PRIMARY KEY AUTOINCREMENT,order_id TEXT NOT NULL,event TEXT NOT NULL,created REAL NOT NULL);
       CREATE INDEX IF NOT EXISTS offers_order_state_expiry ON offers(order_id,state,expires);
       CREATE INDEX IF NOT EXISTS offers_rider_state_expiry ON offers(rider,state,expires);
       CREATE INDEX IF NOT EXISTS jobs_available ON jobs(available,lease_until);
       CREATE INDEX IF NOT EXISTS events_order_id ON tracking_events(order_id,id);
       CREATE INDEX IF NOT EXISTS orders_customer_created ON orders(customer,created);
       CREATE INDEX IF NOT EXISTS orders_restaurant_status ON orders(restaurant,status);
       CREATE INDEX IF NOT EXISTS orders_rider_status ON orders(rider,status);""",
    """UPDATE orders SET status='READY' WHERE status='UNASSIGNED';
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
       END;""",
    """CREATE INDEX IF NOT EXISTS offers_batch ON offers(batch_id,state);
       CREATE TABLE IF NOT EXISTS dispatch_metrics(id INTEGER PRIMARY KEY AUTOINCREMENT,order_id TEXT NOT NULL,offered_at REAL NOT NULL,accepted_at REAL);""",
    """CREATE TABLE IF NOT EXISTS menu_items(id TEXT PRIMARY KEY,restaurant TEXT NOT NULL REFERENCES actors(id),name TEXT NOT NULL,unit_price INTEGER NOT NULL CHECK(unit_price>0),available INTEGER NOT NULL DEFAULT 1 CHECK(available IN (0,1)));
       CREATE TABLE IF NOT EXISTS order_items(id TEXT PRIMARY KEY,order_id TEXT NOT NULL REFERENCES orders(id),menu_item_id TEXT NOT NULL REFERENCES menu_items(id),name TEXT NOT NULL,unit_price INTEGER NOT NULL CHECK(unit_price>0),quantity INTEGER NOT NULL CHECK(quantity BETWEEN 1 AND 20),UNIQUE(order_id,menu_item_id));
       CREATE INDEX IF NOT EXISTS menu_restaurant_available ON menu_items(restaurant,available);
       CREATE INDEX IF NOT EXISTS order_items_order ON order_items(order_id);""",
]


def migrate() -> None:
    with database() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY, applied REAL NOT NULL)"
        )
        for version, sql in enumerate(MIGRATIONS, 1):
            if not conn.execute(
                "SELECT 1 FROM schema_migrations WHERE version=?", (version,)
            ).fetchone():
                conn.executescript(
                    "BEGIN IMMEDIATE;\n"
                    + sql
                    + f"\nINSERT INTO schema_migrations VALUES({version},{time.time()});\nCOMMIT;"
                )
            if version == 2:
                columns = {r["name"] for r in conn.execute("PRAGMA table_info(offers)")}
                if "created" not in columns:
                    conn.execute(
                        "ALTER TABLE offers ADD COLUMN created REAL NOT NULL DEFAULT 0"
                    )
                if "batch_id" not in columns:
                    conn.execute("ALTER TABLE offers ADD COLUMN batch_id TEXT")
        # Upgrade databases created by the first local prototype without discarding data.
        columns = {r["name"] for r in conn.execute("PRAGMA table_info(offers)")}
        if "created" not in columns:
            conn.execute(
                "ALTER TABLE offers ADD COLUMN created REAL NOT NULL DEFAULT 0"
            )
        if "batch_id" not in columns:
            conn.execute("ALTER TABLE offers ADD COLUMN batch_id TEXT")
        paycols = {r["name"] for r in conn.execute("PRAGMA table_info(payments)")}
        if "body_hash" not in paycols:
            conn.execute(
                "ALTER TABLE payments ADD COLUMN body_hash TEXT NOT NULL DEFAULT ''"
            )
        conn.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS location_index USING rtree(rowid,min_lat,max_lat,min_lng,max_lng)"
        )
        conn.execute(
            """INSERT OR REPLACE INTO location_index(rowid,min_lat,max_lat,min_lng,max_lng)
          SELECT a.rowid,l.lat,l.lat,l.lng,l.lng FROM locations l JOIN actors a ON a.id=l.rider"""
        )
