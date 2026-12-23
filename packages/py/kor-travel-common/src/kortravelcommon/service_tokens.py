# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
"""앱끼리 부를 때 헤더로 보내는 접근 키(서비스 토큰)의 확인. 표준 라이브러리만 쓴다.

앱은 받는 키를 :class:`ServiceKey`로 선언한다. 키마다 **지금 키와 다음 키** 두 개를 함께 받을 수
있어, 부르는 쪽과 동시에 배포하지 않고 키를 바꾼다. FastAPI 연결은 ``web.service_tokens``, 바꾸는
순서는 ``docs/runbooks/api-callers.md``에 있다.

- 원문은 보관하지 않는다. 만들 때 SHA-256으로 바꾸고 상수 시간으로 비교한다. 해시만 설정하는 앱은
  해시를 그대로 준다.
- 쓸 수 없는 값(32자 미만, 예시 값, 헤더에 실을 수 없는 글자)은 받지 않는다. 그 사실은
  :attr:`ServiceKey.problems`에 남고, 기동을 막으려면 :func:`require_usable_service_keys`를 부른다.
- 통과하면 :class:`~kortravelcommon.callers.Caller`를 돌려준다.
- 로그를 남기지 않는다. 예외와 ``repr``에는 이름과 사유만 있다.

``python -m kortravelcommon.service_tokens 환경변수이름…``은 값을 보이지 않고 환경 변수의 키가 이
규칙을 통과하는지 알려 준다. 쉼표로 나눈 목록은 항목마다 본다.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import os
import re
import sys
import threading
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Final, Literal, Protocol

from .callers import SERVER, Caller, server_scopes

__all__ = [
    "MIN_SERVICE_TOKEN_LENGTH",
    "NEXT_SUFFIX",
    "RejectReason",
    "SecretText",
    "ServiceKey",
    "ServiceTokenRejected",
    "ServiceTokenUsage",
    "Slot",
    "match_service_token",
    "require_usable_service_keys",
    "service_key_problems",
]

MIN_SERVICE_TOKEN_LENGTH: Final = 32
#: 다음 키의 환경 변수 이름은 지금 이름 뒤에 이것을 붙인다.
NEXT_SUFFIX: Final = "_NEXT"

Slot = Literal["current", "next"]
RejectReason = Literal["unconfigured", "peer", "missing", "duplicate", "invalid", "scope"]
SLOTS: Final[tuple[Slot, ...]] = ("current", "next")
REASONS: Final[tuple[RejectReason, ...]] = (
    "unconfigured",
    "peer",
    "missing",
    "duplicate",
    "invalid",
    "scope",
)

_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9:._-]{0,127}")
_PREFIX = re.compile(r"[a-z][a-z0-9_]*")
_SHA256 = re.compile(r"[0-9a-f]{64}")
#: 글자가 이 낱말과 숫자만으로 이루어지면 예시 값이다. 무작위 값은 32자를 이렇게 채울 수 없다.
_EXAMPLE = re.compile(
    r"(?=.*[a-z])(?:change|replace|insert|your|me|this|it|with|here|service|access|admin|api|token"
    r"|secret|key|password|placeholder|example|sample|dummy|fake|test|dev|local|value|random|long"
    r"|string|todo|at|least|characters|chars|or|more|must|be|in|production|[0-9])+"
)


class SecretText(Protocol):
    """pydantic ``SecretStr``처럼 값을 꺼내는 함수가 있는 것."""

    def get_secret_value(self) -> str: ...


class ServiceTokenRejected(Exception):
    """통과하지 못한 사유. 값은 없다.

    ``unconfigured``는 쓸 수 있는 키가 없음, ``peer``는 허용하지 않은 접속 주소, ``missing``은 헤더
    없음, ``duplicate``는 헤더가 둘 이상, ``invalid``는 맞는 키 없음, ``scope``는 키는 맞지만 권한이
    없음이다.
    """

    def __init__(self, reason: RejectReason) -> None:
        super().__init__(reason)
        self.reason: RejectReason = reason


def _text(value: str | SecretText | None) -> str:
    if value is None:
        return ""
    return value if isinstance(value, str) else value.get_secret_value()


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _raw_problem(value: str, *, strict: bool) -> str | None:
    if not value.isascii() or not value.isprintable() or value != value.strip():
        return "bad_characters"
    if not strict:
        return None
    if len(value) < MIN_SERVICE_TOKEN_LENGTH:
        return "too_short"
    if len(set(value)) == 1 or _EXAMPLE.fullmatch(re.sub(r"[^a-z0-9]", "", value.lower())):
        return "example_value"
    return None


class ServiceKey:
    """이름 하나로 받는 키. 지금 키와 다음 키 가운데 하나만 맞으면 된다.

    ``current``와 ``next``는 원문, ``current_sha256``과 ``next_sha256``은 원문의 소문자 SHA-256이다.
    같은 칸에 원문과 해시를 함께 줄 수 없다. ``None``과 빈 문자열은 설정하지 않은 것이다.

    ``scopes``는 이 키로 할 수 있는 일이다. 권한마다 키가 다른 앱은 키를 여러 개 선언한다.
    ``actor``는 요청 기록과 감사 기록에 남길 이름이다. 주지 않으면 ``name``이다.

    ``strict=False``는 개발 환경용이다. 길이와 예시 값을 보지 않는다. 헤더에 실을 수 없는 값은
    그래도 받지 않는다.
    """

    __slots__ = ("_digests", "actor", "configured", "name", "problems", "scopes")

    name: str
    actor: str
    scopes: frozenset[str]
    #: 값이 하나라도 설정됐는가. 쓸 수 없는 값도 설정된 것으로 본다.
    configured: bool
    #: ``(칸, 사유)``. 사유는 ``bad_characters``, ``too_short``, ``example_value``, ``bad_digest``다.
    problems: tuple[tuple[Slot, str], ...]
    _digests: tuple[tuple[Slot, str], ...]

    def __init__(
        self,
        name: str,
        current: str | SecretText | None = None,
        next: str | SecretText | None = None,
        *,
        current_sha256: str | None = None,
        next_sha256: str | None = None,
        scopes: Iterable[str] = (),
        actor: str | None = None,
        strict: bool = True,
    ) -> None:
        if not isinstance(name, str) or _NAME.fullmatch(name) is None:
            raise ValueError("키 이름은 영문자나 숫자로 시작하는 128자 이하의 영숫자·:._- 입니다")
        self.name = name
        self.actor = name if actor is None else actor
        if _NAME.fullmatch(self.actor) is None or self.actor.startswith("external:"):
            raise ValueError("기록에 남길 이름의 형식이 다르거나 external:로 시작합니다")
        self.scopes = server_scopes(scopes)
        digests: list[tuple[Slot, str]] = []
        problems: list[tuple[Slot, str]] = []
        configured = False
        for slot, raw, given in (
            (SLOTS[0], _text(current), current_sha256 or ""),
            (SLOTS[1], _text(next), next_sha256 or ""),
        ):
            if raw and given:
                raise ValueError(f"{name}.{slot}: 원문과 SHA-256 가운데 하나만 줍니다")
            if not raw and not given:
                continue
            configured = True
            if raw:
                problem = _raw_problem(raw, strict=strict)
                digest = _digest(raw) if problem is None else ""
            else:
                problem = None if _SHA256.fullmatch(given) else "bad_digest"
                digest = given
            if problem is not None:
                problems.append((slot, problem))
            elif all(digest != other for _, other in digests):
                # 교체를 끝내고 다음 키를 비우지 않은 상태다. 같은 값이므로 지금 키로만 센다.
                digests.append((slot, digest))
        self.configured = configured
        self.problems = tuple(problems)
        self._digests = tuple(digests)

    @property
    def sha256(self) -> frozenset[str]:
        """받는 값들의 SHA-256. 다른 곳에서 같은 값을 쓰는지 볼 때만 쓴다. 기록하지 않는다."""
        return frozenset(digest for _, digest in self._digests)

    def __repr__(self) -> str:
        usable = [slot for slot, _ in self._digests]
        return f"ServiceKey(name={self.name!r}, usable={usable}, problems={list(self.problems)})"


def match_service_token(
    keys: Iterable[ServiceKey], presented: Sequence[str], *, scope: str | None = None
) -> Caller:
    """받은 헤더 값 목록을 키들과 비교한다. 통과하지 못하면 :class:`ServiceTokenRejected`.

    ``presented``에는 그 이름의 헤더를 **모두** 넣는다. 둘 이상이면 앞단과 앱이 서로 다른 값을 볼 수
    있어 값이 맞아도 막는다. ``scope``를 주면 그 권한이 있는 키만 통과한다. 키는 맞지만 권한이 없으면
    사유가 ``scope``이므로, 403과 401을 나누는 앱은 **다른 권한의 키도 함께** 넣는다.
    """
    declared = tuple(keys)
    if not any(key._digests for key in declared):
        raise ServiceTokenRejected("unconfigured")
    if not any(presented):
        raise ServiceTokenRejected("missing")
    if len(presented) != 1:
        raise ServiceTokenRejected("duplicate")
    # 비ASCII 헤더는 읽는 쪽마다 다르게 풀리므로 어떤 키와도 같지 않다고 본다.
    digest = _digest(presented[0]) if presented[0].isascii() else ""
    found = [
        Caller(SERVER, key.name, key.scopes, key.actor, slot)
        for key in declared
        for slot, expected in key._digests
        if hmac.compare_digest(digest, expected)
    ]
    if not found:
        raise ServiceTokenRejected("invalid")
    for caller in found:
        if scope is None or scope in caller.scopes:
            return caller
    raise ServiceTokenRejected("scope")


def service_key_problems(keys: Iterable[ServiceKey]) -> list[str]:
    """쓸 수 없는 값과, 서로 다른 이름이 같은 값을 쓰는 것을 ``이름.칸: 사유``로 모은다.

    다른 비밀(관리용 토큰, 지표 토큰)과 같은 값인지도 보려면 그 값을 ``ServiceKey``로 만들어 함께
    넣는다.
    """
    problems: list[str] = []
    first: dict[str, tuple[ServiceKey, Slot]] = {}
    for key in keys:
        problems += [f"{key.name}.{slot}: {problem}" for slot, problem in key.problems]
        for slot, digest in key._digests:
            owner, owner_slot = first.setdefault(digest, (key, slot))
            if owner is not key:
                problems.append(f"{key.name}.{slot}: same_as {owner.name}.{owner_slot}")
    return problems


def require_usable_service_keys(keys: Iterable[ServiceKey]) -> None:
    """앱이 뜰 때 부른다. 문제가 있으면 ``ValueError``. 설정하지 않은 키는 문제가 아니다."""
    problems = service_key_problems(keys)
    if problems:
        raise ValueError("서비스 토큰을 쓸 수 없습니다: " + ", ".join(problems))


class ServiceTokenUsage:
    """어느 키로 들어왔는지 이름과 칸만 세는 지표. 키를 바꿀 때 옛 키를 꺼도 되는지 본다.

    값은 프로세스의 메모리에 있다. worker가 여럿이면 scrape마다 다른 worker의 값이 나오므로 횟수보다
    ``last_used`` 시각의 ``max_over_time``을 본다. ``names``의 시계열은 0부터 내보낸다.
    """

    def __init__(
        self, prefix: str, names: Iterable[str] = (), *, clock: Callable[[], float] = time.time
    ) -> None:
        if not isinstance(prefix, str) or _PREFIX.fullmatch(prefix) is None:
            raise ValueError("prefix는 ^[a-z][a-z0-9_]*$ 형식이어야 합니다")
        self._prefix = prefix
        self._clock = clock
        self._lock = threading.Lock()
        self._used: dict[tuple[str, Slot], tuple[int, float]] = {}
        self._rejected: dict[str, int] = dict.fromkeys(REASONS, 0)
        for name in names:
            if _NAME.fullmatch(name) is None:
                raise ValueError("키 이름 형식이 아닙니다")
            for slot in SLOTS:
                self._used[name, slot] = (0, 0.0)

    def accepted(self, caller: Caller) -> None:
        if caller.slot is None:
            raise ValueError("서버 키로 들어온 호출만 셉니다")
        now = self._clock()
        with self._lock:
            for slot in SLOTS:
                self._used.setdefault((caller.name, slot), (0, 0.0))
            count, _ = self._used[caller.name, caller.slot]
            self._used[caller.name, caller.slot] = (count + 1, now)

    def rejected(self, reason: RejectReason) -> None:
        with self._lock:
            self._rejected[reason] += 1

    def exposition(self) -> bytes:
        """Prometheus 노출 텍스트. 앱의 지표 뒤에 이어 붙인다."""
        with self._lock:
            used = sorted(self._used.items())
            rejected = list(self._rejected.items())
        requests = f"{self._prefix}_service_token_requests_total"
        last = f"{self._prefix}_service_token_last_used_timestamp_seconds"
        rejections = f"{self._prefix}_service_token_rejections_total"
        lines = [
            f"# HELP {requests} Requests accepted by a service token, by key name and slot.",
            f"# TYPE {requests} counter",
            *(f'{requests}{{key="{k}",slot="{s}"}} {count}' for (k, s), (count, _) in used),
            f"# HELP {last} Unix time a service token was last accepted, 0 if not since start.",
            f"# TYPE {last} gauge",
            *(f'{last}{{key="{k}",slot="{s}"}} {at:.3f}' for (k, s), (_, at) in used),
            f"# HELP {rejections} Requests rejected by the service token check, by reason.",
            f"# TYPE {rejections} counter",
            *(f'{rejections}{{reason="{reason}"}} {count}' for reason, count in rejected),
        ]
        return ("\n".join(lines) + "\n").encode()


_MESSAGES: Final[Mapping[str, str]] = {
    "bad_characters": "앞뒤 공백, 줄바꿈이나 ASCII가 아닌 글자가 있습니다",
    "too_short": f"{MIN_SERVICE_TOKEN_LENGTH}자보다 짧습니다",
    "example_value": "예시 값입니다",
    "bad_digest": "소문자 SHA-256 형식이 아닙니다",
}


def main(argv: Sequence[str] | None = None, environ: Mapping[str, str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m kortravelcommon.service_tokens",
        description="환경 변수의 서비스 토큰을 쓸 수 있는지 값을 보이지 않고 확인합니다. "
        f"이름 뒤에 {NEXT_SUFFIX}를 붙인 변수도 함께 봅니다. "
        "쉼표가 있으면 여러 키의 목록으로 보고 항목마다 이름[순서]로 알려 줍니다.",
    )
    parser.add_argument("names", nargs="+", metavar="환경변수", help="지금 키의 환경 변수 이름")
    names = list(dict.fromkeys(parser.parse_args(argv).names))
    env = os.environ if environ is None else environ
    failed = False
    owners: dict[str, str] = {}
    for base in names:
        for name in (base, base + NEXT_SUFFIX):
            value = env.get(name, "")
            items = [(name, value)] if value else []
            if "," in value:
                parts = [part.strip() for part in value.split(",")]
                items = [(f"{name}[{n}]", part) for n, part in enumerate(filter(None, parts), 1)]
            if not items:
                print(f"{name}: 없음")
            for label, item in items:
                if base.endswith("_SHA256"):
                    problem = None if _SHA256.fullmatch(item) else "bad_digest"
                    digest = item
                else:
                    problem = _raw_problem(item, strict=True)
                    digest = _digest(item)
                owner = owners.setdefault(digest, label)
                failed = failed or problem is not None or owner != label
                if problem is not None:
                    print(f"{label}: 쓸 수 없음 — {_MESSAGES[problem]}")
                elif owner != label:
                    print(f"{label}: {owner}와 같은 값입니다")
                else:
                    print(f"{label}: 쓸 수 있음")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
