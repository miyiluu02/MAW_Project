"""Parse check amounts written in figures ("60 00/xx") and in words ("Sixty & 00/100")."""
from __future__ import annotations

import re

_UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fourty": 40, "fifty": 50, "sixty": 60,
         "seventy": 70, "eighty": 80, "ninety": 90}
_SCALES = {"hundred": 100, "thousand": 1000, "million": 1_000_000}
_FILLER = {"and", "of", "dollars", "dollar", "only", "no", "exactly", "usd", "even"}

# cents written as a fraction: "00/100", "50/100", "xx/100", "no/100", "00/xx", "--/100"
# (?<!\d): don't take "00/100" out of "100/100" and leave a stray "1" behind
_FRACTION = re.compile(r"(?<!\d)(\d{1,2}|xx|x|no|--|-)\s*/\s*(100|xx|x|00)", re.I)


def _cents(text: str) -> tuple[float, str]:
    m = _FRACTION.search(text)
    if not m:
        return 0.0, text
    num = m.group(1)
    cents = int(num) / 100 if num.isdigit() else 0.0
    return cents, (text[: m.start()] + " " + text[m.end():])


def words_to_number(text: str | None) -> float | None:
    """'Seventy-five' -> 75.0, 'Sixty & 00/100' -> 60.0, 'One hundred twenty-five and 50/100' -> 125.5.
    Returns None if any word is not understood (so the caller can flag it)."""
    if not text or not text.strip():
        return None
    cents, rest = _cents(text.lower())
    rest = rest.replace("&", " and ").replace("$", " ")
    tokens = [t for t in re.split(r"[\s\-,.]+", rest) if t]
    if not tokens:
        return None
    total, current, seen_number = 0, 0, False
    for t in tokens:
        if t in _FILLER:
            continue
        if t in _UNITS:
            current += _UNITS[t]
        elif t in _TENS:
            current += _TENS[t]
        elif t == "hundred":
            current = (current or 1) * 100
        elif t in _SCALES:
            total += (current or 1) * _SCALES[t]
            current = 0
        elif t.isdigit():   # e.g. "75 and 00/100" written in the words line
            current += int(t)
        else:
            return None
        seen_number = True
    if not seen_number:
        return None
    return round(total + current + cents, 2)


def figures_to_number(text: str | None) -> float | None:
    """'75.00' -> 75.0, '$1,250.00' -> 1250.0, '60 00/xx' -> 60.0, '60 50/100' -> 60.5."""
    if not text or not text.strip():
        return None
    s = text.strip().lower()
    cents, rest = _cents(s)
    rest = re.sub(r"(other|\$|usd|dollars?)", " ", rest)
    rest = rest.replace(",", "")
    nums = re.findall(r"\d+(?:\.\d{1,2})?", rest)
    if not nums:
        return None
    if len(nums) == 2 and "." not in nums[0] and len(nums[1]) == 2 and cents == 0:
        return round(int(nums[0]) + int(nums[1]) / 100, 2)   # "60 50" = 60.50
    if len(nums) != 1:
        return None
    return round(float(nums[0]) + cents, 2)
