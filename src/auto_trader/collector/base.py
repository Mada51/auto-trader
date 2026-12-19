"""수집기 인터페이스 초안. 1단계에서 저장소·주기와 함께 확정한다."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Bar:
    symbol: str
    start: datetime
    open: int
    high: int
    low: int
    close: int
    volume: int


class BarSource(Protocol):
    def bars(self, symbol: str, start: date, end: date) -> AsyncIterator[Bar]: ...
