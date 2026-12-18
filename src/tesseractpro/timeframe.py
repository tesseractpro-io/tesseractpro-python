"""Timeframes in the public form: a count and a case-sensitive unit (`1m`, `4h`, `1D`)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal, cast

TimeframeUnit = Literal["s", "m", "h", "D", "W", "M"]

UNITS: tuple[TimeframeUnit, ...] = ("s", "m", "h", "D", "W", "M")
"""Units from shortest to longest: seconds, minutes, hours, days, weeks, months."""

MAX_COUNT: dict[TimeframeUnit, int] = {"s": 60, "m": 1440, "h": 24, "D": 365, "W": 52, "M": 12}
"""The largest count the API accepts per unit."""

_PATTERN = re.compile(r"^([1-9][0-9]{0,3})(s|m|h|D|W|M)$")


class TimeframeError(ValueError):
    """A timeframe outside the public grammar."""


@dataclass(frozen=True)
class Timeframe:
    """A validated timeframe. `str(Timeframe(4, "h"))` is `"4h"`.

    Days, weeks and months are trading periods of the market's session
    calendar, so a timeframe has no fixed length in seconds beyond `h`.
    """

    count: int
    unit: TimeframeUnit

    def __post_init__(self) -> None:
        if self.unit not in MAX_COUNT:
            raise TimeframeError(f"unknown timeframe unit {self.unit!r}; use one of {UNITS}")
        if isinstance(self.count, bool) or not isinstance(self.count, int):
            raise TimeframeError(f"timeframe count must be an integer, got {self.count!r}")
        limit = MAX_COUNT[self.unit]
        if not 1 <= self.count <= limit:
            raise TimeframeError(
                f"timeframe count for unit {self.unit!r} must be between 1 and {limit}, "
                f"got {self.count}"
            )

    @classmethod
    def parse(cls, value: str) -> Timeframe:
        """Parses `"15m"`, `"1D"` …; raises `TimeframeError` for anything else."""
        match = _PATTERN.match(value)
        if match is None:
            raise TimeframeError(
                f"invalid timeframe {value!r}: expected a count of 1-9999 and one of the "
                "units s, m, h, D, W, M (for example 1m, 4h, 1D)"
            )
        return cls(int(match.group(1)), cast(TimeframeUnit, match.group(2)))

    def __str__(self) -> str:
        return f"{self.count}{self.unit}"


def timeframe(value: str | Timeframe) -> str:
    """Validates a timeframe and returns its public form."""
    if isinstance(value, Timeframe):
        return str(value)
    return str(Timeframe.parse(value))
