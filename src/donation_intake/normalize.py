"""Normalisation used only for *comparing* values (the email always shows the values as read)."""
from __future__ import annotations

import re
import unicodedata

_STREET_ABBR = {
    "street": "st", "str": "st", "avenue": "ave", "av": "ave", "lane": "ln", "road": "rd",
    "drive": "dr", "boulevard": "blvd", "court": "ct", "place": "pl", "terrace": "ter",
    "circle": "cir", "highway": "hwy", "parkway": "pkwy", "square": "sq", "apartment": "apt",
    "suite": "ste", "north": "n", "south": "s", "east": "e", "west": "w", "number": "#", "no": "#",
}

_QUOTES = {"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-"}


def _base(s: str | None) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFKC", s)
    for k, v in _QUOTES.items():
        s = s.replace(k, v)
    return s


def name(s: str | None) -> str:
    s = _base(s).casefold()
    s = re.sub(r"[^\w\s&]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def street(s: str | None) -> str:
    s = _base(s).casefold()
    s = re.sub(r"[.,]", " ", s)
    words = [_STREET_ABBR.get(w, w) for w in s.split()]
    return " ".join(words)


def city(s: str | None) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", _base(s).casefold())).strip()


def state(s: str | None) -> str:
    return _base(s).strip().upper()


def zip5(s: str | None) -> str:
    digits = re.sub(r"\D", "", _base(s))
    return digits[:5]


def verbatim(s: str | None) -> str:
    """Tribute text: exact, except unicode quotes/dashes and runs of whitespace."""
    return re.sub(r"\s+", " ", _base(s)).strip()
