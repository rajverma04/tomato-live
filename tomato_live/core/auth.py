from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

from tomato_live.core.config import JWT_SECRET


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def make_token(actor: str, role: str) -> str:
    header = b64(b'{"alg":"HS256","typ":"JWT"}')
    payload = b64(
        json.dumps(
            {
                "sub": actor,
                "role": role,
                "iat": int(time.time()),
                "exp": int(time.time()) + 3600,
            },
            separators=(",", ":"),
        ).encode()
    )
    content = header + "." + payload
    sig = b64(hmac.new(JWT_SECRET.encode(), content.encode(), hashlib.sha256).digest())
    return content + "." + sig


def read_token(value: str) -> dict | None:
    try:
        header, payload, signature = value.split(".")
        if (
            json.loads(base64.urlsafe_b64decode(header + "=" * (-len(header) % 4))).get(
                "alg"
            )
            != "HS256"
        ):
            return None
        content = header + "." + payload
        want = b64(
            hmac.new(JWT_SECRET.encode(), content.encode(), hashlib.sha256).digest()
        )
        if not hmac.compare_digest(signature, want):
            return None
        result = json.loads(
            base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        )
        if int(result["exp"]) <= time.time() or not result.get("sub"):
            return None
        return result
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return None
