"""Canonical scheduled execution identities, independent of runner start delay."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Europe/Amsterdam")
HOURS = (17, 20, 21)

def scheduled_slots(start, end):
    if start.utcoffset() is None or end.utcoffset() is None:
        raise ValueError("Timezone-aware bounds required")
    day = start.astimezone(ZONE).date()
    last = end.astimezone(ZONE).date()
    while day <= last:
        for hour in HOURS:
            slot = datetime(day.year, day.month, day.day, hour, 12, tzinfo=ZONE)
            if start <= slot <= end:
                yield slot
        day += timedelta(days=1)

def latest_slot(created_at):
    if created_at.utcoffset() is None:
        raise ValueError("Timezone-aware creation time required")
    return max(scheduled_slots(created_at - timedelta(days=2), created_at))
