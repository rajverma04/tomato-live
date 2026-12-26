"""Group queued HTTP mutations into durable SQLite commits."""

from concurrent.futures import Future
from queue import Empty, Queue
import threading

from tomato_live.storage.models import db


class BufferedReply:
    """A write handler can validate credentials and produce a response without doing I/O."""

    def __init__(self, request):
        self.headers = request.headers
        self.auth = request.auth

    @staticmethod
    def reply(status, body):
        return status, body


class WriteQueue:
    def __init__(self):
        self.pending = Queue(maxsize=256)

    def submit(self, handler, request, *args):
        reply = Future()
        self.pending.put((handler, BufferedReply(request), args, reply))
        status, body = reply.result()
        return request.reply(status, body)

    def run(self):
        with db.connection_context():
            while True:
                batch = [self.pending.get()]
                while len(batch) < 24:
                    try:
                        batch.append(self.pending.get_nowait())
                    except Empty:
                        break
                results = []
                try:
                    with db.atomic("IMMEDIATE"):
                        for handler, request, args, _ in batch:
                            try:
                                # Every handler encloses its mutations in db.atomic().
                                # Nested inside this transaction, it is a savepoint.
                                results.append(handler(request, *args))
                            except Exception as error:
                                results.append(error)
                except Exception as error:
                    results = [error] * len(batch)
                for (_, _, _, reply), result in zip(batch, results):
                    if isinstance(result, Exception):
                        reply.set_exception(result)
                    else:
                        reply.set_result(result)

    def start(self):
        threading.Thread(target=self.run, name="sqlite-writer", daemon=True).start()


writer = WriteQueue()
