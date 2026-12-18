"""Run the fictional short link service on this computer only."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import sys
from threading import Thread
from urllib.parse import urlsplit

from store import DuplicateCode, MinuteLimit, Store, UnknownCode

CODE = re.compile(r"[a-z0-9]{3,12}\Z")
CLIENT = re.compile(r"[a-z]{1,8}\Z")
TARGET_PATH = re.compile(r"/[A-Za-z0-9/_-]*\Z")


def valid_target(value):
    if not isinstance(value, str) or not value.isascii() or any(c.isspace() for c in value):
        return False
    try:
        parsed = urlsplit(value)
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and parsed.netloc == "example.invalid"
        and TARGET_PATH.fullmatch(parsed.path) is not None
        and not parsed.query and not parsed.fragment
        and "?" not in value and "#" not in value
    )


def make_handler(store, clock):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def _reply(self, status, data=None, *, location=None):
            body = b"" if data is None else json.dumps(data).encode("utf-8")
            self.send_response(status)
            if data is not None:
                self.send_header("Content-Type", "application/json")
            if location is not None:
                self.send_header("Location", location)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if self.path != "/links":
                self._reply(404, {"error": "unknown path"})
                return
            try:
                lengths = self.headers.get_all("Content-Length", [])
                if len(lengths) != 1:
                    raise ValueError
                length = int(lengths[0])
                if not 0 < length <= 1024:
                    raise ValueError
                data = json.loads(self.rfile.read(length))
                code, target = data["code"], data["target"]
                if not isinstance(code, str) or not CODE.fullmatch(code) or not valid_target(target):
                    raise ValueError
            except (ValueError, TypeError, KeyError):
                self._reply(400, {"error": "invalid input"})
                return
            try:
                saved = store.create(code, target)
            except DuplicateCode:
                self._reply(409, {"error": "duplicate"})
            else:
                self._reply(201, {"code": saved})

        def do_GET(self):
            if self.path == "/health":
                self._reply(200, {"status": "ok"})
            elif self.path.startswith("/s/"):
                self._redirect(self.path.removeprefix("/s/"))
            elif self.path.startswith("/stats/"):
                code = self.path.removeprefix("/stats/")
                try:
                    count = store.stats(code)
                except UnknownCode:
                    self._reply(404, {"error": "unknown code"})
                else:
                    self._reply(200, {"code": code, "redirects": count})
            else:
                self._reply(404, {"error": "unknown path"})

        def _redirect(self, code):
            clients = self.headers.get_all("X-Demo-Client", [])
            if len(clients) != 1 or not CLIENT.fullmatch(clients[0]):
                self._reply(400, {"error": "invalid client"})
                return
            try:
                target = store.resolve(code, clients[0], clock())
            except UnknownCode:
                self._reply(404, {"error": "unknown code"})
            except MinuteLimit:
                self._reply(429, {"error": "try next minute"})
            else:
                self._reply(302, location=target)

    return Handler


def stop_from_stdin(server):
    for line in sys.stdin:
        if line.strip() == "stop":
            break
    server.shutdown()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--minute", type=int, default=240)
    args = parser.parse_args()
    handler = make_handler(Store(args.db), lambda: args.minute)
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        Thread(target=stop_from_stdin, args=(server,), daemon=True).start()
        print(f"READY {server.server_port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
