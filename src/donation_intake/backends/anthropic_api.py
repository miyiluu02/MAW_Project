"""Production backend: Anthropic API via the official Python SDK.

Credentials: `ant auth login` (or set ANTHROPIC_API_KEY). Commercial terms apply (no training on data
by default; Zero Data Retention can be requested).
"""
from __future__ import annotations

import base64
import json
import time
from pathlib import Path
from typing import Any

from .base import BackendError, ExtractionResult, Usage, USER_INSTRUCTION

FALLBACK_BETA = "server-side-fallback-2026-07-01"

_ANNOTATIONS = ("description", "title", "default")

# The API rejects images over 5 MB and request bodies over 32 MB (base64 adds a third). A letter can
# have 2 pages x 3 images, and photographed pages saved as PNG reach 7 MB, so large PNGs are re-encoded
# as high-quality JPEG before sending. The redacted PNGs on disk are not changed.
MAX_IMAGE_BYTES = 2_000_000
MAX_REQUEST_IMAGE_BYTES = 24_000_000     # base64 total across all images in one request


def image_payload(path: Path, max_bytes: int = MAX_IMAGE_BYTES) -> tuple[str, str]:
    """(media_type, base64 data) for one image, small enough for the API."""
    raw = path.read_bytes()
    if len(raw) <= max_bytes and path.suffix.lower() == ".png":
        return "image/png", base64.standard_b64encode(raw).decode("ascii")
    import cv2
    import numpy as np
    img = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise BackendError(f"Could not read image {path.name}")
    for quality in (92, 85, 75, 65):
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
        if ok and len(buf) <= max_bytes:
            return "image/jpeg", base64.standard_b64encode(buf.tobytes()).decode("ascii")
    raise BackendError(f"{path.name} is still over {max_bytes / 1e6:.0f} MB as JPEG")


EMPTY_NOTE = 'Use "" (empty string) if absent.'
MAX_UNIONS = 16          # API limit: parameters with anyOf / type arrays, counted per use of a $ref


def api_schema(node: Any) -> Any:
    """Rewrite our JSON Schema into the subset the Claude API accepts for output_config.format.

    The API does not accept type arrays such as {"type": ["string", "null"]} and allows at most 16
    union-typed parameters per schema; ours has 23 nullable fields. So, for this request only:
    - a nullable plain string becomes a plain string, and "" stands for null (from_api_result turns it
      back into None);
    - other nullable fields (the number, the source enum) become {"anyOf": [{...}, {"type": "null"}]}.
    Everything else (properties, required, $defs, $ref) is kept. schemas/donation.schema.json itself
    stays as it is for the other backend and for local validation.
    """
    if isinstance(node, list):
        return [api_schema(v) for v in node]
    if not isinstance(node, dict):
        return node
    out = {k: api_schema(v) for k, v in node.items() if k != "$schema"}
    types = out.get("type")
    if not isinstance(types, list):
        return out
    non_null = [t for t in types if t != "null"]
    if non_null == ["string"] and "null" in types and "enum" not in out:
        desc = out.get("description", "").rstrip()
        return {**out, "type": "string", "description": f"{desc} {EMPTY_NOTE}".strip()}
    annotations = {k: out.pop(k) for k in _ANNOTATIONS if k in out}
    out.pop("type")
    if "enum" in out:
        out["enum"] = [v for v in out["enum"] if v is not None]
    branches = [{"type": t, **out} for t in non_null] if len(non_null) == 1 else \
        [{"type": t} for t in non_null]          # several non-null types: no shared keywords in our schema
    if "null" in types:
        branches.append({"type": "null"})
    if len(branches) == 1:
        return {**annotations, **branches[0]}
    return {**annotations, "anyOf": branches}


def count_unions(schema: dict[str, Any]) -> int:
    """Union-typed parameters as the API counts them: each use of a $ref counts again."""
    defs = schema.get("$defs", {})

    def walk(n: Any) -> int:
        if isinstance(n, dict):
            if "$ref" in n:
                return walk(defs[n["$ref"].split("/")[-1]])
            here = "anyOf" in n or isinstance(n.get("type"), list)
            return here + sum(walk(v) for k, v in n.items() if k != "$defs")
        if isinstance(n, list):
            return sum(walk(v) for v in n)
        return 0
    return walk(schema)


