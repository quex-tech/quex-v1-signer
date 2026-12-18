"""Client of the dstack guest agent: TDX quote and event log over its unix socket."""

import http.client
import json
import socket
from typing import Any

TIMEOUT_S = 30


class _UnixConnection(http.client.HTTPConnection):
    def __init__(self, path: str) -> None:
        super().__init__("dstack", timeout=TIMEOUT_S)
        self._path = path

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(TIMEOUT_S)
        self.sock.connect(self._path)


def get_attestation(socket_path: str, report_data: bytes) -> dict[str, Any]:
    """Returns the agent's GetQuote reply: hex `quote`, JSON string `event_log`, hex `report_data`."""
    conn = _UnixConnection(socket_path)
    try:
        conn.request(
            "POST",
            "/GetQuote",
            body=json.dumps({"report_data": report_data.hex()}),
            headers={"Content-Type": "application/json"},
        )
        resp = conn.getresponse()
        raw = resp.read()
        if resp.status != 200:
            raise RuntimeError(f"dstack GetQuote returned HTTP {resp.status}: {raw[:200]!r}")
    finally:
        conn.close()
    reply: dict[str, Any] = json.loads(raw)
    return reply
