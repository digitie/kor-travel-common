# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: pinvi@add00d28d56eb3c5158f515624d0765ce7df1dba apps/api/app/api/v1/admin_roles_issues.py
# Derived-From: pinvi@add00d28d56eb3c5158f515624d0765ce7df1dba
# apps/api/app/core/admin_roles_issue_metrics.py (고정 창 상한·본문 검사, PR #919)
# Modified: 2026-12-18 — 경로·operation_id·주체 guard·허용 Origin·오류 봉투·카운터 콜백을 주입받는
# 라우터 팩토리로 바꾸고, Origin 검사를 라우트 처리기 앞으로 옮겼다. 모르는 값은 항목만 버리고
# (주체, 종류) 1시간 중복 제거·메모리 상한·단조 시계를 더했다(T-225).
"""관리 셸의 역할 형식 오류 보고를 받는 FastAPI 라우터(extra ``web``, Prometheus 없음).

공용 ``useAdminRoles``의 ``onIssue``(AC-17)를 브라우저
보고기(``@kor-travel/ui/admin-roles-issue-report``)가
``POST``로 보낸다. 본문은 오류 종류 목록(``{"issues": ["unknown-role"]}``)뿐이다. 이 모듈은
검사·상한·라우터만 두고 지표는
콜백(``on_report``·``on_dropped``)으로 넘긴다 — Prometheus 카운터는
``web.admin_roles_issues_metrics``(extra ``prometheus``)가 맡는다.

검사 순서(고정)::

    ① Origin 허용 목록 → 403   (라우트 처리기 앞 — ``subject_guard``의 인증·DB 조회가 실행되지
      않는다)
    ② ``subject_guard``        (앱 의존: 서버가 아는 관리 가능 주체만 통과, 아니면 401·403을 던진다)
    ③ 본문 512바이트(선언·실제) → 400
    ④ 형식(``issues`` 1~16개, 형식이 맞는 문자열) → 400
    ⑤ 모르는 값은 그 항목만 dropped
    ⑥ (주체, 종류) 중복 제거(1시간) → ⑦ 창 상한 → ⑧ 센다

①②에서 거절한 요청은 세지도 dropped로 세지도 않는다. 상한을 넘은 보고는 204로 받고 dropped로만
센다(공격자가 알 수 없다).

Origin 규칙은 BFF용 ``isSameOriginRequest``와 다르다: **허용 목록만**
본다(``origins.normalize_origin``으로 양쪽을 정규화, ``null``·``*``·
경로가 붙은 항목은 버린다) — ``Sec-Fetch-Site`` 거절은 없다(다른 origin의 웹이 API를 부르는 것이
정상이다). 요청 Origin은 브라우저가
보내는 정규 형태(소문자 host·기본 포트 생략)와 글자까지 같아야 한다. 헤더가 둘 이상이면 거절한다.

본문은 원문 stream에서 512바이트까지만 읽고 Pydantic 모델을 쓰지 않는다(422가 입력을 되돌려 주지
않게). 요청에서 온 값(Origin·User-Agent·본문)은
어떤 로그에도 남기지 않는다. 상한기는 worker(프로세스)마다 따로이므로 전체 상한은 ``total × worker
수``다. 한 이벤트 루프 안에서 ``await`` 없이
갱신하고 ``threading.Lock``으로도 보호한다.

이 모듈은 ``from __future__ import annotations``를 쓰지 않는다 — FastAPI가 라우트 함수의 주석을
모듈 전역에서 평가한다.
"""

import hashlib
import json
import logging
import re
import threading
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Final

from fastapi import APIRouter, Depends, Request, Response
from fastapi.routing import APIRoute
from starlette.requests import ClientDisconnect

from ..admin_roles import ADMIN_ROLES_ISSUES
from ..origins import normalize_origin
from .problems import problem_response

__all__ = [
    "ERROR_ORIGIN_NOT_ALLOWED",
    "ERROR_REPORT_INVALID",
    "ERROR_SUBJECT_REQUIRED",
    "MAX_REPORT_BYTES",
    "MAX_REPORT_ENTRIES",
    "AdminRolesIssueLimiter",
    "Admission",
    "ErrorRenderer",
    "ParsedReport",
    "make_admin_roles_issue_router",
    "parse_admin_roles_issue_report",
]

