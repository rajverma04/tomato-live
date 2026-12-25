from __future__ import annotations
from tomato_live.storage.models import Order, Payment, db

import hashlib
import hmac
import re
import time

from tomato_live.core.config import WEBHOOK_SECRET
from tomato_live.core.signals import EVENTS
from tomato_live.storage.events import emit


def webhook(request, raw: bytes, data: dict) -> None:
    signature = request.headers.get("X-Signature", "")
    match = re.fullmatch(r"t=(\d{1,12}),v1=([0-9a-f]{64})", signature)
    if not match:
        return request.reply(
            401, {"error": "invalid_signature", "message": "Invalid signature"}
        )
    timestamp, supplied = match.groups()
    expected = hmac.new(
        WEBHOOK_SECRET.encode(), timestamp.encode() + b"." + raw, hashlib.sha256
    ).hexdigest()
    if abs(time.time() - int(timestamp)) > 300 or not hmac.compare_digest(
        supplied, expected
    ):
        return request.reply(
            401, {"error": "invalid_signature", "message": "Invalid signature"}
        )
    if data.get("type") != "payment.succeeded":
        return request.reply(200, {"received": True})
    event_id = data.get("id")
    payload = data.get("data")
    if (
        not isinstance(event_id, str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", event_id)
        or not isinstance(payload, dict)
    ):
        raise ValueError("Invalid event")
    order_id, amount = payload.get("order_id"), payload.get("amount")
    if not isinstance(order_id, str) or type(amount) is not int or amount < 0:
        raise ValueError("Invalid payment data")
    body_hash = hashlib.sha256(raw).hexdigest()
    with db.connection_context():
        db.begin("IMMEDIATE")
        order = Order.select(Order.total).where(Order.id == order_id).dicts().first()
        if not order or order["total"] != amount:
            db.rollback()
            return request.reply(
                400,
                {
                    "error": "payment_mismatch",
                    "message": "Payment amount does not match order",
                },
            )
        existing = (
            Payment.select(Payment.order_id, Payment.amount, Payment.body_hash)
            .where(Payment.event == event_id)
            .dicts()
            .first()
        )
        if existing:
            if (
                existing["order_id"] != order_id
                or existing["amount"] != amount
                or existing["body_hash"] != body_hash
            ):
                db.rollback()
                return request.reply(
                    409,
                    {"error": "event_conflict", "message": "Event ID was reused"},
                )
            db.commit()
            return request.reply(200, {"received": True, "duplicate": True})
        Payment.insert(
            event=event_id, order_id=order_id, amount=amount, body_hash=body_hash
        ).execute()
        Order.update(payment="PAID").where(Order.id == order_id).execute()
        emit(order_id, {"type": "payment", "status": "PAID"})
        db.commit()
        EVENTS.set()
    return request.reply(200, {"received": True})
