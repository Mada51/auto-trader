"""슬라이딩 윈도우 주문 속도 제한."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta

from auto_trader.core.clock import Clock


class RateLimiter:
    def __init__(self, max_events: int, window: timedelta, clock: Clock) -> None:
        if max_events <= 0:
            raise ValueError("max_events must be positive")
        self._max = max_events
        self._window = window
        self._clock = clock
        self._events: deque[datetime] = deque()

    def _evict(self, now: datetime) -> None:
        while self._events and now - self._events[0] >= self._window:
            self._events.popleft()

    def allows(self) -> bool:
        self._evict(self._clock.now())
        return len(self._events) < self._max

    def record(self) -> None:
        now = self._clock.now()
        self._evict(now)
        self._events.append(now)
