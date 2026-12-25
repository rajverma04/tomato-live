from __future__ import annotations
from tomato_live.storage.models import Actor, ActorRowID, Location, LocationIndex, db

import time
import uuid

from tomato_live.core.config import EVAL_ENABLED
from tomato_live.core.auth import make_token
from tomato_live.delivery.geo import valid_coords


def eval_actors(request, data: dict) -> None:
    if not EVAL_ENABLED:
        return request.reply(404, {"error": "not_found", "message": "Not found"})
    for key in ("riders", "restaurants", "customers"):
        if type(data.get(key)) is not int or not 0 <= data[key] <= 300:
            raise ValueError("Invalid actor count")
    cap = data.get("rider_capacity", 2)
    if type(cap) is not int or not 1 <= cap <= 20:
        raise ValueError("Invalid rider_capacity")
    near = data.get("near", {"lat": 0, "lng": 0})
    if not isinstance(near, dict) or not valid_coords(near.get("lat"), near.get("lng")):
        raise ValueError("Invalid near coordinates")
    output = {"riders": [], "restaurants": [], "customers": []}
    with db.connection_context(), db.atomic("IMMEDIATE"):
        for role, key in (
            ("rider", "riders"),
            ("restaurant", "restaurants"),
            ("customer", "customers"),
        ):
            for n in range(data[key]):
                aid = str(uuid.uuid4())
                token = make_token(aid, role)
                capacity = cap if role == "rider" else 0
                Actor.insert(id=aid, role=role, capacity=capacity).execute()
                if role == "rider":
                    lat = near["lat"] + n * 0.0002
                    lng = near["lng"] + n * 0.0002
                    Location.insert(
                        rider=aid, lat=lat, lng=lng, seen=time.time()
                    ).execute()
                    LocationIndex.replace(
                        rowid=Actor.select(ActorRowID).where(Actor.id == aid),
                        min_lat=lat,
                        max_lat=lat,
                        min_lng=lng,
                        max_lng=lng,
                    ).execute()
                output[key].append(
                    {
                        "id": aid,
                        "token": token,
                        **({"capacity": capacity} if role == "rider" else {}),
                    }
                )
    return request.reply(201, output)
