"""Steps 4-5 – compare the two readings, apply fixed rules, decide AUTO_OK / NEEDS_REVIEW / FAILED.

Everything here is plain code: no model is involved, and the same input always gives the same decision.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from . import normalize as N
from .amounts import figures_to_number, words_to_number
from .redact import find_sensitive_text, scrub_text

AUTO_OK = "AUTO_OK"
NEEDS_REVIEW = "NEEDS_REVIEW"
FAILED = "FAILED"

FIELDS = ["donor_name", "address", "amount", "donation_date", "frequency", "tributes"]


@dataclass
class Reason:
    code: str
    field: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "field": self.field, "message": self.message}


@dataclass
class Decision:
    status: str
    reasons: list[Reason] = field(default_factory=list)
    record: dict[str, Any] = field(default_factory=dict)       # final values (from reader A unless missing)
    agreement: dict[str, bool] = field(default_factory=dict)   # field -> did A and B agree
    readings: dict[str, dict[str, Any]] = field(default_factory=dict)  # per-reader display values

    def flagged_fields(self) -> set[str]:
        return {r.field for r in self.reasons}

    def to_dict(self) -> dict[str, Any]:
        return {"status": self.status, "reasons": [r.to_dict() for r in self.reasons],
                "record": self.record, "agreement": self.agreement, "readings": self.readings}


# --- helpers -----------------------------------------------------------------

def address_text(addr: dict[str, Any] | None) -> str | None:
    if not addr:
        return None
    street, city, state, z = (addr.get(k) for k in ("street", "city", "state", "zip"))
    line2 = " ".join(p for p in [f"{city}," if city else None, state, z] if p)
    parts = [p for p in [street, line2] if p]
    return ", ".join(parts) if parts else None


def display_values(d: dict[str, Any]) -> dict[str, Any]:
    """The six fields of one reading, in the form shown in emails and used for comparison."""
    tribs = [{"type": t["type"], "honoree": t.get("honoree"), "verbatim": t.get("verbatim", ""),
              "printed_label": t.get("printed_label"), "source": t.get("source")}
             for t in d.get("tributes", [])]
    return {
        "donor_name": d["donor_name"].get("value"),
        "address": {k: d["address"].get(k) for k in ("street", "city", "state", "zip")},
        "address_text": address_text(d["address"]),
        "amount": d["amount"].get("value"),
        "written_date": d["donation_date"].get("value"),                  # on the check / letter
        "received_stamp": d["donation_date"].get("received_stamp"),       # charity's "Received" stamp, if any
        "frequency": d["frequency"].get("value"),
        "tributes": tribs,
    }


def _tribute_key(t: dict[str, Any]) -> tuple:
    # type + exact wording; `source` is shown in the email but two readers may name the same
    # piece of paper differently ("handwritten_note" vs "card"), which is not a reading difference.
    return (t["type"], N.verbatim(t.get("verbatim")))


def compare(a: dict[str, Any], b: dict[str, Any], rules: dict[str, Any]) -> dict[str, bool]:
    va, vb = display_values(a), display_values(b)
    tol = float(rules.get("amount", {}).get("tolerance", 0.005))
    amt_a, amt_b = va["amount"], vb["amount"]
    return {
        "donor_name": N.name(va["donor_name"]) == N.name(vb["donor_name"]),
        "address": (N.street(va["address"]["street"]) == N.street(vb["address"]["street"])
                    and N.city(va["address"]["city"]) == N.city(vb["address"]["city"])
                    and N.state(va["address"]["state"]) == N.state(vb["address"]["state"])
                    and N.zip5(va["address"]["zip"]) == N.zip5(vb["address"]["zip"])),
        "amount": (amt_a is not None and amt_b is not None and abs(amt_a - amt_b) <= tol)
                  or (amt_a is None and amt_b is None),
        "donation_date": (va["written_date"] == vb["written_date"]
                          and va["received_stamp"] == vb["received_stamp"]),
        "frequency": va["frequency"] == vb["frequency"],
        "tributes": sorted(map(_tribute_key, va["tributes"])) == sorted(map(_tribute_key, vb["tributes"])),
    }


# --- single-reading rules ---------------------------------------------------------

def date_received(d: dict[str, Any], processed: date) -> tuple[date, str]:
    """The gift's date: the charity's "Received" stamp if the reader found a valid one, else the processing date."""
    stamp = d["donation_date"].get("received_stamp")
    if stamp:
        try:
            return date.fromisoformat(stamp), "received stamp"
        except ValueError:
            pass
    return processed, "date processed"


def check_reading(d: dict[str, Any], who: str, rules: dict[str, Any], today: date) -> list[Reason]:
    """`today` is the processing date (the date received when there is no "Received" stamp)."""
    out: list[Reason] = []
    rv = rules.get("review", {})

    def low_conf(fname: str, label: str) -> None:
        f = d[fname]
        if f.get("legibility") == "illegible" or (
                rv.get("flag_partial_legibility", True) and f.get("legibility") == "partial"):
            out.append(Reason("LOW_CONFIDENCE", fname, f"Reader {who}: {label} only partly legible"))
        elif rv.get("flag_alternatives", True) and f.get("alternatives"):
            alts = "; ".join(f["alternatives"][:3])
            out.append(Reason("LOW_CONFIDENCE", fname, f"Reader {who}: {label} could also read: {alts}"))

    # missing
    if not d["donor_name"].get("value"):
        out.append(Reason("MISSING", "donor_name", f"Reader {who}: no donor name found"))
    addr = d["address"]
    missing_parts = [k for k in ("street", "city", "state", "zip") if not addr.get(k)]
    if missing_parts:
        out.append(Reason("MISSING", "address", f"Reader {who}: address missing {', '.join(missing_parts)}"))
    if d["amount"].get("value") is None:
        out.append(Reason("MISSING", "amount", f"Reader {who}: no amount found"))

    for fname, label in [("donor_name", "name"), ("address", "address"),
                         ("amount", "amount"), ("donation_date", "date")]:
        if d[fname].get("legibility") != "absent":
            low_conf(fname, label)

    # amount: figures vs words vs form
    am = d["amount"]
    tol = float(rules.get("amount", {}).get("tolerance", 0.005))
    parsed: dict[str, float] = {}
    if am.get("check_figures"):
        v = figures_to_number(am["check_figures"])
        if v is None:
            out.append(Reason("AMOUNT_UNVERIFIED", "amount",
                              f"Reader {who}: could not parse check figures '{am['check_figures']}'"))
        else:
            parsed["check figures"] = v
    if am.get("check_words"):
        v = words_to_number(am["check_words"])
        if v is None:
            out.append(Reason("AMOUNT_UNVERIFIED", "amount",
                              f"Reader {who}: could not parse amount in words '{am['check_words']}'"))
        else:
            parsed["amount in words"] = v
    if am.get("form_amount"):
        v = figures_to_number(am["form_amount"])
        if v is not None:
            parsed["reply form"] = v
    if am.get("value") is not None:
        parsed["reported value"] = float(am["value"])
    if parsed and max(parsed.values()) - min(parsed.values()) > tol:
        detail = ", ".join(f"{k} = {v:.2f}" for k, v in parsed.items())
        out.append(Reason("AMOUNT_INCONSISTENT", "amount", f"Reader {who}: amounts disagree ({detail})"))

    # dates: the gift counts on the date received; the date written on the check is checked against it
    dr = rules.get("date", {})
    stamp = d["donation_date"].get("received_stamp")
    if stamp:
        try:
            if date.fromisoformat(stamp) > today:
                out.append(Reason("DATE_SUSPICIOUS", "donation_date",
                                  f"Reader {who}: received stamp {stamp} is after today"))
        except ValueError:
            out.append(Reason("DATE_SUSPICIOUS", "donation_date", f"Reader {who}: received stamp '{stamp}' is not a valid date"))
    received, _ = date_received(d, today)
    dv = d["donation_date"].get("value")
    if dv:
        try:
            dd = date.fromisoformat(dv)
            if dd > received + timedelta(days=int(dr.get("allow_future_days", 0))):
                out.append(Reason("DATE_SUSPICIOUS", "donation_date",
                                  f"Reader {who}: dated {dv}, after the date received {received} (post-dated)"))
            elif (received - dd).days > int(dr.get("max_days_old", 180)):
                out.append(Reason("DATE_SUSPICIOUS", "donation_date",
                                  f"Reader {who}: dated {dv}, more than {dr.get('max_days_old', 180)} days before "
                                  f"the date received {received} (stale)"))
        except ValueError:
            out.append(Reason("DATE_SUSPICIOUS", "donation_date", f"Reader {who}: '{dv}' is not a valid date"))

    # frequency: recurring needs explicit words or a ticked box
    fr = d["frequency"]
    if fr.get("value") == "recurring":
        ev = (fr.get("evidence") or "").lower()
        kws = [k.lower() for k in rules.get("frequency", {}).get("recurring_keywords", [])]
        if not fr.get("recurring_box_ticked") and not any(k in ev for k in kws):
            out.append(Reason("FREQUENCY_UNSUPPORTED", "frequency",
                              f"Reader {who}: marked recurring without clear wording ('{fr.get('evidence')}')"))

    # tributes
    for t in d.get("tributes", []):
        where = t.get("source") or "letter"
        if "[?]" in (t.get("verbatim") or "") or t.get("uncertain_text") or t.get("legibility") not in ("clear",):
            out.append(Reason("TRIBUTE_UNCERTAIN", "tributes",
                              f"Reader {who}: tribute text in {where} is not fully legible"))
        if not (t.get("verbatim") or "").strip():
            out.append(Reason("TRIBUTE_EMPTY", "tributes", f"Reader {who}: tribute box ticked in {where} but no name"))

    # privacy: a long number in the output means redaction missed something
    if find_sensitive_text(json.dumps(d), rules):
        out.append(Reason("PRIVACY_NUMBER_IN_OUTPUT", "privacy",
                          f"Reader {who}: output contains a long number (removed from the email)"))

    # letter contains instructions (possible prompt injection) -> a person should see it
    if d.get("letter_contains_instructions"):
        out.append(Reason("LETTER_HAS_INSTRUCTIONS", "other",
                          f"Reader {who}: the letter contains instructions; they were not followed"))
    return out


def check_zip(addr: dict[str, Any]) -> list[Reason]:
    import zipcodes
    z = N.zip5(addr.get("zip"))
    if len(z) != 5:
        return []          # missing / short ZIP already reported as MISSING
    matches = zipcodes.matching(z)
    if not matches:
        return [Reason("ADDRESS_UNVERIFIED", "address", f"ZIP {z} is not a known US ZIP code")]
    st = N.state(addr.get("state"))
    if st and all(m["state"] != st for m in matches):
        return [Reason("ADDRESS_UNVERIFIED", "address",
                       f"ZIP {z} belongs to {matches[0]['state']}, not {st}")]
    city = N.city(addr.get("city"))
    known = {N.city(m["city"]) for m in matches} | {N.city(c) for m in matches for c in m.get("acceptable_cities", [])}
    if city and city not in known:
        return [Reason("ADDRESS_UNVERIFIED", "address",
                       f"ZIP {z} is {matches[0]['city']}, {matches[0]['state']}, not '{addr.get('city')}'")]
    return []


# --- decision ----------------------------------------------------------------------

def _dedupe(reasons: list[Reason]) -> list[Reason]:
    seen, out = set(), []
    for r in reasons:
        key = (r.code, r.field, r.message)
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out


def decide(readings: dict[str, dict[str, Any] | None], rules: dict[str, Any], today: date | None = None,
           errors: dict[str, str] | None = None) -> Decision:
    """readings: {"a": data_or_None, "b": data_or_None}. `today` = processing date (default: today); it is the
    donation date (date received) unless the letter carries the charity's "Received" stamp."""
    today = today or date.today()
    errors = errors or {}
    ok = {k: v for k, v in readings.items() if v is not None}
    reasons: list[Reason] = []
    for name in readings:
        if readings[name] is None:
            reasons.append(Reason("READER_FAILED", "other",
                                  f"Reader {name.upper()} failed: {errors.get(name, 'unknown error')}"))
    if not ok:
        return Decision(FAILED, reasons)

    primary_name = "a" if "a" in ok else next(iter(ok))
    primary = ok[primary_name]
    for name, d in ok.items():
        reasons += check_reading(d, name.upper(), rules, today)

    agreement: dict[str, bool] = {}
    if len(ok) >= 2:
        names = list(ok)
        agreement = compare(ok[names[0]], ok[names[1]], rules)
        for f, same in agreement.items():
            if not same:
                reasons.append(Reason("READERS_DISAGREE", f, f"The two readings differ on {f.replace('_', ' ')}"))

    if rules.get("address", {}).get("verify_zip", True):
        reasons += check_zip(primary["address"])

    record = display_values(primary)
    received, received_from = date_received(primary, today)
    record["donation_date"] = received.isoformat()            # the gift's date = date received
    record["donation_date_source"] = received_from
    record["frequency_inferred"] = primary["frequency"].get("value") == "one-time" and not primary["frequency"].get("evidence")
    record["payment_method"] = primary.get("payment_method")
    record["notify_contact"] = primary.get("notify_contact")
    record["internal_annotations"] = primary.get("internal_annotations", [])
    record["reader_notes"] = {n.upper(): d.get("reader_notes", "") for n, d in ok.items()}
    record["primary_reader"] = primary_name.upper()
    # never pass a long number on, even if a reader produced one
    record = json.loads(scrub_text(json.dumps(record, ensure_ascii=False), rules))

    reasons = _dedupe(reasons)
    status = NEEDS_REVIEW if reasons else AUTO_OK
    return Decision(status, reasons, record, agreement,
                    {n.upper(): json.loads(scrub_text(json.dumps(display_values(d), ensure_ascii=False), rules))
                     for n, d in ok.items()})
