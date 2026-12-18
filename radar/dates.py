"""Date parsing helpers for the many formats UK portals use."""
from __future__ import annotations

import re
from datetime import date, datetime

_FORMATS = ["%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%a %d %b %Y", "%d %b %Y", "%d %B %Y",
            "%a %d %B %Y", "%d.%m.%Y", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%SZ", "%d/%m/%y"]


def parse_date(text: str | None) -> str | None:
    if not text:
        return None
    t = re.sub(r"\s+", " ", str(text)).strip()
    t = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", t)
    if re.match(r"^\d{4}-\d{2}-\d{2}T", t):
        t = t[:19]
    for f in _FORMATS:
        try:
            return datetime.strptime(t, f).date().isoformat()
        except ValueError:
            continue
    m = re.search(r"\d{1,2}/\d{1,2}/\d{4}", t)
    if m:
        return parse_date(m.group(0))
    return None


def to_date(iso: str | None) -> date | None:
    return date.fromisoformat(iso) if iso else None
