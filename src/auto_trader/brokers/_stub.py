"""실제 API 연동 전 어댑터 공통 뼈대."""

from __future__ import annotations

from datetime import datetime
from typing import NoReturn

from auto_trader.brokers.base import Broker
from auto_trader.config.settings import BrokerCredentials, ensure_paper_endpoint
from auto_trader.core.models import AccountSnapshot, Execution, OrderAck, OrderRequest, Quote


class StubBroker(Broker):
    """3단계(모의투자 연동)에서 구현한다. 지금은 생성 시 설정 검증만 한다."""

    def __init__(self, credentials: BrokerCredentials) -> None:
        credentials.require_complete()
        ensure_paper_endpoint(credentials.base_url)
        self._credentials = credentials

    def _todo(self) -> NoReturn:
        raise NotImplementedError(f"{self.name} adapter is not implemented yet")

    async def authenticate(self) -> None:
        self._todo()

    async def get_quote(self, symbol: str) -> Quote:
        self._todo()

    async def place_order(self, order: OrderRequest) -> OrderAck:
        self._todo()

    async def cancel_order(self, order_id: str) -> None:
        self._todo()

    async def get_account(self) -> AccountSnapshot:
        self._todo()

    async def get_executions(self, since: datetime | None = None) -> list[Execution]:
        self._todo()
