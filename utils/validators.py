"""Input validation."""
from __future__ import annotations

import re
from typing import Tuple

_CITY_RE = re.compile(r"[^\W\d_][\w\s\-'’.,()]*", re.UNICODE)


def validate_city_name(value: str) -> Tuple[bool, str]:
    """Return (is_valid, error_message)."""
    text = (value or "").strip()
    if not text:
        return False, "Please type a city name to search."
    if len(text) < 2:
        return False, "City name is too short — enter at least 2 characters."
    if len(text) > 80:
        return False, "City name is too long (80 characters max)."
    if not _CITY_RE.fullmatch(text):
        return False, "City names can only contain letters, spaces, hyphens and apostrophes."
    return True, ""
