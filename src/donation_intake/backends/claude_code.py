"""Development / demo backend: calls the Claude Code CLI (`claude -p`) with an isolated personal login.

Why isolated: Claude Code on a machine may be configured for another account (for example a company
account in ~/.claude/settings.json). This backend runs `claude` with its own
CLAUDE_CONFIG_DIR and strips provider/API-key environment variables, then refuses to run unless that
isolated login is a first-party Anthropic (claude.ai subscription) login.

Use with made-up data only: subscription usage falls under consumer terms. Production uses the API backend.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from .base import BackendError, ExtractionResult, Usage, USER_INSTRUCTION

# Environment variables that would route Claude Code to another provider or account.
_STRIP_PREFIXES = ("ANTHROPIC_", "CLAUDE_CODE_USE_", "VERTEX_", "CLOUD_ML_", "GOOGLE_")

# Debugger settings inherited from a parent Claude Code / IDE session. With BUN_INSPECT set, every
# `claude -p` child opens a debugger on the same port, so two readers running at once collide
# ("Failed to start server. Is port 9223 in use?").
_DEBUG_VARS = ("BUN_INSPECT", "BUN_INSPECT_CONNECT_TO", "BUN_INSPECT_BRK", "BUN_INSPECT_WAIT", "NODE_OPTIONS")


def _without_debug(env: dict[str, str]) -> dict[str, str]:
    return {k: v for k, v in env.items() if k.upper() not in _DEBUG_VARS}


def isolated_env(config_dir: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(_STRIP_PREFIXES)}
    env["CLAUDE_CONFIG_DIR"] = str(Path(config_dir).expanduser())
    return env


class ClaudeCodeBackend:
    name = "claude_code"

    def __init__(self, config_dir: str = "~/.claude-personal", timeout_s: int = 300,
                 require_first_party: bool = True, claude_bin: str | None = None,
                 profile: str = "isolated"):
        # profile "isolated": own CLAUDE_CONFIG_DIR, provider env stripped (demo / test-set runs)
        # profile "ambient":  the machine's normal Claude Code setup as-is (development only)
        if profile not in ("isolated", "ambient"):
            raise ValueError(f"Unknown claude_code profile {profile!r}")
        self.profile = profile
        self.config_dir = config_dir
        self.timeout_s = timeout_s
        self.require_first_party = require_first_party
        self.claude_bin = claude_bin or shutil.which("claude") or "claude"
        self._checked = False

    def env(self) -> dict[str, str]:
        env = isolated_env(self.config_dir) if self.profile == "isolated" else dict(os.environ)
        return _without_debug(env)

    def auth_status(self) -> dict[str, Any]:
        out = subprocess.run([self.claude_bin, "auth", "status"], env=self.env(),
                             capture_output=True, text=True, encoding="utf-8", timeout=60)
        try:
            return json.loads(out.stdout)
        except json.JSONDecodeError:
            raise BackendError(f"Could not read `claude auth status`: {out.stdout[:300]} {out.stderr[:300]}")

    def preflight(self) -> None:
        if self._checked:
            return
        st = self.auth_status()
        self.provider = st.get("apiProvider", "unknown")
        if self.profile == "ambient":
            if not st.get("loggedIn"):
                raise BackendError(f"Claude Code is not signed in: {st}")
            self._checked = True
            return
        if not st.get("loggedIn"):
            raise BackendError(
                "The isolated Claude Code login is not signed in. Run once:\n"
                f"  CLAUDE_CONFIG_DIR={self.config_dir} claude auth login\n"
                "and sign in with your personal Claude account.")
        if self.require_first_party and (st.get("apiProvider") != "firstParty"
                                          or st.get("authMethod") in ("third_party", "none")):
            raise BackendError(f"Isolated Claude Code login is not a first-party Anthropic login: {st}")
        self._checked = True

    def extract(self, work_dir: Path, image_files: list[str], system_prompt: str,
                schema: dict[str, Any], model: str, effort: str) -> ExtractionResult:
        self.preflight()
        prompt = USER_INSTRUCTION.format(files=", ".join(f"./{f}" for f in image_files)) + \
            " Use the Read tool to open each file."
        cmd = [self.claude_bin, "-p", prompt,
               "--model", model,
               "--effort", effort,
               "--system-prompt", system_prompt,
               "--json-schema", json.dumps(schema),
               "--output-format", "json",
               "--tools", "Read",               # least privilege: can only read files
               "--no-session-persistence"]
        t0 = time.time()
        try:
            proc = subprocess.run(cmd, cwd=work_dir, env=self.env(),
                                  capture_output=True, text=True, encoding="utf-8",
                                  timeout=self.timeout_s)
        except subprocess.TimeoutExpired:
            raise BackendError(f"claude -p timed out after {self.timeout_s}s")
        dt = time.time() - t0
        try:
            res = json.loads(proc.stdout)
        except json.JSONDecodeError:
            raise BackendError(f"claude -p returned non-JSON (exit {proc.returncode}): "
                               f"{proc.stdout[:400]} {proc.stderr[:400]}")
        if res.get("is_error") or res.get("subtype") != "success":
            raise BackendError(f"claude -p error: {res.get('subtype')} {str(res.get('result'))[:400]}")
        data = res.get("structured_output")
        if data is None:
            try:
                data = json.loads(res.get("result") or "")
            except json.JSONDecodeError:
                raise BackendError("claude -p returned no structured output")
        usage = Usage()
        models = []
        for mname, mu in (res.get("modelUsage") or {}).items():
            models.append(mname)
            usage = usage.add(Usage(int(mu.get("inputTokens", 0)), int(mu.get("outputTokens", 0)),
                                    int(mu.get("cacheReadInputTokens", 0)),
                                    int(mu.get("cacheCreationInputTokens", 0))))
        return ExtractionResult(
            data=data, model=",".join(models) or model, usage=usage, duration_s=dt, backend=self.name,
            extra={"num_turns": res.get("num_turns"), "cli_cost_usd": res.get("total_cost_usd"),
                   "provider": getattr(self, "provider", "unknown"), "profile": self.profile})
