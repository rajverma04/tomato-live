"""Compile repetitive fleet queries once. Values stay bound by the SQLite driver."""
from dataclasses import dataclass

from peewee import JOIN, Value
from tomato_live.storage.models import Actor, ActorRowID, Location, LocationIndex, Offer, Order, db


@dataclass(frozen=True)
class Parameter:
    name: str


def parameter(name):
    return Value(Parameter(name), converter=False, unpack=False)


class PreparedQuery:
    def __init__(self, query):
        self.sql, self.parameters = query.sql()

    def execute(self, **values):
        args = [values[p.name] if isinstance(p, Parameter) else p for p in self.parameters]
        return db.execute_sql(self.sql, args)


rider = parameter("rider")
lat = parameter("lat")
lng = parameter("lng")
now = parameter("now")

rider_presence = PreparedQuery(
    Actor.select(ActorRowID, Location.seen)
    .join(Location, JOIN.LEFT_OUTER, on=(Actor.id == Location.rider))
    .where(Actor.id == rider)
)
save_location = PreparedQuery(
    Location.insert(rider=rider, lat=lat, lng=lng, seen=now)
    .on_conflict(conflict_target=[Location.rider],
                 preserve=[Location.lat, Location.lng, Location.seen])
)
save_point = PreparedQuery(
    LocationIndex.replace(rowid=parameter("rowid"), min_lat=lat, max_lat=lat, min_lng=lng, max_lng=lng)
)
tracked_orders = PreparedQuery(
    Order.select(Order.id, Order.lat, Order.lng)
    .where(Order.rider == rider, Order.status.in_(["READY", "PICKED_UP"]))
)
pending_offers = PreparedQuery(
    Offer.select(Offer.id, Offer.order_id)
    .where(Offer.rider == rider, Offer.state == "PENDING", Offer.expires > now)
    .order_by(Offer.created)
)
