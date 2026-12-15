import pytest

from donation_intake.amounts import figures_to_number, words_to_number


@pytest.mark.parametrize("text,expected", [
    ("Seventy-five", 75.0),
    ("Seventy-five & 00/100", 75.0),
    ("Sixty & 00/100", 60.0),
    ("Sixty & no/100", 60.0),
    ("One hundred twenty-five and 50/100", 125.5),
    ("Two thousand five hundred", 2500.0),
    ("Fifty dollars only", 50.0),
    ("Twelve thousand five hundred and 00/xx", 12500.0),
    ("Sixty -of- no/100", 60.0),
])
def test_words(text, expected):
    assert words_to_number(text) == expected


@pytest.mark.parametrize("text", ["", None, "Seventy-fivve", "lots", "Seventy-five 100/100"])
def test_words_unreadable_returns_none(text):
    assert words_to_number(text) is None


@pytest.mark.parametrize("text,expected", [
    ("75.00", 75.0), ("$75.00", 75.0), ("Other $75.00", 75.0), ("$1,250.00", 1250.0),
    ("60 00/xx", 60.0), ("60 50/100", 60.5), ("60", 60.0), ("60 50", 60.5),
])
def test_figures(text, expected):
    assert figures_to_number(text) == expected
