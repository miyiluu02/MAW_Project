"""Microsoft 365 (Graph) sending, with a fake MSAL and a fake HTTP post: nothing leaves the machine."""
import base64
import copy
import email
from datetime import date

import pytest

from donation_intake import m365, notify
from donation_intake.notify import RecipientError, build_message, deliver
from donation_intake.validate import decide

GC = {"auth": "app", "tenant_id_env": "T_ID", "client_id_env": "C_ID", "sender_env": "SENDER",
      "cert_pfx_path_env": "PFX", "cert_passphrase_env": "PFX_PASS", "client_secret_env": "SECRET"}
SECRET_VALUE = "s3cret-value-never-shown"


class FakeResp:
    def __init__(self, status, headers=None, payload=None):
        self.status_code, self.headers, self._payload, self.text = status, headers or {}, payload, ""

    def json(self):
        return self._payload or {}


class FakeMsal:
    """Records how the MSAL apps were built and what they were asked for."""

    def __init__(self, accounts=None, silent=None):
        self.calls, self._accounts, self._silent = [], accounts or [], silent
        outer = self

        class Confidential:
            def __init__(self, client_id, authority, client_credential):
                outer.calls.append(("confidential", client_id, authority, client_credential))

            def acquire_token_for_client(self, scopes):
                outer.calls.append(("for_client", scopes))
                return {"access_token": "tok-app"}

        class Public:
            def __init__(self, client_id, authority, token_cache):
                outer.calls.append(("public", client_id, authority))
                self.cache = token_cache

            def get_accounts(self):
                return outer._accounts

            def acquire_token_silent(self, scopes, account):
                outer.calls.append(("silent", scopes))
                return outer._silent

            def initiate_device_flow(self, scopes):
                outer.calls.append(("device_flow", scopes))
                return {"user_code": "ABC", "message": "Open https://microsoft.com/devicelogin and enter ABC"}

            def acquire_token_by_device_flow(self, flow):
                outer._accounts = [{"username": "sami@example.org"}]
                self.cache.changed = True
                return {"access_token": "tok-user"}

        class Cache:
            def __init__(self):
                self.changed = False

            @property
            def has_state_changed(self):
                return self.changed

            def deserialize(self, s):
                pass

            def serialize(self):
                return "{}"

        self.ConfidentialClientApplication, self.PublicClientApplication = Confidential, Public
        self.SerializableTokenCache = Cache


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("T_ID", "tenant-123")
    monkeypatch.setenv("C_ID", "client-456")
    monkeypatch.setenv("SENDER", "donations@example.org")
    monkeypatch.setenv("SECRET", SECRET_VALUE)
    monkeypatch.delenv("PFX", raising=False)


def test_app_auth_with_secret(env):
    fake = FakeMsal()
    t = m365.get_target(GC, msal_mod=fake)
    assert t.url == "https://graph.microsoft.com/v1.0/users/donations@example.org/sendMail"
    assert t.token == "tok-app" and t.sender == "donations@example.org"
    kind, cid, authority, cred = fake.calls[0]
    assert (cid, authority, cred) == ("client-456", "https://login.microsoftonline.com/tenant-123", SECRET_VALUE)
    assert fake.calls[1] == ("for_client", ["https://graph.microsoft.com/.default"])


def test_app_auth_prefers_certificate(env, monkeypatch):
    monkeypatch.setenv("PFX", "C:/certs/intake.pfx")
    fake = FakeMsal()
    m365.get_target(GC, msal_mod=fake)
    assert fake.calls[0][3] == {"private_key_pfx_path": "C:/certs/intake.pfx"}


def test_missing_setting_names_the_variable_not_a_value(env, monkeypatch):
    monkeypatch.delenv("SECRET")
    with pytest.raises(m365.GraphError, match="M365_CLIENT_SECRET|SECRET"):
        m365.get_target(GC, msal_mod=FakeMsal())


