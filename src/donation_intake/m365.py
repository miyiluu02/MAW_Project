"""Send the finished email through Microsoft 365 (Microsoft Graph `sendMail`).

The message built by notify.build_message (plain text + HTML + inline scan image) is sent unchanged as
MIME, so what Graph sends is byte-for-byte what dry_run writes to outbox/.

Two ways to sign in (config/settings.yaml -> email.graph.auth):

  app          production. An app registration in the organisation's Microsoft Entra ID, given Mail.Send
               for the one sending mailbox only through Exchange Online RBAC for Applications (NOT the
               tenant-wide Mail.Send grant in Entra, which would let it send as anyone). Credential =
               certificate (.pfx, preferred) or client secret. Runs unattended; nobody has to sign in.
  device_code  demo / pilot. The *delegated* permission Mail.Send: a person signs in once in a browser
               (code shown in the terminal) and mail is sent as that person. The token is cached in the
               user's home folder, never in the repository.

Only names of environment variables live in the settings file; values are never printed or logged.
"""
from __future__ import annotations

import base64
import os
import time
from dataclasses import dataclass
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Callable

GRAPH = "https://graph.microsoft.com/v1.0"
APP_SCOPE = ["https://graph.microsoft.com/.default"]
DELEGATED_SCOPE = ["https://graph.microsoft.com/Mail.Send"]
MAX_MIME_BYTES = 3_500_000        # Graph rejects request bodies over 4 MB; base64 adds a third


class GraphError(RuntimeError):
    pass


def _env(gc: dict[str, Any], key: str, required: bool = True) -> str | None:
    name = gc.get(key)
    value = os.environ.get(name) if name else None
    if required and not value:
        raise GraphError(f"Set the environment variable {name or '(' + key + ' not configured)'} "
                         f"to send through Microsoft 365 (see config/settings.yaml -> email.graph)")
    return value


@dataclass
class GraphTarget:
    token: str
    url: str          # .../users/{mailbox}/sendMail (app) or .../me/sendMail (device_code)
    sender: str | None


def _authority(gc: dict[str, Any]) -> str:
    return f"https://login.microsoftonline.com/{_env(gc, 'tenant_id_env')}"


def _app_target(gc: dict[str, Any], msal_mod) -> GraphTarget:
    client_id = _env(gc, "client_id_env")
    mailbox = _env(gc, "sender_env")
    pfx = _env(gc, "cert_pfx_path_env", required=False)
    if pfx:
        cred: Any = {"private_key_pfx_path": pfx}
        passphrase = _env(gc, "cert_passphrase_env", required=False)
        if passphrase:
            cred["passphrase"] = passphrase
    else:
        cred = _env(gc, "client_secret_env")
    app = msal_mod.ConfidentialClientApplication(client_id, authority=_authority(gc), client_credential=cred)
    result = app.acquire_token_for_client(scopes=APP_SCOPE)
    return GraphTarget(_token_or_raise(result), f"{GRAPH}/users/{mailbox}/sendMail", mailbox)


def _device_code_target(gc: dict[str, Any], msal_mod, prompt: Callable[[str], None]) -> GraphTarget:
    cache_path = Path(os.path.expanduser(gc.get("token_cache", "~/.donation-intake/msal_cache.json")))
    cache = msal_mod.SerializableTokenCache()
    if cache_path.exists():
        cache.deserialize(cache_path.read_text(encoding="utf-8"))
    app = msal_mod.PublicClientApplication(_env(gc, "client_id_env"), authority=_authority(gc),
                                           token_cache=cache)
    result = None
    accounts = app.get_accounts()
    if accounts:
        result = app.acquire_token_silent(DELEGATED_SCOPE, account=accounts[0])
    if not result:
        flow = app.initiate_device_flow(scopes=DELEGATED_SCOPE)
        if "user_code" not in flow:
            raise GraphError(f"Could not start Microsoft sign-in: {flow.get('error_description', flow.get('error'))}")
        prompt(flow["message"])          # "To sign in, use a web browser to open ... and enter the code ..."
        result = app.acquire_token_by_device_flow(flow)
    token = _token_or_raise(result)
    accounts = app.get_accounts()
    sender = (accounts[0].get("username") if accounts else None) or \
        (result.get("id_token_claims") or {}).get("preferred_username")
    if cache.has_state_changed:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(cache.serialize(), encoding="utf-8")
        try:
            os.chmod(cache_path, 0o600)
        except OSError:
            pass
    return GraphTarget(token, f"{GRAPH}/me/sendMail", sender)


def _token_or_raise(result: dict[str, Any] | None) -> str:
    if not result or "access_token" not in result:
        result = result or {}
        raise GraphError(f"Microsoft sign-in failed: {result.get('error')}: {result.get('error_description')}")
    return result["access_token"]


def get_target(gc: dict[str, Any], *, msal_mod=None, prompt: Callable[[str], None] = print) -> GraphTarget:
    if msal_mod is None:
        import msal as msal_mod  # imported here so dry_run never needs it
    auth = gc.get("auth", "app")
    needed = ["tenant_id_env", "client_id_env"] + (["sender_env"] if auth == "app" else [])
    missing = [gc.get(k) or k for k in needed if not (gc.get(k) and os.environ.get(gc[k]))]
    if missing:
        raise GraphError(f"Set the environment variable(s) {', '.join(missing)} to send through Microsoft 365 "
                         f"(names come from config/settings.yaml -> email.graph)")
    if auth == "app":
        return _app_target(gc, msal_mod)
    if auth == "device_code":
        return _device_code_target(gc, msal_mod, prompt)
    raise GraphError(f"Unknown email.graph.auth {auth!r} (use app or device_code)")


def send_mime(msg: EmailMessage, target: GraphTarget, *, post=None, retries: int = 3) -> None:
    """POST the MIME message to Graph. Recipients come from the message's own To header."""
    if post is None:
        import requests
        post = requests.post
    body = base64.b64encode(bytes(msg))
    if len(body) > MAX_MIME_BYTES:
        raise GraphError(f"Email is {len(body) / 1e6:.1f} MB encoded; Microsoft Graph accepts up to 4 MB")
    headers = {"Authorization": f"Bearer {target.token}", "Content-Type": "text/plain"}
    for attempt in range(retries):
        r = post(target.url, data=body, headers=headers, timeout=60)
        if r.status_code == 202:
            return
        if r.status_code in (429, 503, 504) and attempt < retries - 1:
            time.sleep(min(int(r.headers.get("Retry-After", "5") or 5), 60))
            continue
        try:
            err = r.json().get("error", {})
            detail = f"{err.get('code')}: {err.get('message')}"
        except Exception:
            detail = (r.text or "")[:300]
        raise GraphError(f"Microsoft Graph sendMail failed ({r.status_code}) {detail}")
