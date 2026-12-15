"""Loading settings, rules, recipients and prompts; version information."""
from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from . import __version__

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_yaml(path: Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@dataclass
class Config:
    settings: dict[str, Any]
    rules: dict[str, Any]
    recipients: dict[str, Any]
    schema: dict[str, Any]
    root: Path = REPO_ROOT
    prompts: dict[str, str] = field(default_factory=dict)  # extractor name -> full system prompt

    # --- convenience -------------------------------------------------------
    @property
    def backend_name(self) -> str:
        return self.settings.get("backend", "claude_code")

    @property
    def candidate_name(self) -> str:
        return self.settings["candidate_name"]

    def path(self, rel: str) -> Path:
        p = Path(rel).expanduser()
        return p if p.is_absolute() else self.root / p

    def recipient_list(self, profile: str | None = None) -> list[str]:
        profile = profile or self.settings["email"]["profile"]
        profiles = self.recipients.get("profiles", {})
        if profile not in profiles:
            raise KeyError(f"Recipient profile '{profile}' not found in config/recipients.yaml "
                           f"(available: {', '.join(profiles)})")
        return list(profiles[profile] or [])

    def all_allowed_recipients(self) -> set[str]:
        out: set[str] = set()
        for lst in self.recipients.get("profiles", {}).values():
            out.update(a.strip().lower() for a in (lst or []))
        return out

    def prompt_hash(self) -> str:
        h = hashlib.sha256()
        for name in sorted(self.prompts):
            h.update(name.encode())
            h.update(self.prompts[name].encode("utf-8"))
        h.update(json.dumps(self.schema, sort_keys=True).encode())
        return h.hexdigest()[:10]


def load_config(root: Path | None = None, overrides: dict[str, Any] | None = None) -> Config:
    root = root or REPO_ROOT
    settings = _load_yaml(root / "config" / "settings.yaml")
    for key, value in (overrides or {}).items():
        # dotted keys, e.g. {"email.mode": "smtp"}
        node = settings
        parts = key.split(".")
        for p in parts[:-1]:
            node = node.setdefault(p, {})
        node[parts[-1]] = value
    rules = _load_yaml(root / "config" / "rules.yaml")
    recipients = _load_yaml(root / "config" / "recipients.yaml")
    with open(root / "schemas" / "donation.schema.json", encoding="utf-8") as f:
        schema = json.load(f)
    shared = (root / "prompts" / "field_rules.md").read_text(encoding="utf-8")
    prompts = {}
    for name, ex in settings["extractors"].items():
        intro = (root / ex["prompt"]).read_text(encoding="utf-8")
        prompts[name] = intro.strip() + "\n\n" + shared.strip() + "\n"
    return Config(settings=settings, rules=rules, recipients=recipients, schema=schema,
                  root=root, prompts=prompts)


def git_commit(root: Path = REPO_ROOT) -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=root,
                             capture_output=True, text=True, timeout=10)
        commit = out.stdout.strip() or "unknown"
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=root,
                               capture_output=True, text=True, timeout=10).stdout.strip()
        return commit + ("-dirty" if dirty else "")
    except Exception:
        return "unknown"


def version_info(cfg: Config) -> dict[str, str]:
    return {
        "pipeline_version": __version__,
        "prompt_hash": cfg.prompt_hash(),
        "git_commit": git_commit(cfg.root),
    }
