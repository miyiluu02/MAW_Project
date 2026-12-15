from .base import BackendError, ExtractionBackend, ExtractionResult, Usage


def make_backend(cfg):
    """Create the backend selected in settings.yaml."""
    name = cfg.backend_name
    if name == "claude_code":
        from .claude_code import ClaudeCodeBackend
        cc = cfg.settings.get("claude_code", {})
        return ClaudeCodeBackend(config_dir=cc.get("config_dir", "~/.claude-personal"),
                                 timeout_s=int(cc.get("timeout_s", 300)),
                                 require_first_party=bool(cc.get("require_first_party", True)),
                                 profile=cc.get("profile", "isolated"))
    if name == "anthropic_api":
        from .anthropic_api import AnthropicAPIBackend
        return AnthropicAPIBackend()
    if name == "replay":
        from .replay import ReplayBackend
        return ReplayBackend(cfg.path(cfg.settings.get("replay_dir", "evals/recordings")))
    raise ValueError(f"Unknown backend '{name}'")


__all__ = ["BackendError", "ExtractionBackend", "ExtractionResult", "Usage", "make_backend"]
