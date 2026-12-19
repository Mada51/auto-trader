# auto-trader

LS·KIS·키움 REST API 기반 국내주식 자동매매 봇. **모의투자 전용**입니다.

## 구조

```
src/auto_trader/
  config/     환경변수 설정. TRADING_ENV=live·실전 도메인은 거부
  core/       도메인 모델(원·주 단위 정수), KRX 호가단위·상하한가, 주입 가능한 Clock
  brokers/    Broker 추상 인터페이스(async) + LS/KIS/키움 stub + 테스트용 MockBroker
  collector/  시세 수집 인터페이스 (1단계에서 구현)
  signals/    전략 신호 인터페이스 (2단계에서 구현)
  order/      OrderGateway: 주문의 유일한 출구. risk 승인 후에만 broker 로 전송
  risk/       RiskManager(일일 손실 한도, 종목당·전체 비중, 주문금액, 호가·상하한가 검증),
              RateLimiter, KillSwitch(코드 또는 파일로 발동)
```

주문 흐름: `Strategy → Signal → OrderGateway.submit → RiskManager.check → Broker.place_order`.
`place_order` 를 `order` 모듈 밖에서 부르면 `tests/test_architecture.py` 가 실패합니다.

## 개발

```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # 모의투자 키만. .env 는 커밋 금지
ruff check . && ruff format --check . && mypy && pytest
```

## 운영 kill switch

`KILL_SWITCH_FILE` 경로에 파일을 만들면 모든 신규 주문이 즉시 거부됩니다 (`touch KILL_SWITCH`).
일일 손실 한도에 닿으면 코드가 자동으로 발동하며, 프로세스 재시작 또는 명시적 reset 전까지 유지됩니다.

## 로드맵

0. 프로젝트 골격 (현재)
1. 데이터 수집기 + 백테스트 엔진 (수수료·세금·슬리피지·호가단위·상하한가 반영)
2. 첫 전략 (종가베팅 로직 이식 등)
3. 모의투자 연동 (브로커 어댑터 구현)
4. 운영 배포 (GitHub Actions → Lightsail/GCP, 고정 IP)