_logger = logging.getLogger(__name__)

#: ``{"issues":["unknown-role"]}`` 꼴이면 100바이트도 안 된다. 넘으면 읽지 않고 거절한다.
MAX_REPORT_BYTES: Final[int] = 512
#: 보고 한 건의 ``issues`` 항목 수 상한. 닫힌 어휘(5)보다 넉넉히 두어 어휘가 늘어도 한 번에 보낼
#: 수 있다.
MAX_REPORT_ENTRIES: Final[int] = 16

ERROR_ORIGIN_NOT_ALLOWED: Final[str] = "ADMIN_ROLES_ISSUE_ORIGIN_NOT_ALLOWED"
ERROR_REPORT_INVALID: Final[str] = "ADMIN_ROLES_ISSUE_REPORT_INVALID"
ERROR_SUBJECT_REQUIRED: Final[str] = "ADMIN_ROLES_ISSUE_SUBJECT_REQUIRED"

_KNOWN: Final[frozenset[str]] = frozenset(ADMIN_ROLES_ISSUES)
#: 형식이 맞는(= 어휘가 늘어도 올 수 있는) 종류 문자열. 어휘 밖이어도 이 모양이면 그 항목만 버린다.
_ISSUE_TOKEN: Final[re.Pattern[str]] = re.compile(r"[a-z][a-z0-9-]{0,31}")

#: ``(status, code, message) -> Response``. 앱 고유 오류 봉투를 쓰는 앱이 넣는다. 기본은
#: problem+json.
ErrorRenderer = Callable[[int, str, str], Response]


@dataclass(frozen=True, slots=True)
class ParsedReport:
    """검사를 통과한 보고.

    ``issues``는 어휘 순서·중복 없음, ``unknown``은 형식만 맞는 어휘 밖 항목 수다.
    """

    issues: tuple[str, ...]
    unknown: int


def parse_admin_roles_issue_report(raw: bytes) -> ParsedReport | None:
    """보고 본문을 검사한다. 모양이 틀리면 None(전체 거절)이다.

    어휘 밖이지만 형식이 맞는 항목은 ``unknown``으로 센다. 다른 키는 무시한다.
    """
    if len(raw) > MAX_REPORT_BYTES:
        return None
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        return None
    if not isinstance(payload, dict):
        return None
    entries = payload.get("issues")
    if not isinstance(entries, list) or not 0 < len(entries) <= MAX_REPORT_ENTRIES:
        return None
    known: set[str] = set()
    unknown = 0
    for entry in entries:
        if not isinstance(entry, str) or _ISSUE_TOKEN.fullmatch(entry) is None:
            return None
        if entry in _KNOWN:
            known.add(entry)
        else:
            unknown += 1
    return ParsedReport(tuple(issue for issue in ADMIN_ROLES_ISSUES if issue in known), unknown)


@dataclass(frozen=True, slots=True)
class Admission:
    """``AdminRolesIssueLimiter.admit``의 결과.

    ``accepted``는 셀 종류, ``dropped``는 상한 때문에 버린 수다.
    """

    accepted: tuple[str, ...]
    dropped: int


def _subject_key(subject: str) -> str:
    return hashlib.sha256(subject.encode("utf-8")).hexdigest()[:22]


