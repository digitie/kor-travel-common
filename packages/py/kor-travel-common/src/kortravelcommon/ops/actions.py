# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""운영 동작 계약 도우미(설계 §4.9) — tier 확인·결과 → HTTP·멱등 키·Dagster 제출 키.

표준 라이브러리만 쓴다(pydantic 모델은 `ops.models`). 동작별 역할 판정·`ops_action` 저장은
앱 소유이며 이 모듈은 다섯 앱이 같은 규칙을 쓰게 하는 순수 함수만 둔다.

- tier 0 = 확인 없음, 1 = 확인 대화, 2 = 사유 5자 이상, 3 = 정확 문구(`confirm_phrase`).
- 멱등 키: 헤더 `Idempotency-Key`(UUID v4/v7) = 응답·감사의 `action_id`(openapi S6). HTTP 상관 키
  `X-Request-ID`와 다른 값이다.
- 결과 5종: `accepted`(200·202) · `unchanged`(200) · `blocked`(409) · `unknown`(202) ·
  `rejected`(422·403, 존재를 숨기는 앱은 404). `rejected`는 저장하지 않는다.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from collections.abc import Mapping
from typing import Any

__all__ = [
    "ACTION_RESULTS",
    "DEFAULT_ACTION_TIERS",
    "DRY_RUN_ACTIONS",
    "IDEMPOTENCY_IN_PROGRESS",
    "IDEMPOTENCY_KEY_MISMATCH",
    "RESULTS_STORED",
    "action_problem",
    "action_tiers",
    "check_confirmation",
    "dagster_submission_key",
    "force_terminate_phrase",
    "is_extension_action",
    "parse_idempotency_key",
    "request_fingerprint",
    "result_http_status",
    "run_tags",
]

ACTION_RESULTS = ("accepted", "unchanged", "blocked", "unknown", "rejected")
RESULTS_STORED = frozenset({"accepted", "unchanged", "blocked", "unknown"})
IDEMPOTENCY_IN_PROGRESS = "IDEMPOTENCY_IN_PROGRESS"
IDEMPOTENCY_KEY_MISMATCH = "IDEMPOTENCY_KEY_MISMATCH"
MIN_REASON_CHARS = 5

DEFAULT_ACTION_TIERS: Mapping[str, int] = {
    "run.cancel": 2,
    "run.force_terminate": 3,
    "run.reexecute": 1,
    "run.reexecute_from_failure": 1,
    "job.launch": 2,
    "schedule.start": 1,
    "schedule.stop": 1,
    "schedule.reset": 2,
    "sensor.start": 1,
    "sensor.stop": 1,
    "location.reload": 2,
    "failure.ack": 0,
    "failure.mute": 2,
    "failure.unmute": 0,
    "dataset.refresh": 1,
    # parity §3.1(2026-12-17) — Map·PinVi 옛 화면 동작을 공용 이름으로.
    "sensor.reset": 2,
    "schedule.set_cron": 2,
    "schedule.clear_cron": 2,
    "request.create": 1,
    "request.cancel": 2,
    "request.dispatch": 1,
    "dataset.policy_update": 2,
}

DRY_RUN_ACTIONS: frozenset[str] = frozenset({"dataset.refresh", "request.create"})
"""dry-run(효과 없는 계획)을 지원하는 표준 동작. 확장 동작은 앱이 router에 따로 등록한다."""

_EXTENSION = re.compile(r"^x\.[a-z][a-z0-9_]{0,31}\.[a-z][a-z0-9_.]{0,63}$")


def is_extension_action(name: str) -> bool:
    """앱 확장 동작 이름(`x.<app>.<name>`)인가."""
    return bool(_EXTENSION.match(name))


def action_tiers(extra: Mapping[str, int] | None = None) -> dict[str, int]:
    """표준 tier 표 + 앱 확장 동작. 확장은 `x.<app>.<name>`만, 표준 이름은 덮을 수 없다."""
    tiers = dict(DEFAULT_ACTION_TIERS)
    for name, tier in (extra or {}).items():
        if name in tiers or not is_extension_action(name):
            raise ValueError(f"확장 동작은 x.<app>.<name> 형식의 새 이름이어야 한다: {name!r}")
        if tier not in (0, 1, 2, 3):
            raise ValueError(f"tier는 0~3이다: {name!r}")
        tiers[name] = tier
    return tiers

