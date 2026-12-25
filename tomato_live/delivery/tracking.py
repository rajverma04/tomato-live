"""Authorized SSE delivery and event replay."""

import time

from tomato_live.storage.models import Order, TrackingEvent, db
from tomato_live.core.signals import EVENTS, STOP


def stream_order(request, actor, order_id):
    try:
        last_id = int(request.headers.get("Last-Event-ID", "0") or 0)
    except ValueError:
        return request.reply(
            400,
            {
                "error": "invalid_request",
                "message": "Last-Event-ID must be an integer",
            },
        )
    if last_id < 0:
        return request.reply(
            400,
            {
                "error": "invalid_request",
                "message": "Last-Event-ID must be non-negative",
            },
        )
    with db.connection_context():
        order = Order.select().where(Order.id == order_id).dicts().first()
        if not request.can_view(actor, order):
            return request.reply(
                404, {"error": "not_found", "message": "Order not found"}
            )
    request.send_response(200)
    request.send_header("Content-Type", "text/event-stream")
    request.send_header("Cache-Control", "no-cache, no-store")
    request.send_header("Connection", "keep-alive")
    request.end_headers()
    deadline = time.time() + 30
    while time.time() < deadline and not STOP.is_set():
        with db.connection_context():
            rows = list(
                TrackingEvent.select(TrackingEvent.id, TrackingEvent.event)
                .where(TrackingEvent.order_id == order_id, TrackingEvent.id > last_id)
                .order_by(TrackingEvent.id)
                .limit(100)
                .dicts()
            )
        for row in rows:
            last_id = row["id"]
            request.wfile.write(f"id: {last_id}\ndata: {row['event']}\n\n".encode())
        request.wfile.flush()
        if not rows:
            request.wfile.write(b": keepalive\n\n")
            request.wfile.flush()
        EVENTS.wait(1)
        EVENTS.clear()
    return
