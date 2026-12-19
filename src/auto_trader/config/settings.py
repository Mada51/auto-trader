"""설정 로딩.

원칙
- 키·계좌번호는 환경변수로만 읽는다. 코드·커밋에 넣지 않는다.
- 현재 단계는 모의투자 전용이다. ``TRADING_ENV=live`` 와 알려진 실전 도메인은 거부한다.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from urllib.parse import urlsplit


class ConfigError(ValueError):
    """설정이 잘못되었거나 허용되지 않는 환경을 가리킬 때."""


class TradingEnv(StrEnum):
    PAPER = "paper"
    LIVE = "live"


class BrokerName(StrEnum):
    LS = "ls"
    KIS = "kis"
    KIWOOM = "kiwoom"


# 실전 도메인 차단 목록 (host, port). port 가 None 이면 포트와 무관하게 차단.
# LS 는 실전·모의 도메인 구분을 공식 문서로 확인한 뒤 추가한다.
LIVE_ENDPOINTS: frozenset[tuple[str, int | None]] = frozenset(
    {
        ("openapi.koreainvestment.com", None),  # KIS 실전 (모의는 openapivts)
        ("api.kiwoom.com", None),  # 키움 실전 (모의는 mockapi)
    }
)


class Secret:
    """repr·로그에 값이 새지 않도록 감싼 문자열."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        self._value = value

    def get(self) -> str:
        return self._value

    def __bool__(self) -> bool:
        return bool(self._value)

    def __repr__(self) -> str:
        return "Secret('***')" if self._value else "Secret('')"

    __str__ = __repr__

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Secret) and other._value == self._value

    def __hash__(self) -> int:
        return hash(self._value)


@dataclass(frozen=True, slots=True)
class BrokerCredentials:
    base_url: str
    app_key: Secret
    app_secret: Secret
    account_no: Secret

    def require_complete(self) -> None:
        missing = [
            name
            for name, value in (
                ("app_key", self.app_key),
                ("app_secret", self.app_secret),
                ("account_no", self.account_no),
            )
            if not value
        ]
        if not self.base_url:
            missing.insert(0, "base_url")
        if missing:
            raise ConfigError(f"missing broker credentials: {', '.join(missing)}")


@dataclass(frozen=True, slots=True)
class RiskSettings:
    daily_loss_limit_krw: int = 300_000
    max_symbol_weight: float = 0.2
    max_gross_exposure: float = 0.8
    max_order_value_krw: int = 2_000_000
    max_orders_per_minute: int = 30

    def __post_init__(self) -> None:
        if self.daily_loss_limit_krw <= 0:
            raise ConfigError("daily_loss_limit_krw must be positive")
        if not 0 < self.max_symbol_weight <= 1:
            raise ConfigError("max_symbol_weight must be in (0, 1]")
        if not 0 < self.max_gross_exposure <= 1:
            raise ConfigError("max_gross_exposure must be in (0, 1]")
        if self.max_symbol_weight > self.max_gross_exposure:
            raise ConfigError("max_symbol_weight must not exceed max_gross_exposure")
        if self.max_order_value_krw <= 0:
            raise ConfigError("max_order_value_krw must be positive")
        if self.max_orders_per_minute <= 0:
            raise ConfigError("max_orders_per_minute must be positive")


@dataclass(frozen=True, slots=True)
class Settings:
    trading_env: TradingEnv
    broker: BrokerName
    credentials: BrokerCredentials
    risk: RiskSettings = field(default_factory=RiskSettings)
    kill_switch_file: Path | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        src: Mapping[str, str] = os.environ if env is None else env

        trading_env = _parse_enum(TradingEnv, src.get("TRADING_ENV", "paper"), "TRADING_ENV")
        if trading_env is not TradingEnv.PAPER:
            raise ConfigError("only TRADING_ENV=paper is allowed in this project")

        broker = _parse_enum(BrokerName, src.get("BROKER", ""), "BROKER")
        prefix = broker.value.upper()
        credentials = BrokerCredentials(
            base_url=src.get(f"{prefix}_BASE_URL", "").strip(),
            app_key=Secret(src.get(f"{prefix}_APP_KEY", "")),
            app_secret=Secret(src.get(f"{prefix}_APP_SECRET", "")),
            account_no=Secret(src.get(f"{prefix}_ACCOUNT_NO", "")),
        )
        if credentials.base_url:
            ensure_paper_endpoint(credentials.base_url)

        defaults = RiskSettings()
        risk = RiskSettings(
            daily_loss_limit_krw=_int(
                src, "RISK_DAILY_LOSS_LIMIT_KRW", defaults.daily_loss_limit_krw
            ),
            max_symbol_weight=_float(src, "RISK_MAX_SYMBOL_WEIGHT", defaults.max_symbol_weight),
            max_gross_exposure=_float(src, "RISK_MAX_GROSS_EXPOSURE", defaults.max_gross_exposure),
            max_order_value_krw=_int(src, "RISK_MAX_ORDER_VALUE_KRW", defaults.max_order_value_krw),
            max_orders_per_minute=_int(
                src, "RISK_MAX_ORDERS_PER_MINUTE", defaults.max_orders_per_minute
            ),
        )

        kill_file = src.get("KILL_SWITCH_FILE", "").strip()
        return cls(
            trading_env=trading_env,
            broker=broker,
            credentials=credentials,
            risk=risk,
            kill_switch_file=Path(kill_file) if kill_file else None,
        )


def ensure_paper_endpoint(base_url: str) -> None:
    """실전 도메인이면 ``ConfigError`` 를 던진다."""
    parts = urlsplit(base_url)
    if parts.scheme not in {"https", "wss"}:
        raise ConfigError(f"broker endpoint must use https/wss: {base_url!r}")
    host = (parts.hostname or "").lower()
    for live_host, live_port in LIVE_ENDPOINTS:
        if host == live_host and (live_port is None or parts.port == live_port):
            raise ConfigError(f"live trading endpoint is not allowed: {host}")


def _parse_enum[E: StrEnum](enum_cls: type[E], raw: str, name: str) -> E:
    try:
        return enum_cls(raw.strip().lower())
    except ValueError:
        allowed = ", ".join(m.value for m in enum_cls)
        raise ConfigError(f"{name} must be one of: {allowed} (got {raw!r})") from None


def _int(src: Mapping[str, str], key: str, default: int) -> int:
    raw = src.get(key, "").strip()
    if not raw:
        return default
    try:
        return int(raw.replace("_", ""))
    except ValueError:
        raise ConfigError(f"{key} must be an integer (got {raw!r})") from None


def _float(src: Mapping[str, str], key: str, default: float) -> float:
    raw = src.get(key, "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        raise ConfigError(f"{key} must be a number (got {raw!r})") from None
