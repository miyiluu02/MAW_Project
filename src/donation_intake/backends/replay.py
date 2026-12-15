"""Offline backend for tests and re-scoring: returns previously recorded extractions.

Recordings are JSON files named <key>.<extractor>.json in a folder, where <key> is the
source file's stem. Lets the checks / email / eval code be tested without any model calls.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .base import BackendError, ExtractionResult


class ReplayBackend:
    name = "replay"

    def __init__(self, recordings_dir: Path):
        self.dir = Path(recordings_dir)
        self.current_key: str | None = None   # set by the pipeline before each document

    def preflight(self) -> None:
        if not self.dir.is_dir():
            raise BackendError(f"Replay folder not found: {self.dir}")

    def extract(self, work_dir: Path, image_files: list[str], system_prompt: str,
                schema: dict[str, Any], model: str, effort: str, extractor: str = "a") -> ExtractionResult:
        path = self.dir / f"{self.current_key}.{extractor}.json"
        if not path.exists():
            raise BackendError(f"No recording {path.name}")
        rec = json.loads(path.read_text(encoding="utf-8"))
        return ExtractionResult(data=rec["data"], model=rec.get("model", "replay"), backend=self.name)
