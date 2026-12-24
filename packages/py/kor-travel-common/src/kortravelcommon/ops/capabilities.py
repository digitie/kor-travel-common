# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# Original implementation for kor-travel-common.
"""앱이 등록한 화면·구독·동작을 요청 주체의 권한에 따라 표시한다."""

from collections.abc import Iterable, Sequence

from .action_handler import ActionAccess
from .live import TopicSpec, can_read_audit
from .models import OpsCapabilities
from .resource_router import can_read_resources


def build_ops_capabilities(
    access: ActionAccess,
    *,
    capabilities: Sequence[str],
    topics: Iterable[TopicSpec],
    actions: Iterable[str],
    live_enabled: bool,
) -> OpsCapabilities:
    """등록 순서를 유지한다. 각 경로의 실제 인가는 호출부에서 별도로 수행한다."""
    scopes = access.scopes
    if not access.actor.strip() or "ops:read" not in scopes:
        return OpsCapabilities(capabilities=[], topics=[], actions=[])

    allowed = {
        "logs": can_read_audit(scopes),
        "resources": can_read_resources(scopes),
        "live": live_enabled,
    }
    screens = [name for name in dict.fromkeys(capabilities) if allowed.get(name, True)]
    subscriptions = (
        dict.fromkeys(spec.name for spec in topics if spec.delivers(scopes))
        if "live" in screens
        else {}
    )
    return OpsCapabilities(
        capabilities=screens,
        topics=list(subscriptions),
        actions=access.visible(dict.fromkeys(actions)),
    )