def test_device_code_first_sign_in_then_cached(env, tmp_path):
    gc = {**GC, "auth": "device_code", "token_cache": str(tmp_path / "cache.json")}
    shown = []
    fake = FakeMsal()
    t = m365.get_target(gc, msal_mod=fake, prompt=shown.append)
    assert t.url.endswith("/me/sendMail") and t.token == "tok-user" and t.sender == "sami@example.org"
    assert shown and "devicelogin" in shown[0]
    assert ("device_flow", ["https://graph.microsoft.com/Mail.Send"]) in fake.calls
    assert (tmp_path / "cache.json").exists()

    fake2 = FakeMsal(accounts=[{"username": "sami@example.org"}], silent={"access_token": "tok-cached"})
    shown.clear()
    t2 = m365.get_target(gc, msal_mod=fake2, prompt=shown.append)
    assert t2.token == "tok-cached" and not shown        # no second sign-in


def _message(cfg, reading):
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=date(2026, 12, 8))
    return build_message(candidate=cfg.candidate_name, decision=d, source_name="x.pdf", doc_id="t1",
                         versions={"pipeline_version": "0.1.0", "prompt_hash": "abc", "git_commit": "x"},
                         models={"a": "m1", "b": "m2"}, backend="replay", page_image=None,
                         sender="a@b.c", recipients=["nreimer@massri.wish.org"])


def test_send_mime_posts_the_same_message(cfg, reading):
    msg = _message(cfg, reading)
    seen = {}

    def post(url, data, headers, timeout):
        seen.update(url=url, data=data, headers=headers)
        return FakeResp(202)

    m365.send_mime(msg, m365.GraphTarget("tok", "https://graph/x/sendMail", None), post=post)
    assert seen["headers"] == {"Authorization": "Bearer tok", "Content-Type": "text/plain"}
    sent = email.message_from_bytes(base64.b64decode(seen["data"]))
    assert "Sami Luu" in sent["Subject"]
    assert sent["To"] == "nreimer@massri.wish.org"


def test_send_mime_retries_when_throttled(cfg, reading, monkeypatch):
    monkeypatch.setattr(m365.time, "sleep", lambda s: None)
    replies = [FakeResp(429, {"Retry-After": "1"}), FakeResp(202)]
    m365.send_mime(_message(cfg, reading), m365.GraphTarget("tok", "u", None),
                   post=lambda *a, **k: replies.pop(0))
    assert not replies


def test_send_mime_error_is_readable_and_hides_token(cfg, reading):
    resp = FakeResp(403, payload={"error": {"code": "ErrorAccessDenied", "message": "Access is denied."}})
    with pytest.raises(m365.GraphError) as e:
        m365.send_mime(_message(cfg, reading), m365.GraphTarget("tok-SECRET", "u", None),
                       post=lambda *a, **k: resp)
    assert "ErrorAccessDenied" in str(e.value) and "tok-SECRET" not in str(e.value)


def _graph_cfg(cfg, tmp_path, profile_list):
    c = copy.copy(cfg)
    c.settings = copy.deepcopy(cfg.settings)
    c.recipients = copy.deepcopy(cfg.recipients)
    c.settings["email"].update(mode="graph", outbox_dir=str(tmp_path), profile="test")
    c.recipients["profiles"]["test"] = profile_list
    return c


def test_deliver_graph_checks_recipients_and_sets_sender(cfg, reading, tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(notify.m365, "get_target",
                        lambda gc: m365.GraphTarget("tok", "u", "donations@example.org"))
    monkeypatch.setattr(notify.m365, "send_mime", lambda msg, target: sent.append(msg))
    c = _graph_cfg(cfg, tmp_path, ["nreimer@massri.wish.org"])
    r = deliver(_message(c, reading), cfg=c, doc_id="t1")
    assert r.mode == "graph" and r.recipients == ["nreimer@massri.wish.org"]
    assert sent[0]["From"] == "donations@example.org" and sent[0]["To"] == "nreimer@massri.wish.org"
    assert (tmp_path / "t1.eml").exists()                 # copy of what was sent


def test_deliver_graph_refuses_unlisted_recipient_before_signing_in(cfg, reading, tmp_path, monkeypatch):
    def no_sign_in(gc):
        raise AssertionError("must not sign in")
    monkeypatch.setattr(notify.m365, "get_target", no_sign_in)
    c = _graph_cfg(cfg, tmp_path, ["nreimer@massri.wish.org"])
    c.all_allowed_recipients = lambda: {"someone@else.org"}
    with pytest.raises(RecipientError):
        deliver(_message(c, reading), cfg=c, doc_id="t2")
