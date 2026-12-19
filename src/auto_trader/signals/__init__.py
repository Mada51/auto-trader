"""전략 신호. 2단계(첫 전략)에서 구현한다.

``signal`` 은 표준 라이브러리 모듈명과 겹쳐 ``signals`` 로 둔다.
전략은 주문을 직접 내지 않고 ``Signal`` 만 만든다. 주문 변환은 ``order`` 쪽 책임이다.
"""

from auto_trader.signals.base import Signal, Strategy

__all__ = ["Signal", "Strategy"]
