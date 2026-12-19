"""주문의 유일한 출구.

전략·운영 코드는 ``Broker.place_order`` 를 직접 부르지 않고 항상 ``OrderGateway.submit`` 을 쓴다.
게이트웨이는 최신 계좌·시세를 조회해 ``RiskManager`` 승인을 받은 주문만 전송한다.
"""

from __future__ import annotations

import asyncio
import logging

from auto_trader.brokers.base import Broker
from auto_trader.core.models import OrderAck, OrderRequest
from auto_trader.risk.manager import RiskDecision, RiskManager

logger = logging.getLogger(__name__)


class OrderRejectedError(Exception):
    def __init__(self, order: OrderRequest, decision: RiskDecision) -> None:
        reasons = ", ".join(v.value for v in decision.violations)
        super().__init__(f"order rejected by risk: {reasons} {decision.detail}".strip())
        self.order = order
        self.decision = decision


class OrderGateway:
    def __init__(self, broker: Broker, risk: RiskManager) -> None:
        self._broker = broker
        self._risk = risk
        # 검증과 전송 사이에 다른 주문이 끼어들어 한도를 넘지 않도록 직렬화한다.
        self._lock = asyncio.Lock()

    async def submit(self, order: OrderRequest) -> OrderAck:
        async with self._lock:
            account = await self._broker.get_account()
            quote = await self._broker.get_quote(order.symbol)
            decision = self._risk.check(order, account, quote)
            if not decision.approved:
                logger.warning("order rejected %s: %s", order, decision)
                raise OrderRejectedError(order, decision)
            self._risk.record_submitted()
            ack = await self._broker.place_order(order)
            logger.info("order submitted %s -> %s", order, ack.order_id)
            return ack
