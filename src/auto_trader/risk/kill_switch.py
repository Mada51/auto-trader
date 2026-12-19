"""Kill switch.

두 경로로 발동된다.
- 코드: 일일 손실 한도 초과 등에서 ``engage(reason)``.
- 운영: ``KILL_SWITCH_FILE`` 경로에 파일을 만들면 (예: ``touch KILL_SWITCH``) 즉시 발동.

한 번 발동되면 프로세스 안에서는 ``reset`` 을 명시적으로 호출하기 전까지 유지된다.
파일은 운영자가 지워야 하며, 파일이 남아 있으면 ``reset`` 해도 계속 발동 상태다.
"""

from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class KillSwitch:
    def __init__(self, trigger_file: Path | None = None) -> None:
        self._trigger_file = trigger_file
        self._reason: str | None = None

    @property
    def engaged(self) -> bool:
        return self.reason is not None

    @property
    def reason(self) -> str | None:
        if self._reason is not None:
            return self._reason
        if self._trigger_file is not None and self._trigger_file.exists():
            return f"kill switch file present: {self._trigger_file}"
        return None

    def engage(self, reason: str) -> None:
        if self._reason is None:
            logger.critical("KILL SWITCH ENGAGED: %s", reason)
            self._reason = reason

    def reset(self) -> None:
        logger.warning("kill switch reset (was: %s)", self._reason)
        self._reason = None
