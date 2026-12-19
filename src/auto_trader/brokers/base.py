"""증권사 공통 인터페이스."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from types import TracebackType
from typing import Self

from auto_trader.core.models import AccountSnapshot, Execution, OrderAck, OrderRequest, Quote


class BrokerError(RuntimeError):
    """증권사 API 호출 실패."""


class Broker(ABC):
    """LS·KIS·키움 어댑터가 구현하는 비동기 인터페이스.

    어댑터는 증권사별 TR·필드명을 이 인터페이스의 도메인 모델로 변환하는 책임만 진다.
    리스크 판단은 하지 않는다 (``auto_trader.risk``).
    """

    name: str

    @abstractmethod
    async def authenticate(self) -> None:
        """접근 토큰 발급·갱신."""

    @abstractmethod
    async def get_quote(self, symbol: str) -> Quote:
        """현재가와 당일 상하한가."""

    @abstractmethod
    async def place_order(self, order: OrderRequest) -> OrderAck:
        """주문 전송. ``OrderGateway`` 외에서 호출 금지."""

    @abstractmethod
    async def cancel_order(self, order_id: str) -> None:
        """주문 취소."""

    @abstractmethod
    async def get_account(self) -> AccountSnapshot:
        """예수금과 보유 종목."""

    @abstractmethod
    async def get_executions(self, since: datetime | None = None) -> list[Execution]:
        """체결 내역."""

    async def close(self) -> None:  # noqa: B027 - 선택적 훅
        """세션·커넥션 정리."""

    async def __aenter__(self) -> Self:
        await self.authenticate()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()
