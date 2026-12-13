"""Optional team review windows. Count actual UTC seconds inside the local schedule."""
from bisect import bisect_right
from datetime import UTC, date, datetime, timedelta
import json
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DAY = timedelta(days=1)
ZERO = timedelta()


class Invalid(ValueError):
    """Use fixed messages without private paths, team names or calendar values."""


class MissingZone(Invalid):
    """The selected IANA entry is not available on this computer."""


def require(valid, reason="Check calendar version, mode and team schedules"):
    if not valid:
        raise Invalid(reason)


def unique(pairs):
    data = dict(pairs)
    require(len(pairs) == len(data), "Repeated calendar field")
    return data


def day(raw):
    require(isinstance(raw, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw))
    return date.fromisoformat(raw)


def minutes(raw):
    require(isinstance(raw, str) and re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]|24:00", raw),
            "Use 24-hour local times, for example 09:30")
    return 60 * int(raw[:2]) + int(raw[3:])


def shifts(raw):
    require(isinstance(raw, list) and len(raw) <= 8)
    spans = []
    for pair in raw:
        require(isinstance(pair, list) and len(pair) == 2)
        start, end = map(minutes, pair)
        require(start < end and (not spans or start >= spans[-1][1]),
                "Sort shifts, avoid overlap and split overnight shifts at midnight")
        spans.append((start, end))
    return spans


def boundary(zone, local_day, minute):
    local = datetime.combine(local_day, datetime.min.time()) + timedelta(minutes=minute)
    possible = {local.replace(tzinfo=zone, fold=f).astimezone(UTC) for f in (0, 1)}
    valid = [t for t in possible if t.astimezone(zone).replace(tzinfo=None) == local]
    require(len(valid) == 1, "A shift boundary is missing or ambiguous at a clock change. Use a date override")
    return valid[0]


class Schedule:
    def __init__(self, row, first, last):
        require(isinstance(row, dict) and set(row) == {"zone", "weekdays", "shifts", "overrides"})
        name = row["zone"]
        require(isinstance(name, str) and len(name) <= 80
                and re.fullmatch(r"[A-Za-z][A-Za-z0-9_+/-]*", name))
        self.zone = zone = ZoneInfo(name)
        self.first, self.last = first, last
        weekdays = row["weekdays"]
        require(isinstance(weekdays, list) and 1 <= len(weekdays) <= 7
                and all(type(i) is int and 1 <= i <= 7 for i in weekdays)
                and len(set(weekdays)) == len(weekdays))
        regular = shifts(row["shifts"])
        require(regular and isinstance(row["overrides"], dict))
        overrides = {day(k): shifts(v) for k, v in row["overrides"].items()}
        require(all(first <= d <= last for d in overrides), "Override outside calendar range")
        # Compile each interval once. A query uses two binary searches regardless of queue age.
        self.starts, self.ends, self.before = [], [], []
        total, current = ZERO, first
        while current <= last:
            slots = overrides.get(current, regular if current.isoweekday() in weekdays else ())
            for start, end in slots:
                a, b = boundary(zone, current, start), boundary(zone, current, end)
                require(a < b and (not self.ends or self.ends[-1] <= a), "Overlapping UTC intervals")
                self.starts.append(a)
                self.ends.append(b)
                self.before.append(total)
                total += b - a
            current += DAY

    def accrued(self, instant):
        require(instant.utcoffset() is not None and self.first <= instant.astimezone(self.zone).date() <= self.last,
                "Calendar must cover capture and every pending review start. Extend it or omit --calendar")
        utc = instant.astimezone(UTC)
        i = bisect_right(self.starts, utc) - 1
        if i < 0:
            return ZERO
        return self.before[i] + (min(utc, self.ends[i]) - self.starts[i])

    def seconds(self, start, end):
        elapsed = self.accrued(end) - self.accrued(start)
        require(start.astimezone(UTC) <= end.astimezone(UTC), "Review begins after capture")
        return int(elapsed.total_seconds())


def load(path, demo):
    try:
        require(not path.is_symlink() and path.is_file() and path.stat().st_size <= 262144,
                "Use a regular local calendar file up to 256 KiB")
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
        require(isinstance(data, dict) and set(data) == {"schema", "synthetic", "from", "through", "teams"}
                and type(data["schema"]) is int and data["schema"] == 1 and data["synthetic"] is demo)
        first, last = day(data["from"]), day(data["through"])
        require(0 <= (last - first).days < 732, "Expected 1 to 732 days of calendar coverage")
        teams = data["teams"]
        require(isinstance(teams, dict) and 1 <= len(teams) <= 32
                and all(k.isprintable() and k == k.strip() and 0 < len(k) <= 100 for k in teams))
        return {team: Schedule(rule, first, last) for team, rule in teams.items()}
    except Invalid:
        raise
    except ZoneInfoNotFoundError:
        raise MissingZone("Check the IANA time zone and installed time-zone data") from None
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        raise Invalid("Check file access, UTF-8 JSON, time zones and calendar dates") from None
