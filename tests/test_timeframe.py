from __future__ import annotations

import pytest

from tesseractpro import Timeframe, TimeframeError
from tesseractpro.timeframe import MAX_COUNT, timeframe


@pytest.mark.parametrize(
    "value", ["1m", "15m", "4h", "1D", "1W", "1M", "30s", "60s", "1440m", "12M"]
)
def test_valid(value: str) -> None:
    assert timeframe(value) == value
    assert str(Timeframe.parse(value)) == value


@pytest.mark.parametrize(
    "value",
    ["", "0m", "1", "D", "1d", "1H", "0.5", "61s", "1441m", "25h", "366D", "53W", "13M", "01m"],
)
def test_invalid(value: str) -> None:
    with pytest.raises(TimeframeError):
        timeframe(value)


def test_build() -> None:
    assert str(Timeframe(4, "h")) == "4h"
    assert timeframe(Timeframe(1, "D")) == "1D"
    with pytest.raises(TimeframeError):
        Timeframe(0, "m")
    with pytest.raises(TimeframeError):
        Timeframe(2, "d")  # type: ignore[arg-type]
    with pytest.raises(TimeframeError):
        Timeframe(True, "m")


def test_limits_match_the_spec() -> None:
    assert MAX_COUNT == {"s": 60, "m": 1440, "h": 24, "D": 365, "W": 52, "M": 12}
    assert issubclass(TimeframeError, ValueError)
