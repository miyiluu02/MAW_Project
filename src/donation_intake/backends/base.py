"""Common interface for model backends. Prompts, schema and checks are shared by all backends."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol


class BackendError(RuntimeError):
    pass


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0

    def add(self, other: "Usage") -> "Usage":
        return Usage(self.input_tokens + other.input_tokens, self.output_tokens + other.output_tokens,
                     self.cache_read_tokens + other.cache_read_tokens,
                     self.cache_write_tokens + other.cache_write_tokens)


@dataclass
class ExtractionResult:
    data: dict[str, Any]
    model: str                      # model that actually answered
    usage: Usage = field(default_factory=Usage)
    duration_s: float = 0.0
    backend: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


class ExtractionBackend(Protocol):
    name: str

    def preflight(self) -> None:
        """Raise BackendError if the backend cannot be used right now."""

    def extract(self, work_dir: Path, image_files: list[str], system_prompt: str,
                schema: dict[str, Any], model: str, effort: str) -> ExtractionResult:
        """Read the (already redacted) images in work_dir and return JSON matching schema."""


USER_INSTRUCTION = (
    "The scanned donation letter is provided as these image files: {files}. "
    "'_full' is the whole page; '_top' and '_bottom' are enlarged overlapping halves of the same page. "
    "Look at every image, then return the extraction as one JSON object that matches the required schema."
)
