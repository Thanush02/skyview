"""Human-friendly time formatting."""
from __future__ import annotations

from datetime import datetime


def time_ago(iso: str, now: datetime | None = None) -> str:
    try:
        then = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    now = now or datetime.now()
    secs = (now - then).total_seconds()
    if secs < 45:
        return "just now"
    if secs < 3600:
        return f"{int(secs // 60) or 1} min ago"
    if secs < 86400 and then.date() == now.date():
        return f"{int(secs // 3600)} h ago"
    if (now.date() - then.date()).days == 1:
        return "yesterday " + then.strftime("%I:%M %p").lstrip("0")
    if (now.date() - then.date()).days < 7:
        return then.strftime("%A %I:%M %p").replace(" 0", " ")
    return then.strftime("%d %b %Y")


def clock(dt: datetime) -> str:
    return dt.strftime("%I:%M %p").lstrip("0")
