from __future__ import annotations

import pytest

from auto_trader.core.market import is_valid_tick, price_limits, round_to_tick, tick_size


@pytest.mark.parametrize(
    ("price", "tick"),
    [
        (1_999, 1),
        (2_000, 5),
        (4_995, 5),
        (5_000, 10),
        (19_990, 10),
        (20_000, 50),
        (49_950, 50),
        (50_000, 100),
        (199_900, 100),
        (200_000, 500),
        (499_500, 500),
        (500_000, 1_000),
        (1_200_000, 1_000),
    ],
)
def test_tick_size(price: int, tick: int) -> None:
    assert tick_size(price) == tick


def test_tick_size_rejects_non_positive() -> None:
    with pytest.raises(ValueError, match="positive"):
        tick_size(0)


def test_valid_tick() -> None:
    assert is_valid_tick(70_000)
    assert not is_valid_tick(70_050)
    assert is_valid_tick(45_050)


def test_round_to_tick() -> None:
    assert round_to_tick(70_050) == 70_000
    assert round_to_tick(70_050, up=True) == 70_100
    assert round_to_tick(70_000, up=True) == 70_000


def test_price_limits() -> None:
    lower, upper = price_limits(70_000)
    assert (lower, upper) == (49_000, 91_000)
    assert is_valid_tick(lower)
    assert is_valid_tick(upper)