class AdminRolesIssueLimiter:
    """worker 메모리의 고정 창 상한 + (주체, 종류) 중복 제거. 모든 표에 크기 상한이 있다.

    창(``window_seconds``)마다 주체 한 명이 받아들여지는 보고는 ``per_subject``건, worker 전체는
    ``total``건이다. 같은 (주체, 종류)는
    ``dedup_seconds`` 안에 다시 세지 않는다(조용히 건너뜀 — 상한 초과가 아니라 dropped가 아니다).
    중복 제거 표가 ``max_dedup``에 차면 새 종류는
    dropped다. 주체는 SHA-256 앞부분만 둔다. 시계는 단조 시계(``time.monotonic``)이고 거꾸로 가면
    창을 새로 연다.

    ``web.rate_limit``의 저장소를 쓰지 않는 이유: 그쪽은 bucket 수에 상한이 없고 비동기이며,
    여기서는 ① 메모리 상한이 필요하고 ② 1시간 중복 제거가
    따로 필요하며 ③ ``await`` 없는 동기 호출이라 이벤트 루프 안에서 원자적이다.
    """

    def __init__(
        self,
        *,
        window_seconds: float = 60.0,
        total: int = 30,
        per_subject: int = 5,
        max_subjects: int = 256,
        dedup_seconds: float = 3600.0,
        max_dedup: int = 1024,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        for name, value in (
            ("window_seconds", window_seconds),
            ("total", total),
            ("per_subject", per_subject),
            ("max_subjects", max_subjects),
            ("dedup_seconds", dedup_seconds),
            ("max_dedup", max_dedup),
        ):
            if not value > 0:
                raise ValueError(f"{name}은 0보다 커야 합니다.")
        self._window = window_seconds
        self._total = total
        self._per_subject = per_subject
        self._max_subjects = max_subjects
        self._dedup_seconds = dedup_seconds
        self._max_dedup = max_dedup
        self._now = now
        self._lock = threading.Lock()
        self._window_start = float("-inf")
        self._accepted = 0
        self._per_key: dict[str, int] = {}
        self._dedup: dict[tuple[str, str], float] = {}

    def _fresh(self, at: float | None, current: float) -> bool:
        # 시계가 거꾸로 가면(at이 미래) 만료로 본다.
        return at is None or current < at or current - at >= self._dedup_seconds

    def admit(self, subject: str, issues: Sequence[str]) -> Admission:
        """보고 하나를 심사해 셀 종류(``accepted``)와 상한으로 버린 수(``dropped``)를 돌려준다."""
        key = _subject_key(subject)
        with self._lock:
            current = self._now()
            if current - self._window_start >= self._window or current < self._window_start:
                self._window_start = current
                self._accepted = 0
                self._per_key = {}
            candidates = [i for i in issues if self._fresh(self._dedup.get((key, i)), current)]
            if not candidates:
                return Admission((), 0)
            used = self._per_key.get(key)
            if used is None:
                subject_full = len(self._per_key) >= self._max_subjects
            else:
                subject_full = used >= self._per_subject
            if subject_full or self._accepted >= self._total:
                return Admission((), 1)
            if len(self._dedup) + len(candidates) > self._max_dedup:
                self._dedup = {
                    k: at for k, at in self._dedup.items() if not self._fresh(at, current)
                }
            room = max(0, self._max_dedup - len(self._dedup))
            accepted = tuple(candidates[:room])
            overflow = len(candidates) - len(accepted)
            if not accepted:
                return Admission((), overflow)
            for issue in accepted:
                self._dedup[(key, issue)] = current
            self._per_key[key] = (used or 0) + 1
            self._accepted += 1
            return Admission(accepted, overflow)


async def _read_bounded_body(request: Request, limit: int) -> bytes | None:
    """본문을 ``limit``바이트까지만 읽는다. 선언 길이나 실제 바이트가 넘으면 None이다."""
    declared = request.headers.get("content-length")
    if declared is not None:
        try:
            if not 0 <= int(declared) <= limit:
                return None
        except ValueError:
            return None
    body = bytearray()
    try:
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > limit:
                return None
    except ClientDisconnect:
        return None
    return bytes(body)


def _call_sink(callback: Callable[[Any], None], value: Any) -> None:
    # 지표 쪽 실패가 보고기를 막지 않는다. 요청에서 온 값은 로그에 남기지 않는다.
    try:
        callback(value)
    except Exception:
        _logger.warning("admin roles issue sink failed", exc_info=True)


def make_admin_roles_issue_router(
    *,
    path: str,
    operation_id: str,
    subject_guard: Callable[..., Any],
    allowed_origins: Callable[[], Iterable[str]],
    on_report: Callable[[tuple[str, ...]], None],
    on_dropped: Callable[[int], None] | None = None,
    render_error: ErrorRenderer | None = None,
    tags: Sequence[str] | None = None,
    limiter: AdminRolesIssueLimiter | None = None,
) -> APIRouter:
    """``POST {path}`` 하나를 가진 라우터를 만든다. 모든 인자는 키워드 전용이다.

    - ``path``·``operation_id``: 필수. 소비자가 OpenAPI 계약을 고정한다(예: PinVi
      ``/auth/me/roles-issues``).
    - ``subject_guard``: **필수** FastAPI 의존. 서버가 아는 **관리 가능 주체**의 불투명 문자열을
      돌려주고, 아니면 401·403을 던진다. 클라이언트에 보이는
      역할 형식이 아니라 서버 권한 정보를 본다(공개 가입 일반 사용자가 경보를 울리지 못하게).
      돌려준 값이 비었거나 문자열이 아니면 401이다.
    - ``allowed_origins``: **필수**. 요청마다 호출한다(설정 재적재를 따른다). 던지면 거절이다.
    - ``on_report(issues)``: 세어야 할 알려진 종류(어휘 순서). ``on_dropped(count)``: 상한·모르는
      항목·중복 표 가득 참으로 버린 수.
    - ``render_error(status, code, message)``: 앱 오류 봉투. 기본은 ``web.problems``
      problem+json이다.
    - 응답은 204(수용·상한 초과·모르는 항목만), 403(Origin), ``subject_guard``의 401·403,
      400(형식·크기)이다. 모두 ``cache-control: no-store``다.
    """
    if not path.startswith("/") or path.startswith("//"):
        raise ValueError("path는 '/'로 시작하는 경로여야 합니다.")
    if not operation_id:
        raise ValueError("operation_id가 비었습니다.")
    for name, value in (
        ("subject_guard", subject_guard),
        ("allowed_origins", allowed_origins),
        ("on_report", on_report),
    ):
        if not callable(value):
            raise TypeError(f"{name}는 호출 가능해야 합니다.")
    rate_limiter = limiter if limiter is not None else AdminRolesIssueLimiter()

    def error(status: int, code: str, message: str) -> Response:
        if render_error is None:
            return problem_response(
                status=status, detail=message, instance=path, code=code,
                headers={"Cache-Control": "no-store"},
            )
        response = render_error(status, code, message)
        response.headers.setdefault("cache-control", "no-store")
        return response

    def origin_allowed(request: Request) -> bool:
        values = request.headers.getlist("origin")
        if len(values) != 1:
            return False
        origin = normalize_origin(values[0], http="allow")
        if origin is None or origin != values[0]:
            return False
        try:
            entries = list(allowed_origins())
        except Exception:
            return False
        return any(
            isinstance(entry, str) and normalize_origin(entry, http="allow") == origin
            for entry in entries
        )

    class OriginGuardedRoute(APIRoute):
        def get_route_handler(self) -> Callable[[Request], Any]:
            handler = super().get_route_handler()

            async def guarded(request: Request) -> Response:
                if not origin_allowed(request):
                    return error(
                        403, ERROR_ORIGIN_NOT_ALLOWED, "허용된 Origin에서만 보낼 수 있습니다."
                    )
                return await handler(request)

            return guarded

    async def report(
        request: Request, subject: Any = Depends(subject_guard)  # noqa: B008
    ) -> Response:
        if not isinstance(subject, str) or not subject:
            return error(401, ERROR_SUBJECT_REQUIRED, "로그인한 관리 계정만 보낼 수 있습니다.")
        raw = await _read_bounded_body(request, MAX_REPORT_BYTES)
        parsed = parse_admin_roles_issue_report(raw) if raw is not None else None
        if parsed is None:
            return error(400, ERROR_REPORT_INVALID, "issues 형식이 맞지 않습니다.")
        accepted: tuple[str, ...] = ()
        dropped = parsed.unknown
        if parsed.issues:
            admission = rate_limiter.admit(subject, parsed.issues)
            accepted = admission.accepted
            dropped += admission.dropped
        if accepted:
            _call_sink(on_report, accepted)
        if dropped and on_dropped is not None:
            _call_sink(on_dropped, dropped)
        return Response(status_code=204, headers={"cache-control": "no-store"})

    router = APIRouter(route_class=OriginGuardedRoute)
    router.add_api_route(
        path,
        report,
        methods=["POST"],
        status_code=204,
        response_class=Response,
        operation_id=operation_id,
        summary="관리 셸 역할 형식 오류 보고",
        tags=list(tags) if tags else None,
        responses={
            400: {"description": "본문 형식 오류 또는 512바이트 초과"},
            401: {"description": "관리 가능 주체 확인 실패"},
            403: {"description": "Origin 없음·허용 목록 아님"},
        },
    )
    return router
