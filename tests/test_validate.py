import copy
from datetime import date

from donation_intake.validate import AUTO_OK, FAILED, NEEDS_REVIEW, decide

TODAY = date(2026, 12, 8)


def codes(decision):
    return {r.code for r in decision.reasons}


def test_clean_letter_auto_ok(reading, cfg):
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    assert d.status == AUTO_OK, d.reasons
    assert d.record["donor_name"] == "John Doe"
    assert d.record["address_text"] == "1 Snow Lane, Westford, MA 01886"
    assert all(d.agreement.values())


def test_readers_disagree_on_tribute_wording(reading, cfg):
    b = copy.deepcopy(reading)
    b["tributes"][0]["verbatim"] = "Jane Doe."      # one character different
    d = decide({"a": reading, "b": b}, cfg.rules, today=TODAY)
    assert d.status == NEEDS_REVIEW
    assert "READERS_DISAGREE" in codes(d)
    assert d.agreement["tributes"] is False


def test_address_abbreviations_still_agree(reading, cfg):
    b = copy.deepcopy(reading)
    b["address"]["street"] = "1 Snow Ln."
    d = decide({"a": reading, "b": b}, cfg.rules, today=TODAY)
    assert d.agreement["address"] is True


def test_amount_figures_vs_words(reading, cfg):
    reading["amount"]["check_words"] = "Fifty & 00/100"
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    assert "AMOUNT_INCONSISTENT" in codes(d)


def test_unparseable_amount_words_flagged(reading, cfg):
    reading["amount"]["check_words"] = "Sevnty-fiv"
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    assert "AMOUNT_UNVERIFIED" in codes(d)


def test_zip_city_mismatch(reading, cfg):
    reading["address"].update({"city": "Someplace", "zip": "01654"})
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    assert "ADDRESS_UNVERIFIED" in codes(d)


def test_unknown_zip(reading, cfg):
    reading["address"]["zip"] = "99999"
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    assert "ADDRESS_UNVERIFIED" in codes(d)


def test_missing_address_part(reading, cfg):
    reading["address"]["street"] = None
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    assert "MISSING" in codes(d)


def test_tribute_question_mark(reading, cfg):
    reading["tributes"][0]["verbatim"] = "Jane D[?]e"
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    assert "TRIBUTE_UNCERTAIN" in codes(d)


def test_partial_legibility_flagged(reading, cfg):
    reading["address"]["legibility"] = "partial"
    reading["address"]["alternatives"] = ["1 Show Lane"]
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    assert "LOW_CONFIDENCE" in codes(d)


def test_recurring_needs_evidence(reading, cfg):
    reading["frequency"] = {"value": "recurring", "evidence": "Thank you for all you do", "recurring_box_ticked": False}
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    assert "FREQUENCY_UNSUPPORTED" in codes(d)
    reading["frequency"]["evidence"] = "Please charge my card monthly"
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    assert "FREQUENCY_UNSUPPORTED" not in codes(d)


def test_post_dated_and_stale_checks(reading, cfg):
    reading["donation_date"]["value"] = "2027-01-15"          # dated after it was received
    assert "DATE_SUSPICIOUS" in codes(decide({"a": reading}, cfg.rules, today=TODAY))
    reading["donation_date"]["value"] = "2025-01-15"          # more than 180 days before it was received
    assert "DATE_SUSPICIOUS" in codes(decide({"a": reading}, cfg.rules, today=TODAY))


def test_donation_date_is_the_date_received(reading, cfg):
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    assert d.record["donation_date"] == "2026-12-08" and d.record["donation_date_source"] == "date processed"
    assert d.record["written_date"] == "2026-10-31"           # check date kept for reference


def test_received_stamp_wins_over_processing_date(reading, cfg):
    reading["donation_date"].update(received_stamp_raw="RECEIVED NOV 03 2026", received_stamp="2026-11-03")
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    assert d.status == AUTO_OK, d.reasons
    assert d.record["donation_date"] == "2026-11-03" and d.record["donation_date_source"] == "received stamp"
    b = copy.deepcopy(reading)
    b["donation_date"]["received_stamp"] = None              # the other reader missed the stamp
    assert "READERS_DISAGREE" in codes(decide({"a": reading, "b": b}, cfg.rules, today=TODAY))
    reading["donation_date"]["received_stamp"] = "2026-12-20"  # stamp after the processing date
    assert "DATE_SUSPICIOUS" in codes(decide({"a": reading}, cfg.rules, today=TODAY))


def test_no_date_on_the_page_is_not_a_problem(reading, cfg):
    reading["donation_date"].update(value=None, check_date_raw=None, legibility="absent")
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    assert d.status == AUTO_OK, d.reasons
    assert d.record["donation_date"] == "2026-12-08"


def test_one_reader_failed_needs_review(reading, cfg):
    d = decide({"a": reading, "b": None}, cfg.rules, today=TODAY, errors={"b": "timeout"})
    assert d.status == NEEDS_REVIEW
    assert "READER_FAILED" in codes(d)


def test_both_failed(cfg):
    d = decide({"a": None, "b": None}, cfg.rules, today=TODAY)
    assert d.status == FAILED


def test_instructions_in_letter_flagged(reading, cfg):
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    assert "LETTER_HAS_INSTRUCTIONS" not in codes(d)       # "no instructions" in notes is not a hit
    reading["letter_contains_instructions"] = True
    d = decide({"a": reading, "b": copy.deepcopy(reading)}, cfg.rules, today=TODAY)
    assert "LETTER_HAS_INSTRUCTIONS" in codes(d)


def test_same_tribute_named_as_different_paper_still_agrees(reading, cfg):
    """Dev round 1: one reader called the note 'handwritten_note', the other 'card'. Same words = agreement."""
    b = copy.deepcopy(reading)
    b["tributes"][0]["source"] = "card" if reading["tributes"][0]["source"] != "card" else "handwritten_note"
    d = decide({"a": reading, "b": b}, cfg.rules, today=TODAY)
    assert d.agreement["tributes"] and d.status == AUTO_OK
