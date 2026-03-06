"""Structured JSONL runtime logger."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class RuntimeLogger:
    path: Path

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, event: str, payload: dict[str, Any]) -> None:
        line = json.dumps({"event": event, **payload}, separators=(",", ":"))
        with self.path.open("a", encoding="utf-8") as fp:
            fp.write(line)
            fp.write("\n")
