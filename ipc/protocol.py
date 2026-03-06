"""IPC utilities and shared state payload types."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
from typing import Any

from jsonschema import ValidationError, validate


_SCHEMA_DIR = Path(__file__).resolve().parent / "schema"
_POOL_STATE_SCHEMA = json.loads((_SCHEMA_DIR / "pool_state.schema.json").read_text(encoding="utf-8"))
_CONTROL_SCHEMA = json.loads((_SCHEMA_DIR / "control_command.schema.json").read_text(encoding="utf-8"))


@dataclass(slots=True)
class Event:
    type: str
    timestamp_ms: float
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class CuePayload:
    detected: bool = False
    line: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0, 0.0])
    tip: list[float] = field(default_factory=lambda: [0.0, 0.0])
    confidence: float = 0.0


@dataclass(slots=True)
class PoolState:
    version: str
    timestamp_ms: float
    state: str
    table: dict[str, Any]
    balls: list[dict[str, Any]]
    events: list[dict[str, Any]]
    profile: str
    calibration: dict[str, Any] = field(default_factory=dict)
    cue: dict[str, Any] = field(default_factory=dict)
    prediction: dict[str, Any] = field(default_factory=dict)
    debug: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        payload = self.to_dict()
        validate_pool_state(payload)
        return json.dumps(payload, separators=(",", ":"))


@dataclass(slots=True)
class ControlCommand:
    command: str
    timestamp_ms: float
    payload: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_json(cls, raw: str) -> "ControlCommand":
        data = json.loads(raw)
        validate_control_command(data)
        return cls(
            command=data["command"],
            timestamp_ms=float(data["timestamp_ms"]),
            payload=dict(data.get("payload", {})),
        )


def validate_pool_state(payload: dict[str, Any]) -> None:
    """Raise ValidationError when payload does not satisfy pool-state schema."""
    validate(payload, _POOL_STATE_SCHEMA)


def validate_control_command(payload: dict[str, Any]) -> None:
    """Raise ValidationError when payload does not satisfy control-command schema."""
    validate(payload, _CONTROL_SCHEMA)


def safe_validate_pool_state(payload: dict[str, Any]) -> tuple[bool, str]:
    try:
        validate_pool_state(payload)
    except ValidationError as exc:
        return False, str(exc)
    return True, ""


def safe_validate_control_command(payload: dict[str, Any]) -> tuple[bool, str]:
    try:
        validate_control_command(payload)
    except ValidationError as exc:
        return False, str(exc)
    return True, ""
