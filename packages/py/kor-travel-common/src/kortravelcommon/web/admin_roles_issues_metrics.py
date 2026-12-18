# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Origin: pinvi@add00d28d56eb3c5158f515624d0765ce7df1dba
# apps/api/app/core/admin_roles_issue_metrics.py
# Modified: 2026-12-18 — 모듈 전역 Counter 대신 (registry, prefix)별 멱등 get-or-create 도우미로
# 바꾸고 prefix를 검증했다. 상한기·본문 검사는 Prometheus 없는 핵심 모듈로 옮겼다(T-225).
"""역할 형식 오류 보고의 Prometheus 카운터 도우미(extra ``prometheus``).

``web.admin_roles_issues``의 라우터 콜백에 그대로 꽂는다::

    counters = admin_roles_issue_counters("pinvi_web")
    make_admin_roles_issue_router(..., on_report=counters.report, on_dropped=counters.dropped)

- ``{prefix}_admin_roles_issues_total{issue}`` — 라벨은 ``issue`` 하나, 값은 닫힌 어휘 다섯
  개뿐이다. **0부터 내보낸다**(``rate()``·
  ``increase()``가 첫 보고를 놓치지 않게).
- ``{prefix}_admin_roles_issue_reports_dropped_total`` — 라벨 없음. 상한 초과·모르는 항목·중복 표
  가득 참으로 버린 수.
- 시계열은 다섯 개 + 하나로 고정이다. 응답 본문·역할 값·사용자 id는 지표에 들어가지 않는다.
- 같은 (registry, prefix)로 다시 부르면 같은 객체를 돌려준다(prometheus_client는 같은 이름을 두 번
  등록하면 ValueError). prefix는
  ``^[a-z][a-z0-9_]*$``다.
- multiprocess(``PROMETHEUS_MULTIPROC_DIR``)에서는 **master가 fork 전에** 한 번 만들어 0 값을 먼저
  쓴다(``prometheus_multiprocess``의
  규약과 같다). worker는 같은 모듈 전역을 상속한다.
"""

from __future__ import annotations

import re
import threading
import weakref
from collections.abc import Iterable

from prometheus_client import REGISTRY, CollectorRegistry, Counter

from ..admin_roles import ADMIN_ROLES_ISSUES

__all__ = ["AdminRolesIssueCounters", "admin_roles_issue_counters"]

_PREFIX = re.compile(r"[a-z][a-z0-9_]*")
_LOCK = threading.Lock()
_BY_REGISTRY: weakref.WeakKeyDictionary[CollectorRegistry, dict[str, AdminRolesIssueCounters]] = (
    weakref.WeakKeyDictionary()
)


class AdminRolesIssueCounters:
    """두 카운터를 묶은 값. 직접 만들지 말고 :func:`admin_roles_issue_counters`를 쓴다."""

    def __init__(self, prefix: str, registry: CollectorRegistry) -> None:
        self.prefix = prefix
        self.issues = Counter(
            f"{prefix}_admin_roles_issues_total",
            "Admin web documents that saw a session role format issue, by issue kind "
            "(first sighting per subject and kind per dedup window, rate-limited). "
            "Should stay 0; non-zero means the server and client role lists disagree.",
            ("issue",),
            registry=registry,
        )
        self.reports_dropped = Counter(
            f"{prefix}_admin_roles_issue_reports_dropped_total",
            "Admin role issue reports or entries dropped by the rate limit, the dedup "
            "table limit, or an unknown issue value.",
            registry=registry,
        )
        # 0부터 내보내야 rate()·increase()가 첫 보고를 놓치지 않는다.
        for issue in ADMIN_ROLES_ISSUES:
            self.issues.labels(issue=issue)

    def report(self, issues: Iterable[str]) -> None:
        """알려진 종류만 센다(어휘 밖 값으로 라벨이 늘지 않게 한 번 더 거른다)."""
        for issue in issues:
            if issue in ADMIN_ROLES_ISSUES:
                self.issues.labels(issue=issue).inc()

    def dropped(self, count: int = 1) -> None:
        if count > 0:
            self.reports_dropped.inc(count)


def admin_roles_issue_counters(
    prefix: str, *, registry: CollectorRegistry | None = None
) -> AdminRolesIssueCounters:
    """(registry, prefix)별로 카운터를 한 번만 만든다. 기본 registry는 전역 ``REGISTRY``다."""
    if not isinstance(prefix, str) or _PREFIX.fullmatch(prefix) is None:
        raise ValueError("prefix는 ^[a-z][a-z0-9_]*$ 형식이어야 합니다.")
    target = registry if registry is not None else REGISTRY
    with _LOCK:
        by_prefix = _BY_REGISTRY.setdefault(target, {})
        counters = by_prefix.get(prefix)
        if counters is None:
            counters = by_prefix[prefix] = AdminRolesIssueCounters(prefix, target)
        return counters