_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[47][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")


def parse_idempotency_key(value: str | None) -> str:
    """UUID v4/v7(소문자 정규화)만 받는다. 아니면 `ValueError`(422 `IDEMPOTENCY_KEY_INVALID`)."""
    if not isinstance(value, str):
        raise ValueError("Idempotency-Key가 없습니다.")
    text = value.strip().lower()
    if not _UUID.match(text):
        raise ValueError("Idempotency-Key는 UUID v4/v7이어야 합니다.")
    return text


def check_confirmation(
    tier: int,
    *,
    reason: str | None,
    confirm_text: str | None,
    confirm_phrase: str | None = None,
    dry_run: bool = False,
    dry_run_supported: bool = False,
) -> str | None:
    """tier 조건을 채우지 못하면 거절 코드(`rejected`), 채우면 None. 단계는 서버가 정한다.

    `dry_run`은 그 동작이 dry-run을 지원할 때만(`dataset.refresh` — dry-run은 tier 0) 확인을
    건너뛴다. 지원하지 않는 동작의 `dry_run`은 `DRY_RUN_UNSUPPORTED`로 거절한다.
    """
    if tier not in (0, 1, 2, 3):
        raise ValueError("tier는 0~3이다.")
    if dry_run:
        return None if dry_run_supported else "DRY_RUN_UNSUPPORTED"
    if tier >= 2 and len((reason or "").strip()) < MIN_REASON_CHARS:
        return "REASON_REQUIRED"
    if tier == 3:
        if not confirm_phrase:
            raise ValueError("tier 3 동작에는 confirm_phrase가 필요하다.")
        if confirm_text != confirm_phrase:
            return "CONFIRM_TEXT_MISMATCH"
    return None


def force_terminate_phrase(run_id: str) -> str:
    """`run.force_terminate`의 확인 문구 = run_id 앞 8자."""
    return run_id[:8]


def result_http_status(
    result: str, *, asynchronous: bool = False, rejected_status: int = 422
) -> int:
    if result == "accepted":
        return 202 if asynchronous else 200
    if result == "unchanged":
        return 200
    if result == "blocked":
        return 409
    if result == "unknown":
        return 202
    if result == "rejected":
        if rejected_status not in (403, 404, 422):
            raise ValueError("rejected는 422·403·404만 쓴다.")
        return rejected_status
    raise ValueError(f"알 수 없는 결과: {result!r}")


def request_fingerprint(body: Mapping[str, Any]) -> str:
    """같은 키·다른 본문(409 `IDEMPOTENCY_KEY_MISMATCH`) 판정용 정규 JSON 지문."""
    canonical = json.dumps(body, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def dagster_submission_key(code_location: str, actor: str, action_id: str) -> str:
    """`launchIdempotentRun` 제출 키 — actor·위치별 파생(형식은 common 하나)."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"kortravel:ops:{code_location}:{actor}:{action_id}"))


def run_tags(*, action_id: str, actor: str, request_id: str | None) -> dict[str, str]:
    tags = {"kortravel/action_id": action_id, "kortravel/actor": actor}
    if request_id:
        tags["kortravel/request_id"] = request_id
    return tags


def action_problem(
    *,
    result: str,
    code: str,
    status: int,
    title: str,
    request_id: str,
    action_id: str | None,
    detail: str | None = None,
) -> dict[str, Any]:
    """M3 problem+json + 확장 멤버 `result`·`action_id`."""
    body: dict[str, Any] = {
        "type": "about:blank",
        "title": title,
        "status": status,
        "code": code,
        "request_id": request_id,
        "errors": [],
        "result": result,
        "action_id": action_id,
    }
    if detail is not None:
        body["detail"] = detail
    return body
