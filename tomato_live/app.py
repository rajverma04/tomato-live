from __future__ import annotations

from http.server import ThreadingHTTPServer
import threading

from tomato_live.core.config import JWT_SECRET, PORT, WEBHOOK_SECRET
from tomato_live.core.signals import EVENTS, STOP
from tomato_live.storage.database import migrate
from tomato_live.storage.write_queue import writer
from tomato_live.delivery.dispatch import worker
from tomato_live.api.http import API


class DeliveryServer(ThreadingHTTPServer):
    request_queue_size = 128


def main() -> None:
    if len(JWT_SECRET) < 32 or len(WEBHOOK_SECRET) < 16:
        raise SystemExit(
            "Set JWT_SECRET (32+ chars) and WEBHOOK_SECRET (16+ chars) before starting"
        )
    migrate()
    writer.start()
    threading.Thread(target=worker, daemon=True, name="dispatch-worker").start()
    server = DeliveryServer(("0.0.0.0", PORT), API)
    print(f"Tomato Live listening on port {server.server_port} — http://localhost:{server.server_port}/docs", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        STOP.set()
        EVENTS.set()
        server.server_close()
