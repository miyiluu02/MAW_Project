"""Step 6 – build and send the email. No model involved: values are filled into a fixed template.

Recipients come only from config/recipients.yaml. The model never sees or chooses them.
"""
from __future__ import annotations

import base64
import html
import os
import re
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import make_msgid
from pathlib import Path
from typing import Any

import cv2

from . import m365
from .validate import AUTO_OK, FAILED, NEEDS_REVIEW, Decision

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")

FIELD_LABELS = [
    ("donor_name", "Donor full name"),
    ("address", "Donor address"),
    ("amount", "Donation amount"),
    ("donation_date", "Donation date (date received)"),
    ("frequency", "Frequency"),
    ("tributes", "\"In memory of\" / tribute text (word for word)"),
]


class RecipientError(ValueError):
    pass


def check_recipients(addresses: list[str], allowlist: set[str]) -> list[str]:
    """Every address must be well-formed and listed in recipients.yaml."""
    if not addresses:
        raise RecipientError("No recipients configured for this profile (config/recipients.yaml)")
    out = []
    for a in addresses:
        a = a.strip()
        if not _EMAIL_RE.match(a):
            raise RecipientError(f"Not a valid email address: {a!r}")
        if a.lower() not in allowlist:
            raise RecipientError(f"{a} is not in config/recipients.yaml")
        out.append(a)
    return out


def _money(v: Any) -> str:
    return f"${v:,.2f}" if isinstance(v, (int, float)) else "—"


def subject_line(candidate: str, decision: Decision, source_name: str) -> str:
    r = decision.record
    name = r.get("donor_name") or "Unknown donor"
    if decision.status == FAILED:
        return f"[{candidate}] ⚠ COULD NOT PROCESS — Donation letter {source_name}"
    base = f"Donation Entry — {name} — {_money(r.get('amount'))}"
    if decision.status == NEEDS_REVIEW:
        return f"[{candidate}] ⚠ NEEDS REVIEW — {base}"
    return f"[{candidate}] {base} — {r.get('donation_date') or 'no date'}"


def _field_value_html(fname: str, r: dict[str, Any]) -> str:
    e = html.escape
    if fname == "donor_name":
        return e(r.get("donor_name") or "—")
    if fname == "address":
        return e(r.get("address_text") or "—")
    if fname == "amount":
        return e(_money(r.get("amount")))
    if fname == "donation_date":
        src = r.get("donation_date_source")
        written = r.get("written_date")
        return (e(r.get("donation_date") or "—") + (f" ({e(src)})" if src else "")
                + f"<div style='color:#666;font-size:12px'>dated on the check / letter: {e(written or 'none found')}</div>")
    if fname == "frequency":
        f = r.get("frequency") or "—"
        return e(f + (" (no recurring wording found)" if r.get("frequency_inferred") else ""))
    if fname == "tributes":
        tribs = r.get("tributes") or []
        if not tribs:
            return "None found"
        items = []
        for t in tribs:
            kind = "In memory of" if t["type"] == "in_memory_of" else "In honor of"
            label = f" (printed label: “{e(t['printed_label'])}”)" if t.get("printed_label") else ""
            items.append(f"<div style='margin:4px 0'><b>{kind}</b> — from {e(t.get('source') or 'letter')}{label}"
                         f"<div style='font-family:Georgia,serif;font-size:15px;background:#f6f6f6;"
                         f"border-left:3px solid #888;padding:4px 8px;margin-top:2px'>"
                         f"“{e(t.get('verbatim') or '')}”</div></div>")
        return "".join(items)
    return "—"


def _field_value_text(fname: str, r: dict[str, Any]) -> str:
    if fname == "tributes":
        tribs = r.get("tributes") or []
        if not tribs:
            return "None found"
        return "\n".join(f"    - {'In memory of' if t['type'] == 'in_memory_of' else 'In honor of'} "
                         f"[{t.get('source')}]: \"{t.get('verbatim')}\"" for t in tribs)
    if fname == "donation_date":
        src = r.get("donation_date_source")
        return (f"{r.get('donation_date') or '—'}" + (f" ({src})" if src else "")
                + f"; dated on the check / letter: {r.get('written_date') or 'none found'}")
    return re.sub(r"<[^>]+>", "", html.unescape(_field_value_html(fname, r)))


