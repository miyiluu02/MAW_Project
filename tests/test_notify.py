import copy
from datetime import date

import pytest

from donation_intake.notify import RecipientError, build_message, check_recipients, subject_line
from donation_intake.validate import decide

TODAY = date(2026, 12, 8)
VERSIONS = {"pipeline_version": "0.1.0", "prompt_hash": "abc", "git_commit": "deadbee"}


def test_subject_contains_candidate_name(reading, cfg):
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    s = subject_line(cfg.candidate_name, d, "x.pdf")
    assert "Sami Luu" in s and "John Doe" in s and "$75.00" in s and "NEEDS REVIEW" not in s


def test_review_subject(reading, cfg):
    reading["address"]["zip"] = "99999"
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    s = subject_line(cfg.candidate_name, d, "x.pdf")
    assert s.startswith("[Sami Luu] ⚠ NEEDS REVIEW")


def test_only_allowlisted_recipients(cfg):
    allow = cfg.all_allowed_recipients()
    assert check_recipients(["nreimer@massri.wish.org"], allow) == ["nreimer@massri.wish.org"]
    with pytest.raises(RecipientError):
        check_recipients(["x@evil.com"], allow)
    with pytest.raises(RecipientError):
        check_recipients([], allow)
    with pytest.raises(RecipientError):
        check_recipients(["not-an-address"], allow | {"not-an-address"})


def test_tribute_text_is_verbatim_in_email(reading, cfg):
    reading["tributes"][0]["verbatim"] = "in loving memery of Grandma Rose"
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    msg = build_message(candidate=cfg.candidate_name, decision=d, source_name="x.pdf", doc_id="t1",
                        versions=VERSIONS, models={"a": "m1", "b": "m2"}, backend="replay",
                        page_image=None, sender="a@b.c", recipients=["nreimer@massri.wish.org"])
    html = msg.get_body(preferencelist=("html",)).get_content()
    text = msg.get_body(preferencelist=("plain",)).get_content()
    assert "in loving memery of Grandma Rose" in html     # misspelling kept
    assert "in loving memery of Grandma Rose" in text


def test_dry_run_html_preview_shows_the_scanned_letter(reading, cfg, tmp_path):
    """A browser cannot follow the email's cid: link, so the saved .html carries the image itself."""
    import base64

    import cv2
    import numpy as np

    from donation_intake.notify import deliver

    page = tmp_path / "page1_full.png"
    cv2.imwrite(str(page), np.full((400, 300, 3), 255, np.uint8))
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    msg = build_message(candidate=cfg.candidate_name, decision=d, source_name="x.pdf", doc_id="t1",
                        versions=VERSIONS, models={"a": "m1", "b": "m2"}, backend="replay",
                        page_image=page, sender="a@b.c", recipients=[])
    c = copy.deepcopy(cfg)
    c.settings["email"].update(mode="dry_run", outbox_dir=str(tmp_path / "outbox"))
    deliver(msg, cfg=c, doc_id="t1", profile="dev")
    preview = (tmp_path / "outbox" / "t1.html").read_text(encoding="utf-8")
    assert "cid:" not in preview
    src = preview.split("src='data:image/jpeg;base64,")[1].split("'")[0]
    assert cv2.imdecode(np.frombuffer(base64.b64decode(src), np.uint8), cv2.IMREAD_COLOR) is not None
    assert "cid:" in msg.get_body(preferencelist=("html",)).get_content()   # the email itself is unchanged


def test_email_shows_date_received_and_written_date(reading, cfg):
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    msg = build_message(candidate=cfg.candidate_name, decision=d, source_name="x.pdf", doc_id="t1",
                        versions=VERSIONS, models={"a": "m1", "b": "m2"}, backend="replay",
                        page_image=None, sender="a@b.c", recipients=["nreimer@massri.wish.org"])
    text = msg.get_body(preferencelist=("plain",)).get_content()
    assert "2026-12-08 (date processed); dated on the check / letter: 2026-10-31" in text
    assert msg["Subject"].endswith("— 2026-12-08")
