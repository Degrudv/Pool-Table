"""UDP transport for CV state streaming and control command ingestion."""

from __future__ import annotations

import json
import socket
from typing import Any

from .protocol import ControlCommand, safe_validate_pool_state


class UdpStatePublisher:
    def __init__(self, host: str, port: int) -> None:
        self.address = (host, port)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setblocking(False)

    def publish(self, payload: dict[str, Any]) -> tuple[bool, str]:
        ok, err = safe_validate_pool_state(payload)
        if not ok:
            return False, f"schema_validation_failed: {err}"
        data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        try:
            self.sock.sendto(data, self.address)
        except OSError as exc:
            return False, str(exc)
        return True, ""


class UdpControlReceiver:
    def __init__(self, host: str, port: int, max_packet: int = 65535) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind((host, port))
        self.sock.setblocking(False)
        self.max_packet = max_packet

    def poll(self) -> list[ControlCommand]:
        commands: list[ControlCommand] = []
        while True:
            try:
                raw, _ = self.sock.recvfrom(self.max_packet)
            except BlockingIOError:
                break
            except OSError:
                break
            try:
                commands.append(ControlCommand.from_json(raw.decode("utf-8")))
            except Exception:
                continue
        return commands
