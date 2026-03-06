"""Send one control command to running CV process."""

from __future__ import annotations

import argparse
import json
import socket
import time


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("command")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=5006)
    p.add_argument("--payload", default="{}", help="JSON object payload")
    args = p.parse_args()

    payload = json.loads(args.payload)
    msg = {
        "command": args.command,
        "timestamp_ms": time.time() * 1000.0,
        "payload": payload,
    }

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.sendto(json.dumps(msg, separators=(",", ":")).encode("utf-8"), (args.host, args.port))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
