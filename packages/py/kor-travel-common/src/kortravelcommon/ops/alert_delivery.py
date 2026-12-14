# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""커밋된 운영 경보의 전달 lease와 Telegram 메시지 형식."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from .events import LedgerConfig
from .failure_processor import DeliveryResult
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
    outcome = DeliveryResult(error_code)
    status = outcome.status
    delay = outcome.retry_after(alert.attempt, 5)
    retry_minutes = int(delay.total_seconds() // 60) if delay else None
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
        if not self.enabled:
            return "TELEGRAM_DISABLED"
        label = " ".join(redact_text(alert.job_key).split())[:150]
        signature = " ".join(redact_text(alert.signature).split())[:120]
        bot = self._bot_key
        return await telegram_request(
            self._client,
            token=bot,
            chat_id=self._chat_id,
            message=f"[{self._app}] {label} · {signature}",
            policy=TelegramPolicy(
                timeout=8, size=16_384, preview_flag=False, http_prefix="TELEGRAM_HTTP_",
                network="TELEGRAM_NETWORK", bad_json="TELEGRAM_BAD_RESPONSE",
            ),
        )


@dataclass(frozen=True)
class TelegramPolicy:
    """기존 발송기의 응답 계약. 응답 본문과 예외 메시지는 저장하지 않는다."""

    timeout: float
    size: int
    network: Literal["class", "upper", "TELEGRAM_NETWORK", "TELEGRAM_UNAVAILABLE"]
    rejected: str = "TELEGRAM_REJECTED"
    bad_json: str = "BAD_JSON"
    http_prefix: str = "HTTP_"
    preview_flag: bool = True
    status_only: bool = False


async def telegram_request(
    client: httpx.AsyncClient,
    *,
    token: str,
    chat_id: str,
    message: str,
    policy: TelegramPolicy,
    api_base: str = "https://api.telegram.org",
) -> str | None:
    """기존 클라이언트로 한 번만 요청한다. 재시도는 전달 행의 예약 시각을 따른다."""
    import httpx

    from ..http import bounded_request

    if any(client.event_hooks.get(name) for name in ("request", "response")):
        return "TELEGRAM_CLIENT_HOOKS"
    logging.getLogger("httpx").addFilter(_TELEGRAM_PATH_FILTER)
    payload: dict[str, str | bool] = {"chat_id": chat_id, "text": message}
    if policy.preview_flag:
        payload["disable_web_page_preview"] = True
    try:
        response = await bounded_request(
            client, "POST", f"{api_base}/bot{token}/sendMessage", json=payload,
            max_response_bytes=policy.size, total_timeout_seconds=policy.timeout,
            follow_redirects=False,
        )
    except (httpx.HTTPError, TimeoutError) as exc:
        name = type(exc).__name__[:64]
        if policy.network == "class":
            return name
        if policy.network == "upper":
            return name.upper()
        return policy.network
    except ValueError:
        if policy.network == "TELEGRAM_UNAVAILABLE":
            return policy.network
        raise
    if response.status_code != 200:
        return f"{policy.http_prefix}{response.status_code}"
    if policy.status_only:
        return None
    try:
        result = response.json()
    except ValueError:
        return policy.bad_json
    if not isinstance(result, dict) or result.get("ok") is not True:
        return policy.rejected
    return None
