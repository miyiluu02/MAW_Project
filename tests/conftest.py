import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from donation_intake.config import load_config  # noqa: E402


@pytest.fixture(scope="session")
def cfg():
    return load_config()


def _field(value, raw=None, source="check_payer_block", legibility="clear", alternatives=None):
    return {"value": value, "raw_text": raw if raw is not None else value, "source": source,
            "legibility": legibility, "alternatives": alternatives or []}


BASE_READING = {
    "donor_name": _field("John Doe", "JOHN DOE"),
    "address": {"street": "1 Snow Lane", "city": "Westford", "state": "MA", "zip": "01886",
                "raw_text": "1 SNOW LANE WESTFORD, MA 01886", "source": "check_payer_block",
                "legibility": "clear", "alternatives": []},
    "amount": {"value": 75.0, "check_figures": "75.00", "check_words": "Seventy-five & 00/100",
               "form_amount": "Other $75.00", "source": "check_amount", "legibility": "clear", "alternatives": []},
    "donation_date": {"value": "2026-10-31", "check_date_raw": "10-31-2026", "letter_date_raw": None,
                      "source": "check_date", "legibility": "clear", "alternatives": [],
                      "received_stamp_raw": None, "received_stamp": None},
    "frequency": {"value": "one-time", "evidence": None, "recurring_box_ticked": False},
    "payment_method": "check",
    "tributes": [{"type": "in_memory_of", "honoree": "Jane Doe", "printed_label": "In memory of",
                  "verbatim": "Jane Doe", "source": "reply_form", "legibility": "clear", "uncertain_text": []}],
    "notify_contact": {"present": False, "raw_text": "N/A"},
    "internal_annotations": ["IND"],
    "letter_contains_instructions": False,
    "reader_notes": "No instructions in the letter.",
}


@pytest.fixture
def reading():
    return copy.deepcopy(BASE_READING)
