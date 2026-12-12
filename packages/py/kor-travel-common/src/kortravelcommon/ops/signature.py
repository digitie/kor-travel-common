# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""실패 서명(설계 §8) — 같은 원인의 실패를 하나로 묶고 다른 원인은 섞지 않는다.

원문 message는 id·시각·숫자가 섞여 묶음을 깨므로 넣지 않는다
(`failure_fingerprint`와 같은 원칙).
Dagster를 import하지 않는다: 구성 요소는 브리지가 GraphQL로 읽은 값(실패 사유·step·오류
정보·traceback)에서 뽑는다. 구성 요소를 바꾸면 `v2:`로 올리고 옛 서명은 보존한다
(조용한 재묶음 금지).

``signature = "v1:" + sha256("\\x1f".join(components))[:12]``
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import astuple, dataclass
from typing import Any

__all__ = [
    "DAGSTER_WRAPPER_CLASSES",
    "TRANSIENT_RUN_REASONS",
    "FailureComponents",
    "app_frame",
    "canceled_signature",
    "classify_signature",
    "failure_components",
    "infra_signature",
    "normalize_step_key",
    "root_error_class",
    "signature_v1",
    "upstream_component",
]

# common `dagster._TRANSIENT_RUN_REASONS`와 같은 집합(worker·launch 장애는 결정적 오류가 아니다).
TRANSIENT_RUN_REASONS = frozenset({"START_TIMEOUT", "UNEXPECTED_TERMINATION", "RUN_WORKER_RESTART"})
DAGSTER_WRAPPER_CLASSES = frozenset(
    {
        "DagsterExecutionStepExecutionError",
        "DagsterUserCodeExecutionError",
        "DagsterExecutionInterruptedError",
        "DagsterUserCodeProcessError",
        "dagster._core.errors.DagsterExecutionStepExecutionError",
        "dagster._core.errors.DagsterUserCodeExecutionError",
        "dagster._core.errors.DagsterExecutionInterruptedError",
        "dagster._core.errors.DagsterUserCodeProcessError",
    }
)
MAX_CAUSE_DEPTH = 8
_DYNAMIC = re.compile(r"\[[^\]]*\]")
_NUMERIC_SEGMENT = re.compile(r"(?:(?<=[._-])|^)[0-9]+(?=$|[._-])")
_FRAME = re.compile(r'File "([^"]+)", line [0-9]+, in ([A-Za-z_<>][A-Za-z0-9_<>]*)')


@dataclass(frozen=True)
class FailureComponents:
    code_location: str
    job_name: str
    failure_reason: str
    step_key_normalized: str = ""
    root_error_class: str = ""
    sqlstate: str = ""
    upstream: str = ""
    app_frame: str = ""


def signature_v1(components: FailureComponents) -> str:
    joined = "\x1f".join(astuple(components))
    return "v1:" + hashlib.sha256(joined.encode("utf-8")).hexdigest()[:12]


def normalize_step_key(step_key: str | None) -> str:
    """동적 mapping 접미사 `[...]`와 숫자만인 구간(`.3`·`_12`)을 지운다."""
    if not step_key:
        return ""
    text = _DYNAMIC.sub("", step_key)
    text = _NUMERIC_SEGMENT.sub("", text)
    text = re.sub(r"[._-]{2,}", lambda m: m.group(0)[0], text)
    return text.strip("._-")


def root_error_class(error: Mapping[str, Any] | None) -> str:
    """Dagster wrapper를 원인(`cause`) 방향으로 최대 8단계 벗긴 형식 이름.

    `error`는 GraphQL `PythonError` 모양(`className`, `cause`) 또는 `{"cls", "cause"}`다.
    """
    current = error
    name = ""
    for _ in range(MAX_CAUSE_DEPTH + 1):
        if not isinstance(current, Mapping):
            break
        name = str(current.get("className") or current.get("cls") or "")
        cause = current.get("cause")
        if name not in DAGSTER_WRAPPER_CLASSES or not isinstance(cause, Mapping):
            break
        current = cause
    return name


def _module_of(path: str, prefixes: Sequence[str]) -> str | None:
    norm = path.replace("\\", "/")
    if norm.endswith(".py"):
        norm = norm[:-3]
    parts = [p for p in norm.split("/") if p]
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    for i in range(len(parts)):
        dotted = ".".join(parts[i:])
        if any(dotted == p or dotted.startswith(p + ".") for p in prefixes):
            return dotted
    return None


def app_frame(stack: Iterable[str] | str | None, app_prefixes: Sequence[str]) -> str:
    """traceback에서 앱 패키지(접두) 안의 가장 깊은 frame `module:function`, 없으면 ""."""
    if not stack or not app_prefixes:
        return ""
    text = stack if isinstance(stack, str) else "\n".join(stack)
    found = ""
    for match in _FRAME.finditer(text):
        module = _module_of(match.group(1), app_prefixes)
        if module is not None:
            found = f"{module}:{match.group(2)}"
    return found


def upstream_component(
    target: str | None, *, status: int | None = None, result_code: str | None = None
) -> str:
    """실패한 step 시도의 원인 사슬에 붙은 호출 하나 → `target:4xx`·`target:rc=<code>`."""
    if not target:
        return ""
    if result_code:
        return f"{target}:rc={result_code}"
    if status is not None and 100 <= status <= 599:
        return f"{target}:{status // 100}xx"
    return f"{target}:error"


def infra_signature(reason: str) -> str:
    return f"infra:{reason}"


def canceled_signature(job_key: str, *, by_max_runtime: bool) -> str:
    """상한 초과 자동 취소(`max_runtime`)는 기본으로 보이고, 사람이 한 취소(`manual`)는 제외."""
    return f"CANCELED:{'max_runtime' if by_max_runtime else 'manual'}:{job_key}"


def failure_components(
    *,
    code_location: str,
    job_name: str,
    failure_reason: str,
    step_key: str | None = None,
    error: Mapping[str, Any] | None = None,
    sqlstate: str | None = None,
    upstream: str = "",
    app_prefixes: Sequence[str] = (),
) -> FailureComponents:
    stack = None
    if isinstance(error, Mapping):
        stack = error.get("stack")
    return FailureComponents(
        code_location=code_location,
        job_name=job_name,
        failure_reason=failure_reason,
        step_key_normalized=normalize_step_key(step_key),
        root_error_class=root_error_class(error),
        sqlstate=sqlstate or "",
        upstream=upstream,
        app_frame=app_frame(stack, app_prefixes),
    )


def classify_signature(
    components: FailureComponents, *, canceled: bool = False, by_max_runtime: bool = False
) -> str:
    """서명 하나: infra(일시 장애) → CANCELED → v1 순서."""
    job_key = f"{components.code_location}:{components.job_name}"
    if components.failure_reason in TRANSIENT_RUN_REASONS:
        return infra_signature(components.failure_reason)
    if canceled:
        return canceled_signature(job_key, by_max_runtime=by_max_runtime)
    return signature_v1(components)
