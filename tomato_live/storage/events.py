from __future__ import annotations
from tomato_live.storage.models import TrackingEvent

import json
import time


def emit(order_id: str, event: dict) -> None:
    TrackingEvent.insert(
        order_id=order_id,
        event=json.dumps(event, separators=(",", ":")),
        created=time.time(),
    ).execute()