def build_message(*, candidate: str, decision: Decision, source_name: str, doc_id: str,
                  versions: dict[str, str], models: dict[str, str], backend: str,
                  page_image: Path | None, sender: str, recipients: list[str]) -> EmailMessage:
    r = decision.record
    flagged = decision.flagged_fields()
    msg = EmailMessage()
    msg["Subject"] = subject_line(candidate, decision, source_name)
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)

    # ---- plain text --------------------------------------------------------
    lines = [f"Status: {decision.status}", f"Letter: {source_name}", ""]
    if decision.status != FAILED:
        for fname, label in FIELD_LABELS:
            mark = " [CHECK]" if fname in flagged else ""
            agree = decision.agreement.get(fname)
            agree_txt = "" if agree is None else (" (both readings agree)" if agree else " (READINGS DIFFER)")
            lines.append(f"{label}{mark}{agree_txt}:\n  {_field_value_text(fname, r)}")
    if decision.reasons:
        lines += ["", "Why this needs a person:"] + [f"  - {x.message}" for x in decision.reasons]
    lines += ["", f"Processing ID: {doc_id} | version {versions['pipeline_version']} | prompts {versions['prompt_hash']}"
              f" | code {versions['git_commit']} | backend {backend} | models A={models.get('a')} B={models.get('b')}"]
    msg.set_content("\n".join(lines))

    # ---- HTML ----------------------------------------------------------------
    e = html.escape
    status_color = {AUTO_OK: "#1a7f37", NEEDS_REVIEW: "#b7791f", FAILED: "#c62828"}[decision.status]
    rows = []
    if decision.status != FAILED:
        for fname, label in FIELD_LABELS:
            bg = "#fff3c4" if fname in flagged else "#ffffff"
            agree = decision.agreement.get(fname)
            agree_txt = "" if agree is None else ("✓ both readings agree" if agree else "✗ readings differ")
            other = ""
            if agree is False:
                alt = decision.readings.get("B", {})
                other = f"<div style='color:#666;font-size:12px'>Reader B read: {e(str(_reading_text(fname, alt)))}</div>"
            rows.append(f"<tr style='background:{bg}'><td style='padding:6px;vertical-align:top;width:30%'><b>{e(label)}</b>"
                        f"<div style='color:#666;font-size:12px'>{e(agree_txt)}</div></td>"
                        f"<td style='padding:6px'>{_field_value_html(fname, r)}{other}</td></tr>")
    reasons_html = ""
    if decision.reasons:
        reasons_html = ("<h3 style='color:#b7791f'>Please check (highlighted above):</h3><ul>"
                        + "".join(f"<li>{e(x.message)}</li>" for x in decision.reasons) + "</ul>")
    extra = []
    if r.get("internal_annotations"):
        extra.append(f"Staff marks seen on the scan (not donor data): {e(', '.join(r['internal_annotations']))}")
    nc = r.get("notify_contact") or {}
    if nc:
        extra.append("Tribute notification: " + (e(nc.get("raw_text") or "") if nc.get("present")
                                                 else f"none ({e(nc.get('raw_text') or 'blank')})"))
    img_html = ""
    cid = None
    if page_image and page_image.exists():
        cid = make_msgid(domain="donation-intake.local")
        img_html = (f"<h3>Scanned letter (account numbers blacked out)</h3>"
                    f"<img src='cid:{cid[1:-1]}' style='max-width:640px;border:1px solid #ccc'>")
    body = (f"<div style='font-family:Arial,sans-serif;font-size:14px;max-width:720px'>"
            f"<p style='font-size:16px'><b style='color:{status_color}'>{e(decision.status.replace('_', ' '))}</b>"
            f" — {e(source_name)}</p>"
            f"<table style='border-collapse:collapse;width:100%' border='1' cellspacing='0'>{''.join(rows)}</table>"
            f"{reasons_html}"
            f"{''.join(f'<p style=\"color:#555\">{x}</p>' for x in extra)}"
            f"{img_html}"
            f"<p style='color:#888;font-size:11px'>Processing ID {e(doc_id)} · version {e(versions['pipeline_version'])}"
            f" · prompts {e(versions['prompt_hash'])} · code {e(versions['git_commit'])} · backend {e(backend)}"
            f" · models A={e(str(models.get('a')))} B={e(str(models.get('b')))}</p></div>")
    msg.add_alternative(body, subtype="html")
    if cid:
        img = cv2.imdecode(_read_bytes(page_image), cv2.IMREAD_COLOR)
        scale = 1100 / img.shape[1]
        if scale < 1:
            img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])
        msg.get_payload()[1].add_related(buf.tobytes(), maintype="image", subtype="jpeg", cid=cid)
    return msg


