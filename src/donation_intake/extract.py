"""Steps 2-3 – two independent extractions, run in parallel, each validated against the schema."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

import jsonschema

from .backends import BackendError, ExtractionResult
from .backends.replay import ReplayBackend
from .config import Config
from .preprocess import PreparedDoc


@dataclass
class ExtractorOutcome:
    name: str
    result: ExtractionResult | None
    error: str | None = None
    attempts: int = 0


def schema_for_model(schema: dict[str, Any]) -> dict[str, Any]:
    """Plain, self-contained schema for the model: no $schema dialect tag, $refs inlined.
    (The Claude Code CLI validator and API structured outputs accept this form most reliably.)"""
    defs = schema.get("$defs", {})

    def walk(node):
        if isinstance(node, dict):
            if "$ref" in node:
                name = node["$ref"].split("/")[-1]
                return walk(defs[name])
            return {k: walk(v) for k, v in node.items() if k not in ("$schema", "$defs")}
        if isinstance(node, list):
            return [walk(x) for x in node]
        return node

    return walk(schema)


def _model_for(cfg: Config, ex: dict[str, Any]) -> str:
    return ex["model_api"] if cfg.backend_name == "anthropic_api" else ex["model_claude_code"]


def run_one(cfg: Config, backend, doc: PreparedDoc, name: str, max_attempts: int = 2) -> ExtractorOutcome:
    ex = cfg.settings["extractors"][name]
    last_err = None
    for attempt in range(1, max_attempts + 1):
        try:
            kwargs = dict(work_dir=doc.work_dir, image_files=doc.image_files,
                          system_prompt=cfg.prompts[name], schema=schema_for_model(cfg.schema),
                          model=_model_for(cfg, ex), effort=ex.get("effort", "high"))
            if isinstance(backend, ReplayBackend):
                kwargs["extractor"] = name
            res = backend.extract(**kwargs)
            jsonschema.validate(res.data, cfg.schema)
            return ExtractorOutcome(name, res, attempts=attempt)
        except jsonschema.ValidationError as e:
            last_err = f"schema: {e.message}"
        except BackendError as e:
            last_err = str(e)
    return ExtractorOutcome(name, None, error=last_err, attempts=max_attempts)


def run_both(cfg: Config, backend, doc: PreparedDoc) -> dict[str, ExtractorOutcome]:
    names = list(cfg.settings["extractors"])
    with ThreadPoolExecutor(max_workers=len(names)) as pool:
        futures = {n: pool.submit(run_one, cfg, backend, doc, n) for n in names}
        return {n: f.result() for n, f in futures.items()}
