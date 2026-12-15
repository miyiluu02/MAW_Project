"""Runs the fixed steps for one letter: prepare -> read twice -> check -> email -> log."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable

from .audit import AuditLog
from .backends import Usage, make_backend
from .backends.replay import ReplayBackend
from .config import Config, version_info
from .extract import run_both
from .notify import build_message, deliver
from .preprocess import PreparedDoc, prepare
from .validate import FAILED, Decision, Reason, decide


class PrivacyGuardError(RuntimeError):
    pass


@dataclass
class LetterResult:
    source: Path
    doc_id: str
    decision: Decision
    usage: Usage = field(default_factory=Usage)
    est_api_cost_usd: float = 0.0          # measured tokens x planned production model prices
    cli_cost_usd: float = 0.0              # cost Claude Code reports for the model actually used
    duration_s: float = 0.0
    models: dict[str, str] = field(default_factory=dict)
    raw_readings: dict[str, Any] = field(default_factory=dict)
    email_file: Path | None = None
    email_mode: str = ""


def check_privacy_guard(cfg: Config, path: Path) -> None:
    """With the dev backend (personal subscription), only made-up data folders may be processed."""
    if cfg.backend_name != "claude_code":
        return
    allowed = [cfg.path(d).resolve() for d in cfg.settings.get("privacy", {}).get("claude_code_allowed_dirs", [])]
    p = path.resolve()
    if not any(p.is_relative_to(a) for a in allowed):
        raise PrivacyGuardError(
            f"{path} is outside {', '.join(str(a) for a in allowed)}. The claude_code backend may only "
            "process made-up test data. Use backend: anthropic_api for real letters.")


def estimate_cost(cfg: Config, model_key: str, u: Usage) -> float:
    prices = cfg.settings.get("pricing_per_mtok", {}).get(model_key)
    if not prices:
        return 0.0
    return (u.input_tokens * prices["input"] + u.output_tokens * prices["output"]
            + u.cache_read_tokens * prices.get("cache_read", prices["input"])
            + u.cache_write_tokens * prices.get("cache_write", prices["input"])) / 1_000_000


def process_letter(cfg: Config, path: Path, *, backend=None, audit: AuditLog | None = None,
                   send: bool = True, profile: str | None = None, today: date | None = None,
                   log: Callable[[str], None] = print) -> LetterResult:
    t0 = time.time()
    check_privacy_guard(cfg, path)
    backend = backend or make_backend(cfg)
    versions = version_info(cfg)
    started = datetime.now().isoformat(timespec="seconds")

    log(f"[1/5] {path.name}: rendering and blacking out account numbers (local)…")
    rset = cfg.settings.get("render", {})
    doc: PreparedDoc = prepare(path, cfg.path(cfg.settings["paths"]["work_dir"]), cfg.rules,
                               dpi=int(rset.get("dpi", 200)), use_tiles=bool(rset.get("tiles", True)))
    masked = sum(len(r.masked) for r in doc.redaction)
    log(f"      masked {masked} area(s); redaction check {'passed' if doc.redaction_ok else 'FAILED'}")

    usage = Usage()
    models: dict[str, str] = {}
    raw: dict[str, Any] = {}
    cost = 0.0
    cli_cost = 0.0
    if not doc.redaction_ok:
        decision = Decision(FAILED, [Reason("REDACTION_CHECK_FAILED", "privacy",
                                            "A number-like text was still visible after redaction; "
                                            "the letter was not sent to the model")])
    else:
        if isinstance(backend, ReplayBackend):
            backend.current_key = path.stem
        backend.preflight()
        log(f"[2/5] reading the letter twice, independently ({backend.name})…")
        outcomes = run_both(cfg, backend, doc)
        readings, errors = {}, {}
        for name, oc in outcomes.items():
            ex = cfg.settings["extractors"][name]
            if oc.result:
                readings[name] = oc.result.data
                raw[name] = oc.result.data
                usage = usage.add(oc.result.usage)
                models[name] = oc.result.model
                cost += estimate_cost(cfg, ex["model_api"], oc.result.usage)
                cli_cost += float(oc.result.extra.get("cli_cost_usd") or 0)
                log(f"      reader {name.upper()} ({oc.result.model}) done in {oc.result.duration_s:.0f}s")
            else:
                readings[name] = None
                errors[name] = oc.error or "unknown error"
                log(f"      reader {name.upper()} FAILED: {oc.error}")
        log("[3/5] comparing readings and checking rules…")
        decision = decide(readings, cfg.rules, today=today, errors=errors)
    log(f"      → {decision.status}")
    for r in decision.reasons:
        log(f"        {r.code} [{r.field}]: {r.message}")

    result = LetterResult(source=path, doc_id=doc.doc_id, decision=decision, usage=usage,
                          est_api_cost_usd=round(cost, 4), cli_cost_usd=round(cli_cost, 4),
                          duration_s=0.0, models=models, raw_readings=raw)

    # keep the machine-readable result next to the redacted images (git-ignored work dir)
    (doc.work_dir / "result.json").write_text(json.dumps({
        "doc_id": doc.doc_id, "source": str(path), "decision": decision.to_dict(), "readings": raw,
        "models": models, "versions": versions, "redaction": [r.to_dict() for r in doc.redaction],
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    if send:
        log("[4/5] writing the email…")
        page_img = doc.work_dir / doc.full_page_files[0] if doc.full_page_files else None
        msg = build_message(candidate=cfg.candidate_name, decision=decision, source_name=path.name,
                            doc_id=doc.doc_id, versions=versions, models=models, backend=backend.name,
                            page_image=page_img, sender="donation-intake@localhost",
                            recipients=cfg.recipient_list(profile))
        sent = deliver(msg, cfg=cfg, doc_id=doc.doc_id, profile=profile)
        result.email_file, result.email_mode = sent.outbox_file, sent.mode
        log(f"      {sent.mode}: {', '.join(sent.recipients) or 'no recipients'} → {sent.outbox_file}")
        log(f"      subject: {msg['Subject']}")

    result.duration_s = round(time.time() - t0, 1)
    if audit:
        audit.record({
            "doc_id": doc.doc_id, "file_sha256": doc.sha256, "started_at": started,
            "status": decision.status, "reason_codes": sorted({r.code for r in decision.reasons}),
            "redaction_masked": masked, "redaction_check_passed": int(doc.redaction_ok),
            "backend": backend.name, "models": models, **versions,
            "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens,
            "cache_read_tokens": usage.cache_read_tokens, "est_api_cost_usd": result.est_api_cost_usd,
            "duration_s": result.duration_s, "email_mode": result.email_mode,
            "recipients_count": len(cfg.recipient_list(profile)) if send else 0,
        })
    log(f"[5/5] logged. {result.duration_s:.0f}s, est. API cost ${result.est_api_cost_usd:.3f}")
    return result
