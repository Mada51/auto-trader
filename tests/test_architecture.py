"""구조 규칙 검사: 브로커 주문 전송은 order 모듈만 할 수 있다."""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "auto_trader"
ALLOWED = {SRC / "order"}
# 어댑터 자신은 place_order 를 정의·구현하므로 제외
DEFINERS = {SRC / "brokers"}


def _calls_place_order(path: Path) -> bool:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "place_order"
        for node in ast.walk(tree)
    )


def test_only_order_module_places_orders() -> None:
    offenders = [
        str(p.relative_to(SRC))
        for p in SRC.rglob("*.py")
        if not any(p.is_relative_to(d) for d in ALLOWED | DEFINERS) and _calls_place_order(p)
    ]
    assert offenders == [], f"place_order must go through OrderGateway: {offenders}"


def test_no_live_domain_literals_outside_guard() -> None:
    live_hosts = ("openapi.koreainvestment.com", "api.kiwoom.com")
    guard = SRC / "config" / "settings.py"
    offenders = [
        str(p.relative_to(SRC))
        for p in SRC.rglob("*.py")
        if p != guard and any(h in p.read_text(encoding="utf-8") for h in live_hosts)
    ]
    assert offenders == []