def _read_bytes(path: Path):
    import numpy as np
    return np.fromfile(str(path), dtype=np.uint8)


def _reading_text(fname: str, reading: dict[str, Any]) -> str:
    if fname == "address":
        return reading.get("address_text") or "—"
    if fname == "tributes":
        return " | ".join(f"[{t.get('source')}] \"{t.get('verbatim')}\"" for t in reading.get("tributes", [])) or "none"
    if fname == "amount":
        return _money(reading.get("amount"))
    return str(reading.get(fname) or "—")


@dataclass
class SendResult:
    mode: str
    recipients: list[str]
    outbox_file: Path | None = None


def preview_html(msg: EmailMessage) -> str | None:
    """The email's HTML for opening in a browser. Email apps show inline images through "cid:"
    links to the attached parts; a browser cannot follow those, so each one is swapped for the
    image itself (a data: URL)."""
    html_part = msg.get_body(preferencelist=("html",))
    if html_part is None:
        return None
    body = html_part.get_content()
    for part in msg.walk():
        cid = part.get("Content-ID")
        if cid and part.get_content_maintype() == "image":
            data = base64.b64encode(part.get_payload(decode=True)).decode("ascii")
            body = body.replace(f"cid:{cid.strip('<>')}", f"data:{part.get_content_type()};base64,{data}")
    return body


def deliver(msg: EmailMessage, *, cfg, doc_id: str, profile: str | None = None) -> SendResult:
    """Send (graph = Microsoft 365, or smtp) or write to outbox (dry_run).
    Recipients are re-checked against the allowlist here, right before sending."""
    email_cfg = cfg.settings["email"]
    mode = email_cfg.get("mode", "dry_run")
    recipients = cfg.recipient_list(profile)
    outbox = cfg.path(email_cfg.get("outbox_dir", "outbox"))
    outbox.mkdir(parents=True, exist_ok=True)
    eml = outbox / f"{doc_id}.eml"

    if mode == "dry_run":
        if recipients:
            check_recipients(recipients, cfg.all_allowed_recipients())
        del msg["To"]
        msg["To"] = ", ".join(recipients) or "(dry run — no recipients)"
        eml.write_bytes(bytes(msg))
        preview = preview_html(msg)
        if preview is not None:
            (outbox / f"{doc_id}.html").write_text(preview, encoding="utf-8")
        return SendResult("dry_run", recipients, eml)

    if mode == "graph":
        recipients = check_recipients(recipients, cfg.all_allowed_recipients())
        target = m365.get_target(email_cfg["graph"])
        if target.sender:
            del msg["From"]
            msg["From"] = target.sender
        del msg["To"]
        msg["To"] = ", ".join(recipients)
        m365.send_mime(msg, target)
        eml.write_bytes(bytes(msg))   # keep a copy of what was sent
        return SendResult("graph", recipients, eml)

    if mode != "smtp":
        raise ValueError(f"Unknown email mode {mode!r} (use dry_run, graph or smtp)")
    recipients = check_recipients(recipients, cfg.all_allowed_recipients())
    sc = email_cfg["smtp"]
    user = os.environ.get(sc["user_env"])
    password = os.environ.get(sc["password_env"])
    sender = os.environ.get(sc.get("from_env", ""), user)
    if not user or not password:
        raise RuntimeError(f"Set {sc['user_env']} and {sc['password_env']} to send email")
    del msg["From"]
    msg["From"] = sender
    del msg["To"]
    msg["To"] = ", ".join(recipients)
    with smtplib.SMTP(sc["host"], int(sc["port"]), timeout=30) as s:
        s.starttls()
        s.login(user, password)
        s.send_message(msg, to_addrs=recipients)
    eml.write_bytes(bytes(msg))   # keep a copy of what was sent
    return SendResult("smtp", recipients, eml)
