"""주문 전 리스크 검증."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from auto_trader.config.settings import RiskSettings
from auto_trader.core.clock import Clock
from auto_trader.core.market import is_valid_tick
from auto_trader.core.models import AccountSnapshot, OrderRequest, OrderType, Quote, Side
from auto_trader.risk.kill_switch import KillSwitch
from auto_trader.risk.rate_limit import RateLimiter

logger = logging.getLogger(__name__)


class RiskViolation(StrEnum):
    KILL_SWITCH = "kill_switch"
    DAILY_LOSS_LIMIT = "daily_loss_limit"
    RATE_LIMIT = "rate_limit"
    INVALID_TICK = "invalid_tick"
    OUTSIDE_PRICE_LIMIT = "outside_price_limit"
    MAX_ORDER_VALUE = "max_order_value"
    MAX_SYMBOL_WEIGHT = "max_symbol_weight"
    MAX_GROSS_EXPOSURE = "max_gross_exposure"
    INSUFFICIENT_CASH = "insufficient_cash"
    INSUFFICIENT_POSITION = "insufficient_position"
    NO_EQUITY = "no_equity"


@dataclass(frozen=True, slots=True)
class RiskDecision:
    violations: tuple[RiskViolation, ...] = ()
    detail: str = ""

    @property
    def approved(self) -> bool:
        return not self.violations


class RiskManager:
    """주문 하나를 계좌·시세 상태와 대조해 승인 여부를 판단한다.

    - kill switch 가 켜져 있으면 매수·매도 모두 거부한다.
    - 당일 시작 자산 대비 손실이 한도에 닿으면 kill switch 를 켠다.
    - 비중 한도는 매수에만 적용한다. 매도는 노출을 줄이므로 허용한다.
    """

    def __init__(
        self,
        settings: RiskSettings,
        clock: Clock,
        kill_switch: KillSwitch | None = None,
    ) -> None:
        self._settings = settings
        self._clock = clock
        self.kill_switch = kill_switch or KillSwitch()
        self._rate = RateLimiter(settings.max_orders_per_minute, timedelta(minutes=1), clock)
        self._day: date | None = None
        self._start_equity: int | None = None

    def start_day(self, account: AccountSnapshot) -> int:
        """장 시작 시 기준 자산을 기록한다. 호출하지 않으면 그날 첫 검증 시점 자산을 쓴다."""
        self._day = self._clock.now().date()
        self._start_equity = account.equity
        logger.info("risk day start %s equity=%d", self._day, self._start_equity)
        return self._start_equity

    def daily_pnl(self, account: AccountSnapshot) -> int:
        start = self._start_equity
        if start is None or self._day != self._clock.now().date():
            start = self.start_day(account)
        return account.equity - start

    def check(self, order: OrderRequest, account: AccountSnapshot, quote: Quote) -> RiskDecision:
        s = self._settings

        pnl = self.daily_pnl(account)
        if pnl <= -s.daily_loss_limit_krw:
            self.kill_switch.engage(f"daily loss {pnl:,} KRW hit limit {s.daily_loss_limit_krw:,}")

        if self.kill_switch.engaged:
            return RiskDecision((RiskViolation.KILL_SWITCH,), self.kill_switch.reason or "")

        violations: list[RiskViolation] = []
        if not self._rate.allows():
            violations.append(RiskViolation.RATE_LIMIT)

        price = quote.price if order.order_type is OrderType.MARKET else order.limit_price
        if price is None:  # OrderRequest 가 보장하지만 타입 좁히기용
            raise ValueError("order price could not be determined")
        if order.order_type is OrderType.LIMIT:
            if not is_valid_tick(price):
                violations.append(RiskViolation.INVALID_TICK)
            if not quote.lower_limit <= price <= quote.upper_limit:
                violations.append(RiskViolation.OUTSIDE_PRICE_LIMIT)

        value = price * order.quantity
        if value > s.max_order_value_krw:
            violations.append(RiskViolation.MAX_ORDER_VALUE)

        if order.side is Side.BUY:
            equity = account.equity
            if equity <= 0:
                violations.append(RiskViolation.NO_EQUITY)
            else:
                if value > account.cash:
                    violations.append(RiskViolation.INSUFFICIENT_CASH)
                if (account.position_value(order.symbol) + value) / equity > s.max_symbol_weight:
                    violations.append(RiskViolation.MAX_SYMBOL_WEIGHT)
                if (account.positions_value + value) / equity > s.max_gross_exposure:
                    violations.append(RiskViolation.MAX_GROSS_EXPOSURE)
        else:
            held = account.positions.get(order.symbol)
            if held is None or held.quantity < order.quantity:
                violations.append(RiskViolation.INSUFFICIENT_POSITION)

        return RiskDecision(tuple(violations))

    def record_submitted(self) -> None:
        """승인된 주문이 실제로 전송된 뒤 호출해 속도 제한에 반영한다."""
        self._rate.record()
