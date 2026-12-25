from __future__ import annotations

import json
import time




def emit(conn, order_id: str, event: dict) -> None:
    conn.execute(
        "INSERT INTO tracking_events(order_id,event,created) VALUES(?,?,?)",
        (order_id, json.dumps(event, separators=(",", ":")), time.time()),
    )
