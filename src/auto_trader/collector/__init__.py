"""시세 수집기. 1단계(데이터 수집기 + 백테스트 엔진)에서 구현한다."""

from auto_trader.collector.base import Bar, BarSource

__all__ = ["Bar", "BarSource"]
