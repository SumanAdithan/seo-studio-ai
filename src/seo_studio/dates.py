"""Date ranges: two equal periods ending a few days ago, because Google's newest days are incomplete."""
from dataclasses import dataclass
from datetime import date, timedelta

LAG_DAYS = 3


@dataclass(frozen=True)
class Range:
    start: date
    end: date

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    def label(self) -> str:
        return f"{self.start:%b %d} – {self.end:%b %d, %Y}"

    def iso(self) -> tuple[str, str]:
        return self.start.isoformat(), self.end.isoformat()


def compare_ranges(days: int = 28, end: date | None = None, today: date | None = None) -> tuple[Range, Range]:
    """(before, after): `after` ends `end` (default: today minus the lag), `before` is the same length just before it."""
    if days < 7:
        raise ValueError("Use at least 7 days, so weekdays and weekends balance out")
    today = today or date.today()
    end = end or today - timedelta(days=LAG_DAYS)
    if end > today - timedelta(days=LAG_DAYS):
        raise ValueError(f"The last {LAG_DAYS} days are incomplete in Google's data; end on {today - timedelta(days=LAG_DAYS)} or earlier")
    after = Range(end - timedelta(days=days - 1), end)
    before = Range(after.start - timedelta(days=days), after.start - timedelta(days=1))
    return before, after


def around(change_day: date, days: int = 28, today: date | None = None) -> tuple[Range, Range | None]:
    """Before/after a change. `after` starts the day after the change and is cut at the lag; None if under 7 days."""
    today = today or date.today()
    before = Range(change_day - timedelta(days=days), change_day - timedelta(days=1))
    last = min(change_day + timedelta(days=days), today - timedelta(days=LAG_DAYS))
    start = change_day + timedelta(days=1)
    if (last - start).days + 1 < 7:
        return before, None
    return before, Range(start, last)
