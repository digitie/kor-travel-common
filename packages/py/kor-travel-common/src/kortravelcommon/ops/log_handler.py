# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""`OpsLogHandler` — system 로그를 `ops_log`에 저장하고 같은 transaction에서 `log.tail`을 낸다.

설계 §9.2·§6.2, ADR-023 결정 2·3. 앱의 logging 설정에 더하는 handler 하나다(설정 자체는 앱 소유).

- 기본 수준 `WARNING`. 레코드는 가린 뒤(message·detail) 손실 허용 큐(`QueueCallSink`)에 넣고,
  배치 writer가 `ops_log` INSERT와 원장 `log.tail` 이벤트를 한 transaction으로 쓴다.
- 큐가 넘치거나 DB가 실패하면 버리고 `dropped`로 센다. 로깅 호출은 막히지 않는다.
- 이 패키지 자체의 로그(`kortravelcommon.ops.*`)는 받지 않는다(DB 실패 로그가 큐로 도는 고리 방지).
- `extra={"event": "provider.fetch_failed", "ops_detail": {...}}`로 분류 코드와 구조화 세부를
  넘긴다.
"""

from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any

from .calllog import QueueCallSink
from .context import actor_var, request_id_var, run_id_var, writing_var
from .redaction import redact_text, redact_value

if TYPE_CHECKING:  # pragma: no cover
    from sqlalchemy.ext.asyncio import AsyncEngine

    from .events import LedgerConfig

__all__ = ["OpsLogHandler", "normalize_level", "ops_log_writer"]

_KST = timezone(timedelta(hours=9), "KST")
MAX_MESSAGE_BYTES = 2048
_EVENT = re.compile(r"^[a-z0-9_.]{1,64}$")


def _cut_utf8(text: str, limit: int = MAX_MESSAGE_BYTES) -> str:
    """UTF-8 바이트 기준 2 KiB(문자 경계 유지, §10)."""
    raw = text.encode("utf-8")
    if len(raw) <= limit:
        return text
    return raw[:limit].decode("utf-8", errors="ignore")
_SKIP_PREFIX = "kortravelcommon.ops"


def _str_or_none(value: Any) -> str | None:
    return None if value is None else str(value)[:200]


def normalize_level(levelno: int) -> str:
    """Python·Dagster 수준을 다섯 단계로(§2.2)."""
    if levelno >= logging.CRITICAL:
        return "CRITICAL"
    if levelno >= logging.ERROR:
        return "ERROR"
    if levelno >= logging.WARNING:
        return "WARNING"
    if levelno >= logging.INFO:
        return "INFO"
    return "DEBUG"


def ops_log_writer(engine: AsyncEngine, cfg: LedgerConfig, *, source: str = "system") -> Any:
    """`ops_log` INSERT + `log.tail` 이벤트를 한 transaction으로 쓰는 배치 writer."""
    import json

    from sqlalchemy import text

    from .events import emit_events

    sql = text(
        f"INSERT INTO {cfg.q('ops_log')} (log_id, at, level, logger, event, message, request_id, "
        "run_id, actor, detail) VALUES (:log_id, CAST(CAST(:at AS text) AS timestamptz), "
        ":level, :logger, "
        ":event, :message, :request_id, :run_id, :actor, CAST(:detail AS jsonb)) "
        "ON CONFLICT (log_id) DO NOTHING"
    )

    async def write(records: list[dict[str, Any]]) -> None:
        rows = [
            {**r, "detail": json.dumps(r["detail"], ensure_ascii=False, default=str)}
            for r in records
        ]
        events = [
            {
                "topic": "log.tail",
                "key": r["log_id"],
                "kind": "log.line",
                "data": {
                    "log_id": r["log_id"], "source": source, "level": r["level"], "at": r["at"],
                    "logger": r["logger"], "event": r["event"], "message": r["message"],
                    "request_id": r["request_id"], "run_id": r["run_id"],
                },
            }
            for r in records
        ]
        async with engine.begin() as conn:
            await conn.execute(sql, rows if len(rows) > 1 else rows[0])
            await emit_events(conn, cfg.schema, events)

    return write


class OpsLogHandler(logging.Handler):
    """logging handler. `start(writer)`를 이벤트 루프에서 부르고 종료 때 `await stop()`."""

    def __init__(self, level: int = logging.WARNING, *, max_queue: int = 1024) -> None:
        super().__init__(level)
        self._max_queue = max_queue
        self.sink: QueueCallSink | None = None
        self.dropped_before_start = 0

    def start(self, writer: Any, *, batch: int = 100, flush_seconds: float = 0.25) -> None:
        if self.sink is not None:
            raise RuntimeError("이미 시작했다.")
        self.sink = QueueCallSink(writer, max_queue=self._max_queue, batch=batch,
                                  flush_seconds=flush_seconds)
        self.sink.start()

    async def stop(self) -> None:
        if self.sink is not None:
            await self.sink.stop()

    @property
    def dropped(self) -> int:
        return self.dropped_before_start + (self.sink.dropped if self.sink else 0)

    def build_record(self, record: logging.LogRecord) -> dict[str, Any]:
        try:
            message = record.getMessage()
        except Exception:
            message = str(record.msg)
        if record.exc_info and record.exc_info[1] is not None:
            exc = record.exc_info[1]
            message = f"{message} | {type(exc).__module__}.{type(exc).__qualname__}: {exc}"
        detail = getattr(record, "ops_detail", None)
        event = getattr(record, "event", None)
        return {
            "log_id": "l_" + uuid.uuid4().hex,
            "at": datetime.fromtimestamp(record.created, _KST).isoformat(timespec="milliseconds"),
            "level": normalize_level(record.levelno),
            "logger": record.name[:200],
            "event": event if isinstance(event, str) and _EVENT.match(event) else None,
            "message": _cut_utf8(redact_text(message)),
            "request_id": request_id_var.get(),
            "run_id": run_id_var.get(),
            "actor": _str_or_none(actor_var.get()),
            "detail": redact_value(detail) if isinstance(detail, dict) else {},
        }

    def emit(self, record: logging.LogRecord) -> None:
        if record.name.startswith(_SKIP_PREFIX) or writing_var.get():
            return  # 자기 로그·기록 쓰는 중의 드라이버 로그가 다시 큐로 도는 고리 방지
        try:
            built = self.build_record(record)
        except Exception:
            self.handleError(record)
            return
        if self.sink is None:
            self.dropped_before_start += 1
            return
        self.sink.submit(built)
