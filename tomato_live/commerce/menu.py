from __future__ import annotations
from tomato_live.storage.models import Actor, MenuItem, db

import uuid

from tomato_live.api.openapi import OPENAPI


def menu(request, actor: dict, restaurant: str, data: dict) -> None:
    if (
        data.keys()
        - OPENAPI["components"]["schemas"]["MenuItemCreate"]["properties"].keys()
    ):
        raise ValueError("Unknown request field")
    if actor["role"] != "restaurant" or actor["sub"] != restaurant:
        return request.reply(403, {"error": "forbidden", "message": "Forbidden"})
    name = data.get("name")
    price = data.get("unit_price")
    if (
        not isinstance(name, str)
        or not name.strip()
        or len(name) > 120
        or type(price) is not int
        or not 1 <= price <= 100_000_000
    ):
        raise ValueError("Invalid menu item")
    with db.connection_context():
        if (
            not Actor.select(Actor.id)
            .where(Actor.id == restaurant, Actor.role == "restaurant")
            .dicts()
            .first()
        ):
            return request.reply(
                404, {"error": "not_found", "message": "Restaurant not found"}
            )
        item = {"id": str(uuid.uuid4()), "name": name.strip(), "unit_price": price}
        MenuItem.insert(
            id=item["id"], restaurant=restaurant, name=item["name"], unit_price=price
        ).execute()
    return request.reply(201, item)
