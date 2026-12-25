from __future__ import annotations
from tomato_live.storage.models import Location, Order, db

import json
import time
import urllib.request

from tomato_live.core.config import SUPPORT_AI_API_KEY, SUPPORT_AI_MODEL, SUPPORT_AI_URL


def support(request, actor: dict, data: dict) -> None:
    order_id = data.get("order_id")
    question = data.get("question")
    if (
        not isinstance(order_id, str)
        or not isinstance(question, str)
        or not question.strip()
        or len(question) > 1000
    ):
        raise ValueError("order_id and question are required")
    order, rider_location = lookup_order_tool(actor, order_id)
    if not order:
        return request.reply(404, {"error": "not_found", "message": "Order not found"})
    if SUPPORT_AI_URL and SUPPORT_AI_MODEL:
        model_result = model_support(actor, order_id, question)
        if model_result is not None:
            return request.reply(200, model_result)
    return request.reply(200, support_result(order, rider_location, question, order_id))


def support_result(order, rider_location, question: str, order_id: str) -> dict:
    if order["status"] == "DELIVERED":
        reason = "none"
        explanation = "The order is delivered."
    elif order["status"] == "CANCELLED":
        reason = "cancelled"
        explanation = "The order is cancelled."
    elif order["payment"] != "PAID":
        reason = "payment_pending"
        explanation = (
            "Payment has not succeeded, so the restaurant has not accepted the order."
        )
    elif order["status"] == "PLACED":
        reason = "awaiting_restaurant"
        explanation = "The restaurant has not accepted the order yet."
    elif order["status"] == "READY" and not order["rider"]:
        reason = "dispatch_search"
        explanation = "The restaurant marked the order ready; the system is looking for an available nearby rider."
    elif order["status"] in ("READY", "PICKED_UP"):
        reason = "rider_in_progress"
        explanation = "A rider is assigned; the order is still in progress."
    else:
        reason = "restaurant_preparation"
        explanation = "The restaurant accepted the order and is preparing it."
    answer = f"Order {order_id} is {order['status']}. {explanation}"
    location = None
    if rider_location:
        location = {
            "lat": rider_location["lat"],
            "lng": rider_location["lng"],
            "updated_at": rider_location["seen"],
        }
        if "where" in question.lower():
            answer += f" Last reported rider location is {rider_location['lat']:.5f}, {rider_location['lng']:.5f}."
    elif "where" in question.lower() and order["rider"]:
        answer += " The rider location is currently unavailable."
    return {
        "answer": answer,
        "status": order["status"],
        "delay_reason": reason,
        "rider_location": location,
    }


def model_support(actor: dict, requested_order_id: str, question: str) -> dict | None:
    """OpenAI-compatible model tool loop; only the scoped order lookup is callable."""
    tool = {
        "type": "function",
        "function": {
            "name": "lookup_order",
            "description": "Read the authenticated customer order and current rider location.",
            "parameters": {
                "type": "object",
                "properties": {"order_id": {"type": "string"}},
                "required": ["order_id"],
                "additionalProperties": False,
            },
        },
    }
    messages = [
        {
            "role": "system",
            "content": "Answer support questions only from the lookup_order tool. Never guess order status, payment state, delay reason, or rider location. Call the tool for the requested order.",
        },
        {
            "role": "user",
            "content": json.dumps(
                {"order_id": requested_order_id, "question": question}
            ),
        },
    ]

    def call(payload):
        request = urllib.request.Request(
            SUPPORT_AI_URL,
            data=json.dumps(payload).encode(),
            headers={
                "Content-Type": "application/json",
                **(
                    {"Authorization": "Bearer " + SUPPORT_AI_API_KEY}
                    if SUPPORT_AI_API_KEY
                    else {}
                ),
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return json.loads(response.read(1_000_000))
        except Exception:
            return None

    first = call(
        {
            "model": SUPPORT_AI_MODEL,
            "messages": messages,
            "tools": [tool],
            "tool_choice": "required",
        }
    )
    try:
        assistant = first["choices"][0]["message"]
        calls = assistant["tool_calls"]
        if len(calls) != 1 or calls[0]["function"]["name"] != "lookup_order":
            return None
        arguments = json.loads(calls[0]["function"]["arguments"])
        if arguments.get("order_id") != requested_order_id:
            return None
    except (TypeError, KeyError, IndexError, ValueError):
        return None
    order, location = lookup_order_tool(actor, requested_order_id)
    if not order:
        return None
    facts = support_result(order, location, question, requested_order_id)
    # Render only facts from the authorized tool result.
    return facts


def lookup_order_tool(actor: dict, order_id: str):
    """Scoped support data tool; returns no records outside the caller's authorization."""
    with db.connection_context():
        order = Order.select().where(Order.id == order_id).dicts().first()
        if not order or (
            actor["role"] != "admin" and actor["sub"] != order["customer"]
        ):
            return None, None
        location = (
            Location.select(Location.lat, Location.lng, Location.seen)
            .where(Location.rider == order["rider"], Location.seen > time.time() - 60)
            .dicts()
            .first()
            if order["rider"]
            else None
        )
        return order, location
