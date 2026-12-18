"""Health test and reusable test helpers for the local exercise."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from dataclasses import dataclass
import http.client
import json
from pathlib import Path
from queue import Empty, Queue
import re
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from store import SimulatedWriteFailure, Store

ROOT = Path(__file__).resolve().parent
FIXTURE = json.loads((ROOT / "fixture.json").read_text(encoding="utf-8"))
TIMEOUT = 10


@dataclass
class Response:
    status: int
    body: dict | None
    location: str | None


def request(port, method, path, *, data=None, clients=()):
    with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=TIMEOUT)) as conn:
        body = None if data is None else json.dumps(data).encode("utf-8")
        conn.putrequest(method, path)
        if body is not None:
            conn.putheader("Content-Type", "application/json")
            conn.putheader("Content-Length", str(len(body)))
        for client in clients:
            conn.putheader("X-Demo-Client", client)
        conn.endheaders(body)
        response = conn.getresponse()
        raw = response.read()
        return Response(response.status, json.loads(raw) if raw else None,
                        response.getheader("Location"))


@contextmanager
def running_server(database, minute=240):
    command = [sys.executable, str(ROOT / "server.py"), "--db", str(database),
               "--port", "0", "--minute", str(minute)]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, encoding="utf-8") as child:
        ready = Queue(maxsize=1)
        Thread(target=lambda: ready.put(child.stdout.readline()), daemon=True).start()
        try:
            try:
                line = ready.get(timeout=TIMEOUT)
            except Empty as error:
                raise RuntimeError("The local service did not report readiness.") from error
            match = re.fullmatch(r"READY ([0-9]+)\n", line)
            if match is None:
                raise RuntimeError(f"The local service did not start: {line!r}")
            yield int(match[1])
        finally:
            if child.poll() is None:
                try:
                    child.stdin.write("stop\n")
                    child.stdin.flush()
                except BrokenPipeError:
                    pass
                try:
                    child.wait(timeout=TIMEOUT)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=TIMEOUT)
                    raise RuntimeError("The local service did not stop in time.")


def saved_rows(database):
    """Use a separate read-only connection to see the saved state."""
    uri = Path(database).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        links = {code: {"target": target, "redirects": count} for code, target, count in
                 conn.execute("SELECT code, target, redirects FROM links ORDER BY code")}
        events = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    return {"links": links, "events": events}


def simulate_interrupted_write(database, code, client, minute):
    """Run the supplied internal fault hook. It has no HTTP route."""
    store = Store(database)
    try:
        with store._write() as conn:
            store._save_redirect(conn, code, client, minute, simulate_failure=True)
    except SimulatedWriteFailure:
        return
    raise AssertionError("The injected failure did not run.")


def parallel_redirects(port, code, clients):
    def redirect(label):
        return request(port, "GET", f"/s/{code}", clients=(label,))

    with ThreadPoolExecutor(max_workers=len(clients)) as pool:
        return list(pool.map(redirect, clients))


class HealthTest(unittest.TestCase):
    def test_health_and_empty_store(self):
        with TemporaryDirectory() as home:
            database = Path(home) / "health.sqlite"
            with running_server(database) as port:
                reply = request(port, "GET", "/health")
                self.assertEqual(reply.status, 200)
                self.assertEqual(reply.body, {"status": "ok"})
                self.assertEqual(saved_rows(database), {"links": {}, "events": 0})
