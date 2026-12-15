# @om-lite
# ruff: noqa: UP006 UP007 UP017 UP045
import dataclasses as dc
import datetime
import math
import typing as ta


##


_CRON_SEARCH_YEARS = 8


class CronError(ValueError):
    pass


@dc.dataclass(frozen=True)
class CronField:
    values: ta.AbstractSet[int]
    wildcard: bool

    def matches(self, value: int) -> bool:
        return value in self.values


@dc.dataclass(frozen=True)
class CronExpression:
    source: str
    minute: CronField
    hour: CronField
    day_of_month: CronField
    month: CronField
    day_of_week: CronField

    def _matches_day(self, value: datetime.datetime) -> bool:
        cron_weekday = (value.weekday() + 1) % 7
        day_of_month_matches = self.day_of_month.matches(value.day)
        day_of_week_matches = self.day_of_week.matches(cron_weekday)
        if self.day_of_month.wildcard and self.day_of_week.wildcard:
            return True
        if self.day_of_month.wildcard:
            return day_of_week_matches
        if self.day_of_week.wildcard:
            return day_of_month_matches
        return day_of_month_matches or day_of_week_matches

    def matches_datetime(self, value: datetime.datetime) -> bool:
        return (
            self.minute.matches(value.minute) and
            self.hour.matches(value.hour) and
            self.month.matches(value.month) and
            self._matches_day(value)
        )

    # Both searches move a whole field at a time - past a month, a day, an hour - rather than a minute at a time, so
    # their cost does not depend on how sparse the expression is or how far away the answer lies. Eight years covers
    # the longest gap a satisfiable expression can have, between two leap days across a skipped leap year.

    def _wall_time_floor_minute(self, wall_time: float) -> datetime.datetime:
        if not math.isfinite(wall_time):
            raise CronError(f'non-finite time for {self.source!r}: {wall_time!r}')
        # Floor to integer seconds before datetime.fromtimestamp so half-to-even microsecond rounding never bumps
        # 59.9999999 up into the next minute.
        floored = math.floor(wall_time)
        current = datetime.datetime.fromtimestamp(floored, datetime.timezone.utc)
        return current.replace(second=0, microsecond=0)

    def next_after(self, wall_time: float) -> float:
        """The first occurrence in a minute later than the one containing the given time."""

        minute = datetime.timedelta(minutes=1)
        try:
            current = self._wall_time_floor_minute(wall_time) + minute
            limit_year = current.year + _CRON_SEARCH_YEARS
            while current.year <= limit_year:
                if not self.month.matches(current.month):
                    current = (current.replace(day=1, hour=0, minute=0) + datetime.timedelta(days=32)).replace(day=1)
                elif not self._matches_day(current):
                    current = current.replace(hour=0, minute=0) + datetime.timedelta(days=1)
                elif not self.hour.matches(current.hour):
                    current = current.replace(minute=0) + datetime.timedelta(hours=1)
                elif not self.minute.matches(current.minute):
                    current += minute
                else:
                    return current.timestamp()
        except CronError:
            raise
        except (OverflowError, OSError, ValueError) as exc:
            raise CronError(f'time is out of range for {self.source!r}: {wall_time!r}') from exc
        raise CronError(f'no occurrence found within eight years for {self.source!r}')

    def previous_at_or_before(self, wall_time: float) -> float:
        """The last occurrence in a minute no later than the one containing the given time."""

        minute = datetime.timedelta(minutes=1)
        try:
            current = self._wall_time_floor_minute(wall_time)
            limit_year = current.year - _CRON_SEARCH_YEARS
            while current.year >= limit_year:
                if not self.month.matches(current.month):
                    current = current.replace(day=1, hour=0, minute=0) - minute
                elif not self._matches_day(current):
                    current = current.replace(hour=0, minute=0) - minute
                elif not self.hour.matches(current.hour):
                    current = current.replace(minute=0) - minute
                elif not self.minute.matches(current.minute):
                    current -= minute
                else:
                    return current.timestamp()
        except CronError:
            raise
        except (OverflowError, OSError, ValueError) as exc:
            raise CronError(f'time is out of range for {self.source!r}: {wall_time!r}') from exc
        raise CronError(f'no occurrence found within eight years for {self.source!r}')


def _cron_parse_int(value: str, minimum: int, maximum: int, field_name: str) -> int:
    if not value or not value.isdigit():
        raise CronError(f'invalid {field_name} value: {value!r}')
    number = int(value)
    if not minimum <= number <= maximum:
        raise CronError(
            f'{field_name} value {number} is outside {minimum}..{maximum}',
        )
    return number


def _cron_parse_field(
        source: str,
        minimum: int,
        maximum: int,
        field_name: str,
        *,
        sunday_seven: bool = False,
) -> CronField:
    if not source:
        raise CronError(f'empty {field_name} field')
    values: ta.Set[int] = set()
    # Both '*' and '*/1' are unrestricted wildcards for dom/dow matching semantics.
    wildcard = source in ('*', '*/1')
    step_cap = (6 if sunday_seven else maximum)
    max_step = step_cap - minimum + 1
    for part in source.split(','):
        if not part:
            raise CronError(f'empty {field_name} list item in {source!r}')
        base, separator, step_source = part.partition('/')
        if separator and '/' in step_source:
            raise CronError(f'invalid {field_name} step syntax: {part!r}')
        step = _cron_parse_int(step_source, 1, max_step, field_name) if separator else 1
        if base == '*':
            start, end = minimum, step_cap
        elif '-' in base:
            start_source, end_source = base.split('-', 1)
            start = _cron_parse_int(start_source, minimum, maximum, field_name)
            end = _cron_parse_int(end_source, minimum, maximum, field_name)
            if end < start:
                raise CronError(f'descending {field_name} range: {base!r}')
        else:
            start = _cron_parse_int(base, minimum, maximum, field_name)
            if separator:
                end = step_cap if (sunday_seven and start <= 6) else maximum
            else:
                end = start
        values.update(range(start, end + 1, step))
    if sunday_seven and 7 in values:
        values.remove(7)
        values.add(0)
    return CronField(values=frozenset(values), wildcard=wildcard)


def parse_cron(source: str) -> CronExpression:
    fields = source.split()
    if len(fields) != 5:
        raise CronError('cron expression must contain minute, hour, day-of-month, month, and day-of-week')
    return CronExpression(
        source=source,
        minute=_cron_parse_field(fields[0], 0, 59, 'minute'),
        hour=_cron_parse_field(fields[1], 0, 23, 'hour'),
        day_of_month=_cron_parse_field(fields[2], 1, 31, 'day-of-month'),
        month=_cron_parse_field(fields[3], 1, 12, 'month'),
        day_of_week=_cron_parse_field(fields[4], 0, 7, 'day-of-week', sunday_seven=True),
    )
