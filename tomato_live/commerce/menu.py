from __future__ import annotations

import uuid

from tomato_live.storage.database import database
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
    with database() as conn:
        if not conn.execute(
            "SELECT 1 FROM actors WHERE id=? AND role='restaurant'", (restaurant,)
        ).fetchone():
            return request.reply(
                404, {"error": "not_found", "message": "Restaurant not found"}
            )
        item = {"id": str(uuid.uuid4()), "name": name.strip(), "unit_price": price}
        conn.execute(
            "INSERT INTO menu_items(id,restaurant,name,unit_price) VALUES(?,?,?,?)",
            (item["id"], restaurant, item["name"], price),
        )
    return request.reply(201, item)