def from_api_result(data: Any, schema: dict[str, Any]) -> Any:
    """Undo api_schema's "" placeholder: "" becomes None wherever the original schema allows null."""
    defs = schema.get("$defs", {})

    def walk(value: Any, node: Any) -> Any:
        if not isinstance(node, dict):
            return value
        if "$ref" in node:
            return walk(value, defs[node["$ref"].split("/")[-1]])
        types = node.get("type")
        types = types if isinstance(types, list) else [types]
        if value == "" and "null" in types:
            return None
        if isinstance(value, dict):
            props = node.get("properties", {})
            return {k: walk(v, props.get(k)) for k, v in value.items()}
        if isinstance(value, list):
            return [walk(v, node.get("items")) for v in value]
        return value
    return walk(data, schema)


class AnthropicAPIBackend:
    name = "anthropic_api"

    def __init__(self, max_tokens: int = 32000, use_fallbacks: bool = True):
        self.max_tokens = max_tokens
        self.use_fallbacks = use_fallbacks
        self._client = None

    @property
    def client(self):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic()
        return self._client

    def preflight(self) -> None:
        try:
            _ = self.client
        except Exception as e:  # missing credentials etc.
            raise BackendError(f"Anthropic client could not be created: {e}")

    def extract(self, work_dir: Path, image_files: list[str], system_prompt: str,
                schema: dict[str, Any], model: str, effort: str) -> ExtractionResult:
        import anthropic

        content: list[dict[str, Any]] = []
        total = 0
        for fn in image_files:
            media_type, data = image_payload(work_dir / fn)
            total += len(data)
            content.append({"type": "text", "text": f"Image: {fn}"})
            content.append({"type": "image", "source": {"type": "base64", "media_type": media_type, "data": data}})
        if total > MAX_REQUEST_IMAGE_BYTES:
            raise BackendError(f"Images total {total / 1e6:.0f} MB encoded; the API accepts 32 MB per request")
        content.append({"type": "text", "text": USER_INSTRUCTION.format(files=", ".join(image_files))})

        kwargs: dict[str, Any] = dict(
            model=model,
            max_tokens=self.max_tokens,
            system=system_prompt,
            thinking={"type": "adaptive"},
            output_config={"effort": effort, "format": {"type": "json_schema", "schema": None}},
            messages=[{"role": "user", "content": content}],
        )
        if self.use_fallbacks:
            kwargs["betas"] = [FALLBACK_BETA]
            kwargs["fallbacks"] = "default"

        sent = api_schema(schema)
        if count_unions(sent) > MAX_UNIONS:
            raise BackendError(f"Schema has {count_unions(sent)} union-typed fields; the API accepts {MAX_UNIONS}")
        kwargs["output_config"]["format"]["schema"] = sent

        t0 = time.time()
        try:
            with self.client.beta.messages.stream(**kwargs) as stream:
                msg = stream.get_final_message()
        except anthropic.RateLimitError as e:
            raise BackendError(f"Rate limited: {e}")
        except anthropic.APIStatusError as e:
            raise BackendError(f"API error {e.status_code}: {e.message}")
        except anthropic.APIConnectionError as e:
            raise BackendError(f"Could not reach the API: {e}")
        dt = time.time() - t0

        if msg.stop_reason == "refusal":
            raise BackendError(f"Model declined the request: {getattr(msg, 'stop_details', None)}")
        if msg.stop_reason == "max_tokens":
            raise BackendError("Output hit max_tokens before the JSON was complete")
        text = next((b.text for b in msg.content if b.type == "text"), None)
        if text is None:
            raise BackendError(f"No text block in response (stop_reason={msg.stop_reason})")
        try:
            data = from_api_result(json.loads(text), schema)
        except json.JSONDecodeError:
            raise BackendError("Response was not valid JSON")
        u = msg.usage
        usage = Usage(u.input_tokens or 0, u.output_tokens or 0,
                      getattr(u, "cache_read_input_tokens", 0) or 0,
                      getattr(u, "cache_creation_input_tokens", 0) or 0)
        return ExtractionResult(data=data, model=msg.model, usage=usage, duration_s=dt, backend=self.name)
