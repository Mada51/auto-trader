"""KRX 시장 규칙: 호가단위, 상하한가.

호가단위는 2023-01-25 시행된 유가증권·코스닥 통합 기준을 따른다.
ETF/ETN 등 별도 호가단위 상품은 이후 단계에서 분리한다.
"""

from __future__ import annotations

# (가격 상한 미만, 호가단위)
_TICK_TABLE: tuple[tuple[int, int], ...] = (
    (2_000, 1),
    (5_000, 5),
    (20_000, 10),
    (50_000, 50),
    (200_000, 100),
    (500_000, 500),
)
_TOP_TICK = 1_000

PRICE_LIMIT_RATE = 0.30  # 일일 가격제한폭 ±30%


def tick_size(price: int) -> int:
    if price <= 0:
        raise ValueError("price must be positive")
    for upper, tick in _TICK_TABLE:
        if price < upper:
            return tick
    return _TOP_TICK


def is_valid_tick(price: int) -> bool:
    return price > 0 and price % tick_size(price) == 0


def round_to_tick(price: int, *, up: bool = False) -> int:
    """가격을 호가단위에 맞춘다. 기본은 내림, ``up=True`` 면 올림."""
    tick = tick_size(price)
    floored = price - price % tick
    if up and floored != price:
        return floored + tick
    return floored


def price_limits(base_price: int) -> tuple[int, int]:
    """기준가로부터 (하한가, 상한가)를 계산한다. 상한가는 내림, 하한가는 올림으로 호가 정렬."""
    upper = round_to_tick(int(base_price * (1 + PRICE_LIMIT_RATE)))
    lower = round_to_tick(max(1, int(base_price * (1 - PRICE_LIMIT_RATE))), up=True)
    return lower, upper
