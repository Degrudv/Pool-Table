import json
from pathlib import Path

from ipc.protocol import safe_validate_control_command, safe_validate_pool_state


def test_pool_state_schema_minimal_valid():
    payload = {
        "version": "1",
        "timestamp_ms": 1.0,
        "state": "IDLE",
        "table": {
            "corners": [[0, 0], [1, 0], [1, 1], [0, 1]],
            "size_px": [1920, 1080],
            "pockets": [],
        },
        "balls": [],
        "events": [],
        "profile": "HIGH",
    }
    ok, err = safe_validate_pool_state(payload)
    assert ok, err


def test_control_schema_valid():
    payload = {"command": "SET_THEME", "timestamp_ms": 1.0, "payload": {"theme": "water"}}
    ok, err = safe_validate_control_command(payload)
    assert ok, err
