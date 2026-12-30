"""Turn daily values into the few figures a person reads. Missing days stay missing."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta


def _window(series, end, size):
    days = [(end - timedelta(days=i)).isoformat() for i in range(size)]
    return {d: series[d] for d in days if d in series}


def _mean(values, weights=None):
    if weights is None:
        return sum(values.values()) / len(values)
    total = sum(weights.get(d, 0) for d in values)
    return sum(v * weights.get(d, 0) for d, v in values.items()) / total if total else None


def _rhythm(days):
    """How many days lie between two entries: 7 for a weekly sheet, 1 for a daily or irregular one."""
    dates = [date.fromisoformat(d) for d in days[-13:]]
    gaps = sorted((b - a).days for a, b in zip(dates, dates[1:]))
    if len(gaps) < 2:
        return 1
    middle = gaps[len(gaps) // 2]
    regular = sum(0.6 * middle <= g <= 1.5 * middle for g in gaps) >= 0.7 * len(gaps)
    return middle if middle >= 5 and regular else 1


@dataclass(frozen=True)
class _Comparison:
    size: int = 7
    delay: int = 1
    weights: Mapping[str, float] | None = None
    sparse: bool = False

    def periods(self, result, done, end):
        """Compare sums or averages over adjacent windows of complete days."""
        now = _window(done, end, self.size)
        then = _window(done, end - timedelta(days=self.size), self.size)
        result["days"] = len(now)
        enough = min(len(now), len(then)) * 2 * result["gap"] >= self.size
        covers_start = min(done) <= (end - timedelta(days=2 * self.size - 1)).isoformat()
        if result["basis"] == "sum":
            result["value"] = sum(now.values())
            if self.sparse and then and covers_start:
                result.update(previous=sum(then.values()), days=self.size)
                return _changed(result)
            if enough and len(now) == len(then):
                result["previous"] = sum(then.values())
            elif enough:  # Closing one extra day can lower totals even if sales per day held up.
                result.update(basis="perday", before=len(then), value=_mean(now), previous=_mean(then))
        else:
            result["value"] = _mean(now, self.weights)
            result["previous"] = _mean(then, self.weights) if enough else None
        if not enough:
            result["why"] = "gap" if covers_start else "new"
            return result
        return _changed(result)


def compare(series, kind, today, *settings, **options):
    """Compare daily values. Accept size, delay, weights and sparse in that order or by name."""
    period = _Comparison(*settings, **options)
    result = {"value": None, "previous": None, "change": None, "basis": kind, "why": None, "end": None, "days": 0, "before": None, "gap": 1,
              "today": series.get(today.isoformat()) if kind == "sum" else None, "stale": False}
    known = sorted(d for d in series if d <= today.isoformat())
    gap = result["gap"] = _rhythm(known)
    if gap > 1 and period.size < 1.5 * gap:  # One row a week or a month: compare the newest row with the one before.
        end, before = known[-1], known[-2]
        result.update(value=series[end], previous=series[before], end=end, before=before, days=1, basis="entry", today=None,
                      stale=(today - date.fromisoformat(end)).days > 1.5 * gap + period.delay + 3)
        return _changed(result)
    # Today is still going on. Comparing it with a full day would always look like a drop.
    done = series if kind == "level" else {d: v for d, v in series.items() if d < today.isoformat()}
    if not done:
        latest = max(series, default=None)
        if latest:  # Only today exists so far.
            result.update(value=series[latest], end=latest, days=1, why="new", today=None, basis="today" if kind == "sum" else kind)
        else:
            result["why"] = "empty"
        return result
    end = date.fromisoformat(max(done))
    result["end"], result["stale"] = end.isoformat(), (today - end).days > period.delay + 3 + (1.5 * gap if gap > 1 else 0)
    if kind != "level":
        return period.periods(result, done, end)
    result.update(value=done[end.isoformat()], days=1)
    before = [d for i in range(4) if (d := (end - timedelta(days=period.size + i)).isoformat()) in done]
    if not before:
        result["why"] = "new"
        return result
    result.update(before=before[0], previous=done[before[0]])
    return _changed(result)


def _changed(result):
    if result["value"] is None or result["previous"] is None:
        result["why"] = "gap"
    elif result["previous"] == 0:
        result["why"] = "zero" if result["value"] else None
        result["change"] = None if result["value"] else 0
    else:
        result["change"] = round(100 * (result["value"] - result["previous"]) / abs(result["previous"]), 1)
    for key in ("value", "previous"):
        if isinstance(result[key], float):
            result[key] = round(result[key], 4)
    return result


def tripped(card, drop):
    """True when a number got worse by at least `drop` percent."""
    if not drop or card["change"] is None or card["good"] == "none" or card["stale"]:
        return False
    return (card["change"] if card["good"] == "down" else -card["change"]) >= drop
