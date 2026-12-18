import json
import os
import socketserver
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler

from quex_backend import dstack


class _Agent(BaseHTTPRequestHandler):
    status = 200

    def do_POST(self) -> None:
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        body = json.dumps({
            "path": self.path,
            "quote": "abcd",
            "event_log": "[]",
            "report_data": request["report_data"],
        }).encode()
        self.send_response(self.status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


class _Server(socketserver.UnixStreamServer):
    def get_request(self):  # type: ignore[no-untyped-def]
        request, _ = super().get_request()
        return request, ("agent", 0)


class TestDstack(unittest.TestCase):
    def setUp(self) -> None:
        # A short path: unix socket paths are limited to about 100 bytes.
        self.dir = tempfile.TemporaryDirectory(dir="/tmp")
        self.path = os.path.join(self.dir.name, "d.sock")
        self.server = _Server(self.path, _Agent)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.dir.cleanup()
        _Agent.status = 200

    def test_get_attestation_posts_report_data_to_get_quote(self) -> None:
        reply = dstack.get_attestation(self.path, b"\x01\x02")
        self.assertEqual(reply["path"], "/GetQuote")
        self.assertEqual(reply["report_data"], "0102")
        self.assertEqual(reply["quote"], "abcd")

    def test_get_attestation_raises_on_agent_error(self) -> None:
        _Agent.status = 500
        with self.assertRaises(RuntimeError):
            dstack.get_attestation(self.path, b"\x01")
