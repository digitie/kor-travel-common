# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""커밋된 운영 경보의 전달 lease와 Telegram 메시지 형식."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .events import LedgerConfig
from .failure_store import _emit_signature
from .redaction import redact_text

if TYPE_CHECKING:
    import httpx
    from sqlalchemy.ext.asyncio import AsyncConnection


@dataclass(frozen=True)
class ClaimedAlert:
    signature: str
    run_id: str
    job_key: str
    attempt: int


async def claim_alerts(
    conn: AsyncConnection,
    cfg: LedgerConfig,
    *,
    limit: int = 8,
) -> list[ClaimedAlert]:
    """짧은 transaction에서 예약한다. 호출자는 커밋한 뒤 메시지를 보낸다."""
    from sqlalchemy import text

    if type(limit) is not int or not 1 <= limit <= 32:
        raise ValueError("경보 예약 한도는 1~32여야 합니다.")
    delivery = cfg.q("ops_alert_delivery")
    # 만료도 집계 이벤트를 발행한다. 다른 쓰기가 잡은 서명은 다음 주기에 처리한다.
    groups = cfg.q("ops_failure_signature")
    expired = await conn.execute(
        text(f"""WITH due AS (
            SELECT a.signature, a.run_id, a.channel
            FROM {delivery} AS a JOIN {groups} AS g ON g.signature = a.signature
            WHERE a.status = 'pending' AND a.attempts = 5 AND a.next_attempt_at <= now()
            ORDER BY a.next_attempt_at, a.created_at, a.signature, a.run_id
            LIMIT :limit FOR NO KEY UPDATE OF g SKIP LOCKED FOR UPDATE OF a SKIP LOCKED
          )
          UPDATE {delivery} AS d
          SET status = 'failed', error_code = 'DELIVERY_LEASE_EXPIRED', next_attempt_at = NULL
          FROM due
          WHERE (d.signature, d.run_id, d.channel) = (due.signature, due.run_id, due.channel)
          RETURNING d.signature"""),
        {"limit": limit},
    )
    for signature in set(expired.scalars()):
        await _emit_signature(conn, cfg, signature)
    result = await conn.execute(
        text(f"""WITH due AS (
            SELECT signature, run_id, channel
            FROM {delivery}
            WHERE status IN ('pending', 'failed') AND attempts < 5 AND next_attempt_at <= now()
            ORDER BY next_attempt_at, created_at, signature, run_id
            LIMIT :limit FOR UPDATE SKIP LOCKED
          )
          UPDATE {delivery} AS d SET status = 'pending', attempts = d.attempts + 1,
            next_attempt_at = now() + interval '5 minutes'
          FROM due
          WHERE (d.signature, d.run_id, d.channel) = (due.signature, due.run_id, due.channel)
          RETURNING d.signature, d.run_id, d.job_key, d.attempts"""),
        {"limit": limit},
    )
    return [ClaimedAlert(row.signature, row.run_id, row.job_key, row.attempts) for row in result]


async def finish_alert(
    conn: AsyncConnection,
    cfg: LedgerConfig,
    alert: ClaimedAlert,
    *,
    error_code: str | None,
) -> bool:
    """같은 예약 회차의 결과만 갱신한다. 새 작업자가 재예약했으면 이전 결과를 버린다."""
    from sqlalchemy import text

    if error_code is not None and not re.fullmatch(r"[A-Z][A-Z0-9_]{0,63}", error_code):
        raise ValueError("경보 실패 코드는 제한된 코드만 저장할 수 있습니다.")
    status = "sent" if error_code is None else "failed"
    retry_minutes = (
        min(60, 5 * 2 ** (alert.attempt - 1)) if error_code and alert.attempt < 5 else None
    )
    table = cfg.q("ops_alert_delivery")
    # 브리지와 같은 서명 행을 먼저 잠근다. 잠금 대기 뒤 별도 SQL로 집계를 읽어야
    # READ COMMITTED에서 직전 커밋의 발생 횟수와 전달 상태가 함께 보인다.
    await conn.execute(
        text(f"SELECT 1 FROM {cfg.q('ops_failure_signature')} "
             "WHERE signature = :signature FOR NO KEY UPDATE"),
        {"signature": alert.signature},
    )
    result = await conn.execute(
        text(f"""UPDATE {table} SET
          status = :status, error_code = :error_code,
          sent_at = CASE WHEN :status = 'sent' THEN now() ELSE NULL END,
          next_attempt_at = now() + make_interval(mins => CAST(:delay AS integer))
          WHERE signature = :signature AND run_id = :run_id AND channel = 'telegram'
            AND attempts = :attempt AND status = 'pending'"""),
        {
            "status": status,
            "error_code": error_code,
            "delay": retry_minutes,
            "signature": alert.signature,
            "run_id": alert.run_id,
            "attempt": alert.attempt,
        },
    )
    if result.rowcount != 1:
        return False
    await _emit_signature(conn, cfg, alert.signature)
    return True


class _TelegramPathFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        if "api.telegram.org/bot" in message:
            record.msg = re.sub(
                r"(api\.telegram\.org/bot)[0-9]+(?::|%3[Aa])[A-Za-z0-9_-]+",
                r"\g<1>[REDACTED]",
                message,
            )
            record.args = ()
        return True


_TELEGRAM_PATH_FILTER = _TelegramPathFilter()


class TelegramAlerter:
    """hook 없는 전용 HTTP 클라이언트와 신뢰할 수 있는 transport로 Telegram에 연결한다."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        app: str,
        bot_key: str,
        chat_id: str,
    ) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", app):
            raise ValueError("운영 콘솔 앱 이름 형식이 올바르지 않습니다.")
        self._client = client
        self._app = app
        self._bot_key = bot_key.strip()
        self._chat_id = chat_id.strip()
        if self._bot_key and not re.fullmatch(r"[0-9]{1,20}:[A-Za-z0-9_-]{20,100}", self._bot_key):
            raise ValueError("Telegram 봇 키 형식이 올바르지 않습니다.")
        self.enabled = bool(self._bot_key and self._chat_id)
        if self.enabled:
            logging.getLogger("httpx").addFilter(_TELEGRAM_PATH_FILTER)

    async def send(self, alert: ClaimedAlert) -> str | None:
        import httpx

        from ..http import bounded_request

        if not self.enabled:
            return "TELEGRAM_DISABLED"
        if self._client.event_hooks.get("request") or self._client.event_hooks.get("response"):
            return "TELEGRAM_CLIENT_HOOKS"
        label = " ".join(redact_text(alert.job_key).split())[:150]
        signature = " ".join(redact_text(alert.signature).split())[:120]
        try:
            response = await bounded_request(
                self._client,
                "POST",
                f"https://api.telegram.org/bot{self._bot_key}/sendMessage",
                json={"chat_id": self._chat_id, "text": f"[{self._app}] {label} · {signature}"},
                total_timeout_seconds=8.0,
                max_response_bytes=16_384,
                follow_redirects=False,
            )
        except httpx.HTTPError:
            return "TELEGRAM_NETWORK"
        if response.status_code != 200:
            return f"TELEGRAM_HTTP_{response.status_code}"
        try:
            result = response.json()
        except ValueError:
            return "TELEGRAM_BAD_RESPONSE"
        if not isinstance(result, dict) or result.get("ok") is not True:
            return "TELEGRAM_REJECTED"
        return None
