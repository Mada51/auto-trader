"""증권사 API 추상화.

``Broker`` 의 ``place_order`` 는 ``auto_trader.order.OrderGateway`` 만 호출한다.
다른 모듈에서 직접 호출하면 architecture 테스트가 실패한다.
"""

from auto_trader.brokers.base import Broker, BrokerError
from auto_trader.brokers.factory import create_broker
from auto_trader.brokers.mock import MockBroker

__all__ = ["Broker", "BrokerError", "MockBroker", "create_broker"]
