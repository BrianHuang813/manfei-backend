"""The salon's calendar day. The server runs on UTC, eight hours behind it."""

from datetime import date, datetime, timedelta, timezone

TAIPEI = timezone(timedelta(hours=8))  # Taiwan has no daylight saving time


def local_today() -> date:
    return datetime.now(TAIPEI).date()
