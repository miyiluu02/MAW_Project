"""Privacy checks: numbers are masked before images leave the machine, and never reach emails or logs."""
import copy
import json
from datetime import date
from pathlib import Path

import cv2
import numpy as np
import pytest

from donation_intake.audit import AuditLog
from donation_intake.pipeline import PrivacyGuardError, check_privacy_guard
from donation_intake.redact import find_sensitive_text, ocr_boxes, redact_page, scrub_text, sensitive_reason
from donation_intake.validate import decide

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("text,hit", [
    ("021000021", True),               # routing number
    ("C021000021C 123456789", True),   # MICR as OCR tends to read it
    ("4111 1111 1111 1111", True),     # card number
    ("4111-1111-1111-1111", True),
    ("10-31-2026", False),             # a date is fine
    ("PH. 978-555-0100", False),       # phone split by dashes is not masked
    ("ZIP 01886", False),
    ("IND5988", False),                # staff mark
])
def test_sensitive_patterns(text, hit, cfg):
    assert (sensitive_reason(text, cfg.rules) is not None) is hit


def test_scrub_text(cfg):
    assert "4111" not in scrub_text("card 4111 1111 1111 1111 thanks", cfg.rules)
    assert scrub_text("Jane Doe", cfg.rules) == "Jane Doe"


def _synthetic_check() -> np.ndarray:
    img = np.full((500, 1400, 3), 255, np.uint8)
    cv2.putText(img, "PAY TO THE ORDER OF Make-A-Wish", (40, 120), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 2)
    cv2.putText(img, "MEMO In memory of Jane", (40, 260), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 2)
    cv2.putText(img, "021000021 123456789 0101", (40, 430), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (0, 0, 0), 3)
    return img


def test_redaction_masks_micr_line_and_keeps_memo(cfg):
    img = _synthetic_check()
    before = [b.text for b in ocr_boxes(img)]
    assert any(sensitive_reason(t, cfg.rules) for t in before), before   # OCR does see the number
    out, report = redact_page(img, cfg.rules)
    assert report.check_passed and report.masked
    after = " ".join(b.text for b in ocr_boxes(out))
    assert not find_sensitive_text(after, cfg.rules)
    assert "memory" in after.lower()                                       # memo still readable


def test_number_in_model_output_never_reaches_record(reading, cfg):
    reading["reader_notes"] = "Account 123456789 visible"
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=date(2026, 12, 8))
    assert "PRIVACY_NUMBER_IN_OUTPUT" in {r.code for r in d.reasons}
    assert "123456789" not in json.dumps(d.record)
    assert "123456789" not in json.dumps(d.readings)


def test_audit_log_has_no_donor_details(tmp_path):
    log = AuditLog(tmp_path / "audit.db")
    log.record({"doc_id": "x", "file_sha256": "abc", "started_at": "t", "status": "AUTO_OK",
                "reason_codes": ["ADDRESS_UNVERIFIED"]})
    cols = set(log.all_rows()[0])
    assert not cols & {"donor_name", "address", "amount", "tributes", "verbatim"}


def test_dev_backend_only_on_made_up_data(cfg):
    check_privacy_guard(cfg, ROOT / "samples" / "Donation-scan.pdf")       # allowed
    with pytest.raises(PrivacyGuardError):
        check_privacy_guard(cfg, ROOT / "docs" / "Instructions for the test.pdf")

@pytest.mark.parametrize("profile", ["isolated", "ambient"])
def test_cli_child_gets_no_debugger_or_other_account(profile, monkeypatch):
    from donation_intake.backends.claude_code import ClaudeCodeBackend
    monkeypatch.setenv("BUN_INSPECT", "ws://127.0.0.1:9223/")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://example.invalid")
    env = ClaudeCodeBackend(config_dir="~/.claude-personal", profile=profile).env()
    assert "BUN_INSPECT" not in env
    assert ("ANTHROPIC_BASE_URL" in env) == (profile == "ambient")


@pytest.mark.parametrize("text,hit", [
    ("1/1512026", False),            # OCR of a handwritten 11/15/2026 with one slash lost
    ("11/15/2026", False), ("12-02-2026", False),
    ("1/15120261", True),            # too many digits for a date
    ("021000021/2026", True),        # a routing number next to a year is still a number
    ("C123456780C 000123456789A 3307", True),
])
def test_dates_are_not_account_numbers(text, hit, cfg):
    assert (sensitive_reason(text, cfg.rules) is not None) == hit
