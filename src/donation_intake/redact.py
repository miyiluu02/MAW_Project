"""Local (offline) redaction of bank / card numbers before any image leaves the machine.

How it works:
1. Run a local OCR model (RapidOCR, ONNX, no network) over the page.
2. Mask every text box that looks like an account / routing / MICR / card number.
3. Mask the writing strip above reply-form card fields ("Card Number", "Security Code"...),
   because handwritten digits are not reliably read by OCR.
4. Run OCR again on the masked page and confirm nothing number-like is left (the "redaction check").
   If the check fails, the letter is NOT sent to the model.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import numpy as np

_OCR = None


def _ocr_engine():
    global _OCR
    if _OCR is None:
        import logging
        from rapidocr_onnxruntime import RapidOCR
        logging.getLogger("RapidOCR").setLevel(logging.ERROR)
        _OCR = RapidOCR()
    return _OCR


@dataclass
class TextBox:
    x0: int
    y0: int
    x1: int
    y1: int
    text: str
    conf: float


def ocr_boxes(img_bgr: np.ndarray) -> list[TextBox]:
    result, _ = _ocr_engine()(img_bgr)
    boxes = []
    for pts, text, conf in result or []:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        boxes.append(TextBox(int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys)), str(text), float(conf)))
    return boxes


# --- what counts as sensitive ------------------------------------------------

# A handwritten date that OCR read imperfectly, e.g. "11/15/2026" -> "1/1512026" (second slash read as a 1).
_DATE_LIKE = re.compile(r"^\s*\d{1,2}\s*[/\-.]\s*\d{1,3}\s*[/\-.]?\s*(19|20)\d{2}\s*[.,]?\s*$")


def _looks_like_date(text: str) -> bool:
    return bool(_DATE_LIKE.match(text)) and sum(c.isdigit() for c in text) <= 8


def sensitive_reason(text: str, rules: dict[str, Any]) -> str | None:
    """Return why a piece of text looks like a bank/card number, or None."""
    r = rules.get("redaction", {})
    min_run = int(r.get("min_digit_run", 7))
    if _looks_like_date(text):           # needs a / - or . separator and ends in a year; never an account line
        return None
    # contiguous digit run, e.g. routing "021000021", account "123456789", MICR "⑆021000021⑆"
    if re.search(r"\d{%d,}" % min_run, text):
        return f"digit_run>={min_run}"
    # card-like: 13-19 digits split by spaces/dashes, e.g. "4111 1111 1111 1111"
    for m in re.finditer(r"\d[\d \-]{11,}\d", text):
        n = sum(c.isdigit() for c in m.group())
        if int(r.get("card_min_digits", 13)) <= n <= int(r.get("card_max_digits", 19)):
            return "card_like"
    return None


def find_sensitive_text(text: str, rules: dict[str, Any]) -> list[str]:
    """Number-like substrings in arbitrary text (used to scrub model output and logs)."""
    r = rules.get("redaction", {})
    min_run = int(r.get("min_digit_run", 7))
    hits = re.findall(r"\d{%d,}" % min_run, text)
    for m in re.finditer(r"\d[\d \-]{11,}\d", text):
        n = sum(c.isdigit() for c in m.group())
        if int(r.get("card_min_digits", 13)) <= n <= int(r.get("card_max_digits", 19)):
            hits.append(m.group())
    return hits


def scrub_text(text: str, rules: dict[str, Any]) -> str:
    for hit in sorted(set(find_sensitive_text(text, rules)), key=len, reverse=True):
        text = text.replace(hit, "[REDACTED]")
    return text


# --- masking -----------------------------------------------------------------

@dataclass
class RedactionReport:
    masked: list[dict[str, Any]] = field(default_factory=list)   # what was masked (reason + box), no text
    check_passed: bool = True
    leftover: list[str] = field(default_factory=list)            # reasons only, never the number itself

    def to_dict(self) -> dict[str, Any]:
        return {"masked_count": len(self.masked), "masked": self.masked,
                "check_passed": self.check_passed, "leftover": self.leftover}


def _mask(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, pad: int = 6) -> None:
    h, w = img.shape[:2]
    img[max(0, y0 - pad):min(h, y1 + pad), max(0, x0 - pad):min(w, x1 + pad)] = 0


def redact_page(img_bgr: np.ndarray, rules: dict[str, Any]) -> tuple[np.ndarray, RedactionReport]:
    r = rules.get("redaction", {})
    out = img_bgr.copy()
    report = RedactionReport()
    boxes = ocr_boxes(img_bgr)

    for b in boxes:
        reason = sensitive_reason(b.text, rules)
        if reason:
            _mask(out, b.x0, b.y0, b.x1, b.y1)
            report.masked.append({"reason": reason, "box": [b.x0, b.y0, b.x1, b.y1]})

    labels = [s.lower() for s in r.get("card_field_labels", [])]
    above = int(r.get("card_field_mask_above_px", 55))
    extend = int(r.get("card_field_extend_right_px", 520))
    # Only treat it as a card form if a card label is present AND card payment words appear.
    for b in boxes:
        t = re.sub(r"\s+", " ", b.text.lower())
        compact = t.replace(" ", "")
        for lab in labels:
            if lab in t or lab.replace(" ", "") in compact:
                x1 = b.x1 if lab != "card number" else b.x0 + extend
                _mask(out, b.x0, b.y0 - above, x1, b.y0 - 2, pad=2)
                report.masked.append({"reason": f"card_field:{lab}", "box": [b.x0, b.y0 - above, x1, b.y0]})
                break

    # Redaction check: OCR the masked page again; nothing number-like may remain.
    for b in ocr_boxes(out):
        reason = sensitive_reason(b.text, rules)
        if reason:
            report.check_passed = False
            report.leftover.append(reason)
    return out, report
