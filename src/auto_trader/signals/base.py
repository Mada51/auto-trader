"""전략 인터페이스 초안."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from auto_trader.collector.base import Bar
from auto_trader.core.models import Side


@dataclass(frozen=True, slots=True)
class Signal:
    symbol: str
    side: Side
    target_weight: float
    reason: str = ""


class Strategy(Protocol):
    name: str

    def on_bars(self, bars: Sequence[Bar]) -> Sequence[Signal]: ...
