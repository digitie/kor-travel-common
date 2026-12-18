# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""커밋된 운영 경보의 전달 lease와 Telegram 메시지 형식.

DB 없이 쓰기: `TelegramAlerter.send_text`(경보 원장 없이 문장 하나)와 `telegram_request`는
SQLAlchemy·원장 표를 쓰지 않는다(이 모듈은 import 때 SQLAlchemy를 읽지 않는다). 원장 lease
(`claim_alerts`·`finish_alert`)만 DB를 쓴다. 자체 Bot API 서버·사내 relay는 `api_base`로 준다.
"""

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


#: 기본 Bot API 주소.
TELEGRAM_API_BASE = "https://api.telegram.org"
_BOT_PATH = re.compile(r"(/bot)[0-9]+(?::|%3[Aa])[A-Za-z0-9_-]+")


def telegram_api_base(value: str = TELEGRAM_API_BASE) -> str:
    """Bot API 주소(`api_base`)를 검사해 끝 `/`를 뗀다.

    http(s) scheme과 host가 있어야 하고 userinfo·query·fragment는 받지 않는다(토큰이 경로에
    붙으므로 주소에 비밀·추가 매개변수를 섞지 않는다). 경로 접두(`https://relay.test/tg`)는 받는다.
    평문 `http`는 loopback·사설 IP·점 없는 서비스 이름(같은 compose 망의 자체 Bot API 서버)만.
    """
    from urllib.parse import urlsplit

    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError("Telegram api_base가 비어 있거나 앞뒤 공백이 있습니다.")
    parts = urlsplit(value)
    if (
        parts.scheme not in {"https", "http"}
        or not parts.hostname
        or "@" in parts.netloc
        or parts.query
        or parts.fragment
        or "?" in value
        or "#" in value
    ):
        raise ValueError("Telegram api_base는 userinfo·query·fragment 없는 http(s) 주소다.")
    if parts.scheme == "http" and not _local_host(parts.hostname):
        # 토큰이 경로에 실린다 — 평문 http는 같은 호스트·사설망 relay에만 허용한다.
        raise ValueError("Telegram api_base의 http는 loopback·사설 IP·서비스 이름에만 쓴다.")
    return value.rstrip("/")


def _local_host(host: str) -> bool:
    import ipaddress

    if host == "localhost" or ("." not in host and ":" not in host):
        return True  # 같은 compose 망의 서비스 이름(`bot-api`)
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return address.is_loopback or address.is_private


class _TelegramPathFilter(logging.Filter):
    """httpx 요청 로그(`HTTP Request: POST …/bot<토큰>/sendMessage`)의 토큰을 가린다.

    `api_base`가 Telegram 주소가 아닐 수 있어(자체 Bot API 서버·relay) host와 무관하게
    `/bot<id>:<토큰>` 경로를 가린다."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001 - 형식이 깨진 기록은 그대로 둔다
            return True
        if "/bot" in message:
            redacted = _BOT_PATH.sub(r"\g<1>[REDACTED]", message)
            if redacted != message:
                record.msg = redacted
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
        api_base: str = TELEGRAM_API_BASE,
    ) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", app):
            raise ValueError("운영 콘솔 앱 이름 형식이 올바르지 않습니다.")
        self._api_base = telegram_api_base(api_base)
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
        label = " ".join(redact_text(alert.job_key).split())[:150]
        signature = " ".join(redact_text(alert.signature).split())[:120]
        return await self._post(f"[{self._app}] {label} · {signature}")

    async def send_text(self, text: str) -> str | None:
        """경보 원장 없이 문장 하나를 보낸다(DB 불필요). 성공이면 None, 아니면 오류 코드.

        본문은 가림(`redact_text`)을 거치고 앞에 `[앱]`을 붙이며 Telegram 한도 안(4096자)으로
        자른다. 재시도는 하지 않는다 — 호출자가 다음 주기에 다시 보낸다."""
        if not isinstance(text, str) or not text.strip():
            raise ValueError("보낼 문장이 비어 있습니다.")
        body = redact_text(text).strip()
        message = f"[{self._app}] {body}"
        # Telegram 한도 4096은 UTF-16 code unit 기준이다(이모지·보조 평면 글자는 2).
        units = message.encode("utf-16-le")
        if len(units) > 8192:
            message = units[:8192].decode("utf-16-le", errors="ignore")
        return await self._post(message)

    async def _post(self, message: str) -> str | None:
        if not self.enabled:
            return "TELEGRAM_DISABLED"
        bot = self._bot_key
        return await telegram_request(
            self._client,
            token=bot,
            chat_id=self._chat_id,
            message=message,
            policy=TelegramPolicy(
                timeout=8, size=16_384, preview_flag=False, http_prefix="TELEGRAM_HTTP_",
                network="TELEGRAM_NETWORK", bad_json="TELEGRAM_BAD_RESPONSE",
            ),
            api_base=self._api_base,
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
    api_base: str = TELEGRAM_API_BASE,
) -> str | None:
    """기존 클라이언트로 한 번만 요청한다. 재시도는 전달 행의 예약 시각을 따른다."""
    import httpx

    from ..http import bounded_request

    try:
        api_base = telegram_api_base(api_base)
    except ValueError:
        return "TELEGRAM_BAD_API_BASE"  # 예외 대신 오류 코드(호출 계약 유지)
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
