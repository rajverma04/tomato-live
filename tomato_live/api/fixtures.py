from __future__ import annotations

import time
import uuid

from tomato_live.core.config import EVAL_ENABLED
from tomato_live.storage.database import database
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
    if not isinstance(near, dict) or not valid_coords(
        near.get("lat"), near.get("lng")
    ):
        raise ValueError("Invalid near coordinates")
    output = {"riders": [], "restaurants": [], "customers": []}
    with database() as conn:
        for role, key in (
            ("rider", "riders"),
            ("restaurant", "restaurants"),
            ("customer", "customers"),
        ):
            for n in range(data[key]):
                aid = str(uuid.uuid4())
                token = make_token(aid, role)
                capacity = cap if role == "rider" else 0
                conn.execute(
                    "INSERT INTO actors(id,role,capacity) VALUES(?,?,?)",
                    (aid, role, capacity),
                )
                if role == "rider":
                    lat = near["lat"] + n * 0.0002
                    lng = near["lng"] + n * 0.0002
                    conn.execute(
                        "INSERT INTO locations VALUES(?,?,?,?)",
                        (aid, lat, lng, time.time()),
                    )
                    conn.execute(
                        "INSERT OR REPLACE INTO location_index VALUES((SELECT rowid FROM actors WHERE id=?),?,?,?,?)",
                        (aid, lat, lat, lng, lng),
                    )
                output[key].append(
                    {
                        "id": aid,
                        "token": token,
                        **({"capacity": capacity} if role == "rider" else {}),
                    }
                )
    return request.reply(201, output)
