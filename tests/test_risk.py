from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from auto_trader.core.clock import FixedClock
from auto_trader.core.models import (
    AccountSnapshot,
    OrderRequest,
    OrderType,
    Position,
    Quote,
    Side,
)
from auto_trader.risk import KillSwitch, RateLimiter, RiskManager, RiskViolation
from tests.conftest import SAMSUNG


def quote(clock: FixedClock, price: int = 70_000) -> Quote:
    return Quote(SAMSUNG, price, 91_000, 49_000, clock.now())


def buy(qty: int, price: int = 70_000) -> OrderRequest:
    return OrderRequest(SAMSUNG, Side.BUY, qty, OrderType.LIMIT, price)


CASH_ONLY = AccountSnapshot(cash=10_000_000)


def test_approves_normal_buy(risk: RiskManager, clock: FixedClock) -> None:
    assert risk.check(buy(10), CASH_ONLY, quote(clock)).approved


def test_invalid_tick_and_price_band(risk: RiskManager, clock: FixedClock) -> None:
    d = risk.check(buy(1, 70_050), CASH_ONLY, quote(clock))
    assert RiskViolation.INVALID_TICK in d.violations
    d = risk.check(buy(1, 92_000), CASH_ONLY, quote(clock))
    assert RiskViolation.OUTSIDE_PRICE_LIMIT in d.violations


def test_max_order_value(risk: RiskManager, clock: FixedClock) -> None:
    # 70,000 * 50 = 3,500,000 > 3,000,000
    assert RiskViolation.MAX_ORDER_VALUE in risk.check(buy(50), CASH_ONLY, quote(clock)).violations


def test_symbol_weight(risk: RiskManager, clock: FixedClock) -> None:
    account = AccountSnapshot(
        cash=8_600_000, positions={SAMSUNG: Position(SAMSUNG, 20, 70_000, 70_000)}
    )
    # 보유 1,400,000 + 주문 700,000 = 2,100,000 / 10,000,000 = 21% > 20%
    d = risk.check(buy(10), account, quote(clock))
    assert d.violations == (RiskViolation.MAX_SYMBOL_WEIGHT,)


def test_gross_exposure(risk: RiskManager, clock: FixedClock) -> None:
    positions = {
        f"{i:06d}": Position(f"{i:06d}", 100, 10_000, 10_000) for i in range(8)
    }  # 8,000,000 보유
    account = AccountSnapshot(cash=2_000_000, positions=positions)
    d = risk.check(buy(1), account, quote(clock))
    assert RiskViolation.MAX_GROSS_EXPOSURE in d.violations


def test_insufficient_cash(risk: RiskManager, clock: FixedClock) -> None:
    account = AccountSnapshot(
        cash=100_000, positions={"000660": Position("000660", 50, 200_000, 200_000)}
    )
    d = risk.check(buy(2), account, quote(clock))
    assert RiskViolation.INSUFFICIENT_CASH in d.violations


def test_sell_requires_position_but_skips_weight(risk: RiskManager, clock: FixedClock) -> None:
    sell = OrderRequest(SAMSUNG, Side.SELL, 5, OrderType.LIMIT, 70_000)
    d = risk.check(sell, CASH_ONLY, quote(clock))
    assert d.violations == (RiskViolation.INSUFFICIENT_POSITION,)
    heavy = AccountSnapshot(cash=0, positions={SAMSUNG: Position(SAMSUNG, 100, 70_000, 70_000)})
    risk.start_day(heavy)
    assert risk.check(sell, heavy, quote(clock)).approved


def test_market_order_uses_quote_price(risk: RiskManager, clock: FixedClock) -> None:
    order = OrderRequest(SAMSUNG, Side.BUY, 50, OrderType.MARKET)
    d = risk.check(order, CASH_ONLY, quote(clock))
    assert RiskViolation.MAX_ORDER_VALUE in d.violations


def test_daily_loss_engages_kill_switch(risk: RiskManager, clock: FixedClock) -> None:
    risk.start_day(CASH_ONLY)
    losing = AccountSnapshot(cash=9_500_000)
    d = risk.check(buy(1), losing, quote(clock))
    assert d.violations == (RiskViolation.KILL_SWITCH,)
    assert risk.kill_switch.engaged
    # 손실이 회복돼도 명시적 reset 전까지 유지
    assert not risk.check(buy(1), CASH_ONLY, quote(clock)).approved


def test_daily_baseline_rolls_over(risk: RiskManager, clock: FixedClock) -> None:
    risk.start_day(CASH_ONLY)
    clock.set(clock.now() + timedelta(days=1))
    # 새 날에는 현재 자산이 기준이 되므로 전일 손실로 차단되지 않는다
    assert risk.check(buy(1), AccountSnapshot(cash=9_000_000), quote(clock)).approved


def test_rate_limit(risk: RiskManager, clock: FixedClock) -> None:
    for _ in range(3):
        assert risk.check(buy(1), CASH_ONLY, quote(clock)).approved
        risk.record_submitted()
    d = risk.check(buy(1), CASH_ONLY, quote(clock))
    assert d.violations == (RiskViolation.RATE_LIMIT,)
    clock.set(clock.now() + timedelta(minutes=1))
    assert risk.check(buy(1), CASH_ONLY, quote(clock)).approved


def test_rate_limiter_window(clock: FixedClock) -> None:
    limiter = RateLimiter(2, timedelta(seconds=10), clock)
    limiter.record()
    clock.set(clock.now() + timedelta(seconds=5))
    limiter.record()
    assert not limiter.allows()
    clock.set(clock.now() + timedelta(seconds=5))
    assert limiter.allows()


def test_kill_switch_file(tmp_path: Path) -> None:
    trigger = tmp_path / "KILL_SWITCH"
    ks = KillSwitch(trigger)
    assert not ks.engaged
    trigger.touch()
    assert ks.engaged
    assert "file" in (ks.reason or "")
    trigger.unlink()
    assert not ks.engaged


def test_kill_switch_manual_reset() -> None:
    ks = KillSwitch()
    ks.engage("test")
    ks.engage("second reason ignored")
    assert ks.reason == "test"
    ks.reset()
    assert not ks.engaged
