"""Peewee mappings for the versioned SQLite schema."""

import threading
import time

from peewee import (
    Column,
    AutoField,
    CompositeKey,
    FloatField,
    IntegerField,
    Model,
    SqliteDatabase,
    TextField,
)
from tomato_live.core.config import DB_PATH

class ServiceDatabase(SqliteDatabase):
    """Record aggregate writer admission latency without logging queries or user data."""

    def begin(self, lock_type=None):
        if lock_type != "IMMEDIATE":
            return super().begin(lock_type)
        started = time.monotonic()
        try:
            return super().begin(lock_type)
        finally:
            global _writes, _max_wait
            elapsed = time.monotonic() - started
            with _sample_lock:
                _writes += 1
                _max_wait = max(_max_wait, elapsed)


_sample_lock = threading.Lock()
_writes = 0
_max_wait = 0.0


def take_write_sample():
    global _writes, _max_wait
    with _sample_lock:
        result = (_writes, round(_max_wait * 1000, 1))
        _writes, _max_wait = 0, 0.0
        return result


db = ServiceDatabase(DB_PATH, timeout=15, pragmas={"foreign_keys": 1})


class Record(Model):
    class Meta:
        database = db


class Actor(Record):
    id = TextField(primary_key=True)
    role = TextField()
    capacity = IntegerField()
    active = IntegerField()

    class Meta:
        table_name = "actors"


class Order(Record):
    id = TextField(primary_key=True)
    customer = TextField()
    restaurant = TextField()
    status = TextField()
    total = IntegerField()
    lat = FloatField()
    lng = FloatField()
    rider = TextField(null=True)
    payment = TextField()
    created = FloatField()

    class Meta:
        table_name = "orders"


class Idempotency(Record):
    actor = TextField()
    key = TextField()
    body = TextField()
    order_id = TextField()

    class Meta:
        table_name = "idem"
        primary_key = CompositeKey("actor", "key")


class Location(Record):
    rider = TextField(primary_key=True)
    lat = FloatField()
    lng = FloatField()
    seen = FloatField()

    class Meta:
        table_name = "locations"


class Offer(Record):
    id = TextField(primary_key=True)
    order_id = TextField()
    rider = TextField()
    state = TextField()
    expires = FloatField()
    created = FloatField()
    batch_id = TextField(null=True)

    class Meta:
        table_name = "offers"


class Payment(Record):
    event = TextField(primary_key=True)
    order_id = TextField()
    amount = IntegerField()
    body_hash = TextField()

    class Meta:
        table_name = "payments"


class Job(Record):
    id = AutoField()
    order_id = TextField()
    available = FloatField()
    lease_until = FloatField()

    class Meta:
        table_name = "jobs"


class TrackingEvent(Record):
    id = AutoField()
    order_id = TextField()
    event = TextField()
    created = FloatField()

    class Meta:
        table_name = "tracking_events"


class LocationIndex(Record):
    rowid = IntegerField(primary_key=True)
    min_lat = FloatField(null=True)
    max_lat = FloatField(null=True)
    min_lng = FloatField(null=True)
    max_lng = FloatField(null=True)

    class Meta:
        table_name = "location_index"


class DispatchMetric(Record):
    id = AutoField()
    order_id = TextField()
    offered_at = FloatField()
    accepted_at = FloatField(null=True)

    class Meta:
        table_name = "dispatch_metrics"


class MenuItem(Record):
    id = TextField(primary_key=True)
    restaurant = TextField()
    name = TextField()
    unit_price = IntegerField()
    available = IntegerField()

    class Meta:
        table_name = "menu_items"


class OrderItem(Record):
    id = TextField(primary_key=True)
    order_id = TextField()
    menu_item_id = TextField()
    name = TextField()
    unit_price = IntegerField()
    quantity = IntegerField()

    class Meta:
        table_name = "order_items"


# SQLite supplies this hidden identifier for the RTree join.
ActorRowID = Column(Actor._meta.table, "rowid")
