"""설정으로부터 브로커 어댑터 생성."""

from __future__ import annotations

from auto_trader.brokers.base import Broker
from auto_trader.brokers.kis import KisBroker
from auto_trader.brokers.kiwoom import KiwoomBroker
from auto_trader.brokers.ls import LsBroker
from auto_trader.config.settings import BrokerName, Settings

_ADAPTERS: dict[BrokerName, type[KisBroker | KiwoomBroker | LsBroker]] = {
    BrokerName.KIS: KisBroker,
    BrokerName.KIWOOM: KiwoomBroker,
    BrokerName.LS: LsBroker,
}


def create_broker(settings: Settings) -> Broker:
    return _ADAPTERS[settings.broker](settings.credentials)
