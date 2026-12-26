"""Peewee mappings for the versioned SQLite schema."""

from collections import deque
import threading
import time

from peewee import (
    Column,
    AutoField,
    CompositeKey,
    FloatField,
    IntegerField,
    Model,
    TextField,
)
from playhouse.pool import PooledSqliteDatabase
from tomato_live.core.config import DB_PATH

class ServiceDatabase(PooledSqliteDatabase):
    """Share prepared-statement caches and admit one IMMEDIATE transaction at a time."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._writers_lock = threading.Lock()
        self._writers = deque()
        self._owner = threading.local()

    def begin(self, lock_type=None):
        if lock_type != "IMMEDIATE":
            return super().begin(lock_type)
        if getattr(self._owner, "writing", False):
            raise RuntimeError("Nested writer transaction")
        started = time.monotonic()
        turn = threading.Event()
        with self._writers_lock:
            if not self._writers:
                turn.set()
            self._writers.append(turn)
        turn.wait()
        self._owner.writing = True
        try:
            result = super().begin(lock_type)
        except BaseException:
            self._release_writer()
            raise
        global _writes, _max_wait
        with _sample_lock:
            _writes += 1
            _max_wait = max(_max_wait, time.monotonic() - started)
        return result

    def _release_writer(self):
        if getattr(self._owner, "writing", False):
            self._owner.writing = False
            with self._writers_lock:
                self._writers.popleft()
                if self._writers:
                    self._writers[0].set()

    def commit(self):
        result = super().commit()
        self._release_writer()
        return result

    def rollback(self):
        result = super().rollback()
        self._release_writer()
        return result

    def close(self):
        # Manual transactions may exit on an exception before calling rollback.
        if not self.is_closed() and self.connection().in_transaction:
            self.rollback()
        return super().close()


_sample_lock = threading.Lock()
_writes = 0
_max_wait = 0.0


def take_write_sample():
    global _writes, _max_wait
    with _sample_lock:
        result = (_writes, round(_max_wait * 1000, 1))
        _writes, _max_wait = 0, 0.0
        return result


db = ServiceDatabase(DB_PATH, max_connections=128, timeout=15,
                     check_same_thread=False, pragmas={"foreign_keys": 1, "busy_timeout": 15000})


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
