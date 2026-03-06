"""OpenGL renderer IPC helpers."""

from __future__ import annotations

import json
import socket
import time
from typing import Any


class StateReceiver:
    def __init__(self, host: str, port: int, max_packet: int = 65535) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind((host, port))
        self.sock.setblocking(False)
        self.max_packet = max_packet
        self.latest: dict[str, Any] | None = None

    def poll_latest(self) -> dict[str, Any] | None:
        while True:
            try:
                raw, _ = self.sock.recvfrom(self.max_packet)
            except BlockingIOError:
                break
            except OSError:
                break
            try:
                self.latest = json.loads(raw.decode("utf-8"))
            except Exception:
                continue
        return self.latest


class ControlSender:
    def __init__(self, host: str, port: int) -> None:
        self.addr = (host, port)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send(self, command: str, payload: dict[str, Any] | None = None) -> None:
        msg = {
            "command": command,
            "timestamp_ms": time.time() * 1000.0,
            "payload": payload or {},
        }
        self.sock.sendto(json.dumps(msg, separators=(",", ":")).encode("utf-8"), self.addr)
